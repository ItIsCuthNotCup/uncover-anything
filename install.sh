#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=false
INSTALL_CLI=true
INSTALL_SKILL=true
PREFIX="${HOME}/.local"
SKILL_DIR="${HOME}/.agents/skills/uncover-anything"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_SKILL="${SCRIPT_DIR}/.agents/skills/uncover-anything"
SRC_WORDLIST="${SCRIPT_DIR}/data/english_clean.txt.gz"

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Builds the pure-Blood `uncover` native binary (v5.0.0) and installs both the
binary + bundled 165k wordlist and the uncover-anything Agent Skill.

Options:
  --prefix DIR      Install compiled `uncover` binary into DIR/bin/uncover (default: ~/.local)
  --skill-dir DIR   Copy skill directory to DIR (default: ~/.agents/skills/uncover-anything)
  --no-cli          Skip compiling and installing the `uncover` binary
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

if [[ -d "${HOME}/.blood/bin" ]]; then
  export PATH="${HOME}/.blood/bin:${PATH}"
fi

if $INSTALL_CLI; then
  command -v blood >/dev/null 2>&1 || {
    echo "error: Blood compiler not found on PATH. Install Blood from https://blood-lang.org/install.sh" >&2
    exit 1
  }
fi

[[ -f "${SRC_SKILL}/SKILL.md" ]] || { echo "error: missing ${SRC_SKILL}/SKILL.md" >&2; exit 1; }

if $INSTALL_SKILL; then
  parent_dir="$(dirname "$SKILL_DIR")"
  run_cmd mkdir -p "$parent_dir"
  if [[ -e "$SKILL_DIR" ]]; then
    backup="${SKILL_DIR}.bak.$(date -u +%Y%m%dT%H%M%SZ)"
    echo "Backing up existing skill dir to ${backup}"
    run_cmd mv "$SKILL_DIR" "$backup"
  fi
  run_cmd cp -R "$SRC_SKILL" "$SKILL_DIR"
  echo "Skill target: ${SKILL_DIR}"
fi

if $INSTALL_CLI; then
  bin_dir="${PREFIX}/bin"
  share_dir="${PREFIX}/share/uncover-anything"
  run_cmd mkdir -p "$bin_dir" "$share_dir"
  if [[ -f "$SRC_WORDLIST" ]]; then
    run_cmd cp "$SRC_WORDLIST" "${share_dir}/english_clean.txt.gz"
  fi
  if $DRY_RUN; then
    printf '[dry-run] (cd %s && blood build -o %s/uncover)\n' "$SCRIPT_DIR" "$bin_dir"
  else
    (cd "$SCRIPT_DIR" && blood build -o "${bin_dir}/uncover")
  fi
  echo "Compiled native Blood binary: ${bin_dir}/uncover"
fi

if $DRY_RUN; then
  echo "Dry run complete. No changes made."
else
  echo "Done. Verify with: ${PREFIX}/bin/uncover doctor --json && ${PREFIX}/bin/uncover selftest --json"
fi
