# Task 002-1: Correções do auditor de parentesco e do schema de métrica

Estado: aguardando revisão
Depende de: 002 (entrega `9a1c6a6` preservada)
Origem: `.agents/tasks/08-mapa-completo-da-testagem/002-schemas-de-registro-e-captura-de-dataset.md` — correção (revisão: glm 9/10 + luna 7/10, decisão corrigir, registro `4a90ef4`)

## Prompt
Corrigir a entrega da task 002 preservando-a, em três pontos delimitados dos achados de revisão:

1. **`derived_from` só com pai existente** (`eval/capture.py` ~linha 243): `parent = inst.get("familia_parametros") or inst["item_id"]` faz os 6 itens de borda da agenda (sem `familia_parametros`) gerarem `derived_from=("agenda-parametros:<próprio-id>",)` — aresta pendente que polui a auditoria. Corrigir: emitir `derived_from` SOMENTE quando `familia_parametros` existir de fato; os itens de borda intencionalmente independentes ficam sem aresta (clusters separados, como já deveriam). Regenerar o manifesto/relatório de captura afetado (`eval/datasets/captura/manifesto-captura.json`) sem mais as 6 arestas `derived_from_sem_no` (ou com a marcação explícita nova do item 2, se aplicável ao caso).
2. **Auditor rejeita aresta com pai ausente** (`eval/audit.py` ~86-99): hoje uma aresta `derived_from` cujo pai não está no grafo é registrada como informativa mas não entra no union-find nem falha a auditoria. Regra nova: qualquer aresta residual `derived_from` com pai ausente é VIOLAÇÃO registrada (resultado da auditoria ≠ `passed`, campo/contador próprio, mensagem clara apontando os IDs). Adicionar teste cobrindo o caso (grafo sintético com aresta pendente → auditoria falha; sem aresta pendente → passa).
3. **`missing_reason` obrigatório quando `eligible=false`** (`eval/schemas/__init__.py` `_semantic_checks` ~83-110 e `eval/schemas/metric-record.schema.json:56`): a descrição do campo promete a verificação, mas `{"eligible": false, "value": 0.83, ...}` sem `missing_reason` é aceito (probe da revisão). Implementar a verificação semântica (rejeitar `eligible=false` sem `missing_reason`) e adicionar fixture negativa correspondente.

Restrições: preservar a entrega `9a1c6a6` (não reverter nada); `eduagent/` e `manifest.json` INTOCADOS; submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; nada apresentado como resultado medido; suíte raiz `uv run pytest tests/` deve terminar com no máximo as 6 falhas pré-existentes (Docling/chunking, cf263c5) — a flacidez conhecida `test_rlimit_applied_to_subprocess` (task006, passa isolada) não conta como regressão se for a única extra sob carga; `uv run pytest tests/eval/ -q` integral verde; commits de entrega e registro separados; temporários em `/tmp/opencode`; branch `melhorias-jociclelio`; nunca `git add -A`.

## Contexto
- `eval/capture.py`, `eval/audit.py`, `eval/schemas/__init__.py`, `eval/schemas/metric-record.schema.json`, `eval/datasets/captura/manifesto-captura.json` — alvos (entrega da task 002).
- `.agents/tasks/08-mapa-completo-da-testagem/002-schemas-de-registro-e-captura-de-dataset.md` — seção Revisão com os achados completos e evidências (probes da revisão).

## Corretude
- [ ] C1 — Captura não emite `derived_from` sem pai existente; manifesto de captura regenerado sem as arestas pendentes antigas (ou com violação explícita nova); auditor marca aresta residual com pai ausente como violação (resultado ≠ passed) com teste de cobertura.
- [ ] C2 — `eligible=false` sem `missing_reason` é rejeitado com erro claro; fixture negativa nova passa na suíte; descrição do schema e implementação coerentes.
- [ ] C3 — `uv run pytest tests/eval/ -q` verde; suíte raiz com apenas as falhas pré-existentes (± flacidez conhecida); `eduagent/` e `manifest.json` intocados; commits entrega/registro separados.

## Execução
- Modelo: GLM-5.3-Flash (provedor `sd2`, via `~/sd2-llm.sh`) — identidade informada pelo runtime.
- Base: 7ccc2f7 (árvore limpa exceto não-rastreados do usuário)
- Entrega: 95a22b1 (preserva a entrega `9a1c6a6` da task 002 — correção pontual, sem reescrita)
- Arquivos da entrega: `eval/capture.py`, `eval/audit.py`, `eval/schemas/__init__.py`, `eval/fixtures/records/negativos/metric-negativo-eligible-falso-sem-razao.json` (nova), `eval/datasets/captura/manifesto-captura.json` e `eval/datasets/captura/relatorio-captura.md` (regenerados), `tests/eval/test_task08_002_schemas_e_captura.py` (+4 testes)
- Evidências:
  - **Item 1 (derived_from só com pai existente):** `capture.py` emite `derived_from=("agenda-parametros:<fam>",)` somente quando `familia_parametros` existe; os 6 casos de borda (sem `familia_parametros`) ficam sem aresta. Manifesto regenerado de forma determinística (`write_capture()`): diff limitado à remoção das 6 arestas `derived_from_sem_no` e ao campo novo `arestas_com_pai_ausente: []` (+1 linha em `relatorio-captura.md`); auditoria segue `passed`, 135 itens, 35 clusters, e os 6 itens de borda permanecem clusters próprios (asserto em teste).
  - **Item 2 (auditor rejeita aresta com pai ausente):** `audit.py` registra `arestas_com_pai_ausente` (mensagem apontando os IDs `de`/`pai_ausente`) e qualquer aresta residual `derived_from_sem_no` força `resultado != passed`. Testes novos: grafo sintético com aresta pendente → `failed` com IDs na mensagem; pai presente → `passed` sem arestas pendentes; captura sem nenhuma aresta `derived_from_sem_no`.
  - **Item 3 (eligible=false exige missing_reason):** `_semantic_checks` rejeita `{"eligible": false, "value": 0.83, ...}` sem `missing_reason` (replica do probe da revisão) com erro claro; fixture negativa `metric-negativo-eligible-falso-sem-razao.json` + teste (rejeição sem razão, aceite com razão); descrição do `metric-record.schema.json` já prometia a regra e agora está coerente com a implementação (schema JSON não alterado).
  - **Suítes:** `uv run pytest tests/eval/ -q` → 85 passed (81 + 4 novos); `uv run pytest tests/ -q` → 719 passed, 7 failed = 6 pré-existentes do piso (Docling/chunking: 006×3, 007×2, 017×1) + `test_rlimit_applied_to_subprocess` (flacidez conhecida: falhou sob carga integral e **passa isolada** — confirmado com execução isolada verde, 1 passed em 0.20s); sem regressão.
  - **Isolamento:** `git diff` restrito a `eval/` e `tests/eval/`; `eduagent/`, `manifest.json`, submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; não-rastreados do usuário não commitados.

## Notas

### Dificuldade esperada
3/10 — Três correções pontuais com achados evidenciados (arquivo:linha) e padrões de teste já existentes na entrega.

### Dificuldade sentida
2/10 — As três correções foram pontuais e os achados vieram com arquivo:linha e probe reproduzível, como previsto (esperada 3/10). Único atrito: o primeiro teste do item 2 falhou porque a mensagem de violação era genérica sem citar os IDs — o requisito "mensagem clara apontando os IDs" exigiu interpolar `de`/`pai_ausente` na `regra` do registro. A regeneração do manifesto foi trivialmente determinística (inputs commitados, `write_capture()` idempotente) e o relatório Markdown só mudou na linha nova do contador de arestas com pai ausente.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `95a22b1`; registro revisado `09d4b6a` (base `7ccc2f7`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs).
- Nota final: 9/10 — três itens verificados independentemente com evidências diretas (regeneração do manifesto reproduzida e idêntica, probe do schema reproduzido, suítes nos valores esperados, isolamento confirmado); desconto por A1 (rigor de teste)
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A1 (baixo) `tests/eval/test_task08_002_schemas_e_captura.py:264` assera a mensagem com disjunção `or` onde `and` seria rigoroso — implementação em `eval/audit.py:235-238` interpola ambos os IDs (verificado por leitura), `de`/`pai_ausente` também asseridos; defeito só de rigor do teste, não bloqueia. GPT-6 Luna (aprovada, 9/10): sem achados; flacidez `test_rlimit_applied_to_subprocess` confirmada passando isolada. Divergência essencial: nenhuma; ambos recomendam fechar.
- Decisão: fechar — família 002 resolvida por subtasks (002 preservada com nota 8/10 e decisão corrigir como histórico); A1 anotado como melhoria de rigor opcional
- Reversão: não se aplica
- Próximo passo: família 002 fechada; task 003 liberada

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
