"""install.sh refuses old pip and can bootstrap uv without a network."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "install.sh"

_ONTOLOGY = """#!/bin/bash
if [[ "$1" == "--version" ]]; then
  echo "personal-ontology 0.1.1"
  exit 0
fi
if [[ "$1" == "install-skill" ]]; then
  exit 0
fi
echo "unexpected ontology: $*" >&2
exit 1
"""

_PYTHON = """#!/bin/bash
set -euo pipefail
if [[ "${1:-}" == "-c" ]]; then
  code="$2"
  if [[ "$code" == *"version_info >= (3, 11)"* ]]; then
    if [[ "${FAKE_PY}" == "3.9" ]]; then
      exit 1
    fi
    exit 0
  fi
  if [[ "$code" == *'print("%d.%d.%d"'* ]]; then
    if [[ "${FAKE_PY}" == "3.9" ]]; then
      echo "3.9.6"
    else
      echo "3.11.0"
    fi
    exit 0
  fi
  echo "unexpected python3 -c: $code" >&2
  exit 1
fi
if [[ "${1:-}" == "-m" && "${2:-}" == "site" ]]; then
  echo "${HOME}/.local"
  exit 0
fi
if [[ "${1:-}" == "-m" && "${2:-}" == "pip" ]]; then
  printf 'pip %s\\n' "$*" >> "${FAKE_LOG}"
  if [[ "${FAKE_PIP_CREATE_ONTOLOGY:-}" == "1" ]]; then
    mkdir -p "${HOME}/.local/bin"
    cat > "${HOME}/.local/bin/ontology" << 'ONT'
__ONTOLOGY__
ONT
    chmod +x "${HOME}/.local/bin/ontology"
  fi
  exit 0
fi
echo "unexpected python3 $*" >&2
exit 1
""".replace("__ONTOLOGY__", _ONTOLOGY)

_CURL = r'''#!/usr/bin/python3
import os
import sys

with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as handle:
    handle.write("curl " + " ".join(sys.argv[1:]) + "\n")
if os.environ.get("FAKE_CURL_MODE") == "fail":
    sys.stderr.write("curl failed\n")
    raise SystemExit(1)
sys.stdout.write(r"""#!/bin/sh
set -eu
mkdir -p "$HOME/.local/bin"
cat > "$HOME/.local/bin/uv" << 'UV'
#!/bin/bash
printf 'uv %s\n' "$*" >> "$FAKE_LOG"
if [ "$1" = "tool" ] && [ "$2" = "install" ]; then
  cat > "$HOME/.local/bin/ontology" << 'ONT'
#!/bin/bash
if [ "$1" = "--version" ]; then
  echo "personal-ontology 0.1.1"
  exit 0
fi
if [ "$1" = "install-skill" ]; then
  exit 0
fi
echo "unexpected ontology: $*" >&2
exit 1
ONT
  chmod +x "$HOME/.local/bin/ontology"
  exit 0
fi
if [ "$1" = "tool" ] && [ "$2" = "dir" ]; then
  printf '%s\n' "$HOME/.local/bin"
  exit 0
fi
exit 0
UV
chmod +x "$HOME/.local/bin/uv"
""")
'''

_PIPX = """#!/bin/bash
printf 'pipx %s\\n' "$*" >> "${FAKE_LOG}"
mkdir -p "${HOME}/.local/bin"
cat > "${HOME}/.local/bin/ontology" << 'ONT'
__ONTOLOGY__
ONT
chmod +x "${HOME}/.local/bin/ontology"
""".replace("__ONTOLOGY__", _ONTOLOGY)


def test_install_sh_syntax():
    parsed = subprocess.run(["bash", "-n", str(INSTALL)], capture_output=True, text=True, check=False)
    assert parsed.returncode == 0, parsed.stderr


def test_old_python_without_uv_refuses_pip_when_auto_uv_is_disabled(tmp_path: Path):
    proc, log = _run(tmp_path, py="3.9", create_ontology=False, extra={"ONTOLOGY_NO_AUTO_UV": "1"})
    assert proc.returncode != 0
    combined = proc.stdout + proc.stderr
    assert "ONTOLOGY_NO_AUTO_UV=1" in combined
    assert "3.11" in combined
    assert "3.9.6" in combined
    assert "ontology is not on PATH" not in combined
    assert "requires-python" in combined
    assert log.strip() == ""


def test_old_python_installs_uv_and_checks_the_ontology_command(tmp_path: Path):
    proc, log = _run(tmp_path, py="3.9", create_ontology=False)
    assert proc.returncode == 0, proc.stderr
    assert "https://astral.sh/uv/install.sh" in log
    assert "uv tool install" in log
    assert "pip " not in log
    assert "personal-ontology 0.1.1" not in proc.stderr
    assert "not on your login PATH" in proc.stdout
    assert 'export PATH="$HOME/.local/bin:$PATH"' in proc.stdout
    assert ".zshrc" in proc.stdout
    assert (tmp_path / "home" / ".local" / "bin" / "ontology").is_file()


def test_python_311_uses_pip_and_does_not_install_uv(tmp_path: Path):
    zshrc = tmp_path / "home" / ".zshrc"
    zshrc.parent.mkdir(parents=True)
    zshrc.write_text('export PATH="$HOME/.local/bin:$PATH"\n', encoding="utf-8")
    proc, log = _run(tmp_path, py="3.11", create_ontology=True)
    assert proc.returncode == 0, proc.stderr
    assert "pip " in log
    assert "astral.sh" not in log
    assert "not on your login PATH" not in proc.stdout
    assert "Using python3 -m pip install --user." in proc.stdout


def test_pip_success_without_an_ontology_binary_is_not_a_path_error(tmp_path: Path):
    proc, log = _run(tmp_path, py="3.11", create_ontology=False)
    assert proc.returncode != 0
    combined = proc.stdout + proc.stderr
    assert "ontology executable was not created" in combined
    assert "ontology is not on PATH" not in combined
    assert "astral.sh" not in log
    assert "pip " in log


def test_old_python_prefers_pipx_over_automatic_uv(tmp_path: Path):
    proc, log = _run(tmp_path, py="3.9", create_ontology=False, pipx=True)
    assert proc.returncode == 0, proc.stderr
    assert log.startswith("pipx ")
    assert "astral.sh" not in log
    assert "not on your login PATH" in proc.stdout


def test_missing_python_does_not_pretend_to_install(tmp_path: Path):
    proc, log = _run(tmp_path, py="3.9", create_ontology=False, python=False, curl_mode="fail")
    assert proc.returncode != 0
    combined = proc.stdout + proc.stderr
    assert "need uv, pipx, or python3" in combined
    assert "ontology is not on PATH" not in combined
    assert log.strip() == ""


def _run(
    tmp_path: Path,
    *,
    py: str,
    create_ontology: bool,
    extra: dict[str, str] | None = None,
    pipx: bool = False,
    python: bool = True,
    curl_mode: str = "install",
) -> tuple[subprocess.CompletedProcess[str], str]:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log_path = tmp_path / "commands.log"
    log_path.write_text("", encoding="utf-8")
    if python:
        _write_exe(bindir / "python3", _PYTHON)
    _write_exe(bindir / "curl", _CURL)
    if pipx:
        _write_exe(bindir / "pipx", _PIPX)
    # /bin is /usr/bin on this image, so a missing python3 must not fall
    # through to the system interpreter.
    path = f"{bindir}:/usr/bin:/bin" if python else str(bindir)
    env = {
        "PATH": path,
        "HOME": str(home),
        "FAKE_LOG": str(log_path),
        "FAKE_PY": py,
        "FAKE_PIP_CREATE_ONTOLOGY": "1" if create_ontology else "0",
        "FAKE_CURL_MODE": curl_mode,
        "ONTOLOGY_AGENT": "auto",
        "ONTOLOGY_REPO": "https://github.com/ivanxia1988/personal-ontology.git",
        "SHELL": "/bin/zsh",
        "LANG": "C.UTF-8",
    }
    if extra:
        env.update(extra)
    proc = subprocess.run(
        ["/bin/bash", str(INSTALL)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    return proc, log_path.read_text(encoding="utf-8")


def _write_exe(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)
