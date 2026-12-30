import json
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from jar_preflight import MAX_DESCRIPTOR, audit, main


def build(path, **members):
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as jar:
        for name, body in members.items():
            jar.writestr(name, body)
    return path


def plugin(path, name="Chat", extra="", descriptor="plugin.yml"):
    text = f"name: {name}\nversion: 1.10\nmain: example.Main\n{extra}"
    return build(path, **{descriptor: text})


def test_dependencies_are_resolved_by_name_or_alias(tmp_path, capsys):
    plugin(tmp_path / "chat.JAR", extra="depend: [API, On]\nsoftdepend: [Optional]")
    plugin(tmp_path / "z.jar", "On", "provides: [API]")
    assert main([str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["findings"] == []
    assert data["plugins"][0] == {
        "file": "chat.JAR",
        "name": "Chat",
        "version": "1.10",
        "descriptor": "plugin.yml",
        "requires": ["API", "On"],
        "provides": [],
    }


def test_paper_merges_required_dependencies_from_both_phases(tmp_path):
    extra = """dependencies:
  bootstrap:
    Early: {}
    Shared: {required: true}
  server:
    Late: {}
    Shared: {required: false}
    Optional: {required: false}
"""
    path = plugin(tmp_path / "paper.jar", extra=extra, descriptor="paper-plugin.yml")
    plugins, findings = audit([path], "paper")
    assert plugins[0].requires == ("Early", "Late", "Shared")
    assert [f.message for f in findings] == [
        "Chat requires Early",
        "Chat requires Late",
        "Chat requires Shared",
    ]
    assert "Paper-only" in audit([path], "bukkit")[1][0].message


def test_platform_selects_descriptor(tmp_path):
    both = build(
        tmp_path / "both.jar",
        **{
            "plugin.yml": "name: One\nversion: 1\nmain: a.B",
            "paper-plugin.yml": "name: Two\nversion: 2\nmain: c.D",
        },
    )
    assert audit([both], "paper")[0][0].name == "Two"
    assert audit([both], "bukkit")[0][0].name == "One"


def test_duplicate_providers_and_missing_dependencies(tmp_path, capsys):
    plugin(tmp_path / "old.jar", "Bridge", "provides: [API]")
    plugin(tmp_path / "new.jar", "Bridge", "provides: [API]")
    plugin(tmp_path / "chat.jar", extra="depend: [Permissions, Permissions]")
    assert main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "[duplicate] new.jar  API also provided by old.jar" in out
    assert "[duplicate] new.jar  Bridge also provided by old.jar" in out
    assert out.count("Chat requires Permissions") == 1
    assert "3 JARs checked, 3 findings" in out


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("[unfinished", "yaml"),
        ("name: Chat\nmain: a.B", "descriptor"),
        ("name: Chat\nversion: 1", "descriptor"),
        ("name: Chat\nname: Another\nmain: a.B\nversion: 1", "descriptor"),
        ("name: Chat\nmain: a.B\nversion: 1\ndepend: Vault", "descriptor"),
        ("#" * (MAX_DESCRIPTOR + 1), "descriptor"),
    ],
)
def test_malformed_descriptors_are_local_to_one_jar(tmp_path, text, code):
    bad = build(tmp_path / "bad.jar", **{"plugin.yml": text})
    good = plugin(tmp_path / "good.jar")
    plugins, findings = audit([bad, good], "paper")
    assert [p.file for p in plugins] == ["good.jar"]
    assert [(f.file, f.code) for f in findings] == [("bad.jar", code)]


def test_mod_and_corrupt_archive_do_not_stop_scan(tmp_path, capsys):
    build(tmp_path / "mod.jar", **{"fabric.mod.json": "{}"})
    (tmp_path / "broken.jar").write_bytes(b"not a zip")
    (tmp_path / "disabled.jar.off").touch()
    (tmp_path / "old").mkdir()
    plugin(tmp_path / "old" / "hidden.jar")
    assert main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "Fabric mod detected" in out
    assert "[archive] broken.jar" in out
    assert "2 JARs checked, 2 findings" in out


def test_empty_or_missing_directory_is_a_usage_error(tmp_path, capsys):
    assert main([str(tmp_path)]) == 2
    assert main([str(tmp_path / "absent")]) == 2
    assert not capsys.readouterr().out


def test_control_characters_cannot_spoof_terminal_lines(tmp_path, capsys):
    plugin(tmp_path / "console.jar", r'"hello\n[missing] fake"')
    assert main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "\n[missing]" not in out
    assert r"hello\n[missing]" in out
