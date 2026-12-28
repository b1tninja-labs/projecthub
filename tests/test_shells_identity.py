"""The commit-identity guard: a commit may only be attributed to an allow-listed address.

These run real git in a temporary repository, with the shipped pre-commit hook wired in through
core.hooksPath, so what is tested is what a commit actually does: the identity git resolves from
GIT_AUTHOR_EMAIL, GIT_COMMITTER_EMAIL, `-c user.email=...` or its own config, and the refusal that follows.
Every address is an example.invalid one; no real address belongs in this repository.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

import pytest

from projecthub.shells import generate, hygiene

PKG = pathlib.Path(generate.__file__).resolve().parent
HOOKS = PKG / "githooks"
NOREPLY = "12345+someone@users.noreply.github.com"
PERSONAL = "someone@personal.example.invalid"

pytestmark = pytest.mark.skipif(shutil.which("sh") is None, reason="the hook is sh")


@pytest.fixture
def sandbox(tmp_path: pathlib.Path):
    """(repo, env): a repository with the hook installed, and an environment git cannot leak out of."""
    home = tmp_path / "home"
    home.mkdir()
    config = home / "gitconfig"
    config.write_text(
        f"[user]\n\tname = Test User\n\temail = {NOREPLY}\n", encoding="utf-8"
    )
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "PROJECTHUB_", "FORGE_")) and k != "EMAIL"
    }
    env.update(
        HOME=str(home),
        USERPROFILE=str(home),
        GIT_CONFIG_GLOBAL=str(config),
        GIT_CONFIG_NOSYSTEM="1",
        PYTHON=sys.executable,
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    for args in (["init", "-q"], ["config", "core.hooksPath", HOOKS.as_posix()]):
        subprocess.run(
            ["git", *args], cwd=repo, env=env, check=True, capture_output=True
        )
    (repo / "a.txt").write_text("x\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "a.txt"], cwd=repo, env=env, check=True, capture_output=True
    )
    return repo, env


def commit(sandbox, *extra: str, git_args: tuple[str, ...] = (), **env: str):
    repo, base = sandbox
    return subprocess.run(
        ["git", *git_args, "commit", "-q", "-m", "m", *extra],
        cwd=repo,
        env={**base, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_noreply_identity_commits(sandbox):
    done = commit(sandbox)
    assert done.returncode == 0, done.stderr


def test_a_personal_author_email_is_refused(sandbox):
    done = commit(sandbox, GIT_AUTHOR_EMAIL=PERSONAL)
    assert done.returncode != 0
    assert PERSONAL in done.stderr
    assert "author email" in done.stderr


def test_a_personal_committer_email_is_refused(sandbox):
    done = commit(sandbox, GIT_COMMITTER_EMAIL=PERSONAL)
    assert done.returncode != 0
    assert PERSONAL in done.stderr
    assert "committer email" in done.stderr


def test_a_dash_c_override_is_refused(sandbox):
    done = commit(sandbox, git_args=("-c", f"user.email={PERSONAL}"))
    assert done.returncode != 0
    assert PERSONAL in done.stderr


def test_the_author_flag_is_refused(sandbox):
    done = commit(sandbox, f"--author=Other <{PERSONAL}>")
    assert done.returncode != 0
    assert PERSONAL in done.stderr


def test_the_escape_variable_allows_exactly_that_address(sandbox):
    done = commit(
        sandbox,
        GIT_AUTHOR_EMAIL=PERSONAL,
        GIT_COMMITTER_EMAIL=PERSONAL,
        PROJECTHUB_ALLOW_COMMIT_EMAIL=PERSONAL,
    )
    assert done.returncode == 0, done.stderr


def test_the_escape_variable_does_not_allow_other_addresses(sandbox):
    done = commit(
        sandbox,
        GIT_AUTHOR_EMAIL=PERSONAL,
        PROJECTHUB_ALLOW_COMMIT_EMAIL="other@example.invalid",
    )
    assert done.returncode != 0


def test_an_empty_identity_is_refused(sandbox):
    done = commit(sandbox, git_args=("-c", "user.email="))
    assert done.returncode != 0
    assert "identity" in done.stderr


def test_the_user_at_hostname_fallback_is_refused(sandbox):
    repo, env = sandbox
    config = pathlib.Path(env["GIT_CONFIG_GLOBAL"])
    config.write_text("[user]\n\tname = Test User\n", encoding="utf-8")
    done = commit(sandbox)
    assert done.returncode != 0
    assert "identity" in done.stderr


@pytest.mark.parametrize(
    ("email", "allowed", "refused"),
    [
        (NOREPLY, "", False),
        ("ME@Users.Noreply.GitHub.com", "", False),
        ("@users.noreply.github.com", "", True),
        ("evil@users.noreply.github.com.example.invalid", "", True),
        (PERSONAL, "", True),
        (PERSONAL, PERSONAL.upper(), False),
        ("", "", True),
        ("user@host.(none)", "", True),
        ("user@WORKSTATION.local", "", True),
    ],
)
def test_email_policy(email, allowed, refused):
    assert bool(hygiene.email_problem(email, allowed)) is refused


def test_a_fallback_shaped_address_is_refused_even_when_git_accepts_it(sandbox):
    # Where git cannot derive a domain it fails by itself and the test above proves little; this one
    # hands it the shape git builds when it can (user@host.(none)) so only the guard can stop it.
    fallback = "dev@buildbox.(none)"
    done = commit(sandbox, GIT_AUTHOR_EMAIL=fallback, GIT_COMMITTER_EMAIL=fallback)
    assert done.returncode != 0
    assert fallback in done.stderr
    assert "fallback" in done.stderr
