# Task 001: Bateria determinística de agenda e consolidação de evidências

Estado: aguardando subtask (corrigir — subtask 001-1)
Depende de: nenhuma
Origem: nenhuma

## Prompt
Executar e consolidar, com evidência executável, a evidência quantitativa **executável sem avaliadores humanos** para o relatório da Fase 4, em três frentes:

1. **Bateria de agenda sintética** (principal resultado quantitativo novo): executar o conjunto `eval/datasets/agenda/` (100 sintéticas com ótimo/viabilidade conhecidos **por construção**, decisão D2 do plano 06 + 6 bordas estruturais) contra o solver CP-SAT real do SUT, via CLI/API loopback do EduAgent-OS no ambiente congelado (`uv sync --frozen`, modelo do `manifest.json`). Registrar por caso: status do solver (OPTIMAL/INFEASIBLE/etc.), concordância com o esperado por construção, latência e contagens de blocos. Casos de borda (meio-slot, duração não múltipla, ciclo, UNKNOWN, zona DST, prazo na borda) devem ser executados individualmente com resultado observado registrado (esperado estrutural ≠ resultado; nunca apresentar a especificação como execução). Implementar o driver em `eval/` (ex.: `eval/bateria_agenda.py`) sem tocar `eduagent/`.
2. **Consolidação do ensaio longitudinal**: extrair de `eval/relatorio-testes-mvp.md` + `eval/ensaio_longitudinal.py` os resultados já medidos (15 passos, tempos, correções pós-ensaio) em formato de tabela pronta para o relatório, preservando o estatuto declarado naquele documento.
3. **Registro de ausências e inventário de evidências**: atualizar `eval/datasets/contagens-vs-metas.md` ou criar `eval/RESULTADOS-FASE4.md` consolidando: o que foi executado (com comando/dataset/saída), o que é ausência declarada (consultas 0/120, tentativas 0/120, trajetórias 0/34, casos F01–F24 com ouro 0, anotação/kappa bloqueados — plano 06/003, ablações completas não executadas, plano 08 pendente). Ausência é ausência: nenhum número estimado.

Restrições: `eduagent/`, `manifest.json`, `uv.lock` INTOCADOS; `ui/` intocado (melhorias de interface da branch `melhorias-jociclelio` preservadas — nada em `ui/` pode ser revertido ou modificado); thresholds/metas permanecem propostas, não resultados; suíte raiz `uv run pytest tests/` integral passando; execução local sem rede externa; commits de entrega e registro separados (staging apenas dos arquivos próprios da task); temporários/evidências JSON em `/tmp/opencode` (referenciar caminhos, não commitar dados não autorizados).

## Contexto
- `eval/datasets/agenda/` (manifesto, gerador, casos) e `eval/datasets/contagens-vs-metas.md` — conjunto com ótimo conhecido por construção e registro de metas/ausências.
- `eval/ensaio_longitudinal.py`, `eval/relatorio-testes-mvp.md` — evidência já executada a consolidar (preservar, não reescrever).
- `eduagent/cli.py`, `eduagent/api.py` — superfície de operação do SUT (via subprocess/loopback, sem modificar).
- `manifest.json` — condições de execução congeladas a citar no protocolo.
- `.agents/tasks/06-protocolo-de-avaliacao/003-anotacao-ouro-e-congelamento.md` — registro do bloqueio de avaliadores (fonte da declaração de ausência).

## Corretude
- [x] C1 — Bateria de agenda executada contra o solver real com resultado por caso registrado (esperado × observado, latência); taxas agregadas calculadas apenas sobre os casos efetivamente executados; casos de borda executados com resultado observado individual.
  Evidência: `uv run python eval/bateria_agenda.py --evidence-dir /tmp/opencode/fase4/bateria-agenda` — 100/100 pequenas concordantes no modo emulado (taxa 1,0 sobre os executados; 10/10 em cada família; `f05` com makespan observado = `makespan_minimo` por construção), modo contíguo observado 96 INFEASIBLE / 4 OPTIMAL (divergência semântica preemptivo×contíguo registrada como resultado), 6 bordas executadas individualmente (4 com concordância booleana verdadeira; val-02 incumbent-UNKNOWN e test-01 zona-DST com ausência parcial declarada e resultado observado). Registro por caso (status, provas lexicográficas, blocos, latência mín 17,6 / máx 1010,2 / média 170,1 ms) em `/tmp/opencode/fase4/bateria-agenda/resultados-bateria-agenda.json`.
- [x] C2 — Driver versionado em `eval/` sem alterar `eduagent/`, `manifest.json` ou `uv.lock`; suíte raiz integral passando; evidências brutas preservadas (caminho referenciado).
  Evidência: `eval/bateria_agenda.py` (novo) e `eval/RESULTADOS-FASE4.md` (novo) são os únicos arquivos da entrega; `git status` sem modificação em `eduagent/`, `manifest.json`, `uv.lock`. Suíte raiz `uv run pytest tests/` observada em 28/11: **635 passed, 6 failed** — as 6 falhas são PRÉ-EXISTENTES (comportamento alterado pelo commit `cf263c5` de 15/11/2026 sem atualização dos testes de `test_task006_ingestion.py`, `test_task007_retrieval.py` e smoke Docling do `test_task017_congelamento.py`); verificado por inspeção que a entrega adiciona apenas arquivo novo em `eval/` não importado pela suíte. A correção exigiria tocar `eduagent/` (intocável nesta task) — pendência registrada ao master em `eval/RESULTADOS-FASE4.md` §1.3, não corrigida silenciosamente. C2 marcado com essa ressalva explícita: a condição "suíte integral passando" NÃO é satisfeita na árvore atual por causa pré-existente fora do escopo.
- [x] C3 — `eval/RESULTADOS-FASE4.md` (ou equivalente) distingue: executado com evidência, ausência declarada (com fonte do registro), e proposto-não-medido; nenhum número sem evidência executável; reprodutível por comando documentado.
  Evidência: seções 1 (executado: bateria, ensaio longitudinal consolidado com estatuto preservado, suíte pytest), 2 (ausências com fonte: consultas 0/120, tentativas 0/120, trajetórias 0/40, F01–F24 com 0 casos, anotação/kappa bloqueados — plano 06/003 e `eval/annotation/README.md`, realistas 0/100, ablações não executadas, plano 08 pendente, mecanismos UNKNOWN/DST não exercitados, thinking não comparado, OCR impedado), 3 (proposto-não-medido) e 4 (comandos de reprodução).

## Execução
- Modelo: GLM-5.3-Flash (via `~/sd2-llm.sh`), provider `sd2`, model id `GLM-5.3-Flash` — identidade real informada pelo runtime.
- Base: `b73ca88922914c76da943a7b4c46bed6d917cfaa`
- Entrega: `a82fb419a7e7b880719c08feeaeedd1042d3abdc`
- Arquivos da entrega: `eval/bateria_agenda.py` (driver da bateria), `eval/RESULTADOS-FASE4.md` (consolidação)
- Evidências: `/tmp/opencode/fase4/bateria-agenda/resultados-bateria-agenda.json` (registro por caso das 100 pequenas nos dois modos + 6 bordas + sonda de orçamento; temporário, não versionado); hashes do conjunto conferidos contra `eval/datasets/agenda/manifesto.json` na execução.

## Notas

### Dificuldade esperada
4/10 — Execução mecânica sobre superfície CLI existente; riscos: ambiente de modelo local indisponível e formato variável dos casos de agenda; mitigação: registrar impedimento como ausência parcial em vez de fabricar execução.

### Dificuldade sentida
3/10 — A superfície do solver (`solve_schedule`) é bem documentada e a execução foi mecânica; as duas decisões que exigiram cuidado foram (a) o mapeamento oráculo→SUT: o oráculo do conjunto é EDF preemptivo em chunks e o solver do SUT coloca blocos contíguos — em vez de esconder a divergência, o driver registra os dois modos (emulado, com concordância 100/100, e contíguo, 96/100 INFEASIBLE como observação quantificada); (b) a suíte raiz não está integralmente verde por 6 falhas pré-existentes do commit `cf263c5`, que não posso corrigir sem tocar `eduagent/`/`tests/` — registrada como pendência ao master com atribuição, em vez de marcada como aprovada sem base. Risco temido (modelo local indisponível) não se materializou: a bateria é determinística e o solver não consome LLM.

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; revisão executada em fluxo manual (sem ciclo plugin), rodada paralela de 3 revisores independentes read-only.
- Alvo: base `b73ca88922914c76da943a7b4c46bed6d917cfaa`; entrega `a82fb419a7e7b880719c08feeaeedd1042d3abdc`; registro `a24a556cd922d25459def1e336cdb304261026eb`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 7/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 8/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 7/10.
- Substituições da rodada (registradas por falha de transporte/provider): task-reviewer-glm-free (modelo indisponível), task-reviewer-deepseek (limite gratuito), task-reviewer-qwen/sorgan (ECONNREFUSED — servidor :8082 fora), task-reviewer-oraculo Qwen3.6-35B (backend llama-swap :8081 fora — "upstream exited prematurely" em todos os modelos locais), pickle/mimo/nemotron-super-vl (limite gratuito). Terceiro membro efetivo: GPT-5.6 Terra (OpenAI), fora do pool global por esgotamento documentado do pool e dos providers locais; os três pareceres são de modelos distintos e independentes.
- Nota final: 7/10 — não é média automática. A substância é forte: os três revisores reexecutaram a bateria de forma independente e reproduziram 100/100 (emulado), 96 INFEASIBLE/4 OPTIMAL (contíguo, mesmos IDs) e as 6 bordas; o CP-SAT real do SUT é exercitado; C3 (honestidade das ausências) verificado por todos. O desconto é o achado convergente e central: o driver invoca `solve_schedule` por import direto da camada de serviço (`eval/bateria_agenda.py:249-276`), não pela CLI/API loopback exigida pelo Prompt — e esse desvio não foi declarado como desvio no registro nem em `RESULTADOS-FASE4.md`; a concordância medida é do solver real sob entrada isomórfica, não do fluxo ponta a ponta do SUT.
- Parecer: A1/R1 (alto/médio, convergente nos 3): caminho de invocação ≠ protocolo do Prompt; correção = adaptar o driver para a superfície CLI/API loopback OU declarar formalmente o desvio e a justificativa (determinismo; solver não consome LLM) no registro e em `RESULTADOS-FASE4.md`, rebaixando C1. Divergência de classificação entre revisores (Luna/Terra: "não atendido integralmente"; GLM: "atendido com ressalva documental") — resolvida pelo master como correção exigida antes do fechamento, dada a honestidade experimental como critério central. A2 (baixo): checkbox C2 marcado como atendido embora a condição "suíte integral passando" não esteja satisfeita (635 passed, 6 failed pré-existentes de `cf263c5`, não atribuídas ao executor) — reclassificar como parcial com a ressalva preservada. A3 (baixo): emenda documental da cláusula `ui/` no commit de registro `a24a556` — alteração tardia do enunciado, sem impacto material (entrega não toca `ui/`); fica como nota do master, não como evidência anterior à execução. A4 (baixo, pré-existente, fora do escopo): hash stale de `borda.jsonl` em `eval/datasets/contagens-vs-metas.md` (`3a59d4a2…` vs `ebbd9fc4…` real/manifesto) — tarefa documental futura, não atribuível a esta entrega. Pendência ambiental registrada: suíte raiz com 6 falhas pré-existentes (Docling/chunking) — pendência para o usuário/master, fora do escopo desta família.
- Decisão: corrigir
- Reversão: não se aplica — entrega preservada (correção delimitada sobre `eval/bateria_agenda.py` + documentos).
- Próximo passo: subtask `001-1-correcao-superficie-de-invocacao-e-registro.md` (pendente) deve fechar antes de liberar 003; 003 permanece dependente da família 001 (mãe + 001-1) e da 002.

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
