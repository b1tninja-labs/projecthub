# Shells: the protocol SDK generator, its gates and the git hook

`projecthub.shells` is the generator that writes the RFC-protocol SDK shells in the workspace, the gates that
judge every generated project, and the pre-commit hook the workspace runs. It came from `sdk-forge`, which is
retired: the planning modules had already moved here, and this is the rest.

## Commands

    projecthub shells generate [--dry-run | --check] [--diff] [--project NAME] [--only KIND] [--adopt]
    projecthub shells generate --plan NAME [--check]      # docs/plan.md of a registered non-shell project
    projecthub shells verify [--project NAME] [--rust PATH] [--json PATH]
    projecthub shells names [--index] [--crates] [--portfolio DIR] NAME ...
    projecthub shells hygiene [--install] [--repo DIR]
    projecthub shells hook pre-commit
    projecthub shells rust new NAME --dest DIR [--bin | --workspace]
    projecthub shells workspace --check | --bootstrap PROJECT [--dry-run]
    projecthub shells repo OWNER/NAME [--dir PATH] [--create [--private]] [--reviewer-id N] [--topic T] [--apply]

`shells repo` is the step that sets a project's GitHub repository up once and the same way every time: wiki off, description and homepage and topics from the crate's `Cargo.toml`, the `release` environment with its `v*` tag rule, and, for a **private or internal** repository, the workflow access level `organization` (`actions/permissions/access`), which is what lets another repository of the organisation use it from CI; without it the second repository gets a 404 that looks like a missing file. A public repository has no such setting (GitHub answers 422), so the step is reported as skipped. It prints the plan and changes nothing without `--apply`, and every step is idempotent. It never overwrites silently: an existing description or homepage is kept unless `--overwrite`, topics are only added, an existing `release` environment is left alone unless `--replace-environment`, and no environment is made for a private repository (required reviewers are documented as unavailable there on the Free, Pro and Team plans). Run it right after the repository is created (`--create` does that too, public unless `--private`).



`--dry-run` and `--check` are the same flag: nothing is written, every change is listed, and the exit status
is 1 if anything would change. `--diff` adds a unified diff to a dry run. A run without `--dry-run` or
`--check` writes into the workspace, including with `--diff`, and records what it wrote in the manifest.

## Where things are

| Was (sdk-forge)          | Now (src/projecthub/shells)  |
|--------------------------|------------------------------|
| `forge.py`               | `generate.py`                |
| `forge_data/`            | `data/`                      |
| `forge_data/generated.json` | `data/generated.json` (the manifest) |
| `templates/`             | `templates/`                 |
| `rustforge.py`           | `rust.py`                    |
| `verify.py`              | `verify.py`                  |
| `names.py`               | `names.py`                   |
| `check_hygiene.py`       | `hygiene.py`                 |
| `workspace.py`           | `workspace.py`               |
| `githooks/pre-commit`    | `githooks/pre-commit`        |
| `requirements-dev.txt`   | `requirements-dev.txt`       |

The templates, the data tables, the manifest and the hook are package data: they ship in the wheel, and the
generator finds them beside `generate.py`.

## Environment

The workspace root is `projecthub.paths.ROOT`: `PROJECTHUB_ROOT`, else `D:/code`. Each variable is read
through `projecthub.paths.env`; [agents.md](agents.md#names-from-before-the-rename) lists the names they had
before the rename, which are still read as fallbacks.

| Variable | Default | What it does |
|----------|---------|--------------|
| `PROJECTHUB_ROOT` | `D:/code` | the workspace the shells live in |
| `PROJECTHUB_MANIFEST` | `data/generated.json` | where the generator records what it last wrote |
| `PROJECTHUB_ALLOW_HEADING_LOSS` | unset | let a commit delete a markdown heading on purpose |
| `PROJECTHUB_ALLOW_COMMIT_EMAIL` | unset | one address the commit-identity check should accept for this commit |
| `PROJECTHUB_NO_COAUTHOR` | unset | `1` makes the commit-msg hook refuse any `Co-authored-by:` trailer, whatever its address |
| `PROJECTHUB_SRC` | the checkout the hook sits in | the `src` directory the hook imports projecthub from |

`VERIFY_TIMEOUT` (seconds per gate, default 900) and `PYTHON` (the interpreter the hook uses) keep their names.

## The git hook

The workspace at `D:\code` sets `core.hooksPath` to the hooks directory of a projecthub checkout at
`D:\code\projecthub`, which is `D:\code\projecthub\src\projecthub\shells\githooks`. The setting belongs to
the workspace, and nothing in this package changes it on its own. `projecthub shells hygiene --install
--repo DIR` writes it for one repository when someone runs that on purpose.

The hook runs `python -m projecthub shells hook pre-commit`. It puts its own checkout's `src` directory on
`PYTHONPATH` first, so it works whether or not projecthub is installed. It refuses a commit that deletes a
markdown heading or adds scratch (`probe_*.py`, `*.log`, `*.out`, `*.err`, `*.diff`). When it cannot import
projecthub, or finds no interpreter, it **exits 1, not 0**. A gate that cannot run and exits 0 reports the
same green as a clean tree. `git commit --no-verify` skips the hook, and that should be a choice someone makes
on purpose, not a habit.

The hook is a POSIX shell script with LF line endings, and `.gitattributes` keeps it that way on Windows
checkouts.

## The commit identity

The hook also refuses a commit made under an address that is not a GitHub noreply one. It asks git what it
will stamp on the commit (`git var GIT_AUTHOR_IDENT` and `git var GIT_COMMITTER_IDENT`), so environment
overrides, `--author` and `git -c user.email=...` are all seen, and refuses when either email is empty, is
git's guessed `user@hostname`, cannot be resolved, or does not end in `@users.noreply.github.com`. The
message names the offending address.

The policy is an allow-list on purpose: a deny-list would have to contain the personal addresses it
forbids, and those do not belong in a public repository. To allow one specific address for one commit, run
`PROJECTHUB_ALLOW_COMMIT_EMAIL=<address> git commit ...`. The usual cause of a refusal is an agent using the
account email its environment supplies instead of the identity in git config; fix the cause with `git config
--global user.email <id>+<login>@users.noreply.github.com`.

The check lives in the hook, so it covers only repositories whose `core.hooksPath` is projecthub's hooks
directory (or that ran `projecthub shells hygiene --install --repo DIR`). `--no-verify` skips it.

## The commit message

A second hook, `commit-msg`, reads the message file git hands it (`python -m projecthub shells hook commit-msg
FILE`) and applies the same allow-list to attribution trailers: a `Co-authored-by:`, `Signed-off-by:`,
`Reviewed-by:` or `Acked-by:` line (any case) whose `<address>` is not a GitHub noreply one is refused, and
the message names the address. A trailer with a bare address and no angle brackets is checked the same way.
Lines starting with `#` are git's comments and are ignored. This closes the path the author check cannot
see: an editor or agent hook that appends a co-author trailer carrying an account email while the commit's
own identity is clean. `PROJECTHUB_ALLOW_COMMIT_EMAIL=<address>` allows one address here too.

`PROJECTHUB_NO_COAUTHOR=1` is an opt-in strictness: the hook then refuses any `Co-authored-by:` trailer,
noreply or not, which is what the workspace rule against `Co-Authored-By` trailers asks for. It is off by
default because a genuine human co-author with a noreply address is legitimate elsewhere. The
`Signed-off-by:`, `Reviewed-by:` and `Acked-by:` trailers are unaffected by it.

Like `pre-commit`, `commit-msg` exits 1 when projecthub or an interpreter cannot be found, and
`--no-verify` skips it. `projecthub shells hygiene --install` writes and wires both hooks; the shipped files
under `githooks/` are what it writes, and a test keeps them identical.

## What generated files say

Generated files now name `projecthub shells generate` as their source. The per-project `AGENTS.md` tells an
agent to run `projecthub pickup --who <your name> --project <name>`. A `docs/plan.md` written before the move
still carries the old generated-file header, and it is still recognised as generator output, so its next
regeneration replaces the header instead of keeping the file as hand-edited.
