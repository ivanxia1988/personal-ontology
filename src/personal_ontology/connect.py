"""Text the user pastes into Cursor, Claude Desktop, or Codex."""

from __future__ import annotations

import json


def endpoint(host: str, port: int) -> str:
    shown = "127.0.0.1" if host == "localhost" else host
    return f"http://{shown}:{port}/mcp"


def cursor_config(url: str) -> dict:
    return {"mcpServers": {"personal-ontology": {"url": url}}}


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
    claude = json.dumps(claude_stdio_config(example=example), indent=2, ensure_ascii=False)
    codex = codex_toml(url).rstrip()
    mode = "示例图谱（虚构的 Marlow 一家，不是你的数据）" if example else "你确认过的本地图谱"
    stdio_note = ""
    if stdio:
        stdio_note = (
            "\n这次以 stdio 启动。地址栏那一行留给 HTTP 模式；"
            "Claude Desktop 请使用下面的 command 配置。\n"
        )
    return f"""个人本体 MCP
数据：{mode}
导入地址 (import address): {url}
{stdio_note}
Cursor — Settings → MCP → 粘贴 URL，或写入 ~/.cursor/mcp.json：
{cursor}

Codex — ~/.codex/config.toml：
{codex}

Claude Desktop — 使用 stdio（claude_desktop_config.json）：
{claude}

ChatGPT 网页版、手机 App 和自定义 GPT 连不上 127.0.0.1。不要为了接上它把服务暴露到公网。
"""
