"""Set up the GitHub repository of a project: settings, org access, topics, release environment.

Why this exists. Creating a repository by hand leaves four things to remember, and each was forgotten in turn:
the repository settings (wiki off, description, topics), the *workflow access level* that lets other
repositories of the organisation use a private repository (without it a CI job of one repository that checks
out or builds against a sibling gets a 404, which looks like a missing file and not like a permission), the
`release` environment that gates a crates.io publish, and its tag rule. This command states them once and applies
them idempotently.

What is measured, not assumed. The workflow access endpoint (`actions/permissions/access`) answers HTTP 422 for a
public repository ("Access policy only applies to internal and private repositories"), so the step is planned
only for a private or internal repository and reported as skipped for a public one. Creating the tag rule of the
environment a second time answers 422 as well, which is treated as already done.

Usage:
    projecthub shells repo OWNER/NAME [--dir PATH]             # print the plan, change nothing
    projecthub shells repo OWNER/NAME --apply                  # make the changes
    projecthub shells repo OWNER/NAME --create [--private] --apply
    projecthub shells repo OWNER/NAME --reviewer-id N --no-environment --topic extra ...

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
    """One `gh` invocation: what it does, its arguments, an optional JSON body, and tolerated failures."""

    what: str
    argv: tuple[str, ...]
    body: dict[str, object] | None = None
    tolerate: tuple[int, ...] = ()  # HTTP statuses that mean "already so"


@dataclass
class Meta:
    description: str | None = None
    keywords: list[str] = field(default_factory=list)
    crate: str | None = None


def crate_meta(directory: pathlib.Path) -> Meta:
    """Description, keywords and crate name from the first `[package]` manifest found, or nothing."""
    candidates = [
        directory / "Cargo.toml",
        *sorted((directory / "crates").glob("*/Cargo.toml")),
    ]
    for manifest in candidates:
        try:
            data = tomllib.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            continue
        package = data.get("package")
        if isinstance(package, dict) and isinstance(package.get("name"), str):
            kw = package.get("keywords")
            return Meta(
                description=package.get("description")
                if isinstance(package.get("description"), str)
                else None,
                keywords=[k for k in kw if isinstance(k, str)]
                if isinstance(kw, list)
                else [],
                crate=package["name"],
            )
    return Meta()


def topics(meta: Meta, extra: list[str]) -> list[str]:
    """Valid, de-duplicated topics: the manifest keywords, `rust` for a crate, then the extras."""
    wanted = [*meta.keywords, *(["rust"] if meta.crate else []), *extra]
    out: list[str] = []
    for t in (w.strip().lower().replace("_", "-") for w in wanted):
        if TOPIC.match(t) and t not in out:
            out.append(t)
    return out[:MAX_TOPICS]


def plan(
    slug: str,
    visibility: str | None,
    meta: Meta,
    *,
    extra_topics: list[str],
    reviewer_id: int | None,
    environment: bool = True,
) -> list[Call]:
    """The calls for a repository that exists (`visibility` is public, private or internal)."""
    calls: list[Call] = []
    patch: dict[str, object] = {"has_wiki": False}
    if meta.description:
        patch["description"] = meta.description
    if meta.crate:
        patch["homepage"] = f"https://crates.io/crates/{meta.crate}"
    calls.append(
        Call(
            "repository settings",
            ("api", "-X", "PATCH", f"repos/{slug}", "--input", "-"),
            patch,
        )
    )
    names = topics(meta, extra_topics)
    if names:
        calls.append(
            Call(
                "topics",
                ("api", "-X", "PUT", f"repos/{slug}/topics", "--input", "-"),
                {"names": names},
            )
        )
    if visibility in ("private", "internal"):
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
    if environment and reviewer_id is not None:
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
                None,
                tolerate=(422,),
            )
        )
    return calls


def skipped(visibility: str | None) -> list[str]:
    """Steps deliberately not planned, with the reason, so a dry run shows them."""
    if visibility == "public":
        return [
            "workflow access for the organisation: not applicable (GitHub allows it for private or internal only)"
        ]
    return []


def status_of(done: app.Done) -> int | None:
    m = re.search(r"HTTP (\d{3})", done.err)
    return int(m.group(1)) if m else None


def execute(calls: list[Call], run: Runner) -> list[str]:
    """Run the calls in order; a failure stops the run. Returns the lines to print."""
    lines: list[str] = []
    for c in calls:
        done = run(list(c.argv), json.dumps(c.body) if c.body is not None else None)
        if done.code == 0:
            lines.append(f"ok    {c.what}")
        elif status_of(done) in c.tolerate:
            lines.append(f"ok    {c.what} (already so)")
        else:
            lines.append(f"FAIL  {c.what}: {done.err.strip() or done.out.strip()}")
            return lines
    return lines


def repo_visibility(slug: str, run: Runner) -> str | None | bool:
    """public, private or internal; None if the repository does not exist; False on another error."""
    done = run(["api", f"repos/{slug}", "--jq", ".visibility"], None)
    if done.code == 0:
        return done.out.strip() or False
    return None if status_of(done) == 404 else False


def current_user_id(run: Runner) -> int | None:
    done = run(["api", "user", "--jq", ".id"], None)
    try:
        return int(done.out.strip()) if done.code == 0 else None
    except ValueError:
        return None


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
    args = p.parse_args(argv)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.slug):
        print("projecthub shells repo: the repository is OWNER/NAME", file=sys.stderr)
        return 2
    name = args.slug.split("/", 1)[1]
    directory = args.dir or paths.ROOT / name
    meta = crate_meta(directory)

    found = repo_visibility(args.slug, run)
    if found is False:
        print(f"projecthub shells repo: cannot read {args.slug}", file=sys.stderr)
        return 1
    calls: list[Call] = []
    if found is None:
        if not args.create:
            print(
                f"{args.slug} does not exist; add --create to create it",
                file=sys.stderr,
            )
            return 1
        visibility = "private" if args.private else "public"
        calls.append(
            Call(
                "create the repository",
                (
                    "repo",
                    "create",
                    args.slug,
                    f"--{visibility}",
                    *(["--description", meta.description] if meta.description else []),
                ),
            )
        )
    else:
        visibility = str(found)
    reviewer = (
        args.reviewer_id if args.reviewer_id is not None else current_user_id(run)
    )
    calls += plan(
        args.slug,
        visibility,
        meta,
        extra_topics=args.topic,
        reviewer_id=reviewer,
        environment=not args.no_environment,
    )
    for c in calls:
        print(
            f"{'run ' if args.apply else 'plan'}  {c.what}: gh {' '.join(c.argv)}"
            + (f"  {json.dumps(c.body)}" if c.body else "")
        )
    for note in skipped(visibility):
        print(f"skip  {note}")
    if not args.apply:
        print("nothing changed (add --apply)")
        return 0
    lines = execute(calls, run)
    print("\n".join(lines))
    return 1 if any(line.startswith("FAIL") for line in lines) else 0


if __name__ == "__main__":
    raise SystemExit(main())
