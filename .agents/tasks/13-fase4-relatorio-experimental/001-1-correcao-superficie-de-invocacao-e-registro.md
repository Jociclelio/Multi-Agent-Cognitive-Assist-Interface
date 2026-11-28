# Task 001-1: Correção da 001 — superfície de invocação e veracidade do registro

Estado: fechada (fechar)
Depende de: 001
Origem: 001 (correção)

## Prompt
Sanar o achado convergente dos três revisores da task 001 (Luna 7/10, GLM sd2 8/10, Terra 7/10 — todos `corrigir`), preservando a entrega `a82fb41` (sem reversão). Um único objetivo, com dois caminhos aceitáveis — **prefira (a); adote (b) apenas se (a) for tecnicamente inviável**:

1. **(a) Caminho preferido — execução pela superfície pública:** estender `eval/bateria_agenda.py` com um modo de execução que invoque o SUT pela superfície de operação pública — CLI (`eduagent.cli`, via `subprocess`) ou API loopback (`eduagent.api`) — para os casos da bateria, registrando o resultado **dessa superfície** por caso. Se a superfície pública não exprimir entrada sintética de agendamento (ex.: aceitar apenas pedidos em linguagem natural), documente a tentativa (comando, erro/saída) e caia para (b) com essa evidência. Verifique antes em `eduagent/cli.py` e `eduagent/api.py` o que é realmente exposto; não modifique `eduagent/`.
2. **(b) Caminho alternativo — declaração formal do desvio:** se (a) for inviável, registrar **explicitamente como desvio do protocolo** (não como recurso silencioso): no registro desta task e em `eval/RESULTADOS-FASE4.md` (§1.1), declarar que a bateria mede `solve_schedule` por **import direto da camada de serviço** (a mesma função que o grafo do Planejador invoca), com CP-SAT real, e **não** o fluxo ponta a ponta CLI/API do SUT; justificar (determinismo; solver não consome LLM; input sintético não exprimível na superfície pública) e citar a tentativa de (a) como evidência da inviabilidade.

Adicionalmente, em ambos os caminhos:
- Corrigir o checkbox C2 no registro da task 001 para refletir a verdade: condição "suíte raiz integral passando" **não satisfeita** (635 passed, 6 failed pré-existentes de `cf263c5`) — marcar como parcial, preservando a ressalva de pré-existência e o isolamento confirmado; não atribua as falhas ao executor.
- Se o driver mudar, reexecutar a bateria (`uv run python eval/bateria_agenda.py --evidence-dir /tmp/opencode/fase4-correcao-001/`) e atualizar os números de `eval/RESULTADOS-FASE4.md` com comando reprodutível; se nada mudar nos números, registrar que a reexecução confirmou os valores.

Restrições INVIOÁVEIS: `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `fase3/`, `fase4/`, `data/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`; nenhum número apresentado como medido sem execução real.

## Contexto
- `eval/bateria_agenda.py` — driver atual; chamadas diretas a `eduagent.services.scheduling.solve_schedule` nas linhas ~89-97, 225-232, 249-276, 475-488 (import direto — objeto da correção).
- `eduagent/cli.py`, `eduagent/api.py` — superfícies públicas a investigar (somente leitura).
- `eval/RESULTADOS-FASE4.md` — §1.1 (modo de execução), §4 (comandos de reprodução) a atualizar.
- `.agents/tasks/13-fase4-relatorio-experimental/001-...md` — seção Revisão consolidada (achados A1/R1, A2, A3) e critérios originais.
- Revisores reproduziram a bateria de forma independente (resultados agregados idênticos; latências variam por máquina — são medidas observadas).

## Corretude
- [x] C1 — Desvio formalmente declarado como desvio (caminho (b); caminho (a) documentado como inviável). A tentativa do caminho (a) foi executada de fato e registrada com comando + saída em `/tmp/opencode/fase4-correcao-001/tentativa-*.txt`: (1) `uv run eduagent plan --help` — superfície aceita apenas `--session`, sem canal para demandas/janelas/limite diário/horizonte/zona; (2) `plan` com `--user` não registrado → `SOURCE_UNRESOLVED` exit 3 (registro de usuário é interno, `ensure_user` da camada de storage); (3) API loopback (`python -m eduagent.api --data-root … --user … --port 8097`, `GET /health` ok) → `POST /turns` `{"message": "/plan"}` com usuário registrado → `AMBIGUOUS_INPUT` "nenhuma demanda pendente para planejar (§9)" — demandas derivam do domínio persistido (`_node_planner_demands` → `demands.pending_demands`), não da requisição; (4) mesma chamada com `SchedulingProblem` sintético embutido no payload → mesmo erro, payload ignorado. Declaração formal do desvio (import direto de `solve_schedule` da camada de serviço, a mesma função que `_node_solver` do grafo do Planejador invoca; CP-SAT real, sem LLM; NÃO é o fluxo ponta a ponta CLI/API) em `eval/RESULTADOS-FASE4.md` §1.1 ("Modo de execução — DESVIO DECLARADO") e no registro da task 001 (C1 reclassificado como parcial). Driver `eval/bateria_agenda.py` inalterado. Nenhum texto sugere cobertura CLI/API que não exista.
- [x] C2 — Registro da task 001 corrigido: C2 reclassificado como **parcial** ("suíte raiz integral passando" NÃO satisfeita — 635 passed, 6 failed pré-existentes do commit `cf263c5` de 15/11/2026), ressalva de pré-existência e isolamento da entrega preservadas, falhas não atribuídas ao executor; C1 também anotado como parcial (rebaixamento pedido pela revisão consolidada). Entrega isolada: commit `94bdb5c` contém somente `eval/RESULTADOS-FASE4.md` (staging por path explícito; `git diff --cached --stat` = 1 arquivo); `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `fase3/`, `fase4/`, `data/` intocados (verificados em `git status` antes e depois).
- [x] C3 — `eval/RESULTADOS-FASE4.md` consistente com o modo de execução final: §1.1 com a declaração formal do desvio + justificativa + tentativa documentada; reexecução de confirmação documentada (comando reprodutível `uv run python eval/bateria_agenda.py --evidence-dir /tmp/opencode/fase4-correcao-001/bateria-agenda`): valores confirmados idênticos — 100/100 emulado; 96 INFEASIBLE / 4 OPTIMAL contíguo com **mesmos IDs** (f03-01, f03-02, f03-05, f10-05); 6 bordas com mesmos status e valores-chave; latências variam por execução (mín 14,3 / máx 1133,3 / média 166,4 ms nesta reexecução — medidas observadas). §4 com comandos da reexecução e da tentativa (a). Seção de ausências (§2) e proposto-não-medido (§3) intactas.

## Execução
- Modelo: GLM-5.3-Flash (via `~/sd2-llm.sh`), provider `sd2`, model id `GLM-5.3-Flash` — identidade real informada pelo runtime.
- Base: `dc765bb2` (dc765bb — "Cria subtasks de correção 001-1 (superfície de invocação) e 002-1 (escapes de validação)")
- Entrega: `94bdb5cf54de2970e8bd35bb3776815e3b42ce30`
- Arquivos da entrega: `eval/RESULTADOS-FASE4.md` (§1.1 desvio declarado + reexecução; §4 comandos). Caminho seguido: **(b)** — declaração formal do desvio — porque a tentativa real do caminho (a) demonstrou que a superfície pública não exprime entrada sintética de agendamento (sem canal de input; demandas derivam do domínio persistido; problema construído de defaults de `_default_problem`/config) e exprimi-la exigiria modificar `eduagent/` (INTOCÁVEL).
- Evidências: `/tmp/opencode/fase4-correcao-001/tentativa-a1-cli-doctor.txt`, `tentativa-a2-cli-plan.txt`, `tentativa-a3-cli-plan-usuario.txt`, `tentativa-a4-api-loopback-plan.txt` (transcrições comando+saída da tentativa do caminho (a), 28/11/2026); `/tmp/opencode/fase4-correcao-001/bateria-agenda/resultados-bateria-agenda.json` (reexecução de confirmação; temporário, não versionado).

## Notas

### Dificuldade esperada
3/10 — Correção delimitada e bem evidenciada pelos revisores; incerteza única é a expressividade da superfície CLI/API para input sintético (mitigada pelo caminho (b)).

### Dificuldade sentida
3/10 — A dificuldade esperada (3/10) se confirmou. O trabalho foi delimitado; a única incerteza real era a expressividade da superfície CLI/API, e foi sanada por execução direta, não por suposição: a tentativa do caminho (a) (CLI `plan --help`, `plan` com usuário não registrado, API loopback `POST /turns` com e sem `SchedulingProblem` sintético no payload) produziu evidência inequívoca de ausência de canal de entrada sintético — o payload é ignorado e as demandas derivam do domínio persistido. Ponto de atenção: `--user` é argumento global da CLI (vem antes do subcomando); a primeira tentativa falhou com `unrecognized arguments` e está preservada na transcrição como parte da evidência. A reexecução da bateria confirmou todos os agregados (mesmos 4 IDs do modo contíguo), o que reforça o estatuto dos números originais. Nenhum impedimento; nenhum número apresentado sem execução real.

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only.
- Alvo: base `dc765bb`; entrega `94bdb5cf54de2970e8bd35bb3776815e3b42ce30`; registro `d1a82e8e0880c5b22993484f879549e8deca6ad8`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 9/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 9,5/10.
- Nota final: 9/10 — não é média automática. Correção delimitada executada exatamente pelo caminho (b) autorizado, com a tentativa do caminho (a) realmente executada e transcrita (4 sondas: CLI sem canal sintético, `SOURCE_UNRESOLVED`, API loopback `AMBIGUOUS_INPUT` com e sem payload), desvio declarado formalmente em §1.1, C1/C2 da task 001 reclassificados como parciais com honestidade, e reexecução de confirmação reproduzida de forma independente por dois revisores com agregados idênticos.
- Parecer: unânime `fechar`. A inviabilidade do caminho (a) foi corroborada por inspeção de fonte independente (Luna, GLM, Terra: `eduagent/cli.py:177-178`, `eduagent/api.py:3420-3441`, `eduagent/graph.py:2229-2415` — demandas vêm do domínio persistido; nenhum canal para `SchedulingProblem` sintético; tocar `eduagent/` é proibido). Achados residuais, todos baixos e não bloqueantes: A-1 (GLM) — linha do `GET /health` citada sem transcrição correspondente; A-2 (GLM) — payload sintético não transcrito; Terra nota que a evidência das sondas vive em `/tmp` (temporária por desenho). Sanáveis em emenda documental opportunista; não afetam validade nem reprodutibilidade. Divergência de nota entre revisores da rodada anterior (parcial vs. atendido com ressalva) resolvida: C1 da task 001 permanece parcial para sempre no histórico — o documento agora diz exatamente o que foi medido.
- Decisão: fechar
- Reversão: não se aplica
- Próximo passo: família 001 (001 + 001-1) resolvida; 003 segue dependente também da família 002 (002 + 002-1 + 002-2).

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
