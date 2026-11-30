"""Read-only adapter for a local ``wechat-cli``.

This module never reads or writes ``all_keys.json``. It does not run
``wechat-cli init``. Key extraction stays inside the CLI the person already
installed; we only call list/history commands and parse their JSON.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from personal_ontology.records import Participant, Record

KEY_FILE = "all_keys.json"

INSTALL_HELP = """\
没有找到 wechat-cli。

personal-ontology 只调用本机已安装的 wechat-cli 的只读命令（sessions、history）。
它不会读取、复制或写入 all_keys.json，也不会替你执行 wechat-cli init。

1. 安装你自己选用的 wechat-cli，并确认命令在 PATH 上。
   如果可执行文件不叫 wechat-cli，设置 WECHAT_CLI 为它的路径。
2. 打开并登录微信后，在你自己的终端里初始化（这一步会由 wechat-cli 自己处理密钥）：
     wechat-cli init
3. 回到这里：
     ontology auth wechat
     ontology extract --source wechat
"""

NOT_READY_HELP = """\
wechat-cli 已安装，但还不能读取会话。

请在微信已登录的终端里自己运行：
  wechat-cli init
然后重新执行 ontology auth wechat。

personal-ontology 不会打开 all_keys.json，也不会代跑 init。
"""


class WeChatError(RuntimeError):
    pass


def find_wechat_cli() -> str | None:
    override = os.environ.get("WECHAT_CLI")
    if override:
        candidate = Path(override)
        if candidate.is_file():
            return str(candidate)
        return shutil.which(override)
    return shutil.which("wechat-cli")


def assert_safe_argv(args: list[str]) -> None:
    for arg in args:
        normalized = arg.replace("\\", "/")
        name = Path(normalized).name
        if name == KEY_FILE or normalized.endswith("/" + KEY_FILE):
            raise WeChatError("Refusing to touch all_keys.json")


def redact(text: str) -> str:
    lines = []
    for line in (text or "").splitlines():
        if KEY_FILE in line:
            lines.append("[redacted: key-file path omitted]")
        else:
            lines.append(line)
    return "\n".join(lines)


def _run(args: list[str], timeout: int = 60) -> str:
    assert_safe_argv(args)
    exe = find_wechat_cli()
    if not exe:
        raise WeChatError(INSTALL_HELP)
    try:
        completed = subprocess.run(
            [exe, *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise WeChatError("wechat-cli 超时。没有保存它的输出。") from exc
    if completed.returncode != 0:
        detail = redact(completed.stderr or completed.stdout or "")
        hint = NOT_READY_HELP
        extra = f"\nwechat-cli 退出码 {completed.returncode}。"
        if detail.strip():
            extra += "\n" + detail[:500]
        raise WeChatError(hint + extra)
    return completed.stdout


def _load_json(text: str) -> object:
    raw = (text or "").strip()
    if not raw:
        return []
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        starts = [index for index in (raw.find("["), raw.find("{")) if index >= 0]
        if not starts:
            raise WeChatError(
                "wechat-cli 有响应，但不是 JSON。请使用支持 --json 的版本。输出内容没有被保存。"
            )
        try:
            return json.loads(raw[min(starts) :])
        except json.JSONDecodeError as exc:
            raise WeChatError(
                "wechat-cli 有响应，但不是 JSON。请使用支持 --json 的版本。输出内容没有被保存。"
            ) from exc


def _unwrap_list(payload: object, keys: tuple[str, ...]) -> list:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, list):
                return value
    raise WeChatError("无法识别 wechat-cli 的 JSON 结构。输出内容没有被保存。")


def check_ready() -> int:
    """Return how many sessions the CLI can see. Raise WeChatError if it cannot."""
    if not find_wechat_cli():
        raise WeChatError(INSTALL_HELP)
    text = _run_first(
        [
            ["sessions", "--limit", "1", "--json"],
            ["sessions", "--limit", "1"],
        ]
    )
    payload = _load_json(text)
    try:
        sessions = _unwrap_list(payload, ("sessions", "items", "data", "chats"))
    except WeChatError:
        if isinstance(payload, dict):
            return 1
        raise
    return len(sessions)


def fetch_histories(session_limit: int, message_limit: int) -> list[dict]:
    if not find_wechat_cli():
        raise WeChatError(INSTALL_HELP)
    text = _run_first(
        [
            ["sessions", "--limit", str(session_limit), "--json"],
            ["sessions", "--limit", str(session_limit)],
        ]
    )
    sessions = _unwrap_list(_load_json(text), ("sessions", "items", "data", "chats"))
    histories: list[dict] = []
    for session in sessions[:session_limit]:
        if not isinstance(session, dict):
            continue
        chat = session.get("chat") or session.get("name") or session.get("title")
        if not chat:
            continue
        history_text = _run_first(
            [
                ["history", str(chat), "--limit", str(message_limit), "--json"],
                ["history", str(chat), "--limit", str(message_limit)],
            ]
        )
        payload = _load_json(history_text)
        histories.extend(_as_histories(payload, fallback_chat=str(chat), fallback_user=session.get("username")))
    return histories


def _run_first(variants: list[list[str]]) -> str:
    last_error: WeChatError | None = None
    for args in variants:
        try:
            return _run(args)
        except WeChatError as exc:
            last_error = exc
            # A missing binary or an explicit key-file refusal should not be retried.
            message = str(exc)
            if "没有找到 wechat-cli" in message or "Refusing to touch" in message:
                raise
    assert last_error is not None
    raise last_error


def _as_histories(payload: object, *, fallback_chat: str, fallback_user: str | None) -> list[dict]:
    if isinstance(payload, dict) and isinstance(payload.get("messages"), list):
        payload.setdefault("chat", fallback_chat)
        if fallback_user and "username" not in payload:
            payload["username"] = fallback_user
        return [payload]
    if isinstance(payload, list):
        if payload and all(isinstance(item, dict) and "messages" in item for item in payload):
            return payload
        if payload and all(isinstance(item, dict) for item in payload):
            return [
                {
                    "chat": fallback_chat,
                    "username": fallback_user,
                    "is_group": False,
                    "messages": payload,
                }
            ]
    raise WeChatError(f"无法解析“{fallback_chat}”的 history JSON。输出内容没有被保存。")


def parse_wechat_history(payload: dict) -> list[Record]:
    chat = str(payload.get("chat") or payload.get("name") or "wechat")
    username = payload.get("username")
    is_group = bool(payload.get("is_group") or payload.get("group"))
    records: list[Record] = []
    for message in payload.get("messages") or []:
        if not isinstance(message, dict):
            continue
        sender = (message.get("sender") or message.get("sender_name") or message.get("from") or "").strip()
        sender_user = message.get("sender_username") or message.get("sender_id") or message.get("wxid")
        content = message.get("content") or message.get("text") or ""
        if not isinstance(content, str):
            content = str(content)
        message_id = message.get("id") or message.get("msg_id") or message.get("local_id")
        if not message_id:
            continue
        observed = message.get("time") or message.get("timestamp")
        if observed is not None:
            observed = str(observed)
        participant = Participant(name=sender, username=str(sender_user) if sender_user else None)
        records.append(
            Record(
                source="wechat",
                locator=f"wechat:{username or chat}/{message_id}",
                text=content,
                participants=[participant] if sender else [],
                observed_at=observed,
                speaker_name=sender or None,
                speaker_username=str(sender_user) if sender_user else None,
                group_name=chat if is_group else None,
                group_username=str(username) if is_group and username else None,
            )
        )
    return records
