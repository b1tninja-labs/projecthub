"""`projecthub shells repo`: the plan for a repository's settings, org access and release environment.

The runner is a fake holding an existing repository's state: nothing here talks to GitHub. What is pinned is
that nothing already there is overwritten or removed without a flag, which calls are planned for a public, a
private and a missing repository, that a dry run sends nothing, and that a failed read stops the command.
"""

from __future__ import annotations

import io
import json
import pathlib

from projecthub import app
from projecthub.shells import cli, repo


class Fake:
    """A scripted `gh` with one repository: answers GETs from its state and records every call."""

    def __init__(
        self,
        visibility: str | None = "public",
        *,
        info: dict[str, object] | None = None,
        environment: dict[str, object] | None = None,
        rules: list[dict[str, str]] | None = None,
        fail: dict[str, tuple[int, str]] | None = None,
    ):
        self.visibility = visibility
        self.info = {
            "description": None,
            "homepage": None,
            "topics": [],
            "has_wiki": True,
            **(info or {}),
        }
        self.environment = environment
        self.rules = rules or []
        self.fail = fail or {}
        self.calls: list[tuple[list[str], str | None]] = []

    def __call__(self, argv: list[str], stdin: str | None = None) -> app.Done:
        self.calls.append((argv, stdin))
        joined = " ".join(argv)
        for needle, (code, err) in self.fail.items():
            if needle in joined:
                return app.Done(code, "", err)
        if argv[:2] == ["api", "user"]:
            return app.Done(0, "4584655\n", "")
        if len(argv) == 2 and argv[0] == "api":
            return self.get(argv[1])
        return app.Done(0, "", "")

    def get(self, endpoint: str) -> app.Done:
        missing = app.Done(1, "", "gh: Not Found (HTTP 404)")
        if self.visibility is None:
            return missing
        if endpoint.endswith("/deployment-branch-policies"):
            return app.Done(0, json.dumps({"branch_policies": self.rules}), "")
        if endpoint.endswith("/environments/release"):
            return (
                missing
                if self.environment is None
                else app.Done(0, json.dumps(self.environment), "")
            )
        return app.Done(0, json.dumps({"visibility": self.visibility, **self.info}), "")

    def writes(self) -> list[str]:
        return [
            " ".join(a)
            for a, _ in self.calls
            if "-X" in a or a[:2] == ["repo", "create"]
        ]

    def body(self, needle: str) -> dict[str, object]:
        return json.loads(
            next(s for a, s in self.calls if "-X" in a and needle in " ".join(a) and s)
        )


def crate(
    tmp_path: pathlib.Path, extra: str = "", name: str = "tftpkit"
) -> pathlib.Path:
    d = tmp_path / "tftpkit"
    (d / "crates" / name).mkdir(parents=True, exist_ok=True)
    (d / "Cargo.toml").write_text(
        '[workspace]\nmembers = ["crates/*"]\n', encoding="utf-8"
    )
    (d / "crates" / name / "Cargo.toml").write_text(
        f'[package]\nname = "{name}"\ndescription = "Sans-I/O TFTP"\n'
        f'keywords = ["tftp", "sans-io", "Bad Topic", "pxe"]\n{extra}',
        encoding="utf-8",
    )
    return d


def go(fake: Fake, directory: pathlib.Path, *flags: str) -> int:
    return repo.main(["o/tftpkit", "--dir", str(directory), *flags], run=fake)


def test_only_the_root_package_or_the_crate_named_like_the_repository_is_used(tmp_path):
    assert repo.crate_meta(crate(tmp_path), "tftpkit").crate == "tftpkit"
    other = crate(tmp_path / "w", name="apdu-core")
    assert repo.crate_meta(other, "tftpkit").crate is None


def test_extra_topics_come_first_and_invalid_ones_are_dropped(tmp_path):
    meta = repo.crate_meta(crate(tmp_path), "tftpkit")
    assert repo.topics(meta, ["Extra_Topic", "tftp"]) == [
        "extra-topic",
        "tftp",
        "sans-io",
        "pxe",
        "rust",
    ]


def test_existing_topics_are_never_removed(tmp_path):
    fake = Fake(info={"topics": ["dhcp", "hyper-v"]})
    assert go(fake, crate(tmp_path), "--apply") == 0
    assert fake.body("/topics")["names"] == [
        "dhcp",
        "hyper-v",
        "tftp",
        "sans-io",
        "pxe",
        "rust",
    ]


def test_an_existing_description_and_homepage_are_kept_unless_overwrite(
    tmp_path, capsys
):
    info = {
        "description": "hand written",
        "homepage": "https://example.invalid",
        "has_wiki": False,
    }
    fake = Fake(info=dict(info))
    assert go(fake, crate(tmp_path), "--apply") == 0
    assert not any("PATCH" in w for w in fake.writes())
    assert "kept 'hand written'" in capsys.readouterr().out
    fake = Fake(info=dict(info))
    assert go(fake, crate(tmp_path), "--apply", "--overwrite") == 0
    assert fake.body("PATCH") == {
        "description": "Sans-I/O TFTP",
        "homepage": "https://crates.io/crates/tftpkit",
    }


def test_an_unpublishable_crate_gets_no_crates_io_homepage(tmp_path):
    fake = Fake()
    assert go(fake, crate(tmp_path, "publish = false\n"), "--apply") == 0
    assert "homepage" not in fake.body("PATCH")


def test_an_existing_environment_keeps_its_protection(tmp_path, capsys):
    env = {
        "deployment_branch_policy": {
            "protected_branches": False,
            "custom_branch_policies": True,
        }
    }
    fake = Fake(environment=env, rules=[{"name": "v*", "type": "tag"}])
    assert go(fake, crate(tmp_path), "--apply") == 0
    assert not any("environments" in w for w in fake.writes())
    assert "left as they are" in capsys.readouterr().out
    fake = Fake(environment=env, rules=[{"name": "v*", "type": "branch"}])
    assert go(fake, crate(tmp_path), "--apply") == 0
    assert [w for w in fake.writes() if "environments" in w and "PUT" in w] == []
    assert any("deployment-branch-policies" in w for w in fake.writes())
    fake = Fake(environment=env, rules=[{"name": "v*", "type": "tag"}])
    assert go(fake, crate(tmp_path), "--apply", "--replace-environment") == 0
    assert any("PUT repos/o/tftpkit/environments/release" in w for w in fake.writes())


def test_a_protected_branches_environment_gets_no_tag_rule(tmp_path):
    env = {
        "deployment_branch_policy": {
            "protected_branches": True,
            "custom_branch_policies": False,
        }
    }
    fake = Fake(environment=env)
    assert go(fake, crate(tmp_path), "--apply") == 0
    assert not any("environments" in w for w in fake.writes())


def test_a_private_repository_gets_org_access_and_no_environment(tmp_path, capsys):
    for visibility in ("private", "internal"):
        fake = Fake(visibility)
        assert go(fake, crate(tmp_path), "--apply") == 0
        assert fake.body("actions/permissions/access") == {
            "access_level": "organization"
        }
        assert not any("environments" in w for w in fake.writes())
    assert "not available for a private repository" in capsys.readouterr().out


def test_no_reviewer_is_an_error_not_a_silent_skip(tmp_path):
    fake = Fake(fail={"api user": (1, "gh: Forbidden (HTTP 403)")})
    assert go(fake, crate(tmp_path), "--apply") == 1
    assert fake.writes() == []
    fake = Fake(fail={"api user": (1, "gh: Forbidden (HTTP 403)")})
    assert go(fake, crate(tmp_path), "--apply", "--no-environment") == 0


def test_a_dry_run_sends_no_write(tmp_path, capsys):
    fake = Fake()
    assert go(fake, crate(tmp_path)) == 0
    assert fake.writes() == []
    assert "nothing changed" in capsys.readouterr().out


def test_apply_on_a_fresh_repository_makes_every_call_in_order(tmp_path):
    fake = Fake()
    assert go(fake, crate(tmp_path), "--apply") == 0
    assert [w.split()[3] for w in fake.writes()] == [
        "repos/o/tftpkit",
        "repos/o/tftpkit/topics",
        "repos/o/tftpkit/environments/release",
        "repos/o/tftpkit/environments/release/deployment-branch-policies",
    ]
    env = fake.body("environments/release")
    assert env["can_admins_bypass"] is False and env["reviewers"] == [
        {"type": "User", "id": 4584655}
    ]


def test_a_failed_read_or_write_stops_and_says_why(tmp_path, capsys):
    fake = Fake(fail={"api repos/o/tftpkit": (1, "gh: Bad credentials (HTTP 401)")})
    assert go(fake, crate(tmp_path), "--apply") == 1
    assert fake.writes() == [] and "Bad credentials" in capsys.readouterr().err
    fake = Fake(
        fail={"PUT repos/o/tftpkit/topics": (1, "gh: Validation Failed (HTTP 422)")}
    )
    assert go(fake, crate(tmp_path), "--apply") == 1
    assert "FAIL  topics" in capsys.readouterr().out
    assert not any("environments" in w for w in fake.writes())


def test_a_missing_repository_needs_create_and_is_public_unless_private(tmp_path):
    fake = Fake(None)
    assert go(fake, crate(tmp_path), "--apply") == 1 and fake.writes() == []
    fake = Fake(None)
    assert go(fake, crate(tmp_path), "--create", "--apply") == 0
    assert fake.writes()[0] == "repo create o/tftpkit --public"
    fake = Fake(None)
    assert go(fake, crate(tmp_path), "--create", "--private", "--apply") == 0
    assert fake.writes()[0] == "repo create o/tftpkit --private"


def test_text_outside_the_console_code_page_does_not_crash(monkeypatch):
    out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr("sys.stdout", out)
    repo.say("a → b")
    out.flush()
    assert b"\\u2192" in out.buffer.getvalue()


def test_the_command_is_registered_and_the_arguments_are_checked(tmp_path):
    assert "repo" in cli.COMMANDS
    assert repo.main(["not-a-slug"], run=Fake()) == 2
    assert repo.main(["o/r", "--dir", str(tmp_path / "nope")], run=Fake()) == 2
