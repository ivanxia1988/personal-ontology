"""Public docs keep the confirmation contract and stay free of raw handles."""

import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "personal-ontology" / "SKILL.md"
PLAYBOOK = ROOT / "skills" / "personal-ontology" / "deep-dive-playbook.md"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_deep_dive_playbook_is_linked_from_the_public_docs():
    skill = _read(SKILL)
    playbook = _read(PLAYBOOK)
    readme = _read(ROOT / "README.md")
    readme_en = _read(ROOT / "README.en.md")

    assert playbook.startswith("# Deep-dive playbook")
    assert "deep-dive-playbook.md" in skill
    assert "skills/personal-ontology/deep-dive-playbook.md" in readme
    assert "skills/personal-ontology/deep-dive-playbook.md" in readme_en
    assert "](SKILL.md)" in playbook


def test_skill_keeps_the_confirmation_and_loopback_rules():
    skill = _read(SKILL)
    assert "Do not `confirm` a batch" in skill
    assert "all_keys.json" in skill
    assert "Do not run `wechat-cli init`" in skill
    assert "127.0.0.1" in skill
    assert "0.0.0.0" in skill
    assert "ChatGPT" in skill
    assert "Cinder Wharf" in skill
    assert "Tansy Marlow" in skill
    assert "Brass Lantern Studio" in skill


def test_skill_install_paths_and_marlow_effect_are_public():
    skill = _read(SKILL)
    playbook = _read(PLAYBOOK)
    readme = _read(ROOT / "README.md")
    readme_en = _read(ROOT / "README.en.md")
    invoke = "Use the personal-ontology skill to extract a draft from my Gmail/WeChat and let me review it."
    for text in (skill, readme, readme_en):
        assert invoke in text
        for path in (
            "~/.claude/skills/personal-ontology/",
            ".claude/skills/personal-ontology/",
            "~/.codex/skills/personal-ontology/",
            ".agents/skills/personal-ontology/",
            "~/.cursor/skills/personal-ontology/",
            ".cursor/skills/personal-ontology/",
        ):
            assert path in text
    for text in (readme, readme_en, playbook):
        assert "Skip the clam chowder place next time" in text
        assert "```mermaid" in text
        assert "status: pending" in text or "| pending |" in text
        assert "wxid_" not in text
    assert "#marlow-walkthrough" in readme
    assert "#marlow-walkthrough" in readme_en
    assert "## Marlow walkthrough" in playbook


def test_deep_dive_funnel_and_wechat_pitfalls_are_actionable():
    skill = _read(SKILL)
    playbook = _read(PLAYBOOK)
    for text in (skill, playbook):
        for token in ("L0", "L1", "L2", "L3", "30×", "50×", "100×", "150×"):
            assert token in text
        assert "history --json" in text
        assert "12-month" in text or "12 months" in text
        assert "[YYYY-MM-DD HH:MM]" in text
        assert "wxid_" not in text

    readme = _read(ROOT / "README.md") + _read(ROOT / "README.en.md")
    assert "wxid_" not in readme


ONE_LINER = (
    "curl -fsSL https://raw.githubusercontent.com/ivanxia1988/personal-ontology/main/install.sh | bash"
)
UV_INSTALL = "uv tool install git+https://github.com/ivanxia1988/personal-ontology.git"
INSTALL_SKILL = "ontology install-skill --agent all"

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_WXID = re.compile(r"wxid_[A-Za-z0-9_]+")
# Fictional Marlow addresses in the employer heuristic test. gmail.com is there
# so freemail is not treated as an employer. northglass.io is a made-up company
# domain, not a mailbox anyone can receive. Every other address must be *.example.
_FICTIONAL_EMAILS = {
    "nia.marlow@gmail.com",
    "nia.marlow@northglass.io",
}
_SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "dist", "build", ".mypy_cache"}
_TEXT_SUFFIXES = {".md", ".py", ".toml", ".json", ".sh", ".txt", ".in"}


def test_one_command_install_is_documented_and_install_sh_parses():
    script_path = ROOT / "install.sh"
    assert script_path.is_file()
    parsed = subprocess.run(["bash", "-n", str(script_path)], capture_output=True, text=True, check=False)
    assert parsed.returncode == 0, parsed.stderr
    script = _read(script_path)
    assert script.startswith("#!/usr/bin/env bash\n")
    assert "set -euo pipefail" in script
    assert 'ONTOLOGY_AGENT="${ONTOLOGY_AGENT:-auto}"' in script
    assert "ONTOLOGY_REPO" in script
    assert "https://github.com/ivanxia1988/personal-ontology.git" in script
    assert "uv tool install --force --from" in script
    assert "personal-ontology" in script
    assert "pipx install" in script
    assert "python3 -m pip install --user" in script
    assert 'ontology install-skill --agent "${ONTOLOGY_AGENT}"' in script
    assert "ontology serve --example" in script
    assert "ontology init" in script
    assert "Use the personal-ontology skill to extract a draft from my Gmail/WeChat and let me review it." in script
    assert "ONTOLOGY_NO_AUTO_UV" in script
    assert "https://astral.sh/uv/install.sh" in script
    assert "version_info >= (3, 11)" in script
    assert "ontology --version" in script
    assert "ontology executable was not created" in script
    assert "wxid_" not in script

    for name in ("README.md", "README.en.md"):
        text = _read(ROOT / name)
        assert ONE_LINER in text
        assert UV_INSTALL in text
        assert INSTALL_SKILL in text
        assert "ontology serve --example" in text
        assert "ontology connect" in text
        assert "ontology init" in text
        assert "3.11" in text
        assert "/health" in text
        assert "ONTOLOGY_NO_AUTO_UV" in text
        assert "https://astral.sh/uv/install.sh" in text
        assert "<details>" in text
        assert "手动安装 / Manual install from source" in text
        assert "ln -sfn" in text
        assert "cp -R" in text
        assert "wxid_" not in text


def test_no_real_pii_anywhere():
    """wxid_ tokens and email addresses stay inside the fictional Marlow fixture shape."""
    public = "\n".join(
        _read(path)
        for path in (
            ROOT / "README.md",
            ROOT / "README.en.md",
            ROOT / "install.sh",
            SKILL,
            PLAYBOOK,
        )
    )
    assert "wxid_" not in public
    assert "gmail.com" not in public
    assert "northglass" not in public

    offenders: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        if path.suffix not in _TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in _WXID.finditer(text):
            token = match.group(0)
            if "example" not in token:
                offenders.append(f"{path.relative_to(ROOT)}: {token}")
        for match in _EMAIL.finditer(text):
            email = match.group(0)
            if email.endswith(".example") or email in _FICTIONAL_EMAILS:
                continue
            offenders.append(f"{path.relative_to(ROOT)}: {email}")
    assert offenders == []
