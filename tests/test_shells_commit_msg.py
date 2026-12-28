"""The commit-msg guard: an attribution trailer may only name an allow-listed address.

Real git in a temporary repository, with the shipped hooks wired in through core.hooksPath, so what is
tested is what `git commit` does with a message. Every address is an example.invalid one; no real address
belongs in this repository.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

import pytest

from projecthub.shells import generate, hygiene

HOOKS = pathlib.Path(generate.__file__).resolve().parent / "githooks"
NOREPLY = "12345+someone@users.noreply.github.com"
FOREIGN = "pat@trailer.example.invalid"
THEM = "Pat Example"

pytestmark = pytest.mark.skipif(shutil.which("sh") is None, reason="the hook is sh")


@pytest.fixture
def sandbox(tmp_path: pathlib.Path):
    """(repo, env): a repository with the hooks installed, an allowed identity, and a sealed environment."""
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
        PYTHONPATH=str(pathlib.Path(generate.__file__).resolve().parents[2]),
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


def commit(sandbox, message: str, **env: str):
    repo, base = sandbox
    return subprocess.run(
        ["git", "commit", "-q", "-m", message],
        cwd=repo,
        env={**base, **env},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    "trailer", ["Co-authored-by", "Signed-off-by", "Reviewed-by", "Acked-by"]
)
def test_a_trailer_with_a_foreign_email_is_refused(sandbox, trailer):
    done = commit(sandbox, f"subject\n\n{trailer}: {THEM} <{FOREIGN}>")
    assert done.returncode != 0
    assert FOREIGN in done.stderr
    assert "trailer" in done.stderr


def test_trailer_keys_are_case_insensitive(sandbox):
    done = commit(sandbox, f"subject\n\nCO-AUTHORED-BY: {THEM} <{FOREIGN}>")
    assert done.returncode != 0
    assert FOREIGN in done.stderr


def test_a_noreply_trailer_commits(sandbox):
    done = commit(sandbox, f"subject\n\nCo-authored-by: {THEM} <{NOREPLY}>")
    assert done.returncode == 0, done.stderr


def test_an_address_in_prose_is_not_a_trailer(sandbox):
    done = commit(sandbox, f"subject mentioning <{FOREIGN}> in prose")
    assert done.returncode == 0, done.stderr


def test_a_bare_address_in_a_trailer_is_refused(sandbox):
    done = commit(sandbox, f"subject\n\nSigned-off-by: {FOREIGN}")
    assert done.returncode != 0
    assert FOREIGN in done.stderr


def test_the_escape_variable_allows_that_trailer_address(sandbox):
    done = commit(
        sandbox,
        f"subject\n\nSigned-off-by: {THEM} <{FOREIGN}>",
        PROJECTHUB_ALLOW_COMMIT_EMAIL=FOREIGN,
    )
    assert done.returncode == 0, done.stderr


def test_a_comment_line_is_not_a_trailer(sandbox):
    repo, base = sandbox
    msg = repo / "msg.txt"
    msg.write_text(
        f"subject\n\n# Co-authored-by: {THEM} <{FOREIGN}>\n", encoding="utf-8"
    )
    done = subprocess.run(
        ["git", "commit", "-q", "-F", str(msg)],
        cwd=repo,
        env=base,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr


def test_no_coauthor_refuses_any_coauthor_trailer(sandbox):
    done = commit(
        sandbox,
        f"subject\n\nCo-authored-by: {THEM} <{NOREPLY}>",
        PROJECTHUB_NO_COAUTHOR="1",
    )
    assert done.returncode != 0
    assert "PROJECTHUB_NO_COAUTHOR" in done.stderr


def test_no_coauthor_leaves_other_trailers_alone(sandbox):
    done = commit(
        sandbox,
        f"subject\n\nSigned-off-by: {THEM} <{NOREPLY}>",
        PROJECTHUB_NO_COAUTHOR="1",
    )
    assert done.returncode == 0, done.stderr


def test_a_coauthor_commits_unless_the_variable_is_one(sandbox):
    done = commit(
        sandbox,
        f"subject\n\nCo-authored-by: {THEM} <{NOREPLY}>",
        PROJECTHUB_NO_COAUTHOR="0",
    )
    assert done.returncode == 0, done.stderr


def test_message_policy_unit():
    assert hygiene.message_problems(f"s\n\nCo-authored-by: A <{FOREIGN}>")
    assert not hygiene.message_problems(f"s\n\nCo-authored-by: A <{NOREPLY}>")
    assert hygiene.message_problems(
        f"s\n\nCo-authored-by: A <{NOREPLY}>", no_coauthor=True
    )
    assert not hygiene.message_problems(
        f"s\n\nCo-authored-by: A <{FOREIGN}>", allowed=FOREIGN
    )
