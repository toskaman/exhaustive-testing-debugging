#!/usr/bin/env bash
# Install the exhaustive-testing-debugging Agent Skill for local AI agents.
# Usage:
#   bash install.sh claude codex antigravity
#   bash install.sh all --dry-run
set -euo pipefail

SKILL_NAME="exhaustive-testing-debugging"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE="$SCRIPT_DIR/$SKILL_NAME"

if [ ! -f "$SOURCE/SKILL.md" ]; then
  echo "SKILL.md introuvable dans $SOURCE — lance ce script depuis la racine du repo cloné." >&2
  exit 1
fi

declare -A TARGETS=(
  [claude]="$HOME/.claude/skills"
  [codex]="$HOME/.codex/skills"
  [agents]="$HOME/.agents/skills"
  [antigravity]="$HOME/.gemini/skills"
  [cursor]="$HOME/.cursor/skills"
  [windsurf]="$HOME/.windsurf/skills"
  [freebuff]="$HOME/Library/Application Support/Freebuff/skills"
)

DRY_RUN=0
REQUESTED=()
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    all) REQUESTED+=("${!TARGETS[@]}") ;;
    *) REQUESTED+=("$arg") ;;
  esac
done
if [ "${#REQUESTED[@]}" -eq 0 ]; then
  REQUESTED=("${!TARGETS[@]}")
fi

for name in "${REQUESTED[@]}"; do
  dest_root="${TARGETS[$name]:-}"
  if [ -z "$dest_root" ]; then
    echo "Cible inconnue '$name'. Connues : ${!TARGETS[*]} all" >&2
    exit 1
  fi
  dest="$dest_root/$SKILL_NAME"
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[dry-run] $name -> $dest"
    continue
  fi
  mkdir -p "$dest_root"
  rm -rf "$dest"
  cp -R "$SOURCE" "$dest"
  find "$dest" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
  if [ -f "$dest/SKILL.md" ]; then
    echo "[ok] $name -> $dest"
  else
    echo "[ECHEC] $name -> $dest (SKILL.md absent)" >&2
    exit 1
  fi
done
echo "Termine : ${REQUESTED[*]}"
