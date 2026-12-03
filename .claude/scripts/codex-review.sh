#!/usr/bin/env bash
# workflow-kit: revisão adversarial do Codex, somente leitura, da branch atual contra origin/main.
# Uso: .claude/scripts/codex-review.sh [foco em texto livre]
# Usa o runtime do plugin openai-codex do Claude Code; o adversarial-review não edita arquivos.
set -euo pipefail
cache="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins/cache/openai-codex/codex"
companion=$(ls -d "$cache"/*/scripts/codex-companion.mjs 2>/dev/null | sort -V | tail -1 || true)
if [ -z "$companion" ]; then
  echo "Plugin do Codex não encontrado em $cache. Rode /codex:setup no Claude Code." >&2
  exit 1
fi
git fetch -q origin main
exec node "$companion" adversarial-review --wait --base origin/main --scope branch "$@"
