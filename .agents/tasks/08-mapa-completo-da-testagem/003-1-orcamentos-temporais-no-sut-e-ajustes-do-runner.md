# Task 003-1: Orçamentos temporais no SUT e ajustes do runner

Estado: aguardando revisão
Depende de: 003 (entrega `a51da05` preservada)
Origem: `.agents/tasks/08-mapa-completo-da-testagem/003-runner-condicoes-e-recursos-compartilhados.md` — correção (revisão: glm 7,5/10 + luna 9/10, decisão corrigir, registro `e45e817`)

## Prompt
Corrigir a entrega da task 003 preservando-a, em três pontos delimitados dos achados de revisão:

1. **A1 (médio) — orçamentos temporais devem chegar ao SUT** (`eval/budgets.py:75` `Budgets.to_config()` nunca chamado; `eval/runner.py:514,629-635`; `eval/adapters.py:545-560`): hoje `turno_ativo` (120s), `geracao` (90s) e `solver` (10s) existem só como metadata/bloco `budgets` do resource doc; o SUT roda com defaults de `config/default.yaml` (`active_deadline_s: 900`, `tutor.llm_timeout_s: 900`). Correção preferencial: passar `self._budgets.to_config()` no config do `adapter.initialize` (via parâmetro do runner), mapeando para as chaves reais consumidas pelo SUT (verificar em `eduagent/` — leitura apenas — quais chaves controlam prazo ativo/timeout de geração/solver; se alguma não tiver knob consumido no MVP, registrá-la em `pending_knobs` com a mesma transparência das ablações). Alternativa aceitável SOMENTE se a injeção for inviável sem tocar `eduagent/`: declarar `turno_ativo/geracao/solver` como knobs pendentes explícitos do runner e corrigir a docstring/afirmação de "implementado" (`runner.py:27`). Em ambos os casos, adicionar teste que prove o caminho (config efetiva do initialize contém os valores do ensaio, ou pendência declarada por execução).
2. **A2 (baixo) — `sandbox_timezone` parâmetro morto** (`eval/runner.py:489,517`): o Runner armazena `self._sandbox_timezone` que nunca é usado (o adapter tem parâmetro homônimo funcional). Remover o parâmetro do Runner ou repassá-lo ao adapter na construção/config do initialize (com teste).
3. **A3 (baixo) — RNG "shuffle" nominal** (`eval/runner.py:154-160` vs `282-301`): `RNG_PURPOSES` inclui `"shuffle"` e `separated_rngs(seed)` deriva um RNG de shuffle da seed do arm, mas `counterbalanced_order` usa `random.Random(shuffle_seed)` direto — o RNG derivado nunca é consumido. Consumir o RNG derivado (`f"shuffle:{shuffle_seed}"`) em `counterbalanced_order` preservando determinismo (ajustar teste se necessário), ou remover `"shuffle"` de `RNG_PURPOSES` e documentar a fonte real da seed do shuffle na docstring.

Restrições: preservar a entrega `a51da05` (não reverter nada); `eduagent/` e `manifest.json` INTOCADOS (a injeção é via config do adapter, nunca edição do SUT); submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; orçamentos continuam rotulados ENSAIO a congelar após piloto; nada apresentado como resultado medido; suíte raiz `uv run pytest tests/` com no máximo as 6 falhas pré-existentes (± flacidez `test_rlimit_applied_to_subprocess`, que passa isolada); `uv run pytest tests/eval/ -q` integral verde; commits de entrega e registro separados; temporários em `/tmp/opencode`; branch `melhorias-jociclelio`; nunca `git add -A`.

## Contexto
- `eval/budgets.py`, `eval/runner.py`, `eval/adapters.py` — alvos (entrega da task 003); `eduagent/` — leitura apenas para mapear as chaves reais de config.
- `.agents/tasks/08-mapa-completo-da-testagem/003-runner-condicoes-e-recursos-compartilhados.md` — seção Revisão com os achados A1–A3 completos (evidências e linhas).

## Corretude
- [x] C1 — Orçamentos temporais do ensaio chegam à config efetiva do SUT via adapter (com teste provando o caminho) OU estão declarados como knobs pendentes explícitos por execução com a transparência das ablações; nenhuma afirmação de "implementado" sem lastro; `eduagent/` intocado.
- [x] C2 — `sandbox_timezone` do runner removido ou repassado com teste; RNG de shuffle consumido ou removido/documentado; determinismo dos testes preservado.
- [x] C3 — `uv run pytest tests/eval/ -q` verde; suíte raiz com apenas as falhas pré-existentes (± flacidez conhecida); commits entrega/registro separados; nada apresentado como resultado medido.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade informada pelo runtime)
- Base: d8d539a (branch `melhorias-jociclelio`; entrega da 003 `a51da05` preservada)
- Entrega: 187b578
- Arquivos da entrega: `eval/budgets.py` (A1: `to_config()` reescrito emitindo SOMENTE chaves com consumidor real em `eduagent/` — `max_llm_calls/max_tool_calls/max_graph_steps/max_repairs_total/active_deadline_s` + `tutor.llm_timeout_s`; novo `PENDING_CONFIG_KNOBS` com `solver_budget_s/window/max_output_tokens/tool_reserve/margin/max_repair_artifact`), `eval/runner.py` (A1: `_condition_with_budgets` injeta `Budgets.to_config()` nos `config_overrides` da condição — teto comum com precedência sobre overrides — usada em `_run_arm` e `_base_snapshot`; bloco `orcamentos_no_sut` no resource doc com knobs injetados/pendentes/nota; docstrings do módulo e da classe corrigidas; A2: parâmetro `sandbox_timezone` removido do Runner; A3: `counterbalanced_order` consome o RNG derivado de `sha256("shuffle:<seed>")`), `tests/eval/test_task08_003_runner_condicoes_e_recursos.py` (7 testes novos na classe `TestOrcamentosNoSutRevisao0031` + `_AdapterEspy` que prova o consumo END-TO-END no SUT real).
- Evidências:
  - **Mapeamento das chaves REAIS do SUT (leitura de `eduagent/`, NUNCA editado)**:
    - Consumidos do config injetado em `RuntimeContext.open`: `max_llm_calls`, `max_tool_calls`, `max_graph_steps`, `max_repairs_total`, `active_deadline_s` → `LimitsConfig.from_mapping` (`eduagent/graph.py:296-304`, aplicado em `graph.py:736`); `tutor.llm_timeout_s` → `RuntimeContext.open` (`eduagent/runtime.py:172-182`, default 900).
    - SEM consumidor via config injetada (pendências declaradas): `solver_budget_s` — tem consumidor (`SolverSettings.from_mapping`, `eduagent/services/scheduling.py:1256-1267`) mas APENAS via `load_solver_settings()` que lê o ARQUIVO `config/default.yaml` (`scheduling.py:1270-1287`); `EduAgentGraph` aceita `solver_settings` (`graph.py:783`) e `RuntimeContext.open` não o repassa — injetar no dict seria no-op silencioso; `window/max_output_tokens/tool_reserve/margin/max_repair_artifact` — zero ocorrências como chave de config em `eduagent/` (envelope do §5 existe só como metadata do harness; a chave raiz `llm_timeout_s` de `config/default.yaml` também não tem consumidor).
  - **Item 1 (A1)**: injeção preferencial implementada — `Budgets.to_config()` vai na config do `adapter.initialize` via `config_overrides` da condição (sem tocar `eduagent/`); turno ativo (120 s) e geração (90 s) chegam ao SUT; solver (10 s) é pendência declarada (`PENDING_CONFIG_KNOBS` + bloco `orcamentos_no_sut` por execução, mesma transparência das ablações). Teste prova o caminho completo com valores distintos de tudo (111 s/77 s): Runner → condition overrides → adapter.initialize → `RuntimeContext` → `graph._limits_config.active_deadline_s == 111.0` e `graph._tutor._config.llm_timeout_s == 77.0` (consumo REAL no SUT, não metadata); teto comum verificado entre MA_FULL/SA_EQUIVALENT; default do runner injeta 120/90 do mapa §5; `solver_budget_s` ausente da config e presente em `knobs_pendentes` do resource. Docstring "implementado" do runner agora tem lastro para o que chega ao SUT e declara o que fica pendente.
  - **Item 2 (A2)**: parâmetro `sandbox_timezone` removido do `Runner.__init__` (a timezone é parâmetro funcional do adapter, revisão 001-1 A4); teste prova `TypeError` ao passá-lo ao Runner.
  - **Item 3 (A3)**: `counterbalanced_order` agora consome o RNG derivado `sha256("shuffle:<seed>")[:16]` (mesmo esquema de `separated_rngs`); teste prova equivalência com a derivação documentada, determinismo por seed, variação entre seeds (0 ≠ 7) e permutação preservada. Ordem sob mesma seed mudou em relação à prática antiga (`random.Random(seed)` direto) — determinismo por seed fixa mantido; testes pré-existentes de counterbalancing (determinismo/permutação) passam sem ajuste.
  - `uv run pytest tests/eval/` → 125 passed (118 pré-existentes + 7 novos), integral verde.
  - `uv run pytest tests/` → 759 passed, 7 failed — exatamente o piso pré-existente: 6 falhas Docling/chunking (3× task006a, 2× task007 chunking, 1× task017 G5) + `test_rlimit_applied_to_subprocess` (flacidez conhecida da task 006, passa isolada: re-execução individual → 1 passed). Nenhuma regressão nova.
  - `eduagent/` e `manifest.json` intocados (`git status` limpo fora dos 3 arquivos da entrega); submódulo, `ui/`, `schemas/`, `fase3/`, `fase4/` intocados; nada apresentado como resultado medido; orçamentos continuam rotulados ENSAIO a congelar após o piloto (`ensaio_a_congelar_apos_piloto=true` preservado no resource).
  - Não executado: campanha/piloto (fora do escopo).

## Notas

### Dificuldade esperada
4/10 — Mapear as chaves reais de config do SUT (leitura de `eduagent/`) exige cuidado para não inventar knob inexistente; o padrão `pending_knobs` já existe e é o fallback seguro.

### Dificuldade sentida
5/10 — A correção em si foi direta, mas dois pontos exigiram cuidado: (1) o mapeamento de chaves revelou surpresas além do previsto pela revisão — além de `solver_budget_s` ser file-based (não alcançável pelo config injetado), a chave raiz `llm_timeout_s` de `config/default.yaml` NÃO tem consumidor (só `tutor.llm_timeout_s`), e o envelope `window/max_output_tokens/tool_reserve/margin/max_repair_artifact` do antigo `to_config()` também não tinha consumidor nenhum; emitir essas chaves seria no-op silencioso, então `to_config()` foi enxugado para só chaves reais com pendências explícitas em `PENDING_CONFIG_KNOBS`. (2) O teste do caminho A1 precisava provar consumo no SUT REAL (não só presença no dict): o `_AdapterEspy` captura `graph._limits_config` e `graph._tutor._config` no momento do `initialize`, com valores de ensaio distintos de todos os defaults (111/77) para eliminar coincidência. Toque mínimo preservado: nenhuma mudança de comportamento fora dos três achados; suítes e rótulos ENSAIO intactos.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `187b578`; registro revisado `e924457` (base `d8d539a`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs).
- Nota final: 9/10 — três itens corrigidos com lastro verificado independentemente (mapeamento de chaves 100% confirmado em `eduagent/`, nenhuma chave inventada; caminho A1 provado END-TO-END no SUT real com 111s/77s; suítes reproduzidas); desconto por 2 achados cosméticos/latentes
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A1-baixo resource doc lista chave aninhada só como "tutor" (`sorted(dict)` de topo) — impreciso para auditoria automática, cosmético; A2-baixo merge shallow do `RuntimeContext.open` (`eduagent/runtime.py:138-139`) descartaria chaves futuras de `tutor:` — fragilidade latente, comentário/deep-merge pode ficar para task futura. GPT-6 Luna (aprovada, 9/10): sem achados; C1–C3 verificadas, flacidez confirmada isolada. Divergência essencial: nenhuma; ambos recomendam fechar.
- Decisão: fechar — família 003 resolvida por subtasks (003 preservada com nota 8/10 e decisão corrigir como histórico); achados cosméticos anotados como opcionais
- Reversão: não se aplica
- Próximo passo: família 003 fechada; task 004 liberada

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
