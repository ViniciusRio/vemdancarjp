# Estado atual (máx. ~15 linhas; atualizar quando um agente parar)
## Feito
- Backend: agenda pública, OIDC/sessão/CSRF, CRUD admin de eventos e locais (Passo 8) e gestão de admins (Passo 9, PR #14) na main.
- Specs: openspec/specs/admin-events, admin-venues e admin-access, com todas as changes arquivadas.
- Fluxo de agentes v2 (workflow-kit) na main: Codex até 5 rodadas, AGY como QA de aceite.
- deploy.yml separado em jobs checks e deploy (ci/split-checks-deploy, em revisão).
- Postgres local migrado do Docker Desktop para o Kiri (mesma porta 5433, dados conferidos); README documenta o uso (docs/readme-kiri).
## Bloqueado
- Produção: home em erro. O domínio do projeto Supabase não resolve mais (projeto pausado ou removido). Adiado: o foco é remover o Supabase.
- Deploy do backend (Cloud Run + Neon) em feat/backend-production-deploy, parado.
## Próximo
1. Revisar o Passo 10: o Supabase está inacessível, então a reconciliação fica pendente até definir a fonte de verdade e confirmar se há backup para comparar.
