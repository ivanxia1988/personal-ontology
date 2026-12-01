"""Skill markdown shipped with the package.

``skills/personal-ontology/`` at the repo root is the source of truth.
``bundled_skill/`` next to this module is a symlink to those files, and
``pyproject.toml`` package data puts the same bytes in the wheel. A test
compares the two so they cannot drift.
"""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path

SKILL_FILENAMES = ("SKILL.md", "deep-dive-playbook.md")


class SkillBundleError(FileNotFoundError):
    """SKILL.md or deep-dive-playbook.md is missing from the package."""


def repo_skill_dir() -> Path:
    """Repo checkout layout: ``src/personal_ontology/../../skills/personal-ontology``."""
    return Path(__file__).resolve().parents[2] / "skills" / "personal-ontology"


def _complete(directory: Path) -> bool:
    return all((directory / name).is_file() for name in SKILL_FILENAMES)


def skill_directory() -> Path:
    """Directory whose ``SKILL.md`` and ``deep-dive-playbook.md`` we install.

    Prefer the packaged ``bundled_skill`` directory (symlink in a checkout,
    real files in a wheel). Fall back to the repo tree when the package data
    is not beside the module, which is how an editable checkout stays a
    single copy.
    """
    packaged = Path(__file__).resolve().parent / "bundled_skill"
    if _complete(packaged):
        return packaged
    repo = repo_skill_dir()
    if _complete(repo):
        return repo
    return packaged


def load_skill_files() -> dict[str, bytes]:
    """Return the two skill files, keyed by filename, bytes unchanged."""
    directory = skill_directory()
    if _complete(directory):
        return {name: (directory / name).read_bytes() for name in SKILL_FILENAMES}
    try:
        root = files("personal_ontology").joinpath("bundled_skill")
        loaded = {name: root.joinpath(name).read_bytes() for name in SKILL_FILENAMES}
    except (FileNotFoundError, OSError, TypeError) as exc:
        raise SkillBundleError(
            "安装包里没有 SKILL.md 和 deep-dive-playbook.md。"
            "技能文件应在 skills/personal-ontology/，并随包数据一起安装。"
        ) from exc
    missing = [name for name in SKILL_FILENAMES if name not in loaded]
    if missing:
        raise SkillBundleError(f"安装包里缺少技能文件：{', '.join(missing)}")
    return loaded
