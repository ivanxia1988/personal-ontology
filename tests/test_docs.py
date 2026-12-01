"""Public docs keep the confirmation contract and stay free of raw handles."""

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
