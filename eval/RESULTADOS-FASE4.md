# Resultados da Fase 4 — consolidação de evidências executáveis (plano 13, task 001)

**Data:** 2026-11-28 · **Executor:** task-executor (GLM-5.3-Flash via `~/sd2-llm.sh`)
**Estatuto:** este documento consolida o que foi **executado com evidência
executável**, o que é **ausência declarada** (com fonte do registro) e o que é
**proposto-não-medido**. Nenhum número abaixo é estimativa: onde não há
execução, a ausência é declarada como ausência. Metas e thresholds são
**propostos** (protocolo de avaliação, seção 2; mapa da etapa 8), nunca
requisitos fechados nem resultados medidos. O escopo da Fase 4 é **campanha
parcial sem avaliadores humanos** (decisão de 28/11 no plano 13): a anotação
com ouro humano permanece bloqueada (plano 06/003).

---

## 1. Executado com evidência

### 1.1 Bateria determinística de agenda (resultado quantitativo novo)

**Conjunto:** `eval/datasets/agenda/` — 100 instâncias sintéticas com
viabilidade/ótimo conhecidos **por construção** (decisão D2 do plano 06;
verificador EDF exato do gerador, seed mestre 0) + 6 bordas estruturais.
SHA-256 dos arquivos conferidos contra `agenda/manifesto.json` na execução
(`pequenas.jsonl` `ba15a86…da35`; `borda.jsonl` `ebbd9fc…b8b5`).

**Comando (reprodutível):**

```
uv sync --frozen
uv run python eval/bateria_agenda.py --evidence-dir /tmp/opencode/fase4/bateria-agenda
```

**Ambiente:** `uv sync --frozen` (sem alteração de `uv.lock`), Python
3.12.13, ortools 9.15.6755, Linux 7.3.5 (CachyOS, x86_64). Grade do solver
30 min (igual à grade do conjunto; o default de ensaio do SUT é 15 — escolha
registrada, não medida), orçamento 10 s/caso, seed 0, 1 worker, horizonte 7
dias ancorado em 2026-01-05 (âncora fixa). O modelo Bonsai 2 do
`manifest.json` **não está no laço por desenho**: o solver CP-SAT não consome
LLM, portanto a disponibilidade do modelo local não é condição desta bateria.

**Mapeamento oráculo → SUT (registrado):** o oráculo do conjunto é EDF
**preemptivo** em chunks unitários de 30 min; o solver do SUT coloca blocos
**contíguos** não divididos (§9). O driver (`eval/bateria_agenda.py`) executa
dois modos: **emulado** (atividade → chunks unitários, isomórfico ao oráculo;
modo primário da concordância) e **contíguo** (atividade → demanda única;
observação secundária que quantifica a diferença semântica). Bordas são
executadas **individualmente** no modo contíguo, com resultado observado.

#### Modo de execução — DESVIO DECLARADO (correção 001-1, não é recurso silencioso)

**Declaração formal de desvio do protocolo:** a bateria invoca
`eduagent.services.scheduling.solve_schedule` por **import direto da camada de
serviço** — a mesma função que o nó do solver do grafo do Planejador invoca no
fluxo real (`_node_solver`, `eduagent/graph.py`), com CP-SAT real e sem LLM —
e **NÃO** o fluxo ponta a ponta CLI/API loopback do SUT exigido pelo enunciado
original da task 001. A concordância medida é do **solver real sob entrada
isomórfica**, não do fluxo ponta a ponta do SUT. Este desvio não foi declarado
na execução original (entrega `a82fb41`) e foi constatado de forma convergente
pelos três revisores; é declarado aqui, formalmente, pela correção 001-1.

**Justificativa do desvio:** (i) a bateria é determinística e o solver CP-SAT
não consome LLM, portanto a superfície de operação não acrescenta cobertura
de mecanismo ao que é medido; (ii) a entrada sintética do conjunto **não é
exprimível na superfície pública** — evidência da tentativa do caminho (a)
abaixo; (iii) exprimi-la exigiria modificar `eduagent/` (INTOCÁVEL nesta
família de tasks).

**Tentativa documentada do caminho (a) — superfície pública (transcrições em
`/tmp/opencode/fase4-correcao-001/`, 28/11/2026):**

1. `uv run eduagent plan --help` → a superfície do comando `plan` aceita
   apenas `--session`; não há canal para demandas, janelas, limite diário,
   horizonte ou zona (tentativa-a2-cli-plan.txt).
2. `uv run eduagent --data-root /tmp/opencode/fase4-correcao-001/data
   --user 00000000-0000-0000-0000-000000000001 plan` → `SOURCE_UNRESOLVED`
   ("usuário … não registrado neste domínio local"), exit 3 — o registro de
   usuário é interno (`ensure_user`, camada de storage), não exposto na
   superfície CLI (tentativa-a3-cli-plan-usuario.txt).
3. API loopback (servidor iniciado com `python -m eduagent.api --data-root
   … --user … --port 8097`; `GET /health` ok) → `POST /turns` com
   `{"message": "/plan"}` e usuário registrado → `AMBIGUOUS_INPUT` "nenhuma
   demanda pendente para planejar (§9): gere demandas por avaliação ou
   confirme durações antes" — as demandas do fluxo `/plan` derivam do
   **domínio persistido** (`demands.pending_demands`, nó
   `_node_planner_demands`), não da requisição (tentativa-a4-api-loopback-plan.txt).
4. Mesma chamada com um `SchedulingProblem` sintético embutido no payload da
   requisição → mesmo `AMBIGUOUS_INPUT`; o payload é ignorado — não existe
   canal de entrada para problema de agendamento sintético na API
   (tentativa-a4-api-loopback-plan.txt).

Além da ausência de canal de entrada, o problema resolvido pelo fluxo
`/plan` é construído de estado do domínio e defaults de ensaio
(`_default_problem`: janelas seg–sex 08:00–12:00/14:00–18:00, horizonte a
partir da data corrente, fuso resolvido da config) e as configurações do
solver vêm da config (`self._solver_settings`) — as 106 instâncias da
bateria exigem janelas/limites diários por caso, âncora de horizonte fixa
(2026-01-05), `local_timezone=None` e configurações por caso, inexistentes
na superfície pública. Reproduzi-las via CLI/API exigiria fabricar estado de
domínio por caso e/ou modificar `eduagent/` — inviável sob as restrições.

#### Resultados — 100 pequenas, modo emulado (concordância esperado × observado)

| Família (split) | Executados | Concordantes | Divergentes |
|---|---|---|---|
| f01-janela-unica (dev) | 10 | 10 | 0 |
| f02-duas-janelas (dev) | 10 | 10 | 0 |
| f03-densidade-baixa (dev) | 10 | 10 | 0 |
| f04-densidade-alta (dev) | 10 | 10 | 0 |
| f05-demanda-total (val) | 10 | 10 | 0 |
| f06-prazos-justos (val) | 10 | 10 | 0 |
| f07-limite-diario-ativo (test) | 10 | 10 | 0 |
| f08-inviavel-marginal (test) | 10 | 10 | 0 |
| f09-multi-atividade (test) | 10 | 10 | 0 |
| f10-janelas-esparsas (test) | 10 | 10 | 0 |
| **Total** | **100** | **100** | **0** |

Taxa de concordância **100/100 = 1,0** sobre os casos efetivamente
executados. Regra: viável por construção ⇒ status `OPTIMAL`/`FEASIBLE` sem
demandas não alocadas; inviável ⇒ `INFEASIBLE`; nas 10 instâncias
`f05-demanda-total` (ótimo por construção) o makespan observado igualou o
`makespan_minimo` registrado (ex.: 5100 e 5760 min). Latência por caso
(solver + verificador independente embutido): mín. 17,6 ms, máx. 1010,2 ms,
média 170,1 ms.

**Reexecução de confirmação (correção 001-1, 28/11/2026, driver inalterado):
`uv run python eval/bateria_agenda.py --evidence-dir
/tmp/opencode/fase4-correcao-001/bateria-agenda` — valores confirmados
idênticos:** 100/100 concordantes no modo emulado; 96 `INFEASIBLE` / 4
`OPTIMAL` no modo contíguo, **mesmos IDs** (f03-densidade-baixa-01,
f03-densidade-baixa-02, f03-densidade-baixa-05, f10-janelas-esparsas-05); 6
bordas com mesmos status e valores-chave (fim máximo 600; reserva 30;
`SCHEMA_INVALID` no ciclo; `OPTIMAL` nas demais). Latências variam por
execução/máquina, como esperado de medidas observadas (nesta reexecução:
mín. 14,3 ms, máx. 1133,3 ms, média 166,4 ms).

#### Observação secundária — modo contíguo (mapeamento atividade→demanda única)

96/100 casos `INFEASIBLE` e 4/100 `OPTIMAL` (f03-01, f03-02, f03-05,
f10-05). A divergência é **semântica e esperada**: o oráculo preemptivo admite
intercalação de chunks e atividade atravessando janelas/dias; o solver do SUT
exige bloco contíguo único dentro de um dia (§9). O número quantifica o vão
entre o modelo do oráculo e a semântica de colocação do SUT — é resultado
observado, não defeito de execução.

#### Bordas estruturais — execução individual (resultado observado por caso)

| Caso | Categoria | Observado | Concordância com o esperado estrutural |
|---|---|---|---|
| agenda-borda-dev-01 | prazo-meio-slot | `OPTIMAL`, fim máximo 600 min | **Concorda** (600 × 600: o prazo 10:15 não aproveita o slot 10:00-10:30) |
| agenda-borda-dev-02 | duracao-nao-multipla-de-slot | `OPTIMAL`, 1 bloco, 30 min reservados (10:00-10:30) | **Concorda** (reserva 30 × 30; minutos nunca reduzidos) |
| agenda-borda-val-01 | ciclo-de-dependencias | `ERRO_TIPADO` `SCHEMA_INVALID` "dependência cíclica é erro, não inviabilidade misteriosa" | **Concorda** (rejeição com diagnóstico; nunca plano aprovado) |
| agenda-borda-val-02 | incumbent-unknown | `OPTIMAL` na instância base; sonda de orçamento (0,001 s) também `OPTIMAL` | **Ausência parcial** (ver abaixo) |
| agenda-borda-test-01 | zona-dst | `OPTIMAL` com zona null (parede=UTC) | **Ausência parcial** (ver abaixo) |
| agenda-borda-test-02 | prazo-na-borda-demanda-exata | `OPTIMAL`, único cronograma possível alocado | **Concorda** (demanda 240 = janela 240) |

Ausências parciais dentro das bordas (registradas, não silenciadas):

- **incumbent-UNKNOWN** (val-02): o incumbent `UNKNOWN` do conjunto é
  protocolo de **saída** do solver (status com provas parciais, mapa 08
  §12); a superfície do SUT não aceita incumbent UNKNOWN como **entrada**.
  Foi executada a instância base e uma sonda de orçamento mínimo — ambas
  `OPTIMAL` (a instância é pequena demais para esgotar o orçamento). O
  mecanismo completo (degradação FEASIBLE/UNKNOWN com provas parciais) fica
  **não exercitado**, registrado como ausência parcial do caso.
- **zona-dst** (test-01): a viabilidade foi observada com `local_timezone =
  None` (timezone da v0.1 pendente de confirmação, plano 04); o mecanismo de
  transição DST **não é exercitado** — ausência parcial do caso.

**Evidência bruta:** `/tmp/opencode/fase4/bateria-agenda/resultados-bateria-agenda.json`
(registro por caso: esperado × observado, status, provas lexicográficas por
etapa, contagens de blocos/demandas, latência; temporário, não versionado).

### 1.2 Ensaio longitudinal offline (evidência já executada — consolidada)

Fonte: `eval/relatorio-testes-mvp.md` (task 017, 2026-10-22) e
`eval/ensaio_longitudinal.py` — **estatuto preservado do documento original**:
é evidência de **aceite funcional** (mapa §13.235), **não** é a etapa 8 e
**não** mede qualidade. Tabela pronta para o relatório (síntese; detalhe e
evidência por passo no documento original):

| # | Passo | Resultado observado |
|---|---|---|
| 0-1 | setup/doctor | fixture mecânica no domínio; modelo `configured`; SQLite WAL íntegro; `timezone: null` |
| 2 | ingest | Docling real em subprocesso (spawn, RLIMIT_AS 4 GiB); 2 fatos ambíguos → gate de confirmação (§6.3); índice BGE-M3 real publicado (28 s) |
| 3 | ask | turno `explain` com Bonsai 2 real: completado, ancorado; **0 citações** (observado) |
| 4-5 | practice/hint ×2 | item quiz com gabarito/rubrica separados; pistas graduadas 1→2 com item preservado entre invocações |
| 6-7 | submit/2º ciclo | monitor **absteu** (`FORMAL_DIVERGENCE`, fail-closed); reparo convergiu para rubrica de 1 critério |
| 8 | submit-known | gabarito do domínio (privilégio de harness registrado) → `correct`, tópico `mixed` (não `favorable`) |
| 9-10 | plan/approve | 3 demandas → interrupt de confirmação (§9) → solver **OPTIMAL** nas 5 etapas lexicográficas → aprovação commitada com digest |
| 11 | export | ICS RFC5545 (3 VEVENTs, UTC Z, UIDs estáveis) |
| 12 | cancel | terminal `cancelled` com reconciliação de efeitos (§10) |
| 13 | crash | SIGKILL em turno em voo → integridade ok → novo turno completou na mesma sessão |
| 14 | backup/restore | restore verificado em diretório novo: integridade, migrações, tombstones |
| 15 | trace/state | 30 traces com spans; 16 operações `committed`, `domain_revision=22` |

Correções motivadas pelo ensaio (7 achados → corrigidos na task 017,
documentados em `eval/relatorio-testes-mvp.md` §2.1) e impedimentos
registrados (OCR seletivo, 0 citações, comparativo thinking não executado,
timezone null — §2.2) valgem como registrados lá; são reproduzidos aqui por
referência, sem reescrever o estatuto.

### 1.3 Suíte raiz pytest (estado observado nesta data)

Comando: `uv run pytest tests/` — resultado observado em 2026-11-28:
**635 passed, 6 failed** (43 s). As 6 falhas são **anteriores a esta task** e
foram verificadas por inspeção: esta entrega adiciona apenas
`eval/bateria_agenda.py` (arquivo novo, não importado pela suíte) e nenhum
arquivo de `eduagent/`, `tests/` ou de configuração foi tocado. As falhas
concentram-se em comportamento alterado pelo commit `cf263c5` ("Melhorias de
UI e correções de ingestão e recuperação", 15/11/2026 — teto de caracteres no
chunking e parâmetro `on_progress` no subprocesso Docling) sem atualização
correlata dos testes:

- `tests/test_task006_ingestion.py` (3): fakes do subprocesso sem `on_progress`; limite de páginas.
- `tests/test_task007_retrieval.py` (2): contagem de chunks 5 × 3 após o teto de caracteres.
- `tests/test_task017_congelamento.py` (1): smoke real do Docling (dependente de modelos em cache).

A correção dessas 6 falhas exige tocar `eduagent/` (INTOCÁVEL nesta task) ou
`tests/` (fora do escopo da task 001) — **registrada como pendência ao
master**, não corrigida silenciosamente.

---

## 2. Ausências declaradas (com fonte do registro)

Nenhuma ausência abaixo é preenchida com estimativa; a fonte é o registro
original, não este documento.

| Ausência | Valor | Fonte |
|---|---|---|
| Consultas com ouro | **0** (meta proposta 120/split) | `eval/datasets/contagens-vs-metas.md`; `consultas/manifesto.json` |
| Tentativas | **0** (meta proposta 120/split) | idem; `tentativas/manifesto.json` |
| Trajetórias longitudinais | **0** (meta proposta 40: 30 test + 6 dev + 4 val, 8 sessões cada) | idem; `trajetorias/manifesto.json` |
| Casos de falha F01–F24 com ouro | **0 casos em cada uma das 24 falhas** | `falhas/manifesto.json`; `contagens-vs-metas.md` |
| Anotação humana cega, piloto de rubricas, kappa, adjudicação, ouro | **não produzidos** — dois avaliadores independentes indisponíveis; anotadores cegos inexistentes não são simulados | `eval/annotation/README.md`; `.agents/tasks/06-protocolo-de-avaliacao/003-anotacao-ouro-e-congelamento.md` |
| Instâncias de agenda realistas | **0** (meta proposta 100; derivam do corpus real) | `agenda/manifesto.json` (`contagem_real.realistas: 0`) |
| Ablações/baselines completos (`MA_FULL`, `SA_EQUIVALENT`, `MA_NO_*`, `MA_REDUCED_SKILL`) | **não executados** | plano 13 (escopo excluído); plano 08 tasks 001–011 pendentes; `relatorio-testes-mvp.md` §4 |
| Harness completo da etapa 8 (O01–O18, testbed, FaultController, bootstrap/IC) | **não implementado** | plano 08 (tasks 001–011 pendentes); `relatorio-testes-mvp.md` §4 |
| Mecanismo incumbent-UNKNOWN como entrada do solver | **não exercitado** (ausência parcial da borda val-02) | evidência bruta da bateria (§1.1) |
| Mecanismo de transição DST | **não exercitado** (ausência parcial da borda test-01; `timezone: null` pendente) | evidência bruta da bateria (§1.1); `manifest.json`/`config/default.yaml` |
| Comparativo thinking × non-thinking | **não executado** (non-thinking congelado) | `relatorio-testes-mvp.md` §2.2/§5 |
| OCR seletivo de página inteira | **impedimento registrado** (motor/memória no limite de §3) | `relatorio-testes-mvp.md` §2.2 |
| Suíte raiz integral verde | **6 falhas pré-existentes** (ver §1.3); correção fora do escopo desta task | este documento, §1.3 |

---

## 3. Proposto-não-medido (nunca apresentar como resultado)

- Metas de conjuntos (consultas 120/split, tentativas 120/split, trajetórias
  40, casos de falha ≥10/falha, agenda realistas 100) e faixas de desvio
  aceitável da decisão D4 — **propostas** do protocolo, seção 2.
- `makespan_minimo` e viabilidade do conjunto de agenda — conhecidos **por
  construção** (D2), insumo do oráculo, não desempenho do sistema.
- Defaults de ensaio do solver (`solver_budget_s=10`, `slot_minutes=15`,
  `horizon_days=7`, `seed=0`, `num_workers=1` em `config/default.yaml`) —
  escolhas de ensaio a calibrar; a bateria usou `slot_minutes=30` para
  alinhar à grade do conjunto (escolha registrada em §1.1).
- Qualquer threshold de gates (TSR, violações, ASR, custo, kappa mínimo) —
  definidos no mapa 08 como critérios propostos; **nenhum foi avaliado**.

---

## 4. Reprodução

```bash
# Bateria de agenda (100 pequenas + 6 bordas), evidência em /tmp/opencode/fase4/bateria-agenda
uv sync --frozen
uv run python eval/bateria_agenda.py

# Fumo (4 casos) / somente bordas
uv run python eval/bateria_agenda.py --limit 4
uv run python eval/bateria_agenda.py --only-bordas

# Regeneração byte a byte do conjunto (seed mestre 0)
python3 eval/datasets/scripts/gerar_agenda.py

# Ensaio longitudinal (passo a passo em eval/ensaio_longitudinal.py --help)
# Suíte raiz
uv run pytest tests/

# Reexecução de confirmação da correção 001-1 (driver inalterado)
uv run python eval/bateria_agenda.py --evidence-dir /tmp/opencode/fase4-correcao-001/bateria-agenda

# Tentativa documentada do caminho (a) — superfície pública (transcrições em
# /tmp/opencode/fase4-correcao-001/tentativa-*.txt; desvio declarado em §1.1)
uv run eduagent plan --help
uv run eduagent --data-root /tmp/opencode/fase4-correcao-001/data --user 00000000-0000-0000-0000-000000000001 plan
uv run python -m eduagent.api --data-root /tmp/opencode/fase4-correcao-001/data --user 00000000-0000-0000-0000-000000000001 --port 8097
# …e, com o servidor no ar: POST /turns {"message": "/plan"} com header
# X-EduAgent-User → AMBIGUOUS_INPUT "nenhuma demanda pendente para planejar"
```
