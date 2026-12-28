"""Refuse a commit that deletes structure by accident or adds scratch to a tracked tree.

Both checks exist because they were needed, repeatedly, in one working session: markdown headings were
dropped five separate times by replacement edits that matched a heading line and omitted it from the
replacement text, and scratch output landed in repository trees where a later `git add -A` swept it into
a commit. Neither is caught by a linter or a type checker. Both produce a diff that looks like a
documentation edit, so they survive review until someone counts headings, which nobody does.

The rule is deliberately narrow and it never rewrites anything: if headings vanished, the commit stops
and says which ones. Decide on purpose, then commit again with PROJECTHUB_ALLOW_HEADING_LOSS=1.

A third check guards who a commit is attributed to. It resolves the identity git will actually use
(`git var GIT_AUTHOR_IDENT` and `GIT_COMMITTER_IDENT`, which already fold in GIT_AUTHOR_EMAIL-style
environment variables and `git -c user.email=...`) and refuses any address that is not a GitHub noreply
address, plus empty and auto-detected `user@hostname` identities. The policy is an allow-list, so no
personal address is ever written into this repository; PROJECTHUB_ALLOW_COMMIT_EMAIL=<address> allows one
specific address for one commit.

The same policy applies to the commit message, through a second hook, commit-msg: a Co-authored-by,
Signed-off-by, Reviewed-by or Acked-by trailer naming an address outside the allow-list is refused, because
an editor or agent hook can put an account email there without touching the author identity. With
PROJECTHUB_NO_COAUTHOR=1 a Co-authored-by trailer is refused whatever its address.

    projecthub shells hygiene              # inspect the staged index
    projecthub shells hygiene --install    # wire it up as this repository's pre-commit hook
    projecthub shells hook pre-commit      # what the installed hook runs
    projecthub shells hook commit-msg FILE # what the installed commit-msg hook runs
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
from collections import Counter

from projecthub import paths

# probe_* was the shape scratch actually took here; .log/.out/.err were the redirection targets that got
# committed. Anything matching is refused on the way in, and only reported (not refused) if a commit
# adds nothing new to it.
SCRATCH_RE = re.compile(r"(?:^|/)(?:probe_[^/]+\.py|[^/]+\.(?:log|out|err|diff))$")
HEADING_RE = re.compile(r"^#{1,6} \S.*$", re.MULTILINE)
# Read through projecthub.paths.env, so the spelling commands and notes used before the rename still works.
ALLOW = "PROJECTHUB_ALLOW_HEADING_LOSS"
ALLOW_EMAIL = "PROJECTHUB_ALLOW_COMMIT_EMAIL"
# The allow-list. Anything else is refused, which is why no personal address needs to be named anywhere.
ALLOWED_EMAIL_SUFFIXES = ("@users.noreply.github.com",)
IDENT_RE = re.compile(r"^(?P<name>.*?)\s*<(?P<email>[^<>]*)>")
NO_COAUTHOR = "PROJECTHUB_NO_COAUTHOR"
TRAILER_RE = re.compile(
    r"^[ \t]*(?P<key>co-authored-by|signed-off-by|reviewed-by|acked-by)[ \t]*:(?P<value>.*)$",
    re.IGNORECASE | re.MULTILINE,
)
ANGLE_RE = re.compile(r"<([^<>]*)>")
BARE_RE = re.compile(r"[^\s<>,;]+@[^\s<>,;]+")


def git(args: list[str], cwd: pathlib.Path) -> str:
    done = subprocess.run(  # noqa: S603
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return done.stdout if done.returncode == 0 else ""


def staged_markdown(cwd: pathlib.Path) -> list[str]:
    """Markdown paths added or modified in the index."""
    out = git(
        ["diff", "--cached", "--name-only", "--diff-filter=ACM", "--", "*.md"], cwd
    )
    return [line for line in out.splitlines() if line]


def staged_scratch(cwd: pathlib.Path) -> list[str]:
    """Newly added files whose names mark them as scratch."""
    out = git(["diff", "--cached", "--name-only", "--diff-filter=A"], cwd)
    return [line for line in out.splitlines() if SCRATCH_RE.search(line)]


def heading_regression(before: str, after: str) -> list[str]:
    """Headings present in `before` and gone from `after`, order-insensitive, duplicates preserved.

    Duplicates matter: a document with the same sub-heading twice loses one silently if the comparison
    is a set difference, which is exactly the case a careless replace produces most often.
    """
    lost: list[str] = []
    remaining = Counter(HEADING_RE.findall(after))
    for heading in HEADING_RE.findall(before):
        if remaining[heading] > 0:
            remaining[heading] -= 1
        else:
            lost.append(heading)
    return lost


def identity(kind: str, cwd: pathlib.Path) -> tuple[str, str]:
    """(email, error) git will use for `kind` (AUTHOR or COMMITTER); error is set when git cannot say."""
    done = subprocess.run(  # noqa: S603
        ["git", "var", f"GIT_{kind}_IDENT"],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    match = IDENT_RE.match(done.stdout.strip()) if done.returncode == 0 else None
    if match is None:
        return "", done.stderr.strip() or "git var gave no identity"
    return match["email"].strip(), ""


def email_problem(email: str, allowed: str = "") -> str:
    """Why `email` may not author a commit, or "" if it may."""
    if not email:
        return "is empty"
    if allowed and email.lower() == allowed.strip().lower():
        return ""
    if email.lower().endswith(ALLOWED_EMAIL_SUFFIXES) and not email.startswith("@"):
        return ""
    if "@" not in email or email.rsplit("@", 1)[1].lower().endswith(
        (".(none)", ".local", ".localdomain", ".lan")
    ):
        return "looks like git's auto-detected user@hostname fallback"
    return "is not a GitHub noreply address"


def message_problems(
    message: str, allowed: str = "", no_coauthor: bool = False
) -> list[str]:
    """Reasons a commit message's attribution trailers are not acceptable; `#` lines are git's own comments."""
    text = "\n".join(
        line for line in message.splitlines() if not line.lstrip().startswith("#")
    )
    problems: list[str] = []
    for found in TRAILER_RE.finditer(text):
        key = found["key"].capitalize()
        value = found["value"].strip()
        if no_coauthor and key == "Co-authored-by":
            problems.append(
                f"message trailer '{key}: {value}' refused: {NO_COAUTHOR}=1 forbids co-author trailers"
            )
            continue
        emails = ANGLE_RE.findall(value) or BARE_RE.findall(value)
        for email in emails:
            why = email_problem(email.strip(), allowed)
            if why:
                problems.append(
                    f"message trailer '{key}:' email {email.strip() or '(empty)'} {why}"
                )
    return problems


def identity_problems(cwd: pathlib.Path) -> list[str]:
    """Reasons the identity git would stamp on this commit is not acceptable."""
    allowed = paths.env("ALLOW_COMMIT_EMAIL")
    problems: list[str] = []
    for kind in ("AUTHOR", "COMMITTER"):
        email, error = identity(kind, cwd)
        if error:
            problems.append(f"{kind.lower()} identity cannot be resolved: {error}")
            continue
        why = email_problem(email, allowed)
        if why:
            shown = email or "(empty)"
            problems.append(f"{kind.lower()} email {shown} {why}")
    return problems


def check(cwd: pathlib.Path) -> list[str]:
    """Every reason this staged state should not become a commit."""
    problems: list[str] = []
    if not paths.env("ALLOW_HEADING_LOSS"):
        for path in staged_markdown(cwd):
            before = git(["show", f"HEAD:{path}"], cwd)
            if not before:
                continue  # new file: nothing to regress against
            after = git(["show", f":{path}"], cwd)
            for heading in heading_regression(before, after):
                problems.append(f"{path}: heading vanished: {heading}")
    for path in staged_scratch(cwd):
        problems.append(
            f"{path}: looks like scratch; commit it outside the tree or rename it"
        )
    problems.extend(f"identity: {problem}" for problem in identity_problems(cwd))
    return problems


HOOK_TEMPLATE = """#!/bin/sh
# Installed by `projecthub shells hygiene --install`; it lives in src/projecthub/shells/githooks of a
# projecthub checkout, and the workspace points core.hooksPath at that directory.
# Stops a commit that deletes a markdown heading by accident or adds scratch to the tree.
@@ABOUT@@

# A path the interpreter can read: MSYS sh on Windows prints /d/code, which python does not understand,
# and `pwd -W` gives D:/code there. Elsewhere `pwd -W` fails and plain `pwd` is the answer.
native() { (cd "$1" 2>/dev/null && { pwd -W 2>/dev/null || pwd; }); }

# This file is three directories below the checkout's src directory. PROJECTHUB_SRC overrides that, for
# a hooks directory copied elsewhere; with neither, an installed projecthub has to be importable.
SRC="${PROJECTHUB_SRC:-$(native "$(dirname "$0")/../../..")}"
case "$(uname -s 2>/dev/null)" in
  MINGW* | MSYS* | CYGWIN*) SEP=";" ;;
  *) SEP=":" ;;
esac
if [ -n "$SRC" ] && [ -f "$SRC/projecthub/shells/hygiene.py" ]; then
  PYTHONPATH="$SRC${PYTHONPATH:+$SEP$PYTHONPATH}"
  export PYTHONPATH
fi

# `python` and `py` are not interchangeable on Windows boxes: one is often absent while the other is
# the launcher, and a `python` on PATH can be a stub that runs nothing. The import below is the test.
PY="${PYTHON:-python}"
command -v "$PY" >/dev/null 2>&1 || PY=py

if ! command -v "$PY" >/dev/null 2>&1 || ! "$PY" -c "import projecthub.shells.hygiene" >/dev/null 2>&1; then
  # Deliberately fatal. A gate that cannot run and exits 0 reports the same green as a clean tree,
  # which is how a check becomes decoration without anyone deciding to remove it.
  echo "@@NAME@@: cannot run the projecthub hygiene check (projecthub not importable or no interpreter)." >&2
  echo "@@NAME@@: set PROJECTHUB_SRC or PYTHON, or bypass with --no-verify if you accept no check ran." >&2
  exit 1
fi
exec "$PY" -m projecthub shells hook @@NAME@@@@ARGS@@
"""

PRE_COMMIT_ABOUT = """# Also refuses a commit whose author or committer email is not a GitHub noreply address.
# Escape hatch: git commit --no-verify, PROJECTHUB_ALLOW_HEADING_LOSS=1 for the heading check only, or
# PROJECTHUB_ALLOW_COMMIT_EMAIL=<address> to allow one specific address."""
COMMIT_MSG_ABOUT = """# This is the commit-msg hook: it refuses a message whose Co-authored-by, Signed-off-by, Reviewed-by or
# Acked-by trailer carries an address that is not a GitHub noreply one (PROJECTHUB_ALLOW_COMMIT_EMAIL=<address>
# allows one), and, with PROJECTHUB_NO_COAUTHOR=1, any Co-authored-by trailer. git commit --no-verify skips it."""


def hook_text(name: str, about: str, args: str = "") -> str:
    """The shell script for hook `name`; `args` is what it passes on (git hands commit-msg its message file)."""
    return (
        HOOK_TEMPLATE.replace("@@ABOUT@@", about)
        .replace("@@ARGS@@", args)
        .replace("@@NAME@@", name)
    )


HOOK = hook_text("pre-commit", PRE_COMMIT_ABOUT)
COMMIT_MSG_HOOK = hook_text("commit-msg", COMMIT_MSG_ABOUT, ' "$1"')
HOOK_FILES = {"pre-commit": HOOK, "commit-msg": COMMIT_MSG_HOOK}

MARK = "# Installed by `projecthub shells hygiene --install`"
# The first line of every hook the old generator installed; one of those may be replaced too.
OLD_MARK = "# Installed by " + "sdk-forge/check_hygiene.py --install."
HOOKS = pathlib.Path(__file__).resolve().parent / "githooks"


def install(cwd: pathlib.Path) -> int:
    """Point this repository's hooks path at projecthub's githooks directory, writing the hook if needed."""
    HOOKS.mkdir(parents=True, exist_ok=True)
    for name, text in HOOK_FILES.items():
        hook = HOOKS / name
        if hook.exists():
            current = hook.read_text(encoding="utf-8")
            if MARK not in current and OLD_MARK not in current:
                print(
                    f"refusing to overwrite an existing hook at {hook}", file=sys.stderr
                )
                return 1
    for name, text in HOOK_FILES.items():
        hook = HOOKS / name
        hook.write_text(text, encoding="utf-8", newline="\n")
        hook.chmod(hook.stat().st_mode | 0o111)
    done = subprocess.run(  # noqa: S603
        [
            "git",
            "config",
            "core.hooksPath",
            str(HOOKS.relative_to(cwd) if HOOKS.is_relative_to(cwd) else HOOKS),
        ],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        print(
            f"git config core.hooksPath failed: {done.stderr.strip()}", file=sys.stderr
        )
        return 1
    print(f"hook installed: {cwd} -> {HOOKS}")
    return 0


def report(cwd: pathlib.Path) -> int:
    """Run the checks on `cwd`'s staged index and print why it may not be committed; 1 if it may not."""
    problems = check(cwd)
    for problem in problems:
        print(f"hygiene: {problem}", file=sys.stderr)
    if problems:
        print(
            f"{len(problems)} problem(s); {ALLOW}=1 to override the heading check, "
            f"{ALLOW_EMAIL}=<address> to allow one commit email. "
            "Fix an identity with: git config --global user.email <id>+<login>@users.noreply.github.com",
            file=sys.stderr,
        )
        return 1
    return 0


def report_message(path: pathlib.Path) -> int:
    """Check the commit message file git passes to commit-msg; 1 if its trailers name a refused address."""
    try:
        message = path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        print(
            f"hygiene: cannot read the commit message {path}: {error}", file=sys.stderr
        )
        return 1
    problems = message_problems(
        message,
        paths.env("ALLOW_COMMIT_EMAIL"),
        paths.env("NO_COAUTHOR") == "1",
    )
    for problem in problems:
        print(f"hygiene: {problem}", file=sys.stderr)
    if problems:
        print(
            f"{len(problems)} problem(s); remove the trailer, or {ALLOW_EMAIL}=<address> to allow one address",
            file=sys.stderr,
        )
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="projecthub shells hygiene", description=__doc__
    )
    parser.add_argument(
        "--install", action="store_true", help="set core.hooksPath and write the hook"
    )
    parser.add_argument(
        "--repo", default=".", help="repository to inspect or install into"
    )
    args = parser.parse_args(argv)
    cwd = pathlib.Path(args.repo).resolve()

    if args.install:
        return install(cwd)
    return report(cwd)


if __name__ == "__main__":
    raise SystemExit(main())
