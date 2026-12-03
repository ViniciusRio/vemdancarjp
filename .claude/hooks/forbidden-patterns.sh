#!/usr/bin/env bash
# workflow-kit: PreToolUse (Edit|Write). Bloqueia texto proibido.
# Regras em .claude/forbidden-patterns.tsv, do repositório: <glob do arquivo><TAB><regex ERE><TAB><mensagem>.
set -u
conf="${CLAUDE_PROJECT_DIR:-.}/.claude/forbidden-patterns.tsv"
[ -f "$conf" ] || exit 0
input=$(cat)
file=$(jq -r '.tool_input.file_path // empty' <<<"$input")
text=$(jq -r '.tool_input.content // .tool_input.new_string // empty' <<<"$input")
[ -z "$file" ] || [ -z "$text" ] && exit 0
while IFS=$'\t' read -r glob regex msg; do
  case "$glob" in ''|'#'*) continue ;; esac
  # shellcheck disable=SC2254
  case "$file" in $glob) ;; *) continue ;; esac
  if grep -qE -- "$regex" <<<"$text"; then
    echo "Bloqueado ($file): $msg [regra em .claude/forbidden-patterns.tsv]" >&2
    exit 2
  fi
done < "$conf"
exit 0
