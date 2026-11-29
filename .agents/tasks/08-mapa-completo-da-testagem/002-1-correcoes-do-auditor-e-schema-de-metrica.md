# Task 002-1: Correções do auditor de parentesco e do schema de métrica

Estado: pendente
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
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
3/10 — Três correções pontuais com achados evidenciados (arquivo:linha) e padrões de teste já existentes na entrega.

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
