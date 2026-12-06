"""`projecthub shells repo`: the plan for a repository's settings, org access and release environment.

The runner is a fake: nothing here talks to GitHub. What is pinned is which calls are planned for a public,
a private and a missing repository, that a dry run sends nothing, and the two measured GitHub behaviours (the
workflow access endpoint only for private or internal repositories; a repeated tag rule answers 422).
"""

from __future__ import annotations

import json
import pathlib

from projecthub import app
from projecthub.shells import cli, repo


class Fake:
    """A scripted `gh`: answers by the endpoint in the argument list and records every call."""

    def __init__(
        self,
        visibility: str | None = "public",
        fail: dict[str, tuple[int, str]] | None = None,
    ):
        self.visibility = visibility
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
        if (
            argv[0] == "api"
            and "--jq" in argv
            and argv[1].startswith("repos/")
            and ".visibility" in argv
        ):
            if self.visibility is None:
                return app.Done(1, "", "gh: Not Found (HTTP 404)")
            return app.Done(0, self.visibility + "\n", "")
        return app.Done(0, "", "")

    def writes(self) -> list[str]:
        return [
            " ".join(a)
            for a, _ in self.calls
            if "-X" in a or a[:2] == ["repo", "create"]
        ]


def crate(tmp_path: pathlib.Path) -> pathlib.Path:
    d = tmp_path / "tftpkit"
    (d / "crates" / "tftpkit").mkdir(parents=True, exist_ok=True)
    (d / "Cargo.toml").write_text(
        '[workspace]\nmembers = ["crates/*"]\n', encoding="utf-8"
    )
    (d / "crates" / "tftpkit" / "Cargo.toml").write_text(
        '[package]\nname = "tftpkit"\ndescription = "Sans-I/O TFTP"\nkeywords = ["tftp", "sans-io", "Bad Topic", "pxe"]\n',
        encoding="utf-8",
    )
    return d


def test_meta_comes_from_the_first_package_manifest(tmp_path):
    meta = repo.crate_meta(crate(tmp_path))
    assert (meta.crate, meta.description) == ("tftpkit", "Sans-I/O TFTP")
    assert repo.topics(meta, ["Extra_Topic", "tftp"]) == [
        "tftp",
        "sans-io",
        "pxe",
        "rust",
        "extra-topic",
    ]


def test_a_public_repository_gets_no_workflow_access_call():
    calls = repo.plan(
        "o/r", "public", repo.Meta("d", [], "r"), extra_topics=[], reviewer_id=7
    )
    assert not any("actions/permissions/access" in " ".join(c.argv) for c in calls)
    assert repo.skipped("public")


def test_a_private_repository_gets_organisation_workflow_access():
    for visibility in ("private", "internal"):
        calls = repo.plan(
            "o/r", visibility, repo.Meta(), extra_topics=[], reviewer_id=7
        )
        access = [c for c in calls if "actions/permissions/access" in " ".join(c.argv)]
        assert len(access) == 1 and access[0].body == {"access_level": "organization"}
        assert not repo.skipped(visibility)


def test_the_environment_needs_a_reviewer_and_can_be_left_out():
    assert not any(
        "environments" in " ".join(c.argv)
        for c in repo.plan(
            "o/r", "public", repo.Meta(), extra_topics=[], reviewer_id=None
        )
    )
    assert not any(
        "environments" in " ".join(c.argv)
        for c in repo.plan(
            "o/r",
            "public",
            repo.Meta(),
            extra_topics=[],
            reviewer_id=7,
            environment=False,
        )
    )
    env = [
        c
        for c in repo.plan("o/r", "public", repo.Meta(), extra_topics=[], reviewer_id=7)
        if c.what == "release environment"
    ][0]
    assert env.body["can_admins_bypass"] is False and env.body["reviewers"] == [
        {"type": "User", "id": 7}
    ]


def test_a_dry_run_sends_no_write(tmp_path, capsys):
    fake = Fake("private")
    assert repo.main(["o/tftpkit", "--dir", str(crate(tmp_path))], run=fake) == 0
    assert fake.writes() == []
    out = capsys.readouterr().out
    assert (
        "plan" in out
        and "nothing changed" in out
        and "actions/permissions/access" in out
    )


def test_apply_makes_every_planned_call_in_order(tmp_path):
    fake = Fake("private")
    assert (
        repo.main(["o/tftpkit", "--dir", str(crate(tmp_path)), "--apply"], run=fake)
        == 0
    )
    writes = fake.writes()
    assert [w.split()[3] if w.startswith("api") else w for w in writes] == [
        "repos/o/tftpkit",
        "repos/o/tftpkit/topics",
        "repos/o/tftpkit/actions/permissions/access",
        "repos/o/tftpkit/environments/release",
        "repos/o/tftpkit/environments/release/deployment-branch-policies",
    ]
    patch = json.loads(next(s for a, s in fake.calls if "PATCH" in a))
    assert patch == {
        "has_wiki": False,
        "description": "Sans-I/O TFTP",
        "homepage": "https://crates.io/crates/tftpkit",
    }


def test_a_repeated_tag_rule_is_already_so_but_another_failure_stops_the_run(
    tmp_path, capsys
):
    ok = Fake(
        "public",
        {"deployment-branch-policies": (1, "gh: Validation Failed (HTTP 422)")},
    )
    assert (
        repo.main(["o/tftpkit", "--dir", str(crate(tmp_path)), "--apply"], run=ok) == 0
    )
    assert "already so" in capsys.readouterr().out
    bad = Fake("public", {"/topics": (1, "gh: Forbidden (HTTP 403)")})
    assert (
        repo.main(["o/tftpkit", "--dir", str(crate(tmp_path)), "--apply"], run=bad) == 1
    )
    assert "FAIL  topics" in capsys.readouterr().out
    assert not any("environments" in w for w in bad.writes())


def test_a_missing_repository_needs_create_and_create_is_public_unless_private(
    tmp_path,
):
    fake = Fake(None)
    assert (
        repo.main(["o/tftpkit", "--dir", str(crate(tmp_path)), "--apply"], run=fake)
        == 1
    )
    assert fake.writes() == []
    fake = Fake(None)
    assert (
        repo.main(
            ["o/tftpkit", "--dir", str(crate(tmp_path)), "--create", "--apply"],
            run=fake,
        )
        == 0
    )
    assert any(w.startswith("repo create o/tftpkit --public") for w in fake.writes())
    fake = Fake(None)
    repo.main(
        [
            "o/tftpkit",
            "--dir",
            str(crate(tmp_path)),
            "--create",
            "--private",
            "--apply",
        ],
        run=fake,
    )
    assert any("--private" in w for w in fake.writes())
    assert any("actions/permissions/access" in w for w in fake.writes())


def test_the_command_is_registered_and_the_slug_is_checked(capsys):
    assert "repo" in cli.COMMANDS
    assert repo.main(["not-a-slug"], run=Fake()) == 2
