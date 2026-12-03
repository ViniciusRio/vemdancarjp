#!/usr/bin/env bash
# workflow-kit: Stop. Se há mudança ainda não verificada, roda .claude/hooks/verify.sh (do repositório).
# verify.sh recebe no stdin a lista de arquivos alterados; sai 0 (ok), 3 (nada a checar) ou outro (falha).
# Falha devolve o Claude ao trabalho uma vez (exit 2); com stop_hook_active, deixa parar.
set -u
input=$(cat)
[ "$(jq -r '.stop_hook_active // false' <<<"$input")" = "true" ] && exit 0
root="${CLAUDE_PROJECT_DIR:-$(pwd)}"
verify="$root/.claude/hooks/verify.sh"
[ -x "$verify" ] || exit 0
cd "$root" 2>/dev/null || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0
changed=$( { git diff --name-only HEAD; git ls-files --others --exclude-standard; } 2>/dev/null | sort -u)
[ -z "$changed" ] && exit 0
stamp=$(git rev-parse --git-path claude-verify-ok)
fingerprint=$( { git rev-parse HEAD; git diff HEAD; git ls-files --others --exclude-standard -z | xargs -0 -r sha1sum; } 2>/dev/null | sha1sum | cut -d' ' -f1)
[ -f "$stamp" ] && [ "$(cat "$stamp")" = "$fingerprint" ] && exit 0
out=$(printf '%s\n' "$changed" | "$verify" 2>&1); status=$?
case $status in
  0|3) echo "$fingerprint" > "$stamp"; exit 0 ;;
esac
{
  echo "Checagem rápida falhou (.claude/hooks/verify.sh, saída $status). Corrija antes de parar. Se a falha for esperada (ex.: TDD no vermelho), explique isso ao usuário e pare."
  printf '%s\n' "$out" | tail -40
} >&2
exit 2
