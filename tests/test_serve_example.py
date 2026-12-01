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
    assert "Claude Code" in proc.stdout
    assert '"type": "http"' in proc.stdout
    assert "请追加到已有配置，不要覆盖整个文件" in proc.stdout
    assert "~/.codex/config.toml" in proc.stdout
    assert ".cursor/mcp.json" in proc.stdout
    assert "~/.cursor/mcp.json" in proc.stdout
    assert "ontology serve（或 ontology serve --example）一直运行" in proc.stdout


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
        from personal_ontology import __version__

        for route in ("/", "/health"):
            health = _get_json(port, route)
            assert health["status"] == "ok"
            assert health["version"] == __version__
            assert health["version"] != ""
            assert health["mode"] == "example"
            assert health["mcp_url"] == f"http://127.0.0.1:{port}/mcp"
        assert _server_version(port) == __version__
        assert not (tmp_path / "config.json").exists()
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


def _get_json(port: int, path: str) -> dict:
    import urllib.request

    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as response:
        assert response.status == 200
        return json.loads(response.read().decode())


def _server_version(port: int) -> str:
    import asyncio

    from mcp import Client

    async def _run() -> str:
        async with Client(f"http://127.0.0.1:{port}/mcp", mode="legacy") as client:
            info = client.server_info
            assert info is not None
            assert info.name == "personal-ontology"
            return info.version

    return asyncio.run(_run())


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


def test_example_home_ignores_the_real_data_directory(tmp_path: Path, monkeypatch) -> None:
    login = tmp_path / "login"
    monkeypatch.setenv("HOME", str(login))
    monkeypatch.setenv("ONTOLOGY_HOME", str(tmp_path / "real"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    from personal_ontology.home import resolve_example_home, resolve_home

    assert resolve_home(None) == (tmp_path / "real").resolve()
    assert resolve_example_home(None) == (
        tmp_path / "cache" / "personal-ontology" / "example"
    ).resolve()
    explicit = tmp_path / "explicit"
    assert resolve_example_home(str(explicit)) == explicit.resolve()
    monkeypatch.delenv("XDG_CACHE_HOME")
    assert resolve_example_home(None) == (
        login / ".cache" / "personal-ontology" / "example"
    ).resolve()


def test_serve_example_does_not_pollute_default_home(tmp_path: Path):
    login = tmp_path / "login"
    login.mkdir()
    cache = tmp_path / "cache"
    sentinel = tmp_path / "real-home"
    env = {
        **os.environ,
        "HOME": str(login),
        "XDG_CACHE_HOME": str(cache),
        "ONTOLOGY_HOME": str(sentinel),
    }
    port = _free_port()
    log_path = tmp_path / "server.log"
    log = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "personal_ontology",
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
        env=env,
    )
    try:
        _wait_for_port(port, log_path, proc)
        from personal_ontology import __version__

        health = _get_json(port, "/health")
        assert _get_json(port, "/") == health
        assert health["status"] == "ok"
        assert health["version"] == __version__
        assert health["mode"] == "example"
        assert health["mcp_url"] == f"http://127.0.0.1:{port}/mcp"
        assert not (login / ".personal-ontology").exists()
        assert not sentinel.exists()
        example = cache / "personal-ontology" / "example"
        assert (example / "example.db").is_file()
        assert (example / "server.json").is_file()
        assert not (example / "config.json").exists()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()

    connected = subprocess.run(
        [sys.executable, "-m", "personal_ontology", "connect"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert connected.returncode == 0, connected.stderr
    assert f"http://127.0.0.1:{port}/mcp" in connected.stdout
    assert "虚构的 Marlow" in connected.stdout
    assert "Claude Code" in connected.stdout
    assert not (login / ".personal-ontology").exists()


def test_serve_personal_health_uses_its_own_home(tmp_path: Path):
    login = tmp_path / "login"
    login.mkdir()
    data = tmp_path / "data"
    env = {**os.environ, "HOME": str(login), "ONTOLOGY_HOME": str(tmp_path / "ignored")}
    init = subprocess.run(
        [sys.executable, "-m", "personal_ontology", "--home", str(data), "init"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert init.returncode == 0, init.stderr
    extracted = subprocess.run(
        [
            sys.executable,
            "-m",
            "personal_ontology",
            "--home",
            str(data),
            "extract",
            "--source",
            "example",
        ],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert extracted.returncode == 0, extracted.stderr
    port = _free_port()
    log_path = tmp_path / "personal.log"
    log = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "personal_ontology",
            "--home",
            str(data),
            "serve",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        stdout=log,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
    )
    try:
        _wait_for_port(port, log_path, proc)
        from personal_ontology import __version__

        health = _get_json(port, "/health")
        assert health["status"] == "ok"
        assert health["version"] == __version__
        assert health["mode"] == "personal"
        assert health["mcp_url"] == f"http://127.0.0.1:{port}/mcp"
        assert (data / "config.json").is_file()
        assert (data / "graph.db").is_file()
        assert not (login / ".personal-ontology").exists()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


def test_connect_prefers_personal_server_json(tmp_path: Path, monkeypatch) -> None:
    login = tmp_path / "login"
    personal = login / ".personal-ontology"
    personal.mkdir(parents=True)
    (personal / "server.json").write_text(
        json.dumps({"host": "127.0.0.1", "port": 8401, "example": False}) + "\n",
        encoding="utf-8",
    )
    cache = tmp_path / "cache"
    example = cache / "personal-ontology" / "example"
    example.mkdir(parents=True)
    (example / "server.json").write_text(
        json.dumps({"host": "127.0.0.1", "port": 8402, "example": True}) + "\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(login))
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))
    monkeypatch.delenv("ONTOLOGY_HOME", raising=False)
    from personal_ontology.cli import main

    personal_out = _capture_main(main, ["connect"])
    assert "8401" in personal_out
    assert "8402" not in personal_out
    example_out = _capture_main(main, ["connect", "--example"])
    assert "8402" in example_out
    assert "虚构的 Marlow" in example_out
    assert "Claude Code" in example_out


def test_init_help_documents_custom_directory():
    proc = subprocess.run(
        [sys.executable, "-m", "personal_ontology", "init", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "ontology --home DIR init" in proc.stdout
    assert "--data-dir" in proc.stdout
    assert "--home" in proc.stdout
    assert "ONTOLOGY_HOME" in proc.stdout
    assert "~/.personal-ontology" in proc.stdout


def test_init_accepts_home_and_data_dir(tmp_path: Path, monkeypatch) -> None:
    login = tmp_path / "login"
    login.mkdir()
    monkeypatch.setenv("HOME", str(login))
    monkeypatch.delenv("ONTOLOGY_HOME", raising=False)
    from personal_ontology.cli import main

    custom = tmp_path / "custom"
    assert main(["init", "--data-dir", str(custom)]) == 0
    assert (custom / "config.json").is_file()
    other = tmp_path / "other"
    assert main(["--home", str(other), "init"]) == 0
    assert (other / "config.json").is_file()
    preferred = tmp_path / "preferred"
    ignored = tmp_path / "ignored"
    assert main(["--home", str(ignored), "init", "--home", str(preferred)]) == 0
    assert (preferred / "config.json").is_file()
    assert not ignored.exists()
    assert not (login / ".personal-ontology").exists()


def _capture_main(main, argv: list[str]) -> str:
    import io
    from contextlib import redirect_stdout

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        assert main(argv) == 0
    return buffer.getvalue()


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
