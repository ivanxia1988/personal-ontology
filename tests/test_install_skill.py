"""ontology install-skill copies the repo skill and does not follow symlinks."""

import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from personal_ontology.cli import main
from personal_ontology.skill_bundle import SKILL_FILENAMES, load_skill_files

ROOT = Path(__file__).resolve().parents[1]
REPO_SKILL = ROOT / "skills" / "personal-ontology"
BUNDLED = ROOT / "src" / "personal_ontology" / "bundled_skill"

GLOBAL_DEST = {
    "claude": Path(".claude/skills/personal-ontology"),
    "codex": Path(".codex/skills/personal-ontology"),
    "cursor": Path(".cursor/skills/personal-ontology"),
}
PROJECT_DEST = {
    "claude": Path(".claude/skills/personal-ontology"),
    "codex": Path(".agents/skills/personal-ontology"),
    "cursor": Path(".cursor/skills/personal-ontology"),
}


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ONTOLOGY_HOME", raising=False)
    return tmp_path


def _assert_matches_repo(dest: Path) -> None:
    for name in SKILL_FILENAMES:
        assert (dest / name).read_bytes() == (REPO_SKILL / name).read_bytes()


def test_bundled_skill_is_the_repo_skill_via_symlink():
    loaded = load_skill_files()
    assert tuple(loaded) == SKILL_FILENAMES
    for name in SKILL_FILENAMES:
        link = BUNDLED / name
        assert link.is_symlink()
        assert link.resolve() == (REPO_SKILL / name).resolve()
        assert loaded[name] == (REPO_SKILL / name).read_bytes()
    assert loaded["SKILL.md"].startswith(b"---\n")
    assert loaded["deep-dive-playbook.md"].startswith(b"# Deep-dive playbook")
    package_data = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "bundled_skill/*.md" in package_data


def test_wheel_bundles_skill_files_identical_to_repo(tmp_path: Path):
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "wheel",
            "--no-deps",
            "--no-build-isolation",
            "-w",
            str(tmp_path),
            str(ROOT),
        ],
        check=True,
        cwd=ROOT,
    )
    wheels = list(tmp_path.glob("personal_ontology-*.whl"))
    assert len(wheels) == 1
    with zipfile.ZipFile(wheels[0]) as archive:
        names = archive.namelist()
        for filename in SKILL_FILENAMES:
            matches = [name for name in names if name.endswith(f"bundled_skill/{filename}")]
            assert matches, names
            assert archive.read(matches[0]) == (REPO_SKILL / filename).read_bytes()


@pytest.mark.parametrize("agent", ["claude", "codex", "cursor"])
def test_install_skill_global_agent(home: Path, capsys: pytest.CaptureFixture[str], agent: str):
    assert main(["install-skill", "--agent", agent]) == 0
    dest = home / GLOBAL_DEST[agent]
    _assert_matches_repo(dest)
    out = capsys.readouterr().out
    assert str(dest) in out
    assert "ontology serve --example" in out
    assert "ontology init" in out
    for other, relative in GLOBAL_DEST.items():
        if other != agent:
            assert not (home / relative).exists()


def test_install_skill_agent_all_global(home: Path, capsys: pytest.CaptureFixture[str]):
    assert main(["install-skill", "--agent", "all"]) == 0
    out = capsys.readouterr().out
    assert "已安装 3 处" in out
    for relative in GLOBAL_DEST.values():
        dest = home / relative
        _assert_matches_repo(dest)
        assert str(dest) in out


def test_install_skill_auto_installs_only_detected_dirs(home: Path):
    (home / ".cursor").mkdir()
    (home / ".codex").mkdir()
    assert main(["install-skill", "--agent", "auto"]) == 0
    _assert_matches_repo(home / GLOBAL_DEST["cursor"])
    _assert_matches_repo(home / GLOBAL_DEST["codex"])
    assert not (home / ".claude").exists()


def test_install_skill_auto_is_the_default(home: Path, capsys: pytest.CaptureFixture[str]):
    (home / ".claude").mkdir()
    assert main(["install-skill"]) == 0
    _assert_matches_repo(home / GLOBAL_DEST["claude"])
    out = capsys.readouterr().out
    assert "未检测到 ~/.codex、~/.cursor，已跳过。" in out
    assert "ontology install-skill --agent all" in out
    assert "不会新建这些目录" in out
    assert not (home / ".codex").exists()
    assert not (home / ".cursor").exists()


def test_install_skill_auto_with_no_agent_dir_prints_guidance(home: Path, capsys: pytest.CaptureFixture[str]):
    assert main(["install-skill", "--agent", "auto"]) == 0
    out = capsys.readouterr().out
    assert "没有检测到 ~/.claude、~/.codex 或 ~/.cursor" in out
    assert "跳过：~/.claude、~/.codex、~/.cursor。" in out
    assert "ontology install-skill --agent all" in out
    assert "ontology serve --example" in out
    assert "ontology init" in out
    assert list(home.iterdir()) == []


@pytest.mark.parametrize("agent", ["claude", "codex", "cursor"])
def test_install_skill_project_agent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, agent: str):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    project = tmp_path / "project"
    project.mkdir()
    assert main(["install-skill", "--scope", "project", "--agent", agent, "--project-dir", str(project)]) == 0
    _assert_matches_repo(project / PROJECT_DEST[agent])
    for other, relative in PROJECT_DEST.items():
        if other != agent:
            assert not (project / relative).exists()
    assert not (tmp_path / "home").exists()


def test_install_skill_project_all_and_auto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    project = tmp_path / "project"
    (project / ".cursor").mkdir(parents=True)
    assert main(["install-skill", "--scope", "project", "--agent", "auto", "--project-dir", str(project)]) == 0
    _assert_matches_repo(project / PROJECT_DEST["cursor"])
    assert not (project / ".claude").exists()
    assert not (project / ".agents").exists()

    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["install-skill", "--scope", "project", "--agent", "all", "--project-dir", str(empty)]) == 0
    for relative in PROJECT_DEST.values():
        _assert_matches_repo(empty / relative)


def test_install_skill_project_scope_defaults_to_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    project = tmp_path / "cwd-project"
    (project / ".agents").mkdir(parents=True)
    monkeypatch.chdir(project)
    assert main(["install-skill", "--scope", "project"]) == 0
    _assert_matches_repo(project / PROJECT_DEST["codex"])


def test_install_skill_force_overwrites_managed_files_only(home: Path):
    dest = home / GLOBAL_DEST["cursor"]
    dest.mkdir(parents=True)
    (dest / "SKILL.md").write_text("old skill\n", encoding="utf-8")
    (dest / "notes.txt").write_text("keep me\n", encoding="utf-8")
    settings = home / ".cursor" / "settings.json"
    settings.write_text("{}\n", encoding="utf-8")
    assert main(["install-skill", "--agent", "cursor", "--force"]) == 0
    _assert_matches_repo(dest)
    assert (dest / "notes.txt").read_text(encoding="utf-8") == "keep me\n"
    assert settings.read_text(encoding="utf-8") == "{}\n"


def test_install_skill_no_force_keeps_existing_managed_files(home: Path, capsys: pytest.CaptureFixture[str]):
    dest = home / GLOBAL_DEST["claude"]
    dest.mkdir(parents=True)
    (dest / "SKILL.md").write_text("custom skill\n", encoding="utf-8")
    assert main(["install-skill", "--agent", "claude", "--no-force"]) == 0
    assert (dest / "SKILL.md").read_text(encoding="utf-8") == "custom skill\n"
    assert (dest / "deep-dive-playbook.md").read_bytes() == (REPO_SKILL / "deep-dive-playbook.md").read_bytes()
    assert "保留已有文件" in capsys.readouterr().out


def test_install_skill_replaces_directory_symlink_without_touching_target(home: Path, capsys: pytest.CaptureFixture[str]):
    target = home / "linked-source"
    target.mkdir()
    (target / "SKILL.md").write_text("do not edit\n", encoding="utf-8")
    (target / "deep-dive-playbook.md").write_text("do not edit\n", encoding="utf-8")
    (target / "extra.md").write_text("stay\n", encoding="utf-8")
    dest = home / GLOBAL_DEST["codex"]
    dest.parent.mkdir(parents=True)
    dest.symlink_to(target, target_is_directory=True)
    assert main(["install-skill", "--agent", "codex"]) == 0
    assert not dest.is_symlink()
    assert dest.is_dir()
    _assert_matches_repo(dest)
    assert (target / "SKILL.md").read_text(encoding="utf-8") == "do not edit\n"
    assert (target / "extra.md").read_text(encoding="utf-8") == "stay\n"
    assert "符号链接" in capsys.readouterr().out


def test_install_skill_does_not_write_through_a_file_symlink(home: Path):
    outside = home / "outside.md"
    outside.write_text("secret\n", encoding="utf-8")
    dest = home / GLOBAL_DEST["cursor"]
    dest.mkdir(parents=True)
    (dest / "SKILL.md").symlink_to(outside)
    assert main(["install-skill", "--agent", "cursor"]) == 0
    assert outside.read_text(encoding="utf-8") == "secret\n"
    assert not (dest / "SKILL.md").is_symlink()
    _assert_matches_repo(dest)


def test_install_skill_no_force_leaves_a_directory_symlink(home: Path):
    target = home / "linked-source"
    target.mkdir()
    (target / "SKILL.md").write_text("linked\n", encoding="utf-8")
    dest = home / GLOBAL_DEST["claude"]
    dest.parent.mkdir(parents=True)
    dest.symlink_to(target, target_is_directory=True)
    assert main(["install-skill", "--agent", "claude", "--no-force"]) == 0
    assert dest.is_symlink()
    assert (target / "SKILL.md").read_text(encoding="utf-8") == "linked\n"
    assert not (target / "deep-dive-playbook.md").exists()


def test_install_skill_ignores_data_home(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    data = tmp_path / "data-home"
    monkeypatch.setenv("ONTOLOGY_HOME", str(data))
    assert main(["--home", str(data), "install-skill", "--agent", "all"]) == 0
    for relative in GLOBAL_DEST.values():
        _assert_matches_repo(home / relative)
    assert not data.exists()


def test_install_skill_rejects_a_file_where_a_directory_should_be(home: Path, capsys: pytest.CaptureFixture[str]):
    dest = home / ".cursor" / "skills" / "personal-ontology"
    dest.parent.mkdir(parents=True)
    dest.write_text("not a directory\n", encoding="utf-8")
    assert main(["install-skill", "--agent", "cursor"]) == 2
    err = capsys.readouterr().err
    assert "不是目录" in err
    assert dest.read_text(encoding="utf-8") == "not a directory\n"


def test_install_skill_rejects_unknown_agent():
    with pytest.raises(SystemExit):
        main(["install-skill", "--agent", "vscode"])


def test_install_skill_second_run_is_idempotent(home: Path):
    assert main(["install-skill", "--agent", "all"]) == 0
    assert main(["install-skill", "--agent", "all"]) == 0
    for relative in GLOBAL_DEST.values():
        _assert_matches_repo(home / relative)
