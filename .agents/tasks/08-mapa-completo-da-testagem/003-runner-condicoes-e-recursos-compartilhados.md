# Task 003: Runner, condições e recursos compartilhados

Estado: aguardando revisão
Depende de: 002
Origem: nenhuma

## Prompt
Implementar o runner e as condições do mapa §5: condições `MA_FULL`, `SA_EQUIVALENT` (SA único com mesmo modelo/corpus/memória/tools/envelope), ablações (sem memória longitudinal, sem compactação, todas as skills carregadas) e `MA_REDUCED_SKILL`, com recursos compartilhados definidos no mapa; orçamentos de chamadas/turno/solver implementados como ENSAIO, marcados para congelamento após piloto (não são limites finais). Algoritmo counterbalanced por bloco; seeds principais 0–4 (uma execução por condição/seed); seeds de falha 0–2; RNGs separados por propósito; relógio virtual para tempos do SUT + watchdog externo (overshoot após 120 s é overshoot, não tempo do SUT). State reset e cache policy registrados por execução; offline como condição separada; conectado com mocks/snapshots (smoke real de conector é fase posterior). Comparação principal sob teto comum de chamadas/tokens/tempo; análise adicional iguala orçamento real consumido.

Restrições: `eduagent/` INTOCADO (condições via adapter da task 001); mapa §5 como fonte; orçamentos rotulados como ensaio a congelar; nada apresentado como resultado medido; suíte raiz passando; commits entrega/registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — §5 (condições, recursos, seeds, relógio virtual/watchdog).
- `eval/runner.py`, `eval/adapters.py` — infraestrutura das tasks 001–002.
- `fase2/documentos/06_protocolo_de_avaliacao.md` — seção 3 (condições e teto comum), para coerência.

## Corretude
- [x] C1 — Cinco condições implementadas com recursos compartilhados do mapa; SA_EQUIVALENT de fato equivalente em modelo/corpus/memória/tools/envelope.
- [x] C2 — Counterbalancing por bloco, seeds principais 0–4 e de falha 0–2, RNGs separados, state reset e cache policy registrados por execução.
- [x] C3 — Relógio virtual + watchdog externo com semântica de overshoot correta; orçamentos marcados como ensaio a congelar; suíte raiz passando.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade informada pelo runtime)
- Base: 227a593 (branch `melhorias-jociclelio`)
- Entrega: a51da05
- Arquivos da entrega: `eval/runner.py` (runner integral §5), `eval/adapters.py` (re-injeção do relógio virtual em capture/load/restart, padrão da revisão 001-1 A2; knobs pendentes declarados para `MA_ALL_SKILLS`/`MA_REDUCED_SKILL`), `tests/eval/test_task08_003_runner_condicoes_e_recursos.py` (nova, 33 testes), `tests/eval/test_task08_001_estrutura_e_adapter.py` (teste do esqueleto `test_run_sem_task003_falha_sem_resultado_parcial` atualizado — o runner integral agora existe; contrato substituído por `test_runner_integral_exige_configuracao_minima`).
- Evidências:
  - `uv run pytest tests/eval/` → 118 passed (85 pré-existentes + 33 novos).
  - `uv run pytest tests/` → 752 passed, 7 failed — exatamente o piso pré-existente: 6 falhas Docling/chunking (cf263c5: 3× task006a, 2× task007 chunking, 1× task017 G5) + `test_rlimit_applied_to_subprocess` (flacidez conhecida da task 006, passa isolada: re-execução individual → 1 passed). Nenhuma regressão nova.
  - C1: 6 condições resolvidas via `CONDITIONS` (adapter task 001); `SA_EQUIVALENT` role=single, `overrides()=={}` (nenhum limite relaxado), mesmo `Budgets` para todas as condições (bloco `budgets` idêntico nos resources de MA_FULL/SA_EQUIVALENT/MA_REDUCED_SKILL); `initial_snapshot_hash` igual entre condições (snapshot idêntico restaurado); ablações inertes (`MA_NO_LONG_MEMORY`, `MA_NO_COMPACTION`, `MA_ALL_SKILLS`) com knobs pendentes registrados por execução (`condicao.knobs_pendentes` + `ablation_status.inerte_no_mvp`), sem simular efeito; `MA_REDUCED_SKILL` com instrução versionada (`reduced-v1`) aplicada como knob pendente `skill_instruction` (SUT MVP sem consumidor — pendência declarada); RunRecords validados contra `run-record.schema.json` (estrito) dentro do runner.
  - C2: `build_main_plan` = 30 arms (6 condições × seeds 0–4, uma execução por condição/seed); `build_fault_plan` = 6 arms (MA/SA × seeds 0–2); seeds fora do desenho recusadas; `separated_rngs` com 5 propósitos (shuffle/gerador/modelo/controlador/bootstrap) derivados por `sha256(purpose:seed)`; counterbalancing por bloco (caso, condição) com posições contíguas e determinismo por shuffle_seed; state reset verificado (todo run começa do mesmo snapshot após mutação de estado; sandbox novo por run); cache policy (`no-cache-entre-condicoes`) e warmup (cold/warm separados) registrados no resource de cada run.
  - C3: relógio virtual avançado pelo roteiro (`virtual_clock_advance` no ledger, instante de ensaio fixo 2026-11-16T09:00Z) e re-injetado após capture/load de snapshot; watchdog `active_budget+5s` com `overshoot_s` medido contra o orçamento ativo (teste determinístico: vencimento após 1º passo → `overshoot=true`, `stopped_reason=watchdog`, "NÃO SLO" no resource); curva `calls=2` impede o 4º passo e registra `tarefas_impedidas_pelo_budget` (nunca silenciado como falha do SUT); orçamentos rotulados `ensaio_a_congelar_apos_piloto=true` + `ENSAIO_LABEL`; horizontes 300s/5s/10s com semântica inconclusiva registrados; falha de harness (run sem turnos) preservada com `harness_error=SCRIPT_SEM_TURNOS` e `classify_run→harness_error` (nunca substituída); braço fault sem FaultController falha de forma tipada (nunca roda como clean).
  - Não executado: campanha/piloto (fora do escopo); CLI `run` permanece task 008; conectado real é fase posterior (runner aceita só `offline`/`mock`).
  - Limitação: `task_completion` registrado é a fração de checks determinísticos do roteiro (nível harness) — não substitui os oráculos semânticos O01–O18 (task 004).

## Notas

### Dificuldade esperada
6/10 — Orquestração de condições com equivalência real entre MA e SA e separação correta de relógios; o risco é vazamento de estado entre condições (state reset incompleto).

### Dificuldade sentida
6/10 — O desenho do runner em si foi direto, mas três pontos exigiram cuidado: (1) descobrir que o `RuntimeContext` reaberto por capture/load/restart perdia o relógio virtual injetado (corrigido com re-injeção no adapter, estendendo o padrão da revisão 001-1 A2); (2) respeitar a forma `{value, reason}` dos contadores do SUT (§12: desconhecido ≠ 0) na acumulação de tokens e na imposição de orçamento via spans; (3) tornar os testes de watchdog/budget determinísticos sem dormir (vencimento forçado por alternância controlada de `Watchdog.expired` e margem negativa só de teste). O digest do snapshot base varia entre runners independentes (carimbo do sandbox fresco) — a garantia do §5 é a identidade DENTRO da comparação, documentada no teste.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `a51da05`; registro revisado `0c7bb18` (base `227a593`)
- Avaliações: GLM-5.3-Flash (sd2): 7,5/10 (requer correções); GPT-6 Luna (openai): 9/10 (aprovada) — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs).
- Nota final: 8/10 — condições/SA equivalente/counterbalancing/seeds/RNGs/state reset/cache policy/relógio virtual+watchdog/overshoot implementados e testados (118 em tests/eval/; raiz 752 passed sem regressão); desconto por A1 (orçamentos temporais não chegam ao SUT)
- Parecer: divergência resolvida pela evidência: GLM-5.3-Flash (A1, médio, reproduzido — `grep to_config` só definição; `config/default.yaml` com `active_deadline_s: 900` vs. ensaio §5 120s/90s/10s; watchdog consultado só entre passos, sem mecanismo de encerramento) mostra que "orçamentos de turno/solver implementados como ENSAIO" vale só como metadata — teto comum de tempo débil no instrumento primário de comparação; GPT-6 Luna (sem achados) validou C1/C2/C3 pelo lado funcional (equivalência SA, ablações inertes honestas, seeds/RNGs/state reset, overshoot, falha harness≠SUT). Achados adicionais do glm: A2 (baixo) `sandbox_timezone` do Runner parâmetro morto; A3 (baixo) RNG "shuffle" nominal não consumido por `counterbalanced_order` (docstring divergente da prática; reprodutibilidade intacta).
- Decisão: corrigir — subtask 003-1: (A1) injetar `Budgets.to_config()` na config do `initialize` (ou, se injeção adiada deliberadamente, declarar `turno_ativo/geracao/solver` como knobs pendentes do runner com a mesma transparência das ablações — sem afirmar "implementado"); (A2) remover ou repassar `sandbox_timezone` com teste; (A3) consumir o RNG derivado de shuffle ou remover de `RNG_PURPOSES` e documentar a fonte da seed.
- Reversão: não se aplica — entrega preservada
- Próximo passo: executar 003-1; task 004 liberada após resolução da família 003
- Acompanhamento da família: **resolvida por subtasks** — 003-1 fechada (glm 9/10 + luna 9/10, entrega `187b578`, registro `e924457`); nota original desta task (8/10) e decisão (corrigir) preservadas como histórico; turno ativo e geração agora chegam ao SUT (solver e chaves sem consumidor declaradas como pendências explícitas)

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
