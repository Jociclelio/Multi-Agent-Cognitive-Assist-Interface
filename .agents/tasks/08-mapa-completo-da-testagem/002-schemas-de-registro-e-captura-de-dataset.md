# Task 002: Schemas de registro e captura de dataset

Estado: aguardando revisão
Depende de: 001
Origem: nenhuma

## Prompt
Implementar os schemas JSON estritos do mapa §3 — `CaseRecord`, `GoldRecord`, `RunRecord`, `MetricRecord`, `AnnotationRecord` — e a captura do dataset conforme metas e targets do mapa §4 e §12.1 (famílias documentais, queries, trajetórias, agendas), incluindo: auditor de parentesco/duplicatas; splits que nunca repartem parentes; clusters = componentes de parentesco; e o fluxo de anotação com dois especialistas + adjudicação (formato dos registros alinhado ao protocolo da etapa 6, task 003 do plano 06). Validação dos schemas com fixtures positivas e negativas (documento inválido rejeitado com erro claro). A captura usa os conjuntos preparados no plano 06 (ou reconstrói equivalentes se o split ainda não estiver materializado em formato consumível — registrar o que foi usado).

Restrições: mapa §3/§4/§12.1 como fonte; schemas estritos (sem campos soltos); nada apresentado como resultado medido; dados autorizados não commitados sem permissão (registrar referências de acesso); suíte raiz passando; commits entrega/registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — §3 (schemas e regra "falha de harness ≠ falha SUT, sem substituição silenciosa"), §4 (dataset), §12.1 (metas/targets e custo humano).
- `.agents/tasks/06-protocolo-de-avaliacao/002-montar-corpus-e-conjuntos-por-split.md` e `003-anotacao-ouro-e-congelamento.md` — conjuntos e anotação produzidos na etapa 6 (insumo/contrato de formato).
- `eval/adapters.py` e estrutura da task 001 — onde a captura se apoia.

## Corretude
- [x] C1 — Cinco schemas implementados e validados com fixtures positivas e negativas; registros rejeitam campos inválidos com erro claro.
- [x] C2 — Captura do dataset conforme §4/§12.1 com auditor de parentesco/duplicatas, splits sem repartir parentes e clusters = componentes de parentesco, com relatório de contagens versus metas e desvios justificados.
- [x] C3 — Formato de anotação compatível com o protocolo da etapa 6 (dois especialistas + adjudicação); suíte raiz passando; nenhum dado não-autorizado commitado.

## Execução
- Modelo: GLM-5.3-Flash (provedor `sd2`, via `~/sd2-llm.sh`) — identidade informada pelo runtime.
- Base: 463c431ae0138ec83c831cbadbed32e09c0589b6 (árvore limpa exceto não-rastreados do usuário)
- Entrega: 9a1c6a6cd39a7832fa93298bd04e548bf598ba09
- Arquivos da entrega: `eval/schemas/` (`__init__.py` + 5 schemas JSON: `case-record`, `gold-record`, `run-record`, `metric-record`, `annotation-record`), `eval/fixtures/records/` (README + 5 positivas + 10 negativas), `eval/audit.py` (auditor de parentesco/duplicatas), `eval/capture.py` (captura + relatório), `eval/datasets/captura/manifesto-captura.json` e `relatorio-captura.md` (gerados), `eval/annotation/agreement.py` e `eval/annotation/adjudication.py` (implementação de formato), `eval/registry.py` (`validate_record`, `classify_run`), `eval/cli.py` (`validate` estendido), `eval/datasets/README.md` (índice), `tests/eval/test_task08_002_schemas_e_captura.py` (44 testes)
- Evidências: ver seção Evidências de verificação abaixo.

### Evidências de verificação

- **C1 (schemas estritos):** 5 schemas draft 2020-12 com `additionalProperties: false`; 5 fixtures positivas passam e 10 negativas são rejeitadas com erro claro (caminho JSON + causa) — `eval.schemas.validate_record_fixtures()` retorna `[]`; regras semânticas do §3.4 cobertas (`value=null` exige `missing_reason`; `denominator=0` proíbe valor — nunca zero automático; `infinite=true` exige `value=null`, nunca JSON Infinity; exatamente um de `output_id`/`failure_id`; spans `start<=end`; arrays vazios rejeitados no ouro; `temporal_ledger` distingue dia/datetime); `run-record` tem enum de condições idêntico a `eval/adapters.CONDITIONS` (testado); `python -m eval.cli validate` exit 0.
- **C2 (captura/auditor):** captura reutiliza os conjuntos consumíveis do plano 06 sem reconstrução (fontes registradas com SHA-256 no manifesto): 19 famílias (dev 6 / val 3 / test 10; redes 9, ans 10), agenda 100 pequenas (40/20/40 exato por família inteira) + 6 bordas (2/2/2), corpus restrito apenas por hashes/referências (19 materiais; campo de conteúdo/fonte/referência-de-acesso por material ausente da captura, testado); auditoria `passed` sobre 135 nós com 35 clusters = componentes de parentesco (union-find), 0 duplicatas de hash, 0 violações de split; detecção de duplicata, de parente repartido entre splits e de vazamento de ouro no corpus provada em testes com grafos sintéticos; metas rotuladas como alvos de planejamento com desvios justificados (D4 com emenda E1) e ausências (consultas, tentativas, trajetórias, agenda realista, F01–F24) declaradas como ausências.
- **C3 (anotação/harness):** `agreement.py` emparelha `AnnotationRecord` por `(blind_artifact_id, dimension, criterion)` com concordantes/discordantes/ausentes e kappa (negativo possível, `==1.0` por convenção em acordo pleno); `adjudication.py` exige exatamente um julgamento do adjudicador por discordância/ausência (`nao_resolvidas` nunca silenciadas), rejeita re-julgamento de acordos e emite `adjudicacao_ref` content-addressed para `GoldRecord.adjudication_ref`; o mapeamento blind→run permanece fora dos registros (campo `blind_artifact_id` + mapa oculto); regra "falha de harness ≠ falha SUT" codificada em `eval.registry.classify_run` (run com `harness_error` fica no relatório como `harness_error`, sem substituição silenciosa).
- **Suíte:** `uv run pytest tests/` → 716 passed com as 6 falhas pré-existentes do piso (Docling/chunking: 006×3, 007×2, 017×1 — não corrigidas); `tests/eval/` → 81 passed (44 novos + 37 da task 001). Nota: `test_task006...test_rlimit_applied_to_subprocess` mostrou-se instável sob carga integral da suíte (falhou em 1 de 3 execuções integrais e passa isolado) — flacidez pré-existente de ambiente, módulo não tocado por esta entrega. `python3 fase2/scripts/verificar_documentos.py` → passed. Isolamento: `git diff` restrito a `eval/` e `tests/eval/`; `eduagent/`, `manifest.json`, submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; não-rastreados do usuário não commitados.
- **Observação de sessão:** durante a execução, edições alheias em andamento apareceram em `.agents/plans/07-.../plan.md` e `.agents/tasks/07-.../002-...md` (revisão da task 07-002 pelo master); não foram tocadas nem commitadas.

## Notas

### Dificuldade esperada
6/10 — Schemas estritos com auditoria de parentesco correta (grafo de componentes); o risco é split com vazamento silencioso.

### Dificuldade sentida
5/10 — A mecânica era clara (schemas, auditor, captura), e as armadilhas foram as previstas: a tentação de inventar sub-estruturas de campo para o `GoldRecord` foi contida listando campo a campo o §3.2 com `additionalProperties: false`; a regra de "ausência ≠ array vazio" exigiu `minItems` em todo array do ouro; e a calibragem do auditor (o que é duplicata determinística por hash versus candidato de similaridade que exige revisão humana sem limiar universal) demandou cuidado para não criar gate inventado. A captura foi facilitada por o plano 06 já ter entregado os conjuntos em formato consumível — nenhum conjunto precisou ser reconstruído; o trabalho real foi registrar honestamente as ausências (consultas/tentativas/trajetórias/falhas em zero) com as justificativas herdadas da D4+E1. Risco de vazamento silencioso mitigado com teste dedicado de violação de split por componente.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `9a1c6a6` (33 arquivos, +4101); registro revisado `3675860` (base `463c431`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10 (aprovada); GPT-6 Luna (openai): 7/10 (requer correções) — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs).
- Nota final: 8/10 — schemas genuinamente estritos com regras semânticas do §3.4 testadas, auditor union-find correto nos casos cobertos, captura reutilizou o plano 06 com fontes registradas, ausências declaradas como ausências; desconto pelos achados no auditor/schemas abaixo
- Parecer: divergência de impacto resolvida pelo master: GLM-5.3-Flash classificou `derived_from` pendente como baixo (manifesto JÁ registra as 6 arestas `derived_from_sem_no` com nota "revisar registro" — não é omissão silenciosa; casos de borda são intencionalmente independentes) e a 7ª falha da suíte como a flacidez `test_rlimit_applied_to_subprocess` declarada pelo executor (reproduzida sob carga, passa isolada; 715+7=722 consistente) — GPT-6 Luna (A2) não atribuiu as falhas à entrega. Achados que motivam a correção: glm-G1 (baixo→incluir) `metric-record.schema.json:56` promete verificação de `missing_reason` para `eligible=false` que `_semantic_checks` não implementa (probe confirmou aceitação sem razão); glm-G2/luna-A1 (baixo/alto) `capture.py:243` gera `derived_from` pendente para os 6 itens de borda (ruído) e `audit.py:86-99` não conecta nem sinaliza aresta com pai ausente no union-find, sem cobertura de teste. Luna também validou C1 (81 passed), determinismo de clusters e adjudicação obrigatória.
- Decisão: corrigir — subtask 002-1 delimitada: (1) captura só emite `derived_from` quando o pai existe no grafo; (2) auditor trata aresta residual com pai ausente como violação registrada (com teste); (3) `_semantic_checks` passa a exigir `missing_reason` quando `eligible=false` (fixture negativa). A2 da luna (relato de suíte) resolvida pela reprodução do glm: flacidez de ambiente já registrada, sem mudança de registro necessária.
- Reversão: não se aplica — entrega preservada
- Próximo passo: executar 002-1; task 003 liberada após resolução da família 002
- Acompanhamento da família: **resolvida por subtasks** — 002-1 fechada (glm 9/10 + luna 9/10, entrega `95a22b1`, registro `09d4b6a`); nota original desta task (8/10) e decisão (corrigir) preservadas como histórico; melhoria de rigor A1 (assert `or`→`and`) anotada como opcional

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
