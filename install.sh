#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=false
INSTALL_CLI=true
INSTALL_SKILL=true
PREFIX="${HOME}/.local"
SKILL_DIR="${HOME}/.agents/skills/uncover-anything"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_SKILL="${SCRIPT_DIR}/.agents/skills/uncover-anything"
SRC_CLI="${SRC_SKILL}/scripts/uncover.py"

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Installs the uncover-anything Agent Skill and the `uncover` CLI symlink.

Options:
  --prefix DIR      Install CLI symlink into DIR/bin/uncover (default: ~/.local)
  --skill-dir DIR   Copy skill directory to DIR (default: ~/.agents/skills/uncover-anything)
  --no-cli          Skip installing the `uncover` symlink
  --no-skill        Skip copying the skill directory
  --dry-run         Print actions without modifying the filesystem
  -h, --help        Show this help message
EOF
}

while (($# > 0)); do
  case "$1" in
    --prefix)
      [[ $# -ge 2 ]] || { echo "error: --prefix requires a value" >&2; exit 2; }
      PREFIX="$2"
      shift 2
      ;;
    --skill-dir)
      [[ $# -ge 2 ]] || { echo "error: --skill-dir requires a value" >&2; exit 2; }
      SKILL_DIR="$2"
      shift 2
      ;;
    --no-cli) INSTALL_CLI=false; shift ;;
    --no-skill) INSTALL_SKILL=false; shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown option: $1" >&2; exit 2 ;;
  esac
done

run_cmd() {
  if $DRY_RUN; then
    printf '[dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

command -v python3 >/dev/null 2>&1 || { echo "error: python3 (>=3.10) is required" >&2; exit 1; }
[[ -f "$SRC_CLI" ]] || { echo "error: missing ${SRC_CLI}" >&2; exit 1; }

if $INSTALL_SKILL; then
  parent_dir="$(dirname "$SKILL_DIR")"
  run_cmd mkdir -p "$parent_dir"
  if [[ -e "$SKILL_DIR" ]]; then
    backup="${SKILL_DIR}.bak.$(date -u +%Y%m%dT%H%M%SZ)"
    echo "Backing up existing skill dir to ${backup}"
    run_cmd mv "$SKILL_DIR" "$backup"
  fi
  run_cmd cp -R "$SRC_SKILL" "$SKILL_DIR"
  run_cmd chmod +x "${SKILL_DIR}/scripts/uncover.py"
  echo "Skill target: ${SKILL_DIR}"
fi

if $INSTALL_CLI; then
  bin_dir="${PREFIX}/bin"
  link_target="${SRC_CLI}"
  if $INSTALL_SKILL; then
    link_target="${SKILL_DIR}/scripts/uncover.py"
  fi
  run_cmd mkdir -p "$bin_dir"
  run_cmd chmod +x "$SRC_CLI"
  run_cmd ln -sf "$link_target" "${bin_dir}/uncover"
  echo "CLI symlink: ${bin_dir}/uncover -> ${link_target}"
fi

if $DRY_RUN; then
  echo "Dry run complete. No changes made."
else
  echo "Done. Verify with: ${PREFIX}/bin/uncover doctor --json"
fi
