---
type: adr
numero: "005"
titulo: Workflow kit compartilhado, hooks do Claude Code e CI no PR
data: 2026-12-02
status: proposta
---

# ADR-005: Workflow kit compartilhado, hooks do Claude Code e CI no PR

## Contexto

O fluxo com agentes (ADR-004) existe em quatro repositórios pessoais, cada um com sua cópia do `docs/AI-WORKFLOW.md`, e as cópias divergiram (limite de rodadas, forma de chamar o Codex, papel do AGY, skills). As regras sem exceção eram só instrução no `AGENTS.md`, que é contexto e não garantia. Aqui o merge na `main` é deploy, e as checagens só rodavam no workflow de deploy, depois do merge.

## Decisão

- `ai-docs/workflow-kit` (fora do repositório) é a fonte do `docs/AI-WORKFLOW.md`, dos hooks, dos subagentes, do script de revisão e do template de PR. `sync.py` aplica e `sync.py --check` acusa divergência. O que é só deste repositório fica na seção "Específico deste repositório", que o sync preserva.
- Hooks do Claude Code: bloqueio de edição na `main`; padrões proibidos (`.claude/forbidden-patterns.tsv`: Options API e `localStorage`); checagem rápida ao parar (`.claude/hooks/verify.sh`: type-check, testes relacionados e compilação do backend); lembrete de revisão e QA depois de `gh pr create` e `git push`.
- Revisão do Codex por `.claude/scripts/codex-review.sh`, somente leitura, até 5 rodadas; AGY faz o QA de aceite e assume a implementação no modo reserva.
- `.github/workflows/ci.yml` roda no PR type-check, lint sem `--fix`, testes, build e o `./gradlew build` do backend (com testes). O check `ci` entra no ruleset da `main`.

## Consequências

- As checagens falham no PR, antes do merge que faz deploy.
- Hooks só valem para o Claude Code; Codex e AGY seguem as regras pelo `AGENTS.md`.
- O hook `Stop` acrescenta alguns segundos a minutos quando há código ainda não verificado; ajuste `verify.sh` se ficar lento.
- O padrão `localStorage` bloqueia qualquer uso em `src/`; caso legítimo exige combinar e ajustar a regra.

## Alternativas consideradas

- Plugin do Claude Code: evitaria as cópias de hooks, mas Codex e AGY não leem plugin do Claude e o `AI-WORKFLOW.md` continuaria copiado.
- Manter as cópias manuais: foi o que gerou a divergência.
