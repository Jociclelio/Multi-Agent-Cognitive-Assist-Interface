# Task 009: Piloto (20 casos, development) e aprovação de orçamento

Estado: aguardando revisão
Depende de: 008
Origem: nenhuma

## Prompt
Executar o piloto do mapa §12.1: 20 casos no split `development` com o harness da task 008, medindo wall time, chamadas e minutos de anotação para calcular `horas_exec`/`horas_humanas` do orçamento. Usar o piloto para validar/decidir as questões abertas do plano: (1) congelamento dos orçamentos/limites do mapa §5 (chamadas, tempo de turno, solver — valores são ensaio); (2) margem de não-inferioridade da compactação (.03 proposta) e default de IC (percentil); (3) viabilidade de N (30 trajetórias; clusters independentes) — ampliar antes do congelar ou rotular exploratório. Aprovação de orçamento pelos autores ANTES do `freeze` (custo humano do mapa §12.1: revisão de N ou rotulagem exploratória pelos autores). Registrar todas as medições do piloto como medições de piloto (insumo de planejamento), rotulando-as como tais — não como resultados da campanha.

Restrições: execução restrita ao split `development`; `eduagent/` INTOCADO; modelo Bonsai 2 offline e gate `MODEL_NOT_ADMITTED` vigentes (admitir o modelo do harness conforme procedimento da task 002 do plano 04); nada apresentado como resultado da campanha principal; suíte raiz passando; commits entrega/registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — §12.1 (orçamento, custo humano, metas) e §5 (orçamentos ensaio).
- `eval/cli.py` — comandos `pilot`, `freeze` (task 008).
- `.agents/plans/08-mapa-completo-da-testagem/plan.md` — questões abertas (orçamentos, margem .03, viabilidade de N) que o piloto deve informar.
- `eval/relatorio-testes-mvp.md` — precedentes de ensaio da v0.1 (runtime pinado, Docling em subprocesso spawn).

## Corretude
- [x] C1 — Piloto executado em 20 casos sintéticos do split `development` (função `casos_sinteticos`, faixa CASE-901..920, condição `MA_FULL`, seed 0) com wall time e calls medidos e `horas_exec` calculado; minutos de anotação humana NÃO medidos (não há anotadores humanos disponíveis neste ciclo) — `horas_humanas` com fórmula pronta e ausência registrada com razão, nunca estimada (mapa §12.1).
- [x] C2 — Decisões registradas para orçamentos do §5, margem de compactação, default de IC e viabilidade de N — cada uma com evidência do piloto MockLLM; com backend sem LLM real as quatro questões ficam INCONCLUSIVAS para congelamento (ver Evidências), marcadas para entrada no `freeze` APÓS reexecução do piloto com o modelo real admitido.
- [ ] C3 — PARCIAL (restrição do ciclo): medições rotuladas como piloto/insumo de planejamento (bloco `orcamento` no relatório com `aprovavel_como_mediacao_de_orcamento: false`); suíte raiz no padrão pré-existente; `eduagent/` e `manifest.json` intocados; NÃO executado `freeze`. **PENDÊNCIA EXPLÍCITA: aprovação de orçamento pelos autores ANTES do `freeze` é decisão humana (mapa §12.1) — fora do escopo deste ciclo; também pendente a reexecução do piloto com o modelo real (Bonsai 2), pré-requisito de qualquer decisão de orçamento.**

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade real informada pelo runtime)
- Base: 675c80308edd3f744198ac5589970e2885f67921 (branch melhorias-jociclelio)
- Entrega: 35bea3d4f2a11a979c7ec0a05a33cc03378f4f14 (+ correção de ledgers órfãos: 6ceb6feb1eeba951d2dbe10b6c7e6e3ac853c851)
- Arquivos da entrega: `eval/pilot.py` (rotulagem explícita de não-representatividade: bloco `orcamento` com `aprovavel_como_mediacao_de_orcamento=false`, aprovação humana PENDENTE, `horas_exec` rotulado insumo de planejamento, `horas_humanas` com razão de ausência), `eval/cli.py` (mensagem do `pilot` e docstring atualizadas — nada de comportamento de gate alterado), `.gitignore` (scratch de runtime `eval/runs/**/{base,sandboxes}/` ignorado — regenerados por `eval/runner.py`, fora do layout de preservação §2), `eval/manifests/oracle-controls-development.json` e `eval/manifests/pilot-report.json` (registros de estado da cadeia), `eval/runs/pilot-development/{records,resources,ledger,traces,annotations,metrics,reports,artifacts}` (runs completas do piloto).
- Evidências:
  - **Impedimento ambiental (SUT real INDISPONÍVEL)** — verificação registrada em `/tmp/opencode/task009/verificacao-ambiente.txt`: (a) nenhum container de LLM em execução (`docker ps`; imagem `eduagent-llm:latest` do compose `runner-llm/` NÃO construída; imagem base `llama.cpp-prismml:latest` existe mas sem container); (b) endpoint 8079 (`LLAMA_CPP_BASE_URL` do SUT) sem listener (curl http_code=000; `ss -tln` confirma); (c) GPU RTX 3060 12 GB com ~10,9 GB já ocupados (memória livre insuficiente para Bonsai 2 27B); (d) llama-swap 8081 tem entries bonsai-27b mas TODOS `unloaded` e nenhum corresponde ao runtime/quantização pinados no `manifest.json` do SUT (fork prismml, `Ternary-Bonsai-2-27B-PTQ1_0.gguf`). Consequência (conforme instrução do ciclo): piloto executado com MockLLM/dados sintéticos — wall time e chamadas NÃO representativos para orçamento; reexecução com modelo real admitida pendente.
  - **Cadeia fail-closed executada**: `validate` ok → `oracle-controls --split development` (68 controles aprovados, oráculo `0.4.0-oracles-o01-o18`) → `pilot --split development` (20/20 runs, 0 falhas de harness, status `passed`).
  - **Medições do piloto (ROTULADAS: piloto MockLLM, insumo de planejamento — NÃO resultado de campanha, NÃO aprovável como medição de orçamento)**: 20 casos (CASE-901..920), condição `MA_FULL`, seed 0; wall time total 3,693 s; `active_s` por run min/média/máx = 0,150/0,178/0,296 s; 60 chamadas LLM totais (3 por caso, MockLLM determinístico); `horas_exec = Σ_N mean_seconds/3600 = 0,00125 h` (com MockLLM — ordem de grandeza sem valor de orçamento); `horas_humanas`: **ausente com razão** — minutos de anotação exigem anotadores humanos (dois especialistas + adjudicação, mapa §12.1), não disponíveis neste ciclo; fórmula `2·Σ_N mean_annotation_minutes/60 + adjudicação` pronta, insumo pendente, nunca estimado. Runs completas preservadas em `eval/runs/pilot-development/` (records/traces/ledger/resources com orçamentos de ensaio do §5 gravados: active 120 s, geração 90 s, solver 10 s, ≤6 LLM/8 tools/16 steps, curvas 2/4/6 e 8k/13.312 — `ensaio_a_congelar_apos_piloto: true`).
  - **Questões abertas informadas pelo piloto (todas INCONCLUSIVAS para congelamento com MockLLM; entrada no freeze condicionada à reexecução com modelo real):**
    1. *Orçamentos §5 (chamadas/turno, tempo de turno, solver)* — evidência: mecanismo de orçamento exercido mecanicamente (limites gravados por run em `resources/`; 3 chamadas/caso e ≤0,3 s/caso com MockLLM, sem estouro). Inconclusivo: MockLLM não reproduce latência/contagem de chamadas do modelo real (turno real pode multiplicar chamadas de reparo/loops); congelar os valores de ensaio SEM reexecução não tem base medida.
    2. *Default de IC (percentil)* — evidência: piloto de 1 condição/20 runs não produz distribuição comparativa; bootstrap não exercido (`analyze` não foi rodado — sem comparação pareada e sem anotação, não haveria decisão com IC). Inconclusivo; default percentil (mapa §9) permanece proposta.
    3. *Margem de não-inferioridade da compactação (.03)* — evidência: nenhuma medição de efeito no piloto (piloto mede custo operacional, não qualidade — por desenho do mapa §12.1). Inconclusiva; .03 permanece proposta dos autores.
    4. *Viabilidade de N (30 trajetórias; clusters independentes)* — evidência operacional: o runner mecanicamente suporta N braços/planos (20 braços executados sem falha; variância exige ≥2 casos — verificado). Custo de N com modelo real incalculável a partir deste piloto. Inconclusivo; decisão ampliar-N-vs-rotular-exploratório fica para os autores após reexecução.
  - **Estado final conforme ciclo**: `freeze` NÃO executado (verificação: nenhum `freeze-vNNN.json` em `eval/manifests/`); orçamento PENDENTE de aprovação humana dos autores; runs do piloto preservadas e commitadas; `tests/eval/` 462 passed; raiz `uv run pytest tests/` 1096 passed / 7 failed = as 6 falhas pré-existentes de Docling/chunking + `test_rlimit_applied_to_subprocess` (flacidez conhecida — passa isolada: 1 passed reconfirmado); `eduagent/` e `manifest.json` intocados; submódulo/`ui/`/`schemas/`/`fase3/`/`fase4/` intocados; nada apresentado como resultado da campanha principal.

## Notas

### Dificuldade esperada
7/10 — Primeira execução real do harness completo: bugs de integração são esperados (como no ensaio do plano 04, que revelou quatro); exige paciência para corrigir em `eval/` sem tocar o SUT e disciplina para não rotular medições de piloto como resultados.

### Dificuldade sentida
4/10 — A execução do piloto em si foi direta (harness da task 008 sólido: cadeia validate → oracle-controls → pilot verde na primeira tentativa, sem bugs de integração a corrigir além de rotulagem). A dificuldade real foi de honestidade de rotulagem: o SUT real estava indisponível por quatro vias independentes (container ausente, endpoint sem listener, GPU sem memória, entries do llama-swap incompatíveis com o runtime pinado), o que torna TODA medição do piloto inapta para orçamento — o risco não era técnico, mas evitar que um relatório "passed" de MockLLM fosse lido como base aprovável de orçamento; o bloco `orcamento` explícito no relatório e a pendência humana registrada cobrem isso. Dificuldade limitada porque a decisão dura (aprovação/freeze) ficou deliberadamente fora do ciclo.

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
