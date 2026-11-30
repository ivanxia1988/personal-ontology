import subprocess
import sys

import pytest

from personal_ontology.bind import BindAddressError, check_bind


def test_loopback_is_allowed():
    assert check_bind("127.0.0.1", allow_remote=False) == "127.0.0.1"
    assert check_bind("localhost", allow_remote=False) == "127.0.0.1"
    assert check_bind("::1", allow_remote=False) == "::1"


def test_wildcard_and_lan_are_refused_by_default():
    for host in ("0.0.0.0", "::", "10.1.2.3", "192.168.1.9"):
        with pytest.raises(BindAddressError) as caught:
            check_bind(host, allow_remote=False)
        assert "127.0.0.1" in str(caught.value)


def test_wildcard_stays_closed_even_with_allow_remote():
    with pytest.raises(BindAddressError):
        check_bind("0.0.0.0", allow_remote=True)
    assert check_bind("10.1.2.3", allow_remote=True) == "10.1.2.3"


def test_cli_refuses_to_bind_wildcard(tmp_path):
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "personal_ontology",
            "--home",
            str(tmp_path),
            "serve",
            "--host",
            "0.0.0.0",
            "--port",
            "8371",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "0.0.0.0" in proc.stderr
    assert "127.0.0.1" in proc.stderr
    proc_remote = subprocess.run(
        [
            sys.executable,
            "-m",
            "personal_ontology",
            "--home",
            str(tmp_path),
            "serve",
            "--host",
            "0.0.0.0",
            "--allow-remote",
            "--port",
            "8371",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_remote.returncode == 2
    assert "Wildcard" in proc_remote.stderr or "0.0.0.0" in proc_remote.stderr
