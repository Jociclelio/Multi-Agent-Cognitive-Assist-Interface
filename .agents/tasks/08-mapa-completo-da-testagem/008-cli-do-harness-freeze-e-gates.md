# Task 008: CLI do harness, freeze e gates de release

Estado: aguardando revisão
Depende de: 004, 005, 007
Origem: nenhuma

## Prompt
Implementar os comandos do `eval/cli.py` conforme mapa §10: `validate`, `oracle-controls`, `pilot`, `freeze`, `run`, `faults`, `annotate-export`, `annotate-import`, `analyze`, `report`. O `freeze` gera manifesto IMUTÁVEL (datasets, configs, margins, budgets, seeds, versões de oráculo/parser, hashes) sem flag de retuning — alterar parâmetros exige novo freeze explícito com registro. Gates de release conforme mapa §10 (release bloqueada quando gate falha, sem flag de contorno). `run`/`faults` preservam runs completas (falha de harness ≠ falha SUT; sem substituição silenciosa). `report` só emite relatório a partir de runs existentes — nunca preenche resultados antes da execução. Mensagens de erro fail-closed quando pré-condição faltar (ex.: `analyze` sem runs, `report` sem `analyze`).

Restrições: `eduagent/` e `manifest.json` do sistema INTOCADOS (o freeze do harness é artefato próprio em `eval/`); mapa §10 como fonte; nada apresentado como resultado medido; suíte raiz passando; commits entrega/registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — §10 (comandos, freeze imutável, gates de release) e §3.3 (runs preservadas).
- `eval/cli.py` e módulos das tasks 001–007 — superfície a expor.
- `eduagent/cli.py` — referência de estilo de CLI do projeto (leitura apenas).

## Corretude
- [x] C1 — Dez comandos implementados com comportamento do mapa §10 e encadeamento de pré-condições fail-closed (validate → oracle-controls → pilot → freeze → run/faults → annotate → analyze → report).
- [x] C2 — `freeze` gera manifesto imutável com todos os campos do mapa e sem flag de retuning; gates de release bloqueiam sem contorno.
- [x] C3 — Runs completas preservadas com distinção harness/SUT; `report` recusa-se a emitir sem runs reais; suíte raiz passando.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade real informada pelo runtime)
- Base: da5743127ff7f1b8c5fec4caf5cf56f531a7fdd1 (branch melhorias-jociclelio)
- Entrega: 44d409d56ccd511b14dad312fda2f83361f64fb9
- Arquivos da entrega: `eval/cli.py` (dez comandos do mapa §10 + ics-smoke + release-gates, encadeamento fail-closed), `eval/release.py` (novo: freeze imutável + gates G1–G6), `eval/pilot.py` (novo: piloto 20 casos com MockLLM/sintéticos), `eval/analysis.py` (novo: agregação analyze), `eval/report.py` (render json/markdown/latex a partir de dados existentes), `tests/eval/test_task08_008_cli_freeze_gates.py` (novo, 29 tests), `tests/eval/test_task08_001_estrutura_e_adapter.py` (1 teste de esqueleto pendente atualizado para o comportamento implementado).
- Evidências:
  - C1 — dez comandos implementados; pré-condições fail-closed testadas por comando (oracle-controls/pilot/run/faults/annotate-export/annotate-import/analyze/report recusam com "PRÉ-CONDIÇÃO FALHOU" quando o elo anterior falta); cadeia completa e2e verde em registro sintético (validate → oracle-controls → pilot → freeze → run 2 condições → faults F01,F02 → annotate-export --blind → annotate-import → analyze → report 3 formatos).
  - C2 — freeze gera `freeze-vNNN.json` com datasets/configs/hypotheses/margins/budgets/seeds/parser_oracle_versions/scripts_attacks (F01–F24 completos)/assinatura sha256 verificável; freeze idêntico recusado; mudança + `--registro` → v002 com `freeze_anterior_hash` encadeado e v001 preservado; `--registro` obrigatório; não existem flags `--retuning`/`--allow-retune` (SystemExit 2); gates G1–G6 bloqueiam sem flag de contorno (`--skip-gates`/`--force-release`/`--bypass-gates`/`--no-gates` → SystemExit 2); G5 com invariante violado bloqueia o report; runs permanecem em disco após bloqueio.
  - C3 — runs completas preservadas (`records/artifacts/ledger/traces/annotations/metrics/reports/resources`); run sintética com `harness_error` fica fora do denominador SUT e permanece no disco (classify_run = "harness_error"); report recusa sem runs/sem analyze e renderiza ausências como "não disponível" com razão (nada preenchido antes da execução); latex é documento-fonte (`\documentclass`…`\end{document}`; build PDF é a task 011).
  - Suítes: `tests/eval/` 462 passed (433 pré-existentes + 29 novos); raiz `uv run pytest tests/` 1096 passed, 7 failed — as 6 falhas pré-existentes de Docling/chunking (cf263c5) + `test_rlimit_applied_to_subprocess` (flacidez conhecida, passa isolada: 1 passed verificado). Nenhuma falha nova.
  - `eduagent/` e `manifest.json` intocados; nenhum novo import de `eduagent/` fora de `eval/adapters.py`; temporários em `/tmp/opencode`; nada apresentado como resultado medido (pilot/analysis/report rotulam ensaio/ausência).

## Notas

### Dificuldade esperada
5/10 — Integração dos módulos anteriores numa CLI coesa; o risco é gate frouxo (flag de contorno) que compromete o congelamento.

### Dificuldade sentida
6/10 — A integração foi direta (módulos 001–007 bem tipados), mas três pontos exigiram cuidado: (a) o pacote `eval/annotation/import.py` colide com a keyword `import` (importlib necessário); (b) cegueira do export: o estrato não pode carregar o nome da condição (`verificar_cego` reprova) — foi preciso rótulo opaco com correspondência guardada só no mapa oculto; (c) desenhar os gates G4/G5 como evidência-registrada fail-closed (aprovação nunca por omissão) sem simular dados — optou-se por exigir registros de evidência da campanha, o que mantém o report bloqueado no estado atual do repositório, honestamente. O schema estrito do RunRecord (`CASE-\d{3,}`) também forçou faixa 9xx para casos sintéticos do piloto.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `44d409d` (7 arquivos); registro revisado `6bc0890` (base `da57431`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only; sondas da CLI em subprocessos com registros sintéticos em `/tmp/opencode`, sem disputa).
- Nota final: 9/10 — 62 verificações próprias do glm (0 falhas) além da suíte: cadeia e2e completa verde, freeze imutável por criação exclusiva com encadeamento de hashes e tamper detectado, gates G1–G6 sem flag de contorno (SystemExit 2), aprovação nunca por omissão, dívida do checker de linearizabilidade registrada e NÃO usada como gate, runs completas preservadas com classify_run, report honesto com ausências declaradas; 462 passed em tests/eval/; desconto por A1–A3 baixos
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A1 (baixo) flag `--fixtures` vs. `--registry` literal do §10 — desvio cosmético de superfície, aceitar como documentado ou alias futuro; A2 (baixo) `annotate-import` seleciona mapa por ordem lexicográfica de glob, não por recência — usar mtime ou `--mapa` explícito se múltiplos exports; A3 (baixo) re-export com mesmo seed sobrescreve pacote/mapa sem rastro — escrita exclusiva ou versionamento. GPT-6 Luna (aprovada, 9/10): sem achados; C1–C3 verificadas por inspeção e suíte. Divergência essencial: nenhuma; ambos recomendam fechar. Suíte raiz: 1096 passed/7 failed (padrão conhecido do piso + rlimit, que passa isolada — reconfirmada).
- Decisão: fechar — implementação do harness (001–008) concluída; A1–A3 anotados como robustez opcional para a campanha (009/010)
- Reversão: não se aplica
- Próximo passo: tasks condicionadas 009–011 conforme escopo do ciclo (piloto executável; parada antes de decisão de orçamento se exigir aprovação humana)

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
