<!-- Gerado pelo workflow-kit (ai-docs/workflow-kit, versão 1.7.1). Não edite acima do marcador "workflow-kit:local": mude o kit e rode sync.py. A seção "Específico deste repositório", no fim, é deste repositório e o sync a preserva. -->
# Fluxo de trabalho com agentes

Como Claude Code, Codex e Antigravity (AGY) trabalham neste repositório: papéis separados, revisão cruzada, QA independente e aprovação humana. Regras, comandos e correções recorrentes ficam no `AGENTS.md`; o estado atual, em `STATUS.md`. O que só vale aqui está em [Específico deste repositório](#específico-deste-repositório).

## Papéis

| Papel | Quem | Responsabilidade |
|---|---|---|
| Implementador | Claude Code | Implementa, corrige os problemas apontados e escreve o handoff |
| Revisor adversarial | Codex | Revisa a spec e o diff **somente leitura**; aponta problemas e não corrige |
| QA de aceite | AGY | Valida os critérios de aceite com o software rodando (navegador, app Android no aparelho ou emulador, chamadas HTTP à API), no mesmo commit da revisão; não edita arquivos |
| Aprovador | Vinícius | Aprova a spec, testa no aparelho quando há UI, aprova o PR e faz o merge |

- O revisor nunca edita arquivos: no Claude Code use `.claude/scripts/codex-review.sh`; pelo CLI do Codex, `--sandbox read-only`, porque a configuração padrão permite escrita.
- De tempos em tempos, inverta os papéis em uma tarefa para evitar pontos cegos.

## Etapas

### 1. Planejar
- Mudança relevante começa com uma change no OpenSpec (`proposal.md`, `design.md`, `tasks.md`). Valide com `openspec validate <change>`.
- O Codex revisa a spec antes do código e Vinícius a aprova. Nenhuma implementação (inclusive `/openspec-apply-change`) começa antes das duas coisas.
- **Exceções, sem change:**
  - Tarefa pequena (typo, uma linha, ajuste trivial): um agente resolve, sem o fluxo completo, com a explicação no chat.
  - Mudança de processo ou documentação: o plano aprovado por Vinícius, com a branch nomeada, vale como spec. A revisão do Codex acontece no PR, antes do merge.

### 2. Implementar
- O trabalho acontece em branch própria (`feat/...`, `fix/...`, `chore/...`, `docs/...`), criada **antes** da primeira edição, nunca na `main`. No Claude Code, um hook bloqueia edição, `git commit` e `git push` com o repositório na `main` ou com HEAD destacado.
- O progresso fica no `tasks.md` da change. Faça a menor mudança que satisfaça a tarefa, sem refactors não relacionados. O plugin [ponytail](#ponytail-plugin-da-máquina) aplica essa regra (sozinho no Claude Code; no AGY, só quando chamado com `/ponytail`): antes de escrever código, procura o que já existe no repositório, na biblioteca padrão, na plataforma e nas dependências instaladas. Ele nunca corta validação, tratamento de erro, segurança nem acessibilidade.
- Commit, push e PR só com autorização explícita. Aprovar um plano ou spec que nomeia a branch e declara que autoriza essas operações vale só para ela. Nunca autoriza push na `main`, force-push ou merge.
- **Pronto para o handoff:** lint, compilação e testes rodados pelo próprio implementador (comandos no `AGENTS.md`), e `STATUS.md` atualizado. Falha anterior à mudança é relatada, não escondida nem corrigida sem explicar.
- O hook `Stop` do Claude Code roda a checagem rápida (`.claude/hooks/verify.sh`) quando o conteúdo da branch (commits desde `origin/main` e mudanças locais) ainda não foi verificado. Ele não substitui a suíte completa antes do handoff, e o CI do PR repete as checagens fora da máquina do agente.

### 3. Handoff
O implementador abre o PR e escreve o handoff na descrição, com o formato de `.github/pull_request_template.md`. Em "Arquivos alterados" e "Decisões", ligue código a conceito com `arquivo:linha`. Quando a etapa 4b se aplicar, liste os cenários de aceite que o QA deve validar, tirados dos critérios da spec, com dados de teste e o ambiente indicado. Se não se aplicar, escreva o motivo. Em "O que ficou de fora", diga o que não foi feito ou testado, mesmo que seja "nada".

### 4. Revisar (Codex)
- O implementador dispara a revisão logo depois de abrir o PR (de spec, código ou documentação, inclusive de branch antiga reaberta) e depois de cada push de correção, sem esperar pedido. Vinícius autorizou esse disparo; ele não autoriza merge. No Claude Code, um hook lembra disso depois de `gh pr create` e de `git push`.
- Comando: `.claude/scripts/codex-review.sh [foco]`. Ele faz `git fetch` e roda a revisão adversarial do Codex, somente leitura, da branch contra `origin/main`. Para revisar só uma spec antes do código, passe o foco: `.claude/scripts/codex-review.sh "revise a change openspec/changes/<change>"`.
- O revisor começa pela spec da mudança e pelos ADRs que ela cita, e abre o código, as specs e as decisões dos fluxos afetados pelo diff, mesmo que a spec não os cite. Não lê toda a documentação. Devolve saída curta com `arquivo:linha`:
  - **Bloqueante:** volta para o implementador corrigir.
  - **Sugestão:** fica registrada e não bloqueia o merge.
- **Ciclo:** o Codex revisa, o implementador corrige e devolve, e o Codex revisa de novo, até não restar bloqueante. A rodada seguinte confere cada problema original contra o diff corrigido, não só o código novo.
- **Receber a revisão:** o implementador segue a skill `receiving-code-review`. Confere cada apontamento no código antes de corrigir, sem concordar por cortesia. Quando discorda, responde no PR com o motivo técnico (`arquivo:linha`, teste ou decisão citada). Um bloqueante contestado continua aberto até o Codex aceitar o motivo na rodada seguinte ou Vinícius decidir. Contestação sem push também dispara a rodada seguinte, com a contestação como foco (`.claude/scripts/codex-review.sh "<contestação>"`), e conta no limite de 5 rodadas. Pedido de Vinícius também é conferido no código; se parecer errado, o implementador avisa antes de aplicar.
- **Máximo de 5 rodadas.** Se ainda houver bloqueante depois da 5ª, Vinícius decide.
- O resultado vai como comentário no PR ("Revisão do Codex, rodada N") antes de reportar a Vinícius. Nada de revisão em arquivos do repositório.
- Sem o Codex disponível (cota ou falha), o subagente `spec-reviewer` do Claude Code faz uma revisão provisória somente leitura. O PR recebe o label `sem-revisao-cruzada` e só vai para a `main` depois de uma rodada do Codex.

### 4b. Validar aceite (AGY)
Roda depois do handoff, **no mesmo commit que o Codex revisa**, e pode correr em paralelo com a revisão.

- **Quando aplicar:** quando houver cenário de aceite que ganhe com validação independente (fluxo de tela, persistência, endpoint, regra de autorização, integração entre camadas). Tarefa pequena e mudança de processo ou documentação seguem as exceções da etapa 1 e pulam o QA.
- **Quem dispara:** o implementador, logo depois de abrir o PR, sem esperar pedido, numa worktree separada no commit do handoff. O AGY não edita arquivos do repositório:

  ```bash
  git worktree add --detach ../vemdancarjp-qa <commit>
  cd ../vemdancarjp-qa && agy -p "<prompt de QA>" --sandbox
  ```

  Na rodada seguinte, reaproveite a worktree com `git -C ../vemdancarjp-qa checkout --detach <novo commit>`.
- **Método, conforme a superfície alterada** (os ambientes deste repositório estão na seção específica):

  | Superfície | Como validar |
  |---|---|
  | Frontend web | Navegador, executando o cenário como o usuário (MCP do Playwright no AGY) |
  | App Android | Instalar o debug e executar o cenário no aparelho de teste por cabo (`adb`) ou no emulador, capturando tela |
  | Backend / API | Cliente HTTP (`curl`, `httpie`), conferindo status, corpo e o que foi persistido |
  | Fluxo entre camadas | Ponta a ponta: ação na tela, chamada à API e resultado nos dois lados |

- **Dados e ambiente:** só dados sintéticos, em ambiente local ou de teste. Nunca produção nem dados reais. Sem ambiente, aparelho ou acesso, o cenário fica **não testado**, com o motivo.
- **Resultado:** o AGY devolve um resumo pronto para colar no PR, e quem disparou cola como comentário:

  ```markdown
  ## QA de aceite (AGY)
  Commit: <sha>
  Ambiente: <aparelho / emulador / local, comandos usados>

  | Cenário | Esperado | Observado | Estado | Evidência |
  |---|---|---|---|---|
  ```

  Estado é **passou**, **falhou** ou **não testado** ("não testado" sempre leva o motivo). Evidência, quando houver: screenshot, resposta HTTP, trecho de log filtrado (nunca o logcat completo). Antes de colar no PR, remova tokens, cookies, credenciais e dados pessoais.
- **Falha:** cenário que falhou conta como **bloqueante** e volta para o implementador. Depois da correção, o AGY repete os cenários afetados no novo commit, junto com a rodada seguinte do Codex, no mesmo limite de 5 rodadas.
- **Antes do merge:** o último resumo do QA lista todos os cenários e o commit em que cada um foi validado. Um cenário validado num commit anterior só vale se a correção não tocou a superfície dele. Um commit posterior reabre a revisão e o QA dos cenários afetados.
- QA verde, como teste verde, não é aprovação humana.

### 5. Aprovar
- Só Vinícius faz merge. Nenhum agente faz merge, por nenhum meio. O `gh` usa a conta dele e o GitHub não permite aprovar o próprio PR, então **o merge é a aprovação**.
- A `main` tem ruleset exigindo PR (0 aprovações), sem force-push e sem exclusão, e os checks `ci` e `secrets` passando. O `secrets` vem do workflow `security` do kit, em que o Gitleaks varre o histórico inteiro e falha quando acha um secret; no mesmo workflow, o OSV-Scanner só informa no resumo do job, inclusive quando não examinou nenhuma dependência. Confira com `gh api repos/ViniciusRio/vemdancarjp/rules/branches/main`. O `deny` de `.claude/settings.json` e os hooks são proteções locais e contornáveis; instrução no `AGENTS.md` é só contexto.
- Planejamento, testes, QA, revisão no aparelho, aprovação humana e fechamento documental são fases distintas. Registre cada uma só depois de acontecer.

### 6. Modo reserva (limite do Claude Code)
- O gatilho é ter **10% da cota restante**. O agente não lê a cota com segurança: ele para quando Vinícius avisa ou quando o Claude Code alerta.
- Ele para num ponto limpo e escreve o handoff. Faz commit WIP na branch só se tiver autorização de commit para ela; sem autorização, deixa as mudanças na pasta de trabalho e o handoff diz isso.
- O **AGY assume a implementação** a partir do handoff, de `git diff origin/main...HEAD` e, para o que não foi commitado, de `git status --short` e `git diff`. Segue as mesmas regras do implementador: branch própria, checagens, `STATUS.md` e handoff no PR. Começa cada tarefa com `/ponytail`, porque no AGY a regra não fica ativa sozinha.
- O **Codex continua revisando** normalmente, somente leitura.
- O AGY não faz o QA do próprio trabalho. PRs desse período recebem o label `sem-qa-independente`; quando o Claude Code voltar, ele executa os cenários de aceite no formato da etapa 4b e cola o resumo no PR. Remove o label quando todos os cenários tiverem passado ou estiverem não testados com motivo aceito por Vinícius. Nada desse período vai para a `main` antes disso.
- Confira que não há `ANTHROPIC_API_KEY` no ambiente, para não trocar a cobrança da assinatura pela da API.

## Isolamento

Branch não isola a pasta de trabalho. **Worktree é obrigatória quando dois agentes editam ao mesmo tempo:**

```bash
git worktree add ../vemdancarjp-claude feat/minha-tarefa
git worktree add ../vemdancarjp-agy feat/outra-tarefa
```

No fluxo sequencial, o revisor somente leitura pode revisar o commit sem worktree própria. O QA sempre usa a worktree `../vemdancarjp-qa`.

## Onde cada coisa fica

| Arquivo | Uso |
|---|---|
| `AGENTS.md` | Fonte única de regras, comandos, estrutura e correções recorrentes. Claude Code (via `CLAUDE.md`), Codex e AGY o leem |
| `CLAUDE.md` | Importa o `AGENTS.md`; só notas específicas do Claude Code |
| `STATUS.md` | Estado atual, ~15 linhas; fonte única. Atualizado quando um agente para |
| `openspec/specs/` e `openspec/changes/*/tasks.md` | Comportamento vigente e progresso das tarefas |
| `design.md` do OpenSpec e `docs/decisions/` | Decisão de uma change; decisão que vale além dela (ADR) |
| Descrição e comentários do PR | Handoff, revisão e QA de aceite |
| Quadro do Kanzo (`~/kanzo`, fora do repositório) | Visão do backlog e do andamento; só acompanha |
| `.claude/` e `.agents/skills/` | Hooks, subagentes, script de revisão e skills (ver "Automação") |
| `ai-docs/workflow-kit` (fora do repositório) | Fonte deste arquivo, dos hooks, dos subagentes, do script de revisão e de `.github/workflows/security.yml`. Mude lá e rode `sync.py` |

Quando um agente repetir um erro já corrigido, acrescente-o às correções recorrentes do `AGENTS.md`. Deixe de fora o que o agente consegue ler no código. Se a mesma regra continuar sendo violada, ela vira hook (ver abaixo).

## Automação do Claude Code

Instrução é contexto; hook é a barreira mais forte que temos, mas local e parcial. As regras sem exceção ficam em hooks de `.claude/settings.json`, que só valem para o Claude Code; Codex e AGY seguem as mesmas regras pelo `AGENTS.md`, e o merge continua sendo de Vinícius.

| Peça | Quando roda | O que faz |
|---|---|---|
| `.claude/hooks/guard-main-branch.py` | Antes de `Edit`/`Write` e de `Bash` | Em repositório na `main`/`master` ou com HEAD destacado, bloqueia edição, `git commit`/`git push` e escrita por Bash (`sed -i`, `perl -i`, `tee`, `>`), seguindo `cd`, subshell e `git -C`/`--git-dir`; comando aninhado (`$(...)`, `sh -c`, `eval`, `xargs`) com operação coberta é bloqueado se qualquer caminho citado estiver na `main`. Bloqueia quando não consegue determinar o diretório. É barreira de melhor esforço contra erro acidental, não contra contorno deliberado, e não detecta escrita feita por um programa (`python -c`, script). Regressão: `tests/test_guard.sh` no kit |
| `.claude/hooks/forbidden-patterns.sh` | Antes de `Edit`/`Write` | Bloqueia texto proibido listado em `.claude/forbidden-patterns.tsv` (do repositório; glob relativo à raiz) |
| `.claude/hooks/stop-verify.sh` | Ao parar (`Stop`) | Se o conteúdo da branch ainda não foi verificado, roda `.claude/hooks/verify.sh` (do repositório). Falha devolve o Claude ao trabalho; se ele parar de novo sem mudar nada (falha esperada, como TDD no vermelho, já explicada), deixa parar. Se mudou, verifica de novo |
| `.claude/hooks/pr-review-reminder.sh` | Depois de `gh pr create` e `git push` | Com PR aberto, lembra de disparar a revisão do Codex e o QA |
| `.claude/scripts/codex-review.sh` | Manual | Revisão adversarial do Codex, somente leitura, contra `origin/main` |
| `.claude/agents/spec-reviewer.md` | Sem Codex disponível | Revisor provisório somente leitura (`Read`, `Grep`, `Glob`) |
| `.claude/agents/finder.md` | Busca ampla | Busca barata com Haiku; devolve só `arquivo:linha` e um resumo |

- Quando o repositório tem `.agents/skills/` (que Codex e AGY leem), as skills comuns ficam lá e `.claude/skills/<nome>` é link simbólico para elas. As skills geradas pelo OpenSpec são exceção: o `openspec update` as regrava em cada pasta.
- `/openspec-archive-change` tem `disable-model-invocation: true`: só Vinícius dispara o arquivamento.
- O kit distribui as próprias skills (`skills/` do kit) para `.agents/skills/<nome>`, com o link em `.claude/skills/<nome>`. Hoje: `receiving-code-review`, copiada do [superpowers](https://github.com/obra/superpowers) (MIT, licença junto da skill).
- Mantenha as skills upstream (`tdd`, `codebase-design`, `diagnosing-bugs`, `receiving-code-review`) sem modificações locais. Revise as mudanças antes de aceitar uma atualização.

### ponytail (plugin da máquina)

O [ponytail](https://github.com/DietrichGebert/ponytail) fica instalado na máquina, não no repositório, e por isso vale em todo projeto. Versão em uso: **v5.3.3**, fixada nos dois agentes. O Codex fica sem ele, porque o papel dele é revisar.

```bash
claude plugin marketplace add "DietrichGebert/ponytail#v5.3.3"
claude plugin install ponytail@ponytail
git clone --depth 1 --branch v5.3.3 https://github.com/DietrichGebert/ponytail.git /tmp/ponytail
agy plugin install /tmp/ponytail
```

- **Atualizar** só de propósito, depois de ler o que mudou desde a tag em uso: troque a tag nos dois agentes e neste arquivo (no kit), e suba a `VERSION`. Uma versão nova muda instruções e hooks sem passar pelo diff de nenhum repositório.

- No Claude Code, os hooks ativam o nível `full` em toda sessão. Use `/ponytail lite` quando o corte de escopo atrapalhar e `/ponytail off` para desligar na sessão. No AGY não há hooks: a regra vale só depois de `/ponytail`, e o nível não persiste.
- `/ponytail-review` é opcional, como autorrevisão antes de abrir o PR. Ele não substitui o Codex, porque é o mesmo modelo revisando o próprio trabalho.
- Os hooks do plugin precisam do `node` no `PATH`.

## Quadro de acompanhamento (Kanzo)

O [Kanzo](https://github.com/emanuele-em/kanzo) mostra o backlog e o andamento num kanban local (http://localhost:4242), que os agentes acessam pelo MCP `kanzo`, identificando o projeto pelo remote do Git. Ele **só acompanha**: specs, `tasks.md`, ADRs, `STATUS.md` e PRs continuam sendo as fontes de verdade.

- Um cartão por change do OpenSpec ou tarefa pequena. A change e o PR dela compartilham o cartão, que recebe a URL do PR. O cartão leva links, não cópia do conteúdo.
- **Pegar trabalho:** o implementador usa `next_task` e move o cartão para `doing` ao começar. Cartões marcados como Human são de Vinícius; agente não pega.
- **Handoff:** ao abrir o PR, o cartão vai para `review`, com um comentário curto. O handoff completo continua no PR.
- Quem move o cartão é quem está no papel de implementador (o AGY, no modo reserva). Revisor e QA não mexem no quadro.
- **Concluir:** só Vinícius move para `done`, depois do merge. Mover o cartão não é aprovação.
- **Dependências:** use `waits_on`; o `next_task` pula os bloqueados.
- Se o quadro divergir do repositório, vale o repositório, e o cartão é corrigido. O quadro é um só, nesta máquina; de outra, use `kanzo share on` e `kanzo join <ip>`.

## Commits

Conventional Commits (`feat: ...`, `fix: ...`, `docs: ...`, `chore: ...`). O agente é identificado pelo trailer `Co-Authored-By` do agente que escreveu o commit, não pelo prefixo.

## Economia de tokens

O que gasta é o que o agente lê: cada arquivo, log ou saída é reenviado a cada turno.

- **Leitura sob demanda:** siga "Antes de programar" no `AGENTS.md`, inclusive nas revisões.
- **Saída curta:** rode build e testes com `set -o pipefail; <comando> 2>&1 | tail -50`. Se falhar, procure o erro antes de abrir o relatório. Nunca imprima relatório HTML nem log completo.
- **Testes focados** durante o trabalho; suíte completa uma vez, antes do handoff.
- **Uma sessão por tarefa:** `/clear` no Claude Code, `/new` no Codex. O handoff carrega o contexto.
- **Compactar no meio de uma tarefa:** `/compact mantenha: objetivo, arquivos alterados, teste que falha, próximo passo`.
- **Revisão e QA isolados:** `codex-review.sh` e `agy -p` devolvem só o resultado. Para esperar o CI, `gh pr checks --watch`, sem loop de checagem.
- **Busca ampla** no subagente `finder` (Haiku), que devolve só a conclusão.
- **Trocar de ferramenta só entre etapas** (spec, implementação, revisão, QA), nunca no meio de uma edição.

| Tarefa | Modelo | Esforço (`/effort`) |
|---|---|---|
| Spec, decisões de produto, arquitetura, segurança | Opus / modelo forte do Codex | `high` (`xhigh` em problema difícil) |
| Implementação a partir de spec aprovada | Sonnet / modelo padrão | `medium` |
| Busca, renomeações, docs, ADR de decisão já tomada | Haiku / mini | `low` |

## Pilotar a sessão

- `Esc` interrompe; `Esc Esc` ou `/rewind` volta o código e/ou a conversa a um ponto anterior.
- Depois de 2 correções sem sucesso na mesma abordagem, `/clear` e reescreva o prompt com o que aprendeu, em vez de uma terceira correção.
- Prompt bom nomeia o arquivo, o sintoma e a definição de pronto.
- **Sessão sem supervisão** (`claude -p`, `/loop`, tarefa agendada): só com definição de pronto e checagem que o próprio agente roda, escopo limitado (worktree, `--permission-mode dontAsk` com `--allowedTools`), teto de turnos e gasto (`--max-turns`, `--max-budget-usd`) e merge sempre humano. Comece com um piloto pequeno.

## Revisão periódica do processo

A cada alguns ciclos, verifique:
- A revisão do Codex acha problemas reais ou só detalhes? Se for só detalhe, ajuste o foco ou inverta os papéis.
- O QA do AGY pega o que testes e revisão não pegaram? Se só repete os testes automatizados, ajuste os cenários ou restrinja a etapa.
- Alguma regra do `AGENTS.md` continua sendo violada? Vira hook.
- O hook `Stop` está lento demais? Ajuste `.claude/hooks/verify.sh`.
- O ponytail diminuiu o tamanho dos diffs e as rodadas do Codex? Se cortou algo que a tarefa pedia, use `lite` ou remova o plugin.
- Os bloqueantes contestados pelo implementador estavam certos? Se o Codex quase sempre tinha razão, a contestação está gastando rodadas.
- O quadro do Kanzo está valendo o trabalho de mantê-lo, ou só duplica o PR e o `tasks.md`?
- O `STATUS.md` continua curto? O `AGENTS.md` está crescendo com coisas que o código já mostra?
- O ruleset da `main` continua ativo, exigindo `ci` e `secrets`? `python3 ~/projects/personal/ai-docs/workflow-kit/sync.py --check` acusa divergência do kit?

<!-- workflow-kit:local -->

## Específico deste repositório

### Revisão
- Em mudanças de OIDC, CSRF ou autorização admin, peça ao revisor foco explícito nesses pontos: `.claude/scripts/codex-review.sh "foco em OIDC, CSRF e autorização admin"`.

### Ambientes de QA (etapa 4b)

| Superfície | Ambiente |
|---|---|
| Frontend (agenda pública, telas) | `npm run dev` (Vite, local), com a configuração de QA abaixo |
| Backend (`backend/`) | Ver "Backend local" abaixo |
| Fluxo que atravessa camadas | Frontend e backend locais juntos |

- **Backend local:** a worktree não herda os arquivos de variáveis, que ficam fora do Git. Na raiz da worktree, exporte `POSTGRES_DB=vemdancarjp`, `POSTGRES_USER=postgres` e `POSTGRES_PASSWORD=postgres` (os padrões de `backend/src/main/resources/application.yml`) e rode `kiri compose -p vemdancarjp up -d` (ou `docker --context kiri compose -p vemdancarjp up -d`), que sobe só o Postgres na porta 5433 no Kiri, o motor local descrito no README. Um `docker compose` sem contexto pode ir para o Docker Desktop e testar outro banco, ou falhar porque a 5433 já está ocupada. O `-p` evita que o nome da pasta da worktree vire o nome do projeto e crie outro volume. Depois, `cd backend && ./gradlew bootRun` (porta 8080). O `docker-compose.yml` fixa o nome `postgres_db`: se o banco de dev já estiver rodando, use esse banco, apenas com dados de teste.
- **Configuração do frontend na worktree de QA:** `VITE_AGENDA_SOURCE=api` e `VITE_API_URL` vazio: a chamada vai para `/api` e o proxy do `vite.config.ts` a encaminha para `localhost:8080`, sem CORS. O cliente do Supabase é criado na importação e não aceita variáveis vazias: use uma URL e uma chave de mentira que não apontem para nenhum projeto real (por exemplo, `http://localhost:54321`). Sem `VITE_AGENDA_SOURCE=api`, a agenda lê o Supabase. Não reaproveite a configuração de produção.
- **Dados:** nunca produção (GitHub Pages) nem o Supabase de produção. Login real com Google OIDC ou com o Supabase só se houver conta e projeto de teste; sem eles, o cenário fica **não testado**, com o motivo.

### Aprovação
- **Merge na `main` é deploy** (`.github/workflows/deploy.yml`). O CI do PR (`.github/workflows/ci.yml`) roda as mesmas checagens antes, para o deploy não ser o primeiro lugar onde elas falham.
- O ruleset exige PR, mas não aprovação, porque o GitHub não aceita autoaprovação, e a credencial do `gh` usada pelos agentes consegue fazer merge.

### Fluxo de Aprendizado
O objetivo do Fluxo de Aprendizado (`PLAN.md`) continua valendo nos Passos da migração: o dono do projeto precisa entender o que está sendo feito.

| Fluxo de Aprendizado | Onde acontece |
|---|---|
| Explicar e aguardar confirmação | Etapa 1: spec ou plano aprovado; em tarefa pequena, no chat |
| Implementar | Etapa 2 |
| Resumir o diff | Etapa 3: handoff |
| Verificar | Etapa 2: definição de pronto |
| Só então avançar | Etapa 5: merge antes do próximo Passo |

**Modo direto** ("só faz"): pula a explicação prévia; o handoff continua obrigatório.

### Arquivos e modelos
- `PLAN.md`: roteiro da migração; leia só o Passo atual. `LEARNING.md`: histórico congelado, não recebe entradas e não é lido por padrão.
- Esforço alto também em segurança: OIDC, CSRF, autorização admin e o corte do Supabase.
