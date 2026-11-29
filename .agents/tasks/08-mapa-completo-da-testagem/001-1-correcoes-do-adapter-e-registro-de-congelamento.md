# Task 001-1: Correções do adapter (knobs/restart/snapshot/timezone/ICS) e registro de congelamento G2

Estado: aguardando revisão
Depende de: 001 (entrega `264ad7e` preservada)
Origem: `.agents/tasks/08-mapa-completo-da-testagem/001-estrutura-do-pacote-eval-e-sutadapter.md` — correção (revisão: glm 8/10 + luna 8/10, decisão corrigir, registro `051ff9d`)

## Prompt
Corrigir a entrega da task 001 preservando-a, em cinco pontos delimitados dos achados de revisão:

1. **A1 — reclassificar `MA_NO_LONG_MEMORY`** (`eval/adapters.py` ~linhas 239-243): o knob `memory_tokens` não tem consumidor no SUT (`grep -rn "memory_tokens" eduagent/` vazio; `RuntimeContext.open` faz merge sem validar chaves) e é no-op silencioso. Mover `memory_tokens` para `pending_knobs` da condição (ou mapear para o mecanismo real do SUT se existir sob outro nome, documentando o mapeamento com evidência); corrigir a alegação correspondente no registro da task 001 (campo "knobs aplicados"); ajustar o teste `test_ablacao_de_memoria_usa_knob_existente` para refletir a classificação correta (pending, não aplicado).
2. **A2 — re-injeção de backend em `restart`/snapshot** (`eval/adapters.py` ~813-822 `_swap_runtime` e ~731-738 `_open_handle`): guardar `backend_factory`/`embedder`/`extractor` no `Handle` e re-injetar ao reabrir o `RuntimeContext`; adicionar teste de invocação pós-restart (invoke → restart → invoke funcional).
3. **A3 — convenção captura↔carga de snapshot**: unificar onde `capture_snapshot` grava e onde `load_snapshot` por ref procura (mesma convenção, documentada em docstring); adicionar teste exercitando capture → load por ref num sandbox novo.
4. **A4 — timezone do sandbox como parâmetro**: remover o `"timezone": "UTC"` fixo de `initialize` (~linha 503) e torná-lo parâmetro/valor herdado da condição ou do manifest do harness, default explícito documentado como pendente de decisão (timezone do SUT permanece `null` — questão aberta deliberada, não decidir aqui).
5. **A5 — pré-check textual do smoke ICS** (`eval/oracles/ical.py` ~110-114): remover o pré-check `"\nDTSTART:"` (casa com VTIMEZONE, não com o VEVENT) ou escopá-lo ao bloco VEVENT; o check do parser já valida o VEVENT independentemente.
6. **R1 — registro de congelamento G2**: DECISÃO DO MASTER (registrada na Revisão da task 001): a regeneração do `uv.lock` foi explicitamente autorizada pelo usuário (única exceção de lock, task 001 do plano 08); a honestidade do registro exige atualização mínima do `manifest.json`, campo `congelamento.lock`: novo `uv_lock_sha256` = `6d3fb10d157ba86f84aa09dac9478e59eeceea7b54ce13ba79b44fc850e8a945`, mantendo `alterado_na_017: false` (fato histórico da task 017) e acrescentando campo novo documentando a regeneração autorizada (ex.: `"regenerado": "plano 08, task 001 — dependências de avaliação no grupo dev, autorização explícita do usuário; zero mudanças em dependências de runtime"`). Atualizar a constante `EXPECTED_UV_LOCK_SHA256` em `tests/test_task017_congelamento.py` para o mesmo hash. `eduagent/` permanece intocado; nenhuma outra seção do `manifest.json` é tocada.

Restrições: preservar a entrega `264ad7e` (não reverter nada da estrutura/interface); `eduagent/` INTOCADO; submódulo, `ui/`, `schemas/`, `fase3/`, `fase4/` intocados; nada apresentado como resultado medido; suíte raiz `uv run pytest tests/` deve terminar SEM nenhuma falha nova além das 6 pré-existentes (Docling/chunking, cf263c5) — após o item 6, o gate G2 volta a passar e o total esperado é 6 failed; commits de entrega e registro separados; temporários em `/tmp/opencode`; branch `melhorias-jociclelio`; nunca `git add -A`.

## Contexto
- `eval/adapters.py`, `eval/oracles/ical.py` — alvos dos itens 1–5 (entrega da task 001).
- `manifest.json` (campo `congelamento.lock`) e `tests/test_task017_congelamento.py` (constante `EXPECTED_UV_LOCK_SHA256`) — alvos do item 6, com a decisão do master registrada na Revisão da task 001 (commit `051ff9d`).
- `.agents/tasks/08-mapa-completo-da-testagem/001-estrutura-do-pacote-eval-e-sutadapter.md` — seção Revisão com os achados A1–A5/R1 completos (evidências e linhas).

## Corretude
- [ ] C1 — `MA_NO_LONG_MEMORY` classificada com `memory_tokens` em `pending_knobs` (ou mapeamento real documentado com evidência); registro e teste coerentes; restart re-injeta backend e invoke pós-restart passa em teste; capture→load por ref funciona em teste; timezone do sandbox é parâmetro com default documentado como pendente; pré-check DTSTART corrigido/removido.
- [ ] C2 — Gate G2 passa de novo: `uv run pytest tests/test_task017_congelamento.py::test_g2_uv_lock_e_timezone_null -q` verde; `manifest.json` com hash novo e nota de regeneração autorizada; `alterado_na_017` e timezone null preservados; nenhuma outra seção do manifest alterada (diff mínimo).
- [ ] C3 — Suíte raiz `uv run pytest tests/` = somente as 6 falhas pré-existentes (nada novo falha); `uv run pytest tests/eval/ -q` integral verde; `eduagent/` intocado; commits entrega/registro separados.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade informada pelo runtime)
- Base: a89a401 (branch `melhorias-jociclelio`; entrega da 001 `264ad7e` preservada)
- Entrega: 55fe454
- Arquivos da entrega: `eval/adapters.py` (A1: `MA_NO_LONG_MEMORY` com `memory_tokens` em `pending_knobs`; A2: `Handle` guarda `backend`/`embedder`/`extractor` e `restart`/`_open_handle`/`_swap_runtime` re-injetam; A3: convenção única captura↔carga — tar em `<sandbox>/../snapshots/<digest>.tar.gz`, `load_snapshot` por ref procura na mesma convenção com fallback ao lado do sandbox; A4: `sandbox_timezone` como parâmetro do adapter, default `None` → `explicit_null` no SUT, `_ensure_user` sem UTC pré-decidido); `eval/oracles/ical.py` (A5: pré-check textual de DTSTART escopado ao bloco VEVENT com regex que aceita parâmetros — antes casava com o DTSTART do VTIMEZONE); `manifest.json` (R1: diff mínimo em `congelamento.lock` — hash novo `6d3fb10d…`, `alterado_na_017: false` preservado, campo novo `regenerado` com a autorização); `tests/test_task017_congelamento.py` (R1: `EXPECTED_UV_LOCK_SHA256` atualizada com nota da autorização); `tests/eval/test_task08_001_estrutura_e_adapter.py` (A1: teste reclassificado para knob pendente; A2: novo teste invoke→restart→invoke funcional; A3: novo teste capture→load por ref em sandbox novo); `.agents/tasks/08-mapa-completo-da-testagem/001-estrutura-do-pacote-eval-e-sutadapter.md` (A1: correção da alegação "knobs aplicados" no registro da 001, conforme item 1 da subtask).
- Evidências:
  - Corretude C1 (itens 1–5): A1 evidenciado — `grep -rn "memory_tokens" eduagent/` vazio (sem mecanismo real sob outro nome em `eduagent/config.py`/`runtime.py`); condição movida para `pending_knobs` com descrição documentando a evidência; teste `test_ablacao_de_memoria_knob_pendente` assera `overrides()=={}` e `pending_knobs==("memory_tokens",)`. A2: `test_invoke_funcional_apos_restart` (invoke → restart → invoke com mesmo status/erros; `restarted.backend is not None`) — obs.: o SUT responde "olá" com `waiting` (aguardando estudante), não `completed`; o teste compara equivalência pré/pós-restart em vez de status absoluto. A3: `test_capture_e_load_por_ref_em_sandbox_novo` — capture (default = convenção) → initialize de sandbox novo sujo → load por ref devolve o digest e `inspect_domain` do sandbox restaurado iguala o digest pré-capture. A4: `config["timezone"] = self._sandbox_timezone` (default `None` → caminho `explicit_null` do `RuntimeContext.open`, mesma pendência deliberada do manifest §3; sem auto-detect no sandbox); `_ensure_user` repassa a timezone do handle (mesmo comportamento da API do SUT, que cria usuário sem timezone). A5: pré-check escopado ao VEVENT via `re.search(r"(?m)^\s*{prop}\s*[;:]", vevent)` — DTSTART do VEVENT (`DTSTART;TZID=...`) reconhecido; o do VTIMEZONE (`DTSTART:19700101T000000`) não contamina mais o resultado.
  - Corretude C2 (gate G2): `uv run pytest tests/test_task017_congelamento.py::test_g2_uv_lock_e_timezone_null -q` = 1 passed; `sha256sum uv.lock` = `6d3fb10d157ba86f84aa09dac9478e59eeceea7b54ce13ba79b44fc850e8a945` (confere com manifest e constante); diff do `manifest.json` limitado ao bloco `congelamento.lock` (hash + campo `regenerado`; `alterado_na_017`, `nota`, timezone null e demais seções intocadas).
  - Corretude C3 (suítes): `uv run pytest tests/` = **6 failed, 672 passed** (41,37 s) — as 6 falhas pré-existentes (Docling/chunking, cf263c5: 3× task006, 2× task007, 1× G5 task017), nenhuma nova; G2 passou a contar entre os passed. `uv run pytest tests/eval/ -q` = **37 passed** (35 da entrega 001 + 2 novos da correção). `eduagent/`, submódulo, `ui/`, `schemas/`, `fase3/`, `fase4/` intocados (git status sem alterações neles).
  - Pendências herdadas: knobs pendentes (MA_NO_COMPACTION/MA_ALL_SKILLS/MA_REDUCED_SKILL + agora memory_tokens) seguem para validação semântica na task 003; runner/subcomandos/oráculos continuam esqueletos das tasks 003/004/005/007/008/011. Nota: outras sessões deixaram modificações não commitadas em `.agents/plans/07-…/plan.md` e `.agents/tasks/07-…/001-…md` (revisão do plano 07 pelo master) — não tocadas e não commitadas nesta task.

## Notas

### Dificuldade esperada
3/10 — Correções delimitadas com achados já evidenciados (arquivo:linha); único ponto sensível é o diff mínimo no `manifest.json` sem tocar outras seções.

### Dificuldade sentida
3/10 — Correções bem delimitadas pelos achados com evidência (arquivo:linha), conforme previsto. Únicos atritos: (1) o teste novo de restart assumiu `completed` e descobriu em execução que o SUT responde "olá" com `waiting` — reescrito como equivalência pré/pós-restart, que é a propriedade que importa; (2) o diff mínimo no `manifest.json` exigiu cuidado para não tocar seção alguma além de `congelamento.lock`; (3) apareceram modificações alheias não commitadas de outra sessão (plano 07) no worktree — contornadas com paths explícitos no `git add`, sem interferir.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `55fe454`; registro revisado `2b97475` (base `a89a401`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs, sem recursos compartilhados em disputa).
- Nota final: 9/10 — os seis itens (A1–A5, R1) verificados independentemente (código, testes, diffs, hashes, suítes); desconto por F1 (defensivo) e pela suíte raiz manter as 6 falhas pré-existentes (não são desta task)
- Parecer: GLM-5.3-Flash (aprovada, 9/10): F1 (baixo, defensivo) `eval/oracles/ical.py:116-119` — `find("END:VEVENT")` sem tratamento de `-1` e regex tolerante a linha dobrada no pré-check diagnóstico; check do parser permanece autoritativo, nenhum resultado corrente afetado; recomendado como melhoria opcional para 003/004. GPT-6 Luna (aprovada, 9/10): sem achados; C1–C3 verificadas. Divergência essencial: nenhuma; ambos recomendam fechar.
- Decisão: fechar — todos os critérios da subtask comprovados; família 001 resolvida por subtasks (001 preservada com nota 8/10 e decisão corrigir como histórico)
- Reversão: não se aplica
- Próximo passo: família 001 fechada; task 002 liberada (F1 anotado como melhoria opcional em 003/004)

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
