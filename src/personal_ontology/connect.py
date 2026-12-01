"""Text the user pastes into Cursor, Claude Desktop, or Codex."""

from __future__ import annotations

import json


def endpoint(host: str, port: int) -> str:
    shown = "127.0.0.1" if host == "localhost" else host
    return f"http://{shown}:{port}/mcp"


def cursor_config(url: str) -> dict:
    return {"mcpServers": {"personal-ontology": {"url": url}}}


def claude_code_config(url: str) -> dict:
    return {"mcpServers": {"personal-ontology": {"type": "http", "url": url}}}


def claude_stdio_config(*, example: bool) -> dict:
    args = ["serve", "--stdio"]
    if example:
        args.append("--example")
    return {"mcpServers": {"personal-ontology": {"command": "ontology", "args": args}}}


def codex_toml(url: str) -> str:
    return f'[mcp_servers.personal-ontology]\nurl = "{url}"\n'


def render(*, host: str, port: int, example: bool, stdio: bool = False) -> str:
    url = endpoint(host, port)
    cursor = json.dumps(cursor_config(url), indent=2, ensure_ascii=False)
    claude_code = json.dumps(claude_code_config(url), indent=2, ensure_ascii=False)
    claude = json.dumps(claude_stdio_config(example=example), indent=2, ensure_ascii=False)
    codex = codex_toml(url).rstrip()
    mode = "示例图谱（虚构的 Marlow 一家，不是你的数据）" if example else "你确认过的本地图谱"
    lines = [
        "个人本体 MCP",
        f"数据：{mode}",
        f"导入地址 (import address): {url}",
    ]
    if stdio:
        lines.append(
            "这次以 stdio 启动。地址栏那一行留给 HTTP 模式；"
            "Claude Desktop 请使用下面的 command 配置。"
        )
    lines.append(
        "使用 HTTP MCP 时，请保持 ontology serve（或 ontology serve --example）一直运行。"
        "服务停了，地址里就没有图谱。"
    )
    lines.append(
        "请追加到已有配置，不要覆盖整个文件："
        "~/.codex/config.toml、~/.cursor/mcp.json、.cursor/mcp.json。"
        "Claude Code 的 ~/.claude.json 和项目 .mcp.json 也只加入 personal-ontology 这一段。"
    )
    lines.append("")
    lines.append("Cursor — Settings → MCP → 粘贴 URL，或追加到 ~/.cursor/mcp.json / .cursor/mcp.json：")
    lines.append(cursor)
    lines.append("")
    lines.append("Claude Code — HTTP，追加到 ~/.claude.json 或项目 .mcp.json：")
    lines.append(claude_code)
    lines.append("")
    lines.append("Codex — 追加到 ~/.codex/config.toml：")
    lines.append(codex)
    lines.append("")
    lines.append("Claude Desktop — 使用 stdio（claude_desktop_config.json）：")
    lines.append(claude)
    lines.append("")
    lines.append("ChatGPT 网页版、手机 App 和自定义 GPT 连不上 127.0.0.1。不要为了接上它把服务暴露到公网。")
    return "\n".join(lines) + "\n"
