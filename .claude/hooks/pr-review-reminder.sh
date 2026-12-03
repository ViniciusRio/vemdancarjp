#!/usr/bin/env bash
# workflow-kit: PostToolUse (Bash). Depois de `gh pr create` ou `git push` bem-sucedidos com PR aberto,
# lembra o Claude de disparar a revisão do Codex e o QA (docs/AI-WORKFLOW.md, etapas 4 e 4b).
set -u
input=$(cat)
cmd=$(jq -r '.tool_input.command // empty' <<<"$input")
case "$cmd" in
  *"gh pr create"*) event="PR aberto" ;;
  *"git push"*) event="Push" ;;
  *) exit 0 ;;
esac
# tool_response em texto indica falha da chamada
jq -e '.tool_response | type == "object"' >/dev/null 2>&1 <<<"$input" || exit 0
cwd=$(jq -r '.cwd // empty' <<<"$input")
cd "${cwd:-${CLAUDE_PROJECT_DIR:-.}}" 2>/dev/null || exit 0
pr=$(timeout 15 gh pr view --json url -q .url 2>/dev/null) || exit 0
[ -z "$pr" ] && exit 0
msg="$event com PR aberto ($pr). Pelo docs/AI-WORKFLOW.md: dispare agora a revisão do Codex (.claude/scripts/codex-review.sh) e registre o resultado como comentário \"Revisão do Codex, rodada N\" (máximo de 5 rodadas). Se a etapa 4b se aplicar, dispare o QA do AGY no mesmo commit. Mova o cartão do Kanzo para review com a URL do PR."
jq -n --arg m "$msg" '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $m}}'
