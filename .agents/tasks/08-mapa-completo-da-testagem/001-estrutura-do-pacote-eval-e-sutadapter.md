# Task 001: Estrutura do pacote eval/ e SUTAdapter

Estado: pendente
Depende de: nenhuma
Origem: nenhuma

## Prompt
Criar a estrutura do pacote `eval/` conforme mapa §2 (`cli.py`, `runner.py`, `adapters.py`, `oracles/`, `faults/`, `metrics/`, `statistics/`, diretórios de fixtures/manifests/runs) e implementar o `SUTAdapter` obrigatório (mapa §1) para as condições MA, SA e ablações, com `TurnResult`, inspeção autoritativa restrita ao harness e `MockLLM` apenas para lógica determinística. Fixar a stack: Python 3.11+, pytest, Hypothesis, JiWER, pytrec_eval, scikit-learn/SciPy; parser ICS independente candidato `ics.py`, pinado APÓS smoke de conformidade RFC (se a fixture RFC falhar, registrar interoperabilidade inconclusiva, não falha automática — mapa §2). O adapter opera o EduAgent-OS real (`eduagent/`, `uv run`) como SUT; `eval/ensaio_longitudinal.py` e `eval/relatorio-testes-mvp.md` existentes são preservados e não são reescritos. Dependências novas entram no grupo `dev` do `pyproject.toml` com `uv sync` regenerando `uv.lock`.

Restrições: código do sistema `eduagent/` e o manifesto congelado (`manifest.json`) INTOCADOS; `fase2/documentos/08_mapa_completo_da_testagem.md` é a fonte normativa — ler integralmente as seções §1–§2 antes de implementar; thresholds do mapa são propostos, não resultados; nada apresentado como resultado medido; submódulo `docs/playground-llmagenticsystem` não tocado; suíte raiz `uv run pytest tests/` (591) deve continuar passando; commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — fonte normativa autocontida: §1 (interface SUT), §2 (estrutura do pacote, stack, parser ICS).
- `eduagent/` — SUT a adaptar (CLI e API loopback em `eduagent/cli.py`, `eduagent/api.py`).
- `eval/ensaio_longitudinal.py`, `eval/relatorio-testes-mvp.md` — artefatos existentes do ensaio do plano 04 (preservar).
- `pyproject.toml`, `uv.lock` — ambiente uv (deps de avaliação no grupo `dev`).

## Corretude
- [ ] C1 — Estrutura de diretórios/arquivos do `eval/` conforme mapa §2, com `SUTAdapter` implementando a interface do mapa §1 para MA, SA e ablações (mesmo modelo/corpus/memória/tools/envelope no SA), `TurnResult` e `MockLLM` restrito a lógica determinística.
- [ ] C2 — Smoke do parser ICS candidato executado contra fixture RFC com resultado registrado (pinado ou interoperabilidade inconclusiva documentada); stack instalada no grupo `dev` com `uv.lock` regenerado e uv.lock raiz do sistema sem mudança de dependências de runtime.
- [ ] C3 — Suíte raiz `uv run pytest tests/` integral passando (piso 591); artefatos do ensaio do plano 04 preservados; código de `eduagent/` e `manifest.json` intocados.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade informada pelo runtime)
- Base: 7e7e7ba (branch `melhorias-jociclelio`)
- Entrega: 264ad7e
- Arquivos da entrega: `eval/__init__.py`, `eval/adapters.py`, `eval/budgets.py`, `eval/clock.py`, `eval/cli.py`, `eval/registry.py`, `eval/report.py`, `eval/runner.py`; `eval/oracles/` (14 módulos: documents, facts, retrieval, claims, pedagogy, state, memory, schedules, ical, effects, traces, bundle, histories + `__init__`); `eval/faults/` (controller com `FaultPlan`/coverage + barriers, tool_proxy, process, network, attacks); `eval/metrics/` (quality, availability, robustness, cost); `eval/statistics/` (clusters, paired_bootstrap, power, multiplicity); `eval/annotation/` (blind_export, import, agreement, adjudication — preservando README/rubricas da Fase 4); `eval/fixtures/` (7 subdirs + `schedules/rfc5545-smoke.ics`); `eval/manifests/` (5 JSONs esqueleto); `eval/runs/README.md`; `tests/eval/test_task08_001_estrutura_e_adapter.py`; `pyproject.toml` (grupo `dev`); `uv.lock` (regenerado). Artefatos do plano 04 (`ensaio_longitudinal.py`, `relatorio-testes-mvp.md`, `bateria_agenda.py`, `corpus/`, `datasets/`, `RESULTADOS-FASE4.md`, `gerar_figuras_fase4.py`) preservados sem reescrita; `eduagent/` e `manifest.json` intocados.
- Evidências:
  - Corretude C1 (estrutura §2 + SUTAdapter §1): layout integral do mapa §2 criado ao lado dos artefatos do plano 04; `SUTAdapter` ABC com os 10 métodos literais do §1; `EduAgentSUTAdapter` opera o SUT real (`RuntimeContext.open` em sandbox próprio) com `TurnResult` de 7 status (`completed/waiting/abstain/conflict/error/cancelled/unknown_effect`), `artifact_refs`/`source_refs`/`operation_ids`/`usage`/erros; `inspect_domain` materializa o snapshot canônico do domínio (exclusivo do harness, não exposto ao agente); `MockLLM` determinístico com `model_id="mock-llm-harness"` (não comparativo); SA via `SingleAgentRole` sobre o MESMO backend/fluxo (mesmas capabilities/limites, `overrides()=={}`); 6 condições do §5 com knobs aplicados (`memory_tokens=0` para MA_NO_LONG_MEMORY) e knobs sem efeito no MVP declarados em `pending_knobs` (MA_NO_COMPACTION), nunca silenciosos; snapshot capture/load content-addressed (`sha256:<hex>`) por cópia do sandbox (§5: sandbox novo + snapshot idêntico). 35/35 testes novos passam (`uv run pytest tests/eval/`).
  - Corretude C2 (smoke ICS + stack): smoke executado contra fixture RFC 5545 (`eval/fixtures/schedules/rfc5545-smoke.ics`, CRLF/UTF-8/folding) com `ics==0.7.3` — resultado **INCONCLUSIVO registrado, não falha automática**: propriedades centrais interpretadas (UID, DTSTAMP via `created`, DTSTART com TZID America/Sao_Paulo, SUMMARY, DESCRIPTION, CATEGORIES, STATUS, X-, unfolding §3.1); subcomponente **VALARM não preservado** pelo candidato → pinado como `ics>=0.7.3,<0.8` com limitação documentada em `eval/oracles/ical.py`; O14 usará verificador próprio mínimo para alarmes. Stack no grupo `dev`: hypothesis 6.170.24, jiwer 4.0.0, pytrec-eval-terrier 0.5.11, scikit-learn, scipy, ics 0.7.3; `uv sync` regenerou `uv.lock` (+314 linhas, **zero remoções** — dependências de runtime do SUT intocadas); `icalendar` permanece dependência de runtime. CLI: `python -m eval.cli ics-smoke` exit 0 com resultado JSON estruturado; `validate` valida a estrutura §2.
  - Corretude C3 (suíte raiz): `uv run pytest tests/` = **669 passed, 7 failed** (41 s). Os 6 failures pré-existentes (piso 635+6, Docling/chunking, commits cf263c5) permanecem: 3× `test_task006_ingestion.py::Test006aDoclingAdapter`, 2× `test_task007_retrieval.py::TestC1Chunking`, 1× `test_task017_congelamento.py::test_g5_smoke_real_docling_texto_nativo`. **1 failure NOVO esperado**: `test_g2_uv_lock_e_timezone_null` — consequência direta da exceção autorizada de regeneração do `uv.lock`, cujo SHA-256 é comparado contra hash congelado no `manifest.json` (task 017). Decisão do operador nesta execução: **flag para o master** — não tocar no `manifest.json` (INTOCADO) nem editar o gate congelado; requer subtask/decisão do master para atualizar o registro de congelamento (`manifest.json` campo `congelamento.lock.uv_lock_sha256` + constante `EXPECTED_UV_LOCK_SHA256` do gate). Hash atual do lock: `6d3fb10d157ba86f84aa09dac9478e59eeceea7b54ce13ba79b44fc850e8a945` (congelado: `40c5156cec3c…`).
  - Pendências/bloqueios herdados desta task: (1) decisão do master sobre o registro de congelamento G2 acima; (2) knobs de ablação `MA_NO_COMPACTION`/`MA_ALL_SKILLS`/`MA_REDUCED_SKILL` declarados mas sem efeito no SUT MVP — validação semântica na task 003; (3) `Runner.run`, subcomandos do mapa §10 e oráculos são esqueletos tipados (`NotImplementedError` apontando para as tasks 003/004/005/007/008/011).

## Notas

### Dificuldade esperada
6/10 — Scaffold com contrato de adapter correto desde o início (condições e inspeção autoritativa) sem contaminar o SUT; dependências pesadas (torch já presente no embedder) podem tensionar limites de memória documentados no parágrafo 3 do mapa 4.

### Dificuldade sentida
6/10 — O contrato do adapter foi o ponto crítico: alinhar a interface literal do mapa §1 (resume/cancel por `turn_id`) com o SUT real (que opera por `session_id`) exigiu mapeamento turno→sessão no `Handle`, e o status de trace real do SUT difere do id efêmero do estado do turno (descoberto em teste). A ablação MA_NO_COMPACTION não tem knob no SUT MVP — resolvido com `pending_knobs` declarado em vez de override silencioso. O conflito G2×uv.lock foi genuinamente imprevisto pela task e consumiu investigação (o gate compara o hash do lock congelado no manifest.json, intocável); resolvido com consulta ao operador e flag para o master em vez de decisão silenciosa. O restante (esqueletos conforme §2) foi mecânico; Docling pesado contornado com `ingestion.extractor: none` explícito nos sandboxes do harness.

### Revisão
- Orquestrador: —
- Alvo: —
- Avaliações: <modelo A: _/10; modelo B: _/10; modelo C: _/10>
- Nota final: _/10
- Parecer: —
- Decisão: —
- Reversão: —
- Próximo passo: —

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
