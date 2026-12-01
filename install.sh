#!/usr/bin/env bash
# One-command install for the personal-ontology CLI and agent skill.
#
#   curl -fsSL https://raw.githubusercontent.com/ivanxia1988/personal-ontology/main/install.sh | bash
#
# Environment (optional):
#   ONTOLOGY_AGENT       auto (default) | all | claude | codex | cursor
#   ONTOLOGY_REPO        Git URL or a local checkout. Default is this GitHub repo.
#   ONTOLOGY_NO_AUTO_UV  set to 1 to refuse the automatic uv install
#
# Flags:
#   --agent <value>   same choices as ONTOLOGY_AGENT
#
# personal-ontology requires Python >= 3.11. Installer order:
#   1. uv
#   2. pipx
#   3. python3 -m pip install --user, only when python3 is >= 3.11
#   4. otherwise install uv from https://astral.sh/uv/install.sh
#      (unless ONTOLOGY_NO_AUTO_UV=1) and use uv tool install
# Old pip (for example pip 21.2 on macOS CLT Python 3.9) ignores
# requires-python and must not be used as a fallback.
# After the CLI is on PATH, this runs: ontology install-skill --agent "$ONTOLOGY_AGENT"

set -euo pipefail

# Snapshot the login PATH before this script prepends tool directories.
ORIGINAL_PATH="${PATH}"

ONTOLOGY_AGENT="${ONTOLOGY_AGENT:-auto}"
ONTOLOGY_REPO="${ONTOLOGY_REPO:-https://github.com/ivanxia1988/personal-ontology.git}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --agent)
      if [[ $# -lt 2 ]]; then
        echo "error: --agent needs a value (auto, all, claude, codex, cursor)" >&2
        exit 1
      fi
      ONTOLOGY_AGENT="$2"
      shift 2
      ;;
    --agent=*)
      ONTOLOGY_AGENT="${1#*=}"
      shift
      ;;
    -h|--help)
      cat <<'EOF'
Usage: install.sh [--agent auto|all|claude|codex|cursor]

  curl -fsSL https://raw.githubusercontent.com/ivanxia1988/personal-ontology/main/install.sh | bash

Environment:
  ONTOLOGY_AGENT       auto (default), all, claude, codex, or cursor
  ONTOLOGY_REPO        git URL or local checkout (default: this GitHub repo)
  ONTOLOGY_NO_AUTO_UV  set to 1 to refuse the automatic uv install

Requires Python >= 3.11. If uv and pipx are missing and python3 is older
than 3.11, this script installs uv from https://astral.sh/uv/install.sh
unless ONTOLOGY_NO_AUTO_UV=1. It does not run pip on Python older than 3.11:
old pip ignores requires-python and can report success without installing
the ontology command.
EOF
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      exit 1
      ;;
  esac
done

case "${ONTOLOGY_AGENT}" in
  auto|all|claude|codex|cursor) ;;
  *)
    echo "error: ONTOLOGY_AGENT must be auto, all, claude, codex, or cursor (got: ${ONTOLOGY_AGENT})" >&2
    exit 1
    ;;
esac

if [[ -z "${ONTOLOGY_REPO}" ]]; then
  echo "error: ONTOLOGY_REPO is empty" >&2
  exit 1
fi

package_spec() {
  if [[ -d "${ONTOLOGY_REPO}" ]]; then
    printf '%s\n' "${ONTOLOGY_REPO}"
    return
  fi
  case "${ONTOLOGY_REPO}" in
    git+*) printf '%s\n' "${ONTOLOGY_REPO}" ;;
    https://*|http://*|ssh://*|file://*|git://*) printf 'git+%s\n' "${ONTOLOGY_REPO}" ;;
    *) printf '%s\n' "${ONTOLOGY_REPO}" ;;
  esac
}

python3_version() {
  python3 -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null || echo "unknown"
}

python3_meets_requirement() {
  python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'
}

prepend_installer_path() {
  export PATH="${HOME}/.local/bin:${HOME}/.cargo/bin:${PATH}"
}

install_with_uv() {
  echo "Using uv."
  # --force makes a second run replace the previous tool install.
  uv tool install --force --from "${SPEC}" personal-ontology
}

install_with_pipx() {
  echo "Using pipx."
  pipx install --force "${SPEC}"
}

install_with_pip() {
  echo "Using python3 -m pip install --user."
  echo "python3 is $(python3_version), which meets >= 3.11."
  if ! python3 -m pip install --user --upgrade "${SPEC}"; then
    echo "error: pip install failed. Install uv or pipx, then run this script again." >&2
    exit 1
  fi
}

install_uv() {
  local py_version
  py_version="$(python3_version)"
  if [[ "${ONTOLOGY_NO_AUTO_UV:-}" == "1" ]]; then
    echo "error: python3 is ${py_version}, older than 3.11, and uv is not installed." >&2
    echo "personal-ontology requires Python >= 3.11." >&2
    echo "This script will not fall back to python3 -m pip install --user: old pip ignores requires-python and can install an empty package with no ontology command." >&2
    echo "Install uv (https://docs.astral.sh/uv/) or Python >= 3.11, then rerun." >&2
    echo "Automatic uv install was skipped because ONTOLOGY_NO_AUTO_UV=1." >&2
    exit 1
  fi
  if ! command -v curl >/dev/null 2>&1; then
    echo "error: python3 is ${py_version} (older than 3.11) and curl is missing, so uv cannot be installed automatically." >&2
    echo "Install uv from https://docs.astral.sh/uv/ or install Python >= 3.11, then rerun." >&2
    exit 1
  fi
  echo "python3 is ${py_version}, older than 3.11, and neither uv nor pipx is available."
  echo "Installing uv so personal-ontology can run on Python >= 3.11."
  echo "Set ONTOLOGY_NO_AUTO_UV=1 to stop here instead of installing uv."
  if ! curl -LsSf https://astral.sh/uv/install.sh | sh; then
    echo "error: automatic uv install failed." >&2
    echo "Install uv from https://docs.astral.sh/uv/ and rerun this script." >&2
    exit 1
  fi
  prepend_installer_path
  if ! command -v uv >/dev/null 2>&1; then
    echo "error: the uv installer finished, but uv is not executable from ~/.local/bin or ~/.cargo/bin." >&2
    echo "The package was not installed." >&2
    exit 1
  fi
}

ensure_ontology_on_path() {
  if command -v ontology >/dev/null 2>&1; then
    return 0
  fi
  # Always at least these two entries so an empty array is never expanded
  # under set -u (macOS ships bash 3.2).
  local dirs=("${HOME}/.local/bin" "${HOME}/.cargo/bin")
  local uv_bin=""
  local user_base=""
  if command -v uv >/dev/null 2>&1; then
    uv_bin="$(uv tool dir --bin 2>/dev/null || true)"
  fi
  if [[ -n "${uv_bin}" ]]; then
    dirs+=("${uv_bin}")
  fi
  if command -v python3 >/dev/null 2>&1; then
    user_base="$(python3 -m site --user-base 2>/dev/null || true)"
  fi
  if [[ -n "${user_base}" ]]; then
    dirs+=("${user_base}/bin")
  fi
  local dir
  for dir in "${dirs[@]}"; do
    if [[ -x "${dir}/ontology" ]]; then
      case ":${PATH}:" in
        *":${dir}:"*) ;;
        *) export PATH="${dir}:${PATH}" ;;
      esac
      return 0
    fi
  done
  return 1
}

verify_ontology() {
  if ! ensure_ontology_on_path; then
    echo "error: personal-ontology was not installed. The ontology executable was not created." >&2
    echo "Python must be >= 3.11. Old pip ignores requires-python and can report success without creating ontology." >&2
    echo "Install uv, or install Python >= 3.11, then run this script again." >&2
    exit 1
  fi
  if ! ontology --version >/dev/null 2>&1; then
    echo "error: found $(command -v ontology), but 'ontology --version' failed." >&2
    echo "The install did not produce a working personal-ontology command." >&2
    exit 1
  fi
}

profiles_mention_local_bin() {
  local profile
  for profile in "${HOME}/.zshrc" "${HOME}/.zprofile" "${HOME}/.bashrc" "${HOME}/.bash_profile" "${HOME}/.profile"; do
    if [[ -f "${profile}" ]] && grep -q '\.local/bin' "${profile}"; then
      return 0
    fi
  done
  return 1
}

print_path_hint() {
  local bin_dir
  bin_dir="$(dirname "$(command -v ontology)")"
  case ":${ORIGINAL_PATH}:" in
    *":${bin_dir}:"*) return 0 ;;
  esac
  if [[ "${bin_dir}" == "${HOME}/.local/bin" ]] && profiles_mention_local_bin; then
    return 0
  fi
  local rc
  case "$(basename "${SHELL:-}")" in
    bash) rc="${HOME}/.bashrc" ;;
    *) rc="${HOME}/.zshrc" ;;
  esac
  echo ""
  echo "${bin_dir} is not on your login PATH, so a new terminal will not find ontology."
  echo "Add it with this one line (~/.zshrc for zsh, ~/.bashrc for bash):"
  if [[ "${bin_dir}" == "${HOME}/.local/bin" ]]; then
    echo "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ${rc}"
  else
    echo "  echo 'export PATH=\"${bin_dir}:\$PATH\"' >> ${rc}"
  fi
}

SPEC="$(package_spec)"
case "${SPEC}" in
  -*)
    echo "error: ONTOLOGY_REPO must not start with -" >&2
    exit 1
    ;;
esac

echo "Installing personal-ontology from ${SPEC}"
echo "personal-ontology requires Python >= 3.11."

if command -v uv >/dev/null 2>&1; then
  install_with_uv
elif command -v pipx >/dev/null 2>&1; then
  install_with_pipx
elif command -v python3 >/dev/null 2>&1 && python3_meets_requirement; then
  install_with_pip
elif command -v python3 >/dev/null 2>&1; then
  install_uv
  install_with_uv
else
  echo "error: need uv, pipx, or python3 on PATH." >&2
  echo "personal-ontology requires Python >= 3.11. Install uv from https://docs.astral.sh/uv/ and rerun." >&2
  exit 1
fi

verify_ontology
ontology install-skill --agent "${ONTOLOGY_AGENT}"
print_path_hint

cat <<'EOF'

Next steps
1. ontology serve --example
2. curl -fsS http://127.0.0.1:8371/health
3. ontology init
4. Use the personal-ontology skill to extract a draft from my Gmail/WeChat and let me review it.
EOF
