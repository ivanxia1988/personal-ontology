"""Copy the packaged skill into Claude Code, Codex, and Cursor skill dirs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from personal_ontology.skill_bundle import SKILL_FILENAMES, SkillBundleError, load_skill_files

AGENTS = ("claude", "codex", "cursor")

# Config directory we treat as "this agent is installed", and the skill dir
# we write. Project Codex uses ``.agents`` (not ``.codex``); that matches the
# layout documented in the README.
GLOBAL_DETECT = {"claude": ".claude", "codex": ".codex", "cursor": ".cursor"}
GLOBAL_DEST = {
    "claude": Path(".claude/skills/personal-ontology"),
    "codex": Path(".codex/skills/personal-ontology"),
    "cursor": Path(".cursor/skills/personal-ontology"),
}
PROJECT_DETECT = {"claude": ".claude", "codex": ".agents", "cursor": ".cursor"}
PROJECT_DEST = {
    "claude": Path(".claude/skills/personal-ontology"),
    "codex": Path(".agents/skills/personal-ontology"),
    "cursor": Path(".cursor/skills/personal-ontology"),
}


class SkillInstallError(Exception):
    """The skill could not be written where asked."""


@dataclass(frozen=True)
class PlacedSkill:
    path: Path
    wrote: tuple[str, ...]
    kept: tuple[str, ...]
    replaced_symlink: bool


@dataclass(frozen=True)
class InstallReport:
    scope: str
    agent: str
    placed: tuple[PlacedSkill, ...]
    skipped: tuple[str, ...]

    @property
    def installed(self) -> tuple[Path, ...]:
        return tuple(item.path for item in self.placed if item.wrote)


def install_skill(
    *,
    agent: str = "auto",
    scope: str = "global",
    project_dir: Path | None = None,
    force: bool = True,
    home: Path | None = None,
) -> InstallReport:
    """Install ``SKILL.md`` and ``deep-dive-playbook.md``.

    ``agent=auto`` writes only where a config directory already exists
    (``~/.claude``, ``~/.codex``, ``~/.cursor`` globally; ``.claude``,
    ``.agents``, ``.cursor`` in a project). ``all`` and a named agent create
    the destination even when that directory is new.

    Only the two managed filenames are written. A symlink at the destination
    is replaced with a real directory so we do not edit the link target.
    ``force=False`` leaves existing managed files untouched.
    """
    if scope not in {"global", "project"}:
        raise SkillInstallError("scope 只能是 global 或 project。")
    if agent not in {*AGENTS, "all", "auto"}:
        raise SkillInstallError("agent 只能是 claude、codex、cursor、all 或 auto。")
    if scope == "global" and project_dir is not None:
        raise SkillInstallError("--project-dir 只在 --scope project 时有效。")

    root = _root(scope, project_dir, home)
    selected, skipped = _select(agent, scope, root)
    try:
        files = load_skill_files()
    except SkillBundleError as exc:
        raise SkillInstallError(str(exc)) from exc

    dests = GLOBAL_DEST if scope == "global" else PROJECT_DEST
    placed = tuple(_place(root / dests[name], files, force=force) for name in selected)
    return InstallReport(scope=scope, agent=agent, placed=placed, skipped=skipped)


def format_report(report: InstallReport) -> str:
    lines: list[str] = []
    installed = [item for item in report.placed if item.wrote]
    kept_only = [item for item in report.placed if item.kept and not item.wrote]
    if installed:
        lines.append(f"已安装 {len(installed)} 处：")
        for item in installed:
            lines.append(f"  {item.path}")
            if item.replaced_symlink:
                lines.append("    已把符号链接换成副本，没有改动链接原来的目标。")
            if item.kept:
                lines.append(f"    保留已有文件（--no-force）：{', '.join(item.kept)}")
    if kept_only:
        lines.append("未覆盖已有技能文件（--no-force）：")
        for item in kept_only:
            lines.append(f"  {item.path}")
    if not installed and not kept_only:
        lines.append("没有安装技能文件。")
        if report.agent == "auto":
            if report.scope == "global":
                lines.append("没有检测到 ~/.claude、~/.codex 或 ~/.cursor。")
            else:
                lines.append("没有检测到 .claude、.agents 或 .cursor。")
            if report.skipped:
                labels = "、".join(_detect_label(report.scope, name) for name in report.skipped)
                lines.append(f"跳过：{labels}。")
            lines.append("auto 不会创建还不存在的代理目录。")
            lines.append("要装进全部位置：ontology install-skill --agent all")
            other = "project" if report.scope == "global" else "global"
            lines.append(f"换范围：ontology install-skill --scope {other} --agent all")
    elif report.skipped:
        labels = "、".join(_detect_label(report.scope, name) for name in report.skipped)
        lines.append(f"未检测到 {labels}，已跳过。")
        if report.agent == "auto":
            lines.append("auto 只写入已经存在的代理目录，不会新建这些目录。")
            lines.append("要装进跳过的位置，运行：ontology install-skill --agent all")
    lines.append("下一步：ontology serve --example")
    lines.append("      或 ontology init")
    return "\n".join(lines) + "\n"


def _root(scope: str, project_dir: Path | None, home: Path | None) -> Path:
    if scope == "project":
        root = Path.cwd() if project_dir is None else Path(project_dir).expanduser()
        root = root.resolve()
        if not root.is_dir():
            raise SkillInstallError(f"项目目录不存在：{root}")
        return root
    return (home if home is not None else Path.home()).expanduser().resolve()


def _select(agent: str, scope: str, root: Path) -> tuple[list[str], tuple[str, ...]]:
    if agent == "all":
        return list(AGENTS), ()
    if agent in AGENTS:
        return [agent], ()
    detect = GLOBAL_DETECT if scope == "global" else PROJECT_DETECT
    found = [name for name in AGENTS if (root / detect[name]).is_dir()]
    skipped = tuple(name for name in AGENTS if name not in found)
    return found, skipped


def _detect_label(scope: str, agent: str) -> str:
    name = (GLOBAL_DETECT if scope == "global" else PROJECT_DETECT)[agent]
    return f"~/{name}" if scope == "global" else name


def _place(dest: Path, files: dict[str, bytes], *, force: bool) -> PlacedSkill:
    replaced_symlink = False
    if dest.is_symlink():
        # Never write through a symlink: that would edit the link target
        # (often a git checkout). --no-force leaves the link alone.
        if not force:
            return PlacedSkill(
                path=dest,
                wrote=(),
                kept=SKILL_FILENAMES,
                replaced_symlink=False,
            )
        dest.unlink()
        replaced_symlink = True
    if dest.exists() and not dest.is_dir():
        raise SkillInstallError(f"{dest} 已存在，而且不是目录。没有写入。")
    dest.mkdir(parents=True, exist_ok=True)
    wrote: list[str] = []
    kept: list[str] = []
    for name in SKILL_FILENAMES:
        target = dest / name
        data = files[name]
        if target.is_symlink():
            if not force:
                kept.append(name)
                continue
            target.unlink()
        elif target.exists() and not force:
            kept.append(name)
            continue
        _write_bytes(target, data)
        wrote.append(name)
    return PlacedSkill(
        path=dest,
        wrote=tuple(wrote),
        kept=tuple(kept),
        replaced_symlink=replaced_symlink,
    )


def _write_bytes(path: Path, data: bytes) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    if temporary.is_symlink() or temporary.exists():
        temporary.unlink()
    temporary.write_bytes(data)
    temporary.replace(path)
