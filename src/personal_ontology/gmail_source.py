"""Read-only Gmail adapter.

The OAuth client JSON belongs to the person running the tool. This package
does not ship a client id or client secret. The only scope requested is
https://www.googleapis.com/auth/gmail.readonly. There is no send, modify,
or delete call in this module.
"""

from __future__ import annotations

import json
from email.utils import getaddresses, parsedate_to_datetime
from pathlib import Path

from personal_ontology.records import Participant, Record

GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
GMAIL_SCOPES = [GMAIL_SCOPE]


class GmailError(RuntimeError):
    pass


def validate_desktop_client(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GmailError(f"无法读取 OAuth 客户端 JSON：{path}") from exc
    installed = data.get("installed")
    if not isinstance(installed, dict) or not installed.get("client_id") or not installed.get("client_secret"):
        raise GmailError(
            "这个 JSON 不是桌面应用（Desktop）OAuth 客户端。"
            "请在你自己的 Google Cloud 项目里创建 OAuth 客户端，类型选 Desktop，"
            "只授予 gmail.readonly。personal-ontology 不附带、也不接受一个共享的 client secret。"
        )
    return data


def git_warning(path: Path) -> str | None:
    for parent in [path.parent, *path.parents]:
        if (parent / ".git").exists():
            return (
                f"警告：{path} 位于 git 仓库内。客户端 JSON 里有 client_secret，"
                "不要提交它。把文件放在仓库外面，并确认 .gitignore 覆盖了它。"
            )
        if parent == parent.parent:
            break
    return None


def authorize(client_path: Path, token_path: Path) -> None:
    """Run the installed-app browser flow and store a refreshable token locally."""
    validate_desktop_client(client_path)
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:  # pragma: no cover
        raise GmailError("缺少 google-auth-oauthlib。请重新安装 personal-ontology。") from exc
    flow = InstalledAppFlow.from_client_secrets_file(str(client_path), GMAIL_SCOPES)
    creds = flow.run_local_server(
        port=0,
        open_browser=True,
        authorization_prompt_message="在浏览器里打开这个地址，并只同意 gmail.readonly：{url}",
        success_message="授权完成，可以回到终端。",
    )
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    try:
        token_path.chmod(0o600)
    except OSError:
        pass


def fetch_messages(token_path: Path, limit: int) -> tuple[str | None, list[dict]]:
    """Return (mailbox email, message dicts). Metadata and snippets only."""
    if not token_path.exists():
        raise GmailError("还没有 Gmail 授权。先运行 ontology auth gmail --client <你的 Desktop JSON>。")
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as exc:  # pragma: no cover
        raise GmailError("缺少 Google API 库。请重新安装 personal-ontology。") from exc
    creds = Credentials.from_authorized_user_file(str(token_path), GMAIL_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
        try:
            token_path.chmod(0o600)
        except OSError:
            pass
    # Discovery cache is off so a world-readable cache file is not written.
    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    profile = service.users().getProfile(userId="me").execute()
    self_email = profile.get("emailAddress")
    remaining = max(1, limit)
    page = None
    messages: list[dict] = []
    while remaining > 0:
        listed = (
            service.users()
            .messages()
            .list(userId="me", maxResults=min(remaining, 50), pageToken=page)
            .execute()
        )
        for item in listed.get("messages", []):
            # format=metadata avoids pulling full bodies. Snippet is enough.
            message = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=item["id"],
                    format="metadata",
                    metadataHeaders=["From", "To", "Cc", "Subject", "Date"],
                )
                .execute()
            )
            messages.append(message)
            remaining -= 1
            if remaining <= 0:
                break
        page = listed.get("nextPageToken")
        if not page:
            break
    return self_email, messages


def parse_gmail_message(message: dict) -> Record:
    headers = {}
    for header in message.get("payload", {}).get("headers", []):
        headers[header.get("name", "").lower()] = header.get("value", "")
    from_people = _participants(headers.get("from", ""))
    others = _participants(headers.get("to", "")) + _participants(headers.get("cc", ""))
    speaker = from_people[0] if from_people else None
    subject = headers.get("subject", "").strip()
    snippet = (message.get("snippet") or "").strip()
    text = ". ".join(part for part in (subject, snippet) if part)
    observed = headers.get("date")
    if observed:
        try:
            observed = parsedate_to_datetime(observed).isoformat()
        except (TypeError, ValueError, IndexError):
            pass
    message_id = message.get("id") or "unknown"
    return Record(
        source="gmail",
        locator=f"gmail:message/{message_id}",
        text=text,
        participants=from_people + others,
        observed_at=observed,
        speaker_name=speaker.name if speaker else None,
        speaker_email=speaker.email if speaker else None,
    )


def _participants(header: str) -> list[Participant]:
    people: list[Participant] = []
    for name, email in getaddresses([header]):
        email = (email or "").strip().lower()
        if not email or "@" not in email:
            continue
        display = (name or "").strip().strip('"').strip()
        people.append(Participant(name=display or email, email=email))
    return people
