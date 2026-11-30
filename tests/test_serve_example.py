import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path


def test_serve_example_self_check():
    proc = subprocess.run(
        [sys.executable, "-m", "personal_ontology", "serve", "--example", "--self-check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["problems"] == []
    child = payload["children"][0]
    assert child["entity"]["name"] == "Tansy Marlow"
    assert child["age"] == 8
    assert any("tin whistle" in item["snippet"] for item in payload["evidence"])
    assert "Brass Lantern" not in proc.stdout
    assert "Tansy M." not in proc.stdout


def test_practice_confirm_flow_from_the_cli(tmp_path: Path):
    env = {**os.environ, "ONTOLOGY_HOME": str(tmp_path)}

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "personal_ontology", *args],
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )

    assert run("init").returncode == 0
    extracted = run("extract", "--source", "example")
    assert extracted.returncode == 0, extracted.stderr
    pending = json.loads(run("review", "--json").stdout)["proposals"]
    parent = next(item for item in pending if item["payload"].get("type") == "parent_of")
    confirmed = run("confirm", parent["id"])
    assert confirmed.returncode == 0
    still = json.loads(run("review", "--json").stdout)["proposals"]
    assert all(item["id"] != parent["id"] for item in still)
    assert any(item["payload"].get("type") == "works_at" for item in still)
    assert any(item["kind"] == "merge" for item in still)


def test_connect_prints_import_address():
    proc = subprocess.run(
        [sys.executable, "-m", "personal_ontology", "connect", "--port", "8371"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "http://127.0.0.1:8371/mcp" in proc.stdout
    assert "mcpServers" in proc.stdout
    assert "personal-ontology" in proc.stdout


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def test_serve_example_answers_over_mcp(tmp_path: Path):
    port = _free_port()
    log_path = tmp_path / "server.log"
    log = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "personal_ontology",
            "--home",
            str(tmp_path),
            "serve",
            "--example",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        stdout=log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _wait_for_port(port, log_path, proc)
        payload = _call(port, "get_brief", {"name_or_id": "Tansy Marlow"})
        assert payload["entity"]["name"] == "Tansy Marlow"
        assert any(item["value"] == "tin whistles" for item in payload["interests"])
        evidence = _call(port, "get_evidence", {"entity_id": payload["entity"]["id"]})
        assert evidence["available"] is True
        assert any("tin whistle" in item["snippet"] for item in evidence["evidence"])
        listed = _list_tools(port)
        for name in (
            "search_entities",
            "get_entity",
            "get_relations",
            "get_brief",
            "list_events",
            "get_evidence",
        ):
            assert name in listed
        nia = _call(port, "get_brief", {"name_or_id": "Nia Marlow"})
        assert all(item["type"] != "works_at" for item in nia["organizations"])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


def _wait_for_port(port: int, log_path: Path, proc: subprocess.Popen) -> None:
    deadline = time.time() + 20
    while time.time() < deadline:
        if proc.poll() is not None:
            raise AssertionError(log_path.read_text(encoding="utf-8"))
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.1)
    raise AssertionError(log_path.read_text(encoding="utf-8"))


def _call(port: int, name: str, arguments: dict) -> dict:
    import asyncio

    from mcp import Client

    async def _run():
        async with Client(f"http://127.0.0.1:{port}/mcp") as client:
            result = await client.call_tool(name, arguments)
            return _payload(result)

    return asyncio.run(_run())


def _list_tools(port: int) -> set[str]:
    import asyncio

    from mcp import Client

    async def _run():
        async with Client(f"http://127.0.0.1:{port}/mcp") as client:
            tools = await client.list_tools()
            names = set()
            for tool in tools.tools:
                names.add(tool.name)
            return names

    return asyncio.run(_run())


def _payload(result) -> dict:
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        if set(structured) == {"result"}:
            inner = structured["result"]
            if isinstance(inner, dict):
                return inner
        return structured
    content = getattr(result, "content", None) or []
    text = content[0].text
    return json.loads(text)
