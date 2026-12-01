#!/usr/bin/env bash
# One-command install for the personal-ontology CLI and agent skill.
#
#   curl -fsSL https://raw.githubusercontent.com/ivanxia1988/personal-ontology/main/install.sh | bash
#
# Environment (optional):
#   ONTOLOGY_AGENT  auto (default) | all | claude | codex | cursor
#   ONTOLOGY_REPO   Git URL or a local checkout. Default is this GitHub repo.
#
# Flags:
#   --agent <value>   same choices as ONTOLOGY_AGENT
#
# Installer order: uv, then pipx, then python3 -m pip install --user.
# After the CLI is on PATH, this runs: ontology install-skill --agent "$ONTOLOGY_AGENT"

set -euo pipefail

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
  ONTOLOGY_AGENT   auto (default), all, claude, codex, or cursor
  ONTOLOGY_REPO    git URL or local checkout (default: this GitHub repo)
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

SPEC="$(package_spec)"
case "${SPEC}" in
  -*)
    echo "error: ONTOLOGY_REPO must not start with -" >&2
    exit 1
    ;;
esac

echo "Installing personal-ontology from ${SPEC}"

if command -v uv >/dev/null 2>&1; then
  echo "Using uv."
  # --force makes a second run replace the previous tool install.
  uv tool install --force --from "${SPEC}" personal-ontology
elif command -v pipx >/dev/null 2>&1; then
  echo "Using pipx."
  pipx install --force "${SPEC}"
elif command -v python3 >/dev/null 2>&1; then
  echo "Using python3 -m pip install --user."
  if ! python3 -m pip install --user --upgrade "${SPEC}"; then
    echo "error: pip install failed. Install uv or pipx, then run this script again." >&2
    exit 1
  fi
else
  echo "error: need uv, pipx, or python3 on PATH." >&2
  exit 1
fi

if ! command -v ontology >/dev/null 2>&1; then
  if command -v uv >/dev/null 2>&1; then
    uv_bin="$(uv tool dir --bin 2>/dev/null || true)"
    if [[ -n "${uv_bin}" && -x "${uv_bin}/ontology" ]]; then
      export PATH="${uv_bin}:${PATH}"
    fi
  fi
fi

if ! command -v ontology >/dev/null 2>&1; then
  user_base="$(python3 -m site --user-base 2>/dev/null || true)"
  if [[ -n "${user_base}" && -x "${user_base}/bin/ontology" ]]; then
    export PATH="${user_base}/bin:${PATH}"
  elif [[ -x "${HOME}/.local/bin/ontology" ]]; then
    export PATH="${HOME}/.local/bin:${PATH}"
  fi
fi

if ! command -v ontology >/dev/null 2>&1; then
  echo "error: ontology is not on PATH after install." >&2
  echo "Add ~/.local/bin (or the uv tool bin directory) to PATH, then run:" >&2
  echo "  ontology install-skill --agent ${ONTOLOGY_AGENT}" >&2
  exit 1
fi

ontology install-skill --agent "${ONTOLOGY_AGENT}"

cat <<'EOF'

Next steps
1. ontology serve --example
2. ontology init
3. Use the personal-ontology skill to extract a draft from my Gmail/WeChat and let me review it.
EOF
