# Estado atual (máx. ~15 linhas; atualizar quando um agente parar)
## Feito
- Backend: agenda pública, OIDC/sessão/CSRF e CRUD admin de eventos e locais na main (Passo 8 concluído).
- Passo 9 (primeiro admin, pedido de acesso e gestão de admins): o PR #11 foi mesclado na branch do #10 e não chegou à main; reaberto em feat/admin-access-to-main, aguardando revisão, QA e merge.
- Specs: openspec/specs/admin-events e admin-venues, com todas as changes arquivadas.
- Fluxo de agentes v2 (workflow-kit) na main: Codex até 5 rodadas, AGY como QA de aceite.
## Bloqueado
- Produção: home em erro. O domínio do projeto Supabase não resolve mais (projeto pausado ou removido). Adiado: o foco é remover o Supabase.
- Deploy do backend (Cloud Run + Neon) em feat/backend-production-deploy, parado.
## Próximo
1. Merge do Passo 9 e arquivar admin-access-management. 2. Revisar o Passo 10: sem Supabase, não há reconciliação.
3. Separar checks e deploy no deploy.yml.
