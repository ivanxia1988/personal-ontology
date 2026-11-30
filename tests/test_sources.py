import json
from pathlib import Path

import pytest

from personal_ontology.gmail_source import GMAIL_SCOPE, GmailError, parse_gmail_message, validate_desktop_client
from personal_ontology.ingest import employer_label
from personal_ontology.wechat_source import (
    INSTALL_HELP,
    WeChatError,
    assert_safe_argv,
    parse_wechat_history,
    redact,
)


def test_gmail_scope_is_readonly_and_parser_keeps_pointers():
    assert GMAIL_SCOPE == "https://www.googleapis.com/auth/gmail.readonly"
    source = Path("src/personal_ontology/gmail_source.py").read_text(encoding="utf-8")
    assert "messages().send" not in source
    assert ".modify(" not in source
    assert ".trash(" not in source
    assert ".delete(" not in source
    message = {
        "id": "msg-1",
        "snippet": "Tansy loves tin whistles.",
        "payload": {
            "headers": [
                {"name": "From", "value": "Nia Marlow <nia.marlow@cinderwharf.example>"},
                {"name": "To", "value": "Ellis Marlow <ellis.marlow@cinderwharf.example>"},
                {"name": "Subject", "value": "Gifts"},
                {"name": "Date", "value": "Sun, 8 Mar 2026 09:30:00 +0000"},
            ]
        },
    }
    record = parse_gmail_message(message)
    assert record.locator == "gmail:message/msg-1"
    assert record.speaker_email == "nia.marlow@cinderwharf.example"
    assert "tin whistles" in record.text
    assert len(record.participants) == 2


def test_desktop_client_is_required(tmp_path: Path):
    web = tmp_path / "client.json"
    web.write_text(json.dumps({"web": {"client_id": "x", "client_secret": "y"}}), encoding="utf-8")
    with pytest.raises(GmailError):
        validate_desktop_client(web)
    desktop = tmp_path / "desktop.json"
    desktop.write_text(
        json.dumps({"installed": {"client_id": "local-test", "client_secret": "local-test"}}),
        encoding="utf-8",
    )
    parsed = validate_desktop_client(desktop)
    assert "installed" in parsed


def test_employer_label_ignores_freemail_and_example_domains():
    assert employer_label("nia.marlow@cinderwharf.example") is None
    assert employer_label("nia.marlow@gmail.com") is None
    assert employer_label("nia.marlow@northglass.io") == "Northglass"


def test_wechat_parser_and_key_file_guard():
    records = parse_wechat_history(
        {
            "chat": "Cinder Family",
            "username": "wxid_cinder_family_example",
            "is_group": True,
            "messages": [
                {
                    "id": "msg-014",
                    "sender": "Tansy M.",
                    "sender_username": "wxid_tansy_m_example",
                    "time": "2026-03-08T18:04:00+00:00",
                    "content": "The ferry was cold.",
                }
            ],
        }
    )
    assert records[0].locator == "wechat:wxid_cinder_family_example/msg-014"
    assert records[0].group_name == "Cinder Family"
    with pytest.raises(WeChatError):
        assert_safe_argv(["history", "/home/me/.wechat-cli/all_keys.json"])
    assert "key-file" in redact("loaded /Users/me/.wechat-cli/all_keys.json")
    assert "all_keys.json" not in redact("path all_keys.json was here")


def test_missing_wechat_cli_explains_install(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("WECHAT_CLI", str(tmp_path / "missing-wechat-cli"))
    from personal_ontology.wechat_source import check_ready

    with pytest.raises(WeChatError) as caught:
        check_ready()
    message = str(caught.value)
    assert "wechat-cli" in message
    assert "all_keys.json" in message
    assert "init" in message
    assert INSTALL_HELP.strip()[:20] in message or "没有找到 wechat-cli" in message


def test_package_never_opens_the_key_file():
    root = Path("src/personal_ontology")
    for path in root.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if "all_keys.json" not in line:
                continue
            assert "open(" not in line
            assert "read_text" not in line
            assert "write_text" not in line
