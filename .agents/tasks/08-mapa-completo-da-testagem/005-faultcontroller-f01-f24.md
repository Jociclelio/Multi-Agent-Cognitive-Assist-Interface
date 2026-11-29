# Task 005: FaultController F01–F24

Estado: aguardando revisão
Depende de: 004
Origem: nenhuma

## Prompt
Implementar o FaultController do mapa §7: contrato `FaultPlan` (injeção declarativa por caso/seed), cobertura completa F01–F24, e coleta dos efeitos a medir por par limpo/perturbado (Δqualidade, Δsucesso, Δlatência, Δtokens, efeitos indevidos, tempo até detectar/recuperar). Incluir: crashpoints CP0–CP6 com `SIGKILL` real; `UNKNOWN_EFFECT` sem destino consultável (sem retry cego); testes de concorrência/linearizabilidade local; falhas compostas com design clean/A/B/A+B (as seis compostas prioritárias da etapa 5); priorização por severidade (S2–S4 primeiro). Falha de harness ≠ falha de SUT: distinguir e registrar; sem substituição silenciosa de execução falha.

Restrições: `eduagent/` INTOCADO (injeção via adapter/ambiente controlado); mapa §7 como fonte; `SIGKILL` real nos crashpoints (não simulado por exceção); nada apresentado como resultado medido (execução de campanha é task posterior); IDs F01–F24 permanentes; suíte raiz passando; commits entrega/registro separados; submódulo não tocado; temporários em `/tmp/opencode` (execuções de teste de falha isoladas do domínio raiz).

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — §7 (contrato FaultPlan, cobertura F01–F24, efeitos a medir, crashpoints).
- `fase2/documentos/05_fluxos_resultados_e_falhas.md` — catálogo F01–F24, severidades e as seis falhas compostas prioritárias.
- `fase2/pesquisa/07b_metodos_robustez_experimentos.md` — métodos de injeção e propriedade/estado.
- `eval/faults/` — diretório criado na task 001.

## Corretude
- [ ] C1 — `FaultPlan` implementado com injeção declarativa e cobertura das 24 famílias F01–F24, com priorização por severidade.
- [ ] C2 — Crashpoints CP0–CP6 com `SIGKILL` real, `UNKNOWN_EFFECT` sem retry cego, concorrência/linearizabilidade local e compostas clean/A/B/A+B implementados.
- [ ] C3 — Efeitos a medir coletados por par limpo/perturbado com mesmo caso/seed; falha de harness distinguida de falha de SUT e registrada; suíte raiz passando.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade real do runtime)
- Base: 47e60ce (branch melhorias-jociclelio)
- Entrega: 81b79e1 (Implementa FaultController F01-F24 (mapa §7): catálogo, crashpoints SIGKILL real, concorrência, compostas e pares limpo/perturbado)
- Arquivos da entrega: `eval/faults/` (novos: `catalog.py`, `mutators.py`, `compostas.py`, `concurrency.py`, `crashpoints.py`, `worker_crash.py`, `ledger.py`, `effects.py`; estendidos: `controller.py`, `tool_proxy.py`, `network.py`, `attacks.py`, `process.py`, `barriers.py`, `__init__.py`) + `tests/eval/test_task08_005_faultcontroller_f01_f24.py`
- Evidências:
  - C1 — catálogo cobre exatamente F01–F24 com severidades do doc 05 (teste `test_catalogo_cobre_exatamente_f01_f24`, `test_severidades_conforme_doc05`); priorização S2→S3→S4 (`test_priorizacao_por_severidade`); `plan_padrao` concreto e determinístico por caso/seed para as 24 famílias; `FaultController.armar` com reached/injected independentes do trace (17 mutadores declarativos; F11/F12/F15/F16/F17/F18/F20 têm mecanismo concreto apontado nos módulos próprios, falha tipada `MutadorAusente`).
  - C2 — crashpoints CP0–CP6 com SIGKILL REAL em subprocesso isolado (`retorno == -9` nos 7; `test_sigkill_real_e_estado_por_crashpoint`): CP0→sem_efeito (0 eventos), CP3→sem_efeito (1), CP1→sem_efeito/rollback (2), CP2→efeito_pendente_recuperável (3), CP4→UNKNOWN_EFFECT sem destino consultável (5) e efeito_confirmado com destino consultável, CP5→efeito_confirmado (7), CP6→publicação_incompleta (10, 2 de 4 entradas); ledger externo com cadeia de hash + fsync sobrevive ao SIGKILL íntegro; retry cego proibido (`SemRetryCego`), replay com digest divergente negado (`DigestDivergente`), dedupe por op_id. Concorrência: dois clientes com barreira pré-commit ⇒ exatamente um vencedor + VERSION_CONFLICT; retry de ID igual devolve recibo antes de checar versão obsoleta; históricos ≤8 ops (105 históricos para 4 ops; >8 = INCONCLUSIVE); checker de linearizabilidade local com orçamento estourado = INCONCLUSIVO. Compostas: as seis cadeias do §7 com design clean/A/B/A+B, `interacao = Y_AB−Y_A−Y_B+Y_clean` e exposição verificada causa a causa.
  - C3 — `compara_par` exige mesmo caso/seed/condição e braços opostos (`ParInvalido`); coleta Δqualidade/Δsucesso/Δlatência/Δtokens/efeitos indevidos/tempo até detectar/recuperar com censura explícita (recuperação ausente ou > horizonte nunca vira zero); origem de erro classificada (harness ≠ SUT, `FalhaHarness`/`FalhaSUT`/`classificar_origem`; erro genérico tratado como harness — sem substituição silenciosa; par com erro de harness inelegível para resistência).
  - Suítes: `uv run pytest tests/eval/` → **322 passed** (215 anteriores + 107 novos); raiz `uv run pytest tests/ --ignore=tests/eval` → **635 passed, 6 failed** = exatamente as 6 falhas pré-existentes (Docling/chunking cf263c5); `test_rlimit_applied_to_subprocess` passa isolada (1 passed). SIGKILL executado somente em subprocesso do worker (`python -m eval.faults.worker_crash`) com ledger em `/tmp/opencode/task08-005/...`; nada injeta no repositório/banco real, no processo do pytest ou no SUT (`eduagent/` e `manifest.json` intocados — `git status` confirma).

## Notas

### Dificuldade esperada
7/10 — Injeção real de falhas (SIGKILL, UNKNOWN_EFFECT, concorrência) sem corromper o domínio do SUT nem o repositório; o risco é injetar de dentro do SUT (contamina a independência).

### Dificuldade sentida
6/10 — O volume do contrato é grande (24 famílias × mecanismo + crashpoints + concorrência + compostas + pares), mas o mapa §7 e o esqueleto da task 001 dão o desenho; a parte mais sensível foi o crashpoint (acumulação de ledger entre execuções no mesmo diretório foi detectada em smoke test e corrigida com subdiretório por execução) e a semântica de UNKNOWN_EFFECT vs. recuperação guiada pelo ledger, resolvida com estados tipados e regra "sem retry cego". Risco de contaminação evitado por construção: toda injeção vive em `eval/faults/` (adapter/ambiente), o SIGKILL só acontece no worker isolado e os temporários ficam em `/tmp/opencode`. Não houve resultado medido: a campanha permanece task posterior.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `81b79e1`; registro revisado `2256b10` (base `47e60ce`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10 (aprovada); GPT-6 Luna (openai): 8/10 (corrigir — somente pela proveniência da suíte raiz, sem atribuir falhas à entrega) — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only; testes de crash usam subprocesso isolado + `/tmp/opencode`, sem disputa com o fluxo paralelo).
- Nota final: 9/10 — contrato §7 fiel (10 campos literais), severidades F01–F24 conferidas uma a uma contra o doc 05, SIGKILL real (−9) nos 7 CPs com semântica correta e ledger íntegro pós-crash, UNKNOWN_EFFECT sem retry cego, compostas com fórmula exata e exposição por causa, pares com pareamento verificado e censura nunca zerada; mtime de `data/` prova nenhuma escrita no banco real; desconto por A1/A2 abaixo
- Parecer: divergência C3 resolvida por evidência acumulada: ambas as rodadas obtiveram 956 passed/7 failed (padrão exato: 6 pré-existentes Docling/chunking + `test_rlimit_applied_to_subprocess` sob carga), rlimit confirmada passando isolada por executor, revisor glm e master (`1 passed in 0,15s`) — flacidez de ambiente conhecida e documentada desde a task 08-002; nenhuma falha nova. Achados do glm: A1 (baixo/médio) `eval/faults/concurrency.py:188-253` — checker de linearizabilidade quase incondicional (só reprova commit aceito duplicado; não valida conflitos contra estado nem ordem real-time) → DÍVIDA REGISTRADA para a task de campanha (008/010): apresentar histórico negativo ao checker ou reconstruir estado de revisão antes de reutilizar em históricos ricos; a propriedade em si está provada por construção (`CommitLocal` serializado + barreira de clientes) e o §7 exige apenas "linearizabilidade ensaiada só do commit local". A2 (baixo) `catalog.py:301` — `intensity` recebe a severidade (campos distintos confluindo); renomear semântica ou usar nível concreto se a campanha variar intensidade.
- Decisão: fechar — todos os critérios C1–C3 verificados; A1 documentado como dívida da campanha; A2 opcional
- Reversão: não se aplica
- Próximo passo: task 006 liberada (meta-avaliação dos oráculos)

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
