#!/usr/bin/env bash
# workflow-kit: PreToolUse (Edit|Write|NotebookEdit). Bloqueia edição em arquivo de um repositório que está na main/master.
set -u
input=$(cat)
file=$(jq -r '.tool_input.file_path // .tool_input.notebook_path // empty' <<<"$input")
[ -z "$file" ] && exit 0
dir=$(dirname -- "$file")
while [ ! -d "$dir" ] && [ "$dir" != "/" ]; do dir=$(dirname -- "$dir"); done
branch=$(git -C "$dir" symbolic-ref --quiet --short HEAD 2>/dev/null) || exit 0
case "$branch" in
  main|master)
    echo "Bloqueado: $file está num repositório na branch '$branch'. Crie a branch (feat/..., fix/..., chore/..., docs/...) antes da primeira edição (docs/AI-WORKFLOW.md, etapa 2)." >&2
    exit 2 ;;
esac
exit 0
