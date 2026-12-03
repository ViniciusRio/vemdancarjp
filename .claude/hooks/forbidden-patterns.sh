#!/usr/bin/env bash
# workflow-kit: PreToolUse (Edit|Write). Bloqueia texto proibido.
# Regras em .claude/forbidden-patterns.tsv do repositório do arquivo editado:
# <glob relativo à raiz do repositório><TAB><regex ERE><TAB><mensagem>. O glob casa com o caminho relativo.
set -u
input=$(cat)
file=$(jq -r '.tool_input.file_path // empty' <<<"$input")
text=$(jq -r '.tool_input.content // .tool_input.new_string // empty' <<<"$input")
[ -z "$file" ] || [ -z "$text" ] && exit 0
dir=$(dirname -- "$file")
while [ ! -d "$dir" ] && [ "$dir" != "/" ]; do dir=$(dirname -- "$dir"); done
top=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || top="${CLAUDE_PROJECT_DIR:-}"
[ -n "$top" ] || exit 0
conf="$top/.claude/forbidden-patterns.tsv"
[ -f "$conf" ] || exit 0
case "$file" in /*) rel=${file#"$top"/} ;; *) rel=$file ;; esac
while IFS=$'\t' read -r glob regex msg; do
  case "$glob" in ''|'#'*) continue ;; esac
  # shellcheck disable=SC2254
  case "$rel" in $glob) ;; *) continue ;; esac
  if grep -qE -- "$regex" <<<"$text"; then
    echo "Bloqueado ($rel): $msg [regra em .claude/forbidden-patterns.tsv]" >&2
    exit 2
  fi
done < "$conf"
exit 0
