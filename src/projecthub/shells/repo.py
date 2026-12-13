"""Set up the GitHub repository of a project: settings, org access, topics, release environment.

Why this exists. Creating a repository by hand leaves four things to remember, and each was forgotten in turn:
the repository settings (wiki off, description, topics), the *workflow access level* that lets other
repositories of the organisation use a private repository (without it a CI job of one repository that checks
out or builds against a sibling gets a 404, which looks like a missing file and not like a permission), the
`release` environment that gates a crates.io publish, and its tag rule. This command states them once and applies
them idempotently.

It never overwrites silently. An existing repository is read first: a description or homepage already there is
kept unless `--overwrite`, topics are added to the existing set and never removed (GitHub's topics PUT replaces
the whole set, so the union is sent), and an existing `release` environment keeps its reviewers and branch
policy unless `--replace-environment`. The environment is skipped for a private or internal repository: GitHub
documents required reviewers as unavailable there on the Free, Pro and Team plans.

What is measured, not assumed. The workflow access endpoint (`actions/permissions/access`) answers HTTP 422 for a
public repository ("Access policy only applies to internal and private repositories"), so the step is planned
only for a private or internal repository and reported as skipped for a public one. The environment's tag rules
are listed before one is added, so nothing is posted twice.

Usage:
    projecthub shells repo OWNER/NAME [--dir PATH]             # print the plan, change nothing
    projecthub shells repo OWNER/NAME --apply                  # make the changes
    projecthub shells repo OWNER/NAME --create [--private] --apply
    projecthub shells repo OWNER/NAME --reviewer-id N --no-environment --topic extra ...
    projecthub shells repo OWNER/NAME --overwrite --replace-environment      # replace what is there

`--dir` is the project checkout (default `ROOT/NAME`); its `Cargo.toml` supplies the description, keywords and
the crates.io homepage when it has a `[package]` (a workspace member's manifest is found under `crates/`).
Nothing is created, changed or sent without `--apply`.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field

from projecthub import app, paths

Runner = Callable[[list[str], str | None], app.Done]

TOPIC = re.compile(r"^[a-z0-9][a-z0-9-]{0,49}$")
MAX_TOPICS = 20


@dataclass(frozen=True)
class Call:
    """One `gh` invocation: what it does, its arguments and an optional JSON body."""

    what: str
    argv: tuple[str, ...]
    body: dict[str, object] | None = None


@dataclass
class Meta:
    description: str | None = None
    keywords: list[str] = field(default_factory=list)
    crate: str | None = None
    publishable: bool = True


@dataclass(frozen=True)
class State:
    """What an existing repository already has. A repository about to be created has none of it."""

    visibility: str
    description: str = ""
    homepage: str = ""
    topics: tuple[str, ...] = ()
    has_wiki: bool = True
    environment: dict[str, object] | None = None
    tag_rules: tuple[tuple[str, str], ...] = ()


class GhError(Exception):
    """A read failed for a reason other than "not there"."""


def crate_meta(directory: pathlib.Path, name: str) -> Meta:
    """The manifest of the root package, or else of the workspace member named like the repository.

    Any other member is not used: its crate name may belong to somebody else on crates.io.
    """
    for manifest in (
        directory / "Cargo.toml",
        directory / "crates" / name / "Cargo.toml",
    ):
        try:
            data = tomllib.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            continue
        package = data.get("package")
        if isinstance(package, dict) and isinstance(package.get("name"), str):
            kw = package.get("keywords")
            description = package.get("description")
            return Meta(
                description=description if isinstance(description, str) else None,
                keywords=[k for k in kw if isinstance(k, str)]
                if isinstance(kw, list)
                else [],
                crate=package["name"],
                publishable=package.get("publish") is not False,
            )
    return Meta()


def topics(meta: Meta, extra: list[str]) -> list[str]:
    """Valid, de-duplicated topics to add: the extras first, then the keywords, then `rust` for a crate."""
    wanted = [*extra, *meta.keywords, *(["rust"] if meta.crate else [])]
    out: list[str] = []
    for t in (w.strip().lower().replace("_", "-") for w in wanted):
        if TOPIC.match(t) and t not in out:
            out.append(t)
    return out


def plan(
    slug: str,
    state: State,
    meta: Meta,
    *,
    extra_topics: list[str],
    reviewer_id: int | None,
    environment: bool = True,
    overwrite: bool = False,
    replace_environment: bool = False,
) -> tuple[list[Call], list[str]]:
    """The calls that change something, and notes on what was deliberately left alone."""
    calls: list[Call] = []
    notes: list[str] = []
    name = slug.split("/", 1)[1]

    patch: dict[str, object] = {}
    changes: list[str] = []
    if state.has_wiki:
        patch["has_wiki"] = False
        changes.append("wiki on -> off")
    wanted = {"description": (state.description, meta.description)}
    if meta.crate == name and meta.publishable:
        wanted["homepage"] = (state.homepage, f"https://crates.io/crates/{meta.crate}")
    for key, (old, new) in wanted.items():
        if not new or new == old:
            continue
        if old and not overwrite:
            notes.append(f"{key}: kept {old!r} (--overwrite replaces it with {new!r})")
            continue
        patch[key] = new
        changes.append(f"{key} {old!r} -> {new!r}")
    if patch:
        calls.append(
            Call(
                f"repository settings ({'; '.join(changes)})",
                ("api", "-X", "PATCH", f"repos/{slug}", "--input", "-"),
                patch,
            )
        )

    have = list(state.topics)
    missing = [t for t in topics(meta, extra_topics) if t not in have]
    room = max(0, MAX_TOPICS - len(have))
    if missing[room:]:
        notes.append(
            f"topics: no room for {', '.join(missing[room:])} (the limit is {MAX_TOPICS})"
        )
    if missing[:room]:
        calls.append(
            Call(
                f"topics (add {', '.join(missing[:room])})",
                ("api", "-X", "PUT", f"repos/{slug}/topics", "--input", "-"),
                {"names": have + missing[:room]},
            )
        )

    if state.visibility in ("private", "internal"):
        calls.append(
            Call(
                "workflow access for the organisation",
                (
                    "api",
                    "-X",
                    "PUT",
                    f"repos/{slug}/actions/permissions/access",
                    "--input",
                    "-",
                ),
                {"access_level": "organization"},
            )
        )
    else:
        notes.append(
            "workflow access for the organisation: not applicable (GitHub allows it for private or internal only)"
        )

    if not environment:
        return calls, notes
    if state.visibility in ("private", "internal"):
        notes.append(
            "release environment: not available for a private repository on the Free, Pro or Team plan"
        )
        return calls, notes
    custom = True
    if state.environment is not None and not replace_environment:
        notes.append(
            "release environment: exists, reviewers and branch policy left as they are"
        )
        policy = state.environment.get("deployment_branch_policy")
        custom = (
            isinstance(policy, dict) and policy.get("custom_branch_policies") is True
        )
    else:
        if reviewer_id is None:
            raise GhError(
                "cannot tell who should review a release; pass --reviewer-id N or --no-environment"
            )
        calls.append(
            Call(
                "release environment",
                (
                    "api",
                    "-X",
                    "PUT",
                    f"repos/{slug}/environments/release",
                    "--input",
                    "-",
                ),
                {
                    "reviewers": [{"type": "User", "id": reviewer_id}],
                    "deployment_branch_policy": {
                        "protected_branches": False,
                        "custom_branch_policies": True,
                    },
                    "can_admins_bypass": False,
                },
            )
        )
    if not custom:
        notes.append(
            "release environment tag rule v*: skipped, the environment does not use custom branch policies"
        )
    elif ("v*", "tag") not in state.tag_rules:
        calls.append(
            Call(
                "release environment tag rule v*",
                (
                    "api",
                    "-X",
                    "POST",
                    f"repos/{slug}/environments/release/deployment-branch-policies",
                    "-f",
                    "name=v*",
                    "-f",
                    "type=tag",
                ),
            )
        )
    return calls, notes


def status_of(done: app.Done) -> int | None:
    m = re.search(r"HTTP (\d{3})", done.err)
    return int(m.group(1)) if m else None


def execute(calls: list[Call], run: Runner) -> list[str]:
    """Run the calls in order; a failure stops the run. Returns the lines to print."""
    lines: list[str] = []
    for c in calls:
        done = run(list(c.argv), json.dumps(c.body) if c.body is not None else None)
        if done.code != 0:
            lines.append(f"FAIL  {c.what}: {done.err.strip() or done.out.strip()}")
            return lines
        lines.append(f"ok    {c.what}")
    return lines


def read(endpoint: str, run: Runner) -> dict[str, object] | None:
    """GET a JSON object; None for 404, `GhError` (with gh's message) for anything else."""
    done = run(["api", endpoint], None)
    if done.code != 0:
        if status_of(done) == 404:
            return None
        raise GhError(f"cannot read {endpoint}: {done.err.strip()}")
    try:
        data = json.loads(done.out)
    except ValueError as e:
        raise GhError(f"cannot read {endpoint}: not JSON") from e
    if not isinstance(data, dict):
        raise GhError(f"cannot read {endpoint}: unexpected answer")
    return data


def read_state(slug: str, run: Runner) -> State | None:
    repo_json = read(f"repos/{slug}", run)
    if repo_json is None:
        return None
    env = read(f"repos/{slug}/environments/release", run)
    rules: list[tuple[str, str]] = []
    if env is not None:
        listed = read(
            f"repos/{slug}/environments/release/deployment-branch-policies", run
        )
        policies = (listed or {}).get("branch_policies")
        for r in policies if isinstance(policies, list) else []:
            rules.append((str(r.get("name")), str(r.get("type", "branch"))))
    names = repo_json.get("topics")
    return State(
        visibility=str(repo_json.get("visibility") or "private"),
        description=str(repo_json.get("description") or ""),
        homepage=str(repo_json.get("homepage") or ""),
        topics=tuple(str(t) for t in names) if isinstance(names, list) else (),
        has_wiki=bool(repo_json.get("has_wiki")),
        environment=env,
        tag_rules=tuple(rules),
    )


def current_user_id(run: Runner) -> int | None:
    done = run(["api", "user", "--jq", ".id"], None)
    try:
        return int(done.out.strip()) if done.code == 0 else None
    except ValueError:
        return None


def say(line: str, *, err: bool = False) -> None:
    """Print text that may not fit the console's code page (a crate description with an arrow, say)."""
    stream = sys.stderr if err else sys.stdout
    encoding = stream.encoding or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding), file=stream)


def main(argv: list[str] | None = None, run: Runner = app.gh) -> int:
    p = argparse.ArgumentParser(
        prog="projecthub shells repo", description=__doc__.split("\n\n")[0]
    )
    p.add_argument("slug", help="OWNER/NAME")
    p.add_argument(
        "--dir", type=pathlib.Path, help="the project checkout (default ROOT/NAME)"
    )
    p.add_argument(
        "--apply",
        action="store_true",
        help="make the changes (default: print the plan)",
    )
    p.add_argument(
        "--create",
        action="store_true",
        help="create the repository if it does not exist",
    )
    p.add_argument(
        "--private",
        action="store_true",
        help="with --create: private instead of public",
    )
    p.add_argument(
        "--reviewer-id",
        type=int,
        help="user id that must approve a release (default: you)",
    )
    p.add_argument(
        "--no-environment", action="store_true", help="skip the release environment"
    )
    p.add_argument(
        "--topic", action="append", default=[], help="an extra topic (repeatable)"
    )
    p.add_argument(
        "--overwrite",
        action="store_true",
        help="replace an existing description or homepage",
    )
    p.add_argument(
        "--replace-environment",
        action="store_true",
        help="replace an existing release environment's protection",
    )
    args = p.parse_args(argv)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.slug):
        say("projecthub shells repo: the repository is OWNER/NAME", err=True)
        return 2
    name = args.slug.split("/", 1)[1]
    if args.dir is not None and not args.dir.is_dir():
        say(f"projecthub shells repo: no such directory: {args.dir}", err=True)
        return 2
    meta = crate_meta(args.dir or paths.ROOT / name, name)

    try:
        state = read_state(args.slug, run)
        calls: list[Call] = []
        if state is None:
            if not args.create:
                say(f"{args.slug} does not exist; add --create to create it", err=True)
                return 1
            visibility = "private" if args.private else "public"
            state = State(visibility=visibility)
            calls.append(
                Call(
                    "create the repository",
                    ("repo", "create", args.slug, f"--{visibility}"),
                )
            )
        reviewer = (
            args.reviewer_id if args.reviewer_id is not None else current_user_id(run)
        )
        planned, notes = plan(
            args.slug,
            state,
            meta,
            extra_topics=args.topic,
            reviewer_id=reviewer,
            environment=not args.no_environment,
            overwrite=args.overwrite,
            replace_environment=args.replace_environment,
        )
    except GhError as e:
        say(f"projecthub shells repo: {e}", err=True)
        return 1
    calls += planned
    for c in calls:
        body = f"  {json.dumps(c.body)}" if c.body else ""
        say(
            f"{'run ' if args.apply else 'plan'}  {c.what}: gh {' '.join(c.argv)}{body}"
        )
    for note in notes:
        say(f"keep  {note}")
    if not calls:
        say("nothing to change")
        return 0
    if not args.apply:
        say("nothing changed (add --apply)")
        return 0
    lines = execute(calls, run)
    for line in lines:
        say(line)
    return 1 if any(line.startswith("FAIL") for line in lines) else 0


if __name__ == "__main__":
    raise SystemExit(main())
