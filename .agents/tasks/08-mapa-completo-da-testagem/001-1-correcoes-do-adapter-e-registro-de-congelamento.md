# Task 001-1: Correções do adapter (knobs/restart/snapshot/timezone/ICS) e registro de congelamento G2

Estado: pendente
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
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
3/10 — Correções delimitadas com achados já evidenciados (arquivo:linha); único ponto sensível é o diff mínimo no `manifest.json` sem tocar outras seções.

### Dificuldade sentida
_/10 — <Justificativa do executor, na mesma escala.>

### Revisão
- Orquestrador: —
- Alvo: —
- Avaliações: <modelo A: _/10; modelo B: _/10>
- Nota final: _/10
- Parecer: —
- Decisão: —
- Reversão: —
- Próximo passo: —

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
