"""On-disk home for the graph, tokens, and server address.

Nothing in this directory is meant to be committed. Paths live under
``~/.personal-ontology`` unless ``ONTOLOGY_HOME`` or ``--home`` is set.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def resolve_home(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("ONTOLOGY_HOME")
    if env:
        return Path(env).expanduser().resolve()
    return Path.home() / ".personal-ontology"


def example_cache_home() -> Path:
    """Cache directory for ``serve --example`` when ``--home`` is not passed.

    ``$XDG_CACHE_HOME/personal-ontology/example`` when that variable is set,
    otherwise ``~/.cache/personal-ontology/example``. This is never
    ``~/.personal-ontology``.
    """
    cache_root = os.environ.get("XDG_CACHE_HOME")
    if cache_root:
        base = Path(cache_root).expanduser()
    else:
        base = Path.home() / ".cache"
    return (base / "personal-ontology" / "example").resolve()


def resolve_example_home(explicit: str | None = None) -> Path:
    """Directory for example mode.

    An explicit ``--home`` is used as given. Otherwise the example cache is
    used, and ``ONTOLOGY_HOME`` is ignored so an example server cannot write
    ``config.json``, ``example.db``, or ``server.json`` into the real data
    directory.
    """
    if explicit:
        return Path(explicit).expanduser().resolve()
    return example_cache_home()


def prepare_example_home(path: Path) -> Path:
    """Create the example directory without writing ``config.json``."""
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError:
        pass
    return path


def ensure_home(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError:
        pass
    config = path / "config.json"
    if not config.exists():
        write_config(path, {"version": 1, "gmail_client_path": None, "self_email": None})
    return path


def config_path(home: Path) -> Path:
    return home / "config.json"


def read_config(home: Path) -> dict:
    path = config_path(home)
    if not path.exists():
        return {"version": 1, "gmail_client_path": None, "self_email": None}
    return json.loads(path.read_text(encoding="utf-8"))


def write_config(home: Path, config: dict) -> None:
    home.mkdir(parents=True, exist_ok=True)
    path = config_path(home)
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass


def graph_db(home: Path) -> Path:
    return home / "graph.db"


def example_db(home: Path) -> Path:
    return home / "example.db"


def token_path(home: Path) -> Path:
    return home / "gmail_token.json"


def server_path(home: Path) -> Path:
    return home / "server.json"
