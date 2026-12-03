#!/usr/bin/env bash
# workflow-kit: PreToolUse (Edit|Write|NotebookEdit|Bash).
# - Edit/Write/NotebookEdit: bloqueia edição em arquivo de repositório na main/master ou com HEAD destacado.
# - Bash: bloqueia `git commit` e `git push` nas mesmas condições.
# Proteção parcial: comando Bash que escreve arquivos (sed -i, >, etc.) não é coberto.
set -u
input=$(cat)
tool=$(jq -r '.tool_name // empty' <<<"$input")
block() { echo "Bloqueado: $1 Crie a branch (feat/..., fix/..., chore/..., docs/...) antes (docs/AI-WORKFLOW.md, etapa 2)." >&2; exit 2; }
branch_state() { # imprime main|detached|ok|none para o diretório dado
  git -C "$1" rev-parse --git-dir >/dev/null 2>&1 || { echo none; return; }
  local b; b=$(git -C "$1" symbolic-ref --quiet --short HEAD 2>/dev/null) || { echo detached; return; }
  case "$b" in main|master) echo main ;; *) echo ok ;; esac
}
if [ "$tool" = "Bash" ]; then
  cmd=$(jq -r '.tool_input.command // empty' <<<"$input")
  grep -qE '(^|[;&|[:space:]])git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+(commit|push)([[:space:]]|$)' <<<"$cmd" || exit 0
  dir=$(jq -r '.cwd // empty' <<<"$input"); dir=${dir:-$PWD}
  c=$(grep -oE 'git[[:space:]]+-C[[:space:]]+[^[:space:]]+' <<<"$cmd" | head -1 | awk '{print $3}')
  [ -n "$c" ] && dir=$( [ "${c#/}" != "$c" ] && echo "$c" || echo "$dir/$c" )
  case $(branch_state "$dir") in
    main) block "commit/push com o repositório em $dir na main." ;;
    detached) block "commit/push com HEAD destacado em $dir." ;;
  esac
  exit 0
fi
file=$(jq -r '.tool_input.file_path // .tool_input.notebook_path // empty' <<<"$input")
[ -z "$file" ] && exit 0
dir=$(dirname -- "$file")
while [ ! -d "$dir" ] && [ "$dir" != "/" ]; do dir=$(dirname -- "$dir"); done
case $(branch_state "$dir") in
  main) block "$file está num repositório na main." ;;
  detached) block "$file está num repositório com HEAD destacado (ex.: worktree de QA)." ;;
esac
exit 0
