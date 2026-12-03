#!/usr/bin/env bash
# workflow-kit: Stop. Roda .claude/hooks/verify.sh (do repositório) quando o conteúdo da branch ainda não foi
# verificado: commits desde origin/main, mudanças staged e não staged e arquivos não rastreados.
# verify.sh recebe no stdin a lista de arquivos alterados; sai 0 (ok), 3 (nada a checar) ou outro (falha).
# Falha bloqueia a parada (exit 2). Na parada seguinte, só deixa parar se o conteúdo for o mesmo que falhou
# (a falha já foi relatada, ex.: TDD no vermelho); se mudou, verifica de novo.
set -u
input=$(cat)
active=$(jq -r '.stop_hook_active // false' <<<"$input")
root="${CLAUDE_PROJECT_DIR:-$(pwd)}"
verify="$root/.claude/hooks/verify.sh"
[ -x "$verify" ] || exit 0
cd "$root" 2>/dev/null || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0
# base: origin/main, origin/master ou, sem remoto, a main/master local. Sem nenhuma, verifica tudo (falha segura).
base=""
for ref in origin/main origin/master main master; do
  base=$(git merge-base HEAD "$ref" 2>/dev/null) && [ -n "$base" ] && break
done
untracked=$(git ls-files --others --exclude-standard)
if [ -n "$base" ]; then
  changed=$( { git diff --name-only "$base"; printf '%s\n' "$untracked"; } 2>/dev/null | sed '/^$/d' | sort -u)
else
  base="sem-base:$(git rev-parse HEAD^{tree} 2>/dev/null)"
  changed=$( { git ls-files; printf '%s\n' "$untracked"; } | sed '/^$/d' | sort -u)
fi
[ -z "$changed" ] && exit 0
# impressão digital do conteúdo (não do commit): commitar o que já foi verificado não repete a checagem
fingerprint=$( { echo "$base"; case "$base" in sem-base:*) git diff HEAD ;; *) git diff "$base" ;; esac; git ls-files --others --exclude-standard -z | xargs -0 -r sha1sum; } 2>/dev/null | sha1sum | cut -d' ' -f1)
ok=$(git rev-parse --git-path claude-verify-ok)
failed=$(git rev-parse --git-path claude-verify-failed)
[ -f "$ok" ] && [ "$(cat "$ok")" = "$fingerprint" ] && exit 0
if [ "$active" = "true" ] && [ -f "$failed" ] && [ "$(cat "$failed")" = "$fingerprint" ]; then exit 0; fi
out=$(printf '%s\n' "$changed" | "$verify" 2>&1); status=$?
case $status in
  0|3) echo "$fingerprint" > "$ok"; rm -f "$failed"; exit 0 ;;
esac
echo "$fingerprint" > "$failed"
{
  echo "Checagem rápida falhou (.claude/hooks/verify.sh, saída $status). Corrija antes de parar. Se a falha for esperada (ex.: TDD no vermelho), explique isso ao usuário e pare sem mudar nada."
  printf '%s\n' "$out" | tail -40
} >&2
exit 2
