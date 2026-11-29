# Resultados da Fase 4 — Consolidação de Evidências Executáveis

**Atualização final (Fase 4 consolidada):** 2026-11-29 (incorporando a base inicial de 2026-11-28 do plano 13/task 001 e as execuções completas em GPU local após saneamento de regressões e telemetria; **revisado na task 006** — ajuste do alcance das evidências: piloto de componentes, métricas multissemente nomeadas, delimitação de `F16`/`F18`/`F22` e alinhamento ao mapa 08).
**Estatuto:** este documento consolida o que foi **executado com evidência executável**, o que é **ausência declarada** (com fonte do registro) e o que é **proposto-não-medido**. Nenhum número abaixo é estimativa ou extrapolação: onde não há execução (corpus real de duas disciplinas, ouro humano cego, estudo com alunos reais), a ausência permanece declarada como ausência. Metas e thresholds da Fase 2 (`fase2/documentos/08_mapa_completo_da_testagem.md`) são **propostos**, nunca requisitos aprovados nem métricas de campo medidas.

---

## 1. Executado com evidência

### 1.0 Hardware, modelo admitido (`G1`–`G8`) e sonda *thinking* × *non-thinking*

- **Ambiente local da campanha consolidada:** Intel Core i9-10900K (20 threads), 113 GiB RAM, 2× NVIDIA GeForce RTX 3090 (24 GiB VRAM cada), Python 3.13.18 (`uv sync --frozen --group dev`), SQLite 3.53.1 (WAL), OR-Tools 9.15.6755, Docling 2.141.0, `llama-server` PrismML CUDA 13.3 build 10743 servindo `Ternary-Bonsai-2-27B-PTQ1_0.gguf` (`bonsai2-ptq1-0`, SHA-256 `53107f530aa52eb00912263ab1ee29bd199261c87cd7b4ad4ca1318c1fe33ee3`) e `BAAI/bge-m3` rev `5617a9f61b028005a4858fdac845db406aefb181`.
- **`timezone`:** `null` em `config/default.yaml` e `manifest.json` por decisão pendente; em runtime, `resolve_timezone()` (`eduagent/config.py`) aplica fallback `America/Sao_Paulo` quando não há configuração explícita do ambiente, salvo quando `timezone=None` é injetado para manter UTC puro em bateria controlada.
- **Gate do modelo (`tests/gates/task002_gate_modelo.py --thinking`):** veredito **`MODEL_ADMITTED`** com **8/8 critérios obrigatórios aprovados (`G1`–`G8`)** (`eval/evidencias-fase4/gate-modelo-report.json`); `G4` registrou 39 tokens de prompt e 33 de saída via SSE; `G5` validou conformidade estrita ao JSON Schema. Na checagem opcional diagnóstica `T1` (`thinking=True`, teto curto `max_tokens=256`), ocorreu `INTERNAL_FAILURE` (*Resposta sem texto final*) por esgotar o orçamento em `reasoning_content`.
- **Sonda *thinking* × *non-thinking* (`eval/sonda_thinking.py`, `max_tokens=1024`, seed 42, 4 prompts estruturados):**
  - `non_thinking` (`NON_THINKING_SAMPLER`): **4/4** JSONs válidos, **3/4** acertos no oráculo (falha na verificação aritmética de capacidade da agenda), latência média **1,823 s**, **339** tokens de prompt e **232** de saída (`0,0` chars de pensamento).
  - `thinking`: **4/4** JSONs válidos, **4/4** acertos no oráculo, latência média **4,960 s** (**2,72×** mais lento), **483** tokens de prompt e **1.020** de saída (**4,40×** mais tokens de saída; média **750,8** caracteres em pensamento).

---

### 1.1 Bateria determinística de agenda (`eval/bateria_agenda.py`)

**Conjunto:** `eval/datasets/agenda/` — 100 instâncias sintéticas com viabilidade/ótimo conhecidos **por construção** (decisão D2 do plano 06; verificador EDF exato do gerador, seed mestre 0) + 6 bordas estruturais. SHA-256 dos arquivos conferidos contra `eval/datasets/agenda/manifesto.json` (com suporte a normalização LF para checkouts CRLF sem modificar os arquivos congelados: `pequenas.jsonl` `ba15a86…da35`; `borda.jsonl` `ebbd9fc…b8b5`).

**Comando (reprodutível):**

```bash
uv sync --frozen --group dev
uv run python eval/bateria_agenda.py --evidence-dir eval/evidencias-fase4
```

**Configuração da bateria:** grade do solver de 30 min (alinhada ao dataset; o default de ensaio do SUT para uso geral é `slot_minutes=15` em `config/default.yaml`), orçamento 10 s/caso, seed 0, 1 worker, horizonte de 7 dias ancorado em `2026-01-05`. O modelo Bonsai 2 **não está no laço por desenho** (solver CP-SAT determinístico).

**Mapeamento oráculo → SUT (registrado):** o oráculo do conjunto é EDF **preemptivo** em chunks unitários de 30 min; o solver do SUT coloca blocos **contíguos** não divididos (§9). O driver executa dois modos: **emulado** (atividade → chunks unitários, isomórfico ao oráculo; modo primário da concordância) e **contíguo** (atividade → demanda única; observação secundária que quantifica a diferença semântica).

#### Desvio declarado do protocolo

A bateria invoca `eduagent.services.scheduling.solve_schedule` por **import direto da camada de serviço** (a mesma função chamada por `_node_solver` em `eduagent/graph.py`) e **NÃO** a superfície pública CLI/API loopback, pois `eduagent plan --help` aceita apenas `--session`, o registro de usuário é interno (`ensure_user`) e `POST /turns {"message": "/plan"}` deriva demandas exclusivamente do domínio persistido (`AMBIGUOUS_INPUT` sem demandas cadastradas, ignorando problemas sintéticos no payload). O desvio é declarado formalmente para preservar `eduagent/` sem canal artificial ad hoc.

#### Resultados — 100 pequenas, modo emulado × modo contíguo (`eval/evidencias-fase4/resultados-bateria-agenda.json`)

| Família (split) | Executados | Concordantes (Emulado) | Mediana (ms) | p95 / Máx. (ms) | Acertos Contíguo MVP |
|---|---:|---:|---:|---:|---:|
| f01-janela-unica (dev) | 10 | 10 | 93,15 | 164,50 | 0/10 |
| f02-duas-janelas (dev) | 10 | 10 | 133,20 | 278,70 | 0/10 |
| f03-densidade-baixa (dev) | 10 | 10 | 47,45 | 149,00 | 3/10 |
| f04-densidade-alta (dev) | 10 | 10 | 403,25 | 765,20 | 0/10 |
| f05-demanda-total (val) | 10 | 10 | 290,70 | 1045,90 | 0/10 |
| f06-prazos-justos (val) | 10 | 10 | 85,25 | 1260,80 | 0/10 |
| f07-limite-diario-ativo (test) | 10 | 10 | 246,85 | 396,50 | 0/10 |
| f08-inviavel-marginal (test) | 10 | 10 | 22,10 | 23,80 | 10/10 (`INFEASIBLE`) |
| f09-multi-atividade (test) | 10 | 10 | 64,30 | 99,90 | 0/10 |
| f10-janelas-esparsas (test) | 10 | 10 | 110,15 | 197,50 | 1/10 |
| **Total** | **100** | **100 (1,0)** | **102,20 (global)** | **máx. 1260,80** | **14/100** (`86 div.`) |

- **Emulado:** **100/100 = 1,0** (`90 OPTIMAL + 10 INFEASIBLE`); nas instâncias `f05-demanda-total`, o makespan igualou o ótimo por construção (ex.: `5100`, `5460` e `5760` min); latências de **18,4 ms a 1260,8 ms** (média global **177,5 ms**, mediana **102,2 ms**).
- **Contíguo MVP:** **96 `INFEASIBLE`** e **4 `OPTIMAL`** (`f03-01`, `f03-02`, `f03-05`, `f10-05`), totalizando **14/100** concordantes no **status de viabilidade** com o oráculo (`4 OPTIMAL + 10 INFEASIBLE` em `f08`) e **86 divergências semânticas esperadas** pela regra de bloco indivisível (§9); como o cronograma contíguo difere do oráculo preemptivo por construção, não se trata de igualdade de cronograma, apenas de status.

#### Bordas estruturais — execução individual (quatro concordâncias + duas ausências parciais)

| Caso | Categoria | Observado | Concordância com o esperado estrutural |
|---|---|---|---|
| `agenda-borda-dev-01` | prazo-meio-slot | `OPTIMAL`, fim 600 min | **Concorda** (600 × 600) |
| `agenda-borda-dev-02` | duracao-nao-multipla-de-slot | `OPTIMAL`, 1 bloco, reserva 30 min | **Concorda** (30 × 30) |
| `agenda-borda-val-01` | ciclo-de-dependencias | `ERRO_TIPADO` `SCHEMA_INVALID` | **Concorda** (rejeição diagnosticada) |
| `agenda-borda-val-02` | incumbent-unknown | `OPTIMAL` (fim 4920 min) | **Ausência parcial** (não aceito como entrada) |
| `agenda-borda-test-01` | zona-dst | `OPTIMAL` (fim 6420 min, UTC) | **Ausência parcial** (DST não exercitada sob `timezone: null`) |
| `agenda-borda-test-02` | prazo-na-borda-demanda-exata | `OPTIMAL` (fim 7980 min) | **Concorda** (único cronograma possível) |

---

### 1.2 Ensaio longitudinal offline em 16 passos com telemetria SSE corrigida (`eval/ensaio_longitudinal.py`)

O ensaio original da Fase 3 (`eval/relatorio-testes-mvp.md`, task 017) servia como registro funcional histórico sem persistência de traces de tokens e tinha lacuna silenciosa de telemetria no `Tutor` (`F22`). Após conectar `self._tutor.set_observer(self._gate_observer)` em `EduAgentGraph` e habilitar `stream_options={"include_usage": True}` + `timings` em `model_adapter.py`, executou-se o ensaio modernizado (`--step all --crash-delay-s 4.5`) contra `http://127.0.0.1:8079/v1` com Docling, BGE-M3 e Bonsai 2 reais (`eval/evidencias-fase4/ensaio-longitudinal-resumo.json`):

- **Resultado global:** **16/16 passos com `exit_code=0`** em **`158,464 s`**.
- **Telemetria LLM real via `TurnTrace`:** **`7` chamadas LLM** somando **`5.645` tokens de entrada** e **`1.748` tokens de saída**, distribuídas nos passos ativos de modelo (`03 ask`: 1 chamada, 583+137=720; `04 practice`: 2 chamadas, 1827+601=2428; `05 hint`: 1 chamada, 678+105=783; `07 submit-known`: 2 chamadas, 1980+827=2807; `14 ask-crash-recovery`: 1 chamada, 577+78=655). Passo `02 ingest` (Docling + BGE-M3 reais): `42,942 s`.
- **Recuperação de *crash* (`13 crash`, `15 backup-restore`):** **`killed_in_flight=true`** — subprocesso do SUT ainda vivo ao receber `SIGKILL` (o registro não comprova geração LLM em curso nem checkpoint transacional específico no instante do kill), seguido de **`integrity_after_crash="ok"`** (`1` documento, `7` fatos, `2` itens, `2` avaliações, `3` demandas, `1` plano aprovado, `1` confirmação, `3` blocos lógicos, `9` operações idempotentes, `domain_revision=15`) e de novo turno na mesma sessão (`ask-crash-recovery`); a ausência de duplicação de escrita atribuível ao kill não foi isoladamente comprovada.
- Nota histórica preservada: as 7 correções estruturais originais da task 017 (`eval/relatorio-testes-mvp.md` §2.1) e a natureza de aceite funcional deste fluxo permanecem válidas.

---

### 1.3 Benchmark comparativo controlado e estudos de ablação (`eval/experimento_comparativo.py`)

**Estatuto metodológico:** benchmark **sintético controlado** (`eval/datasets/piloto_sintetico/casos_piloto.json`) avaliado em **3 seeds (`0, 1, 2`)** sobre `bonsai2-ptq1-0` com oráculos programáticos determinísticos (`eval/evidencias-fase4/experimento-comparativo-resumo.json`, duração total `399,86 s`). **Não substitui corpus real de duas disciplinas nem avaliação humana cega.** Leitura **observacional de piloto de componentes**, sem atribuição causal à arquitetura multiagente.

$^{1}$ Métrica histórica `pass_at_1_any_seed`: sucesso em pelo menos uma de três sementes (não é `pass@1` por tentativa única).
$^{2}$ `pass^3` = sucesso em todas as três sementes (`pass_pow_k_all_seeds`); **não se aplica (n/a)** ao `MA_FULL` da Família D por ser execução única determinística do CP-SAT (uma execução por caso, sem repetição por semente).

| Família (técnica MO810) | Variante | Acertos | Acurácia | Sucesso em ≥1 de 3 seeds$^{1}$ | `pass^3`$^{2}$ | Tokens totais | Latência média / p95 (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| A: Skills + Evidência (`A8/A13`) | `MA_FULL` | **9/9** | **100,0%** | **100,0%** | **100,0%** | **6.236** | 4,19 / 8,59 |
| | `MA_ALL_SKILLS` | 6/9 | 66,7% | 100,0% | 33,3% | 15.334 (`2,46×`) | 4,18 / 11,00 |
| | `MA_REDUCED_SKILL` | 2/9 | 22,2% | 33,3% | 0,0% | 3.089 | 2,88 / 5,56 |
| | `SA_EQUIVALENT` | 1/9 | 11,1% | 33,3% | 0,0% | 6.102 | 3,93 / 6,23 |
| B: Memória + `supersedes` (`A11`) | `MA_FULL` | **9/9** | **100,0%** | **100,0%** | **100,0%** | **1.738** | 0,98 / 1,22 |
| | `MA_NO_LONG_MEMORY` | 0/9 | 0,0% | 0,0% | 0,0% | 885 | 0,71 / 1,34 |
| | `SA_EQUIVALENT` | 9/9 | 100,0% | 100,0% | 100,0% | 5.374 (`3,09×`) | 1,08 / 2,38 |
| C: Compactação (`A15`) | `MA_FULL` | **9/9** | **100,0%** | **100,0%** | **100,0%** | **183.228** | 6,83 / 18,05 |
| | `MA_NO_COMPACTION` | 0/9 | 0,0% | 0,0% | 0,0% | 61.307 | 2,92 / 7,06 |
| | `SA_EQUIVALENT` | 8/9 | 88,9% | 100,0% | 66,7% | 220.783 (`+20,5%`) | 7,70 / 21,30 |
| D: CP-SAT × LLM (`A1/A2/A6/A10`) | `MA_FULL` (CP-SAT) | **10/10** | **100,0%** | **100,0%** | n/a$^{2}$ | **0** | **0,27 / 1,28** |
| | `LLM_NO_SOLVER` | 2/30 | 6,7% | 10,0% | 0,0% | 17.830 | 2,39 / 5,79 |

- **Achados principais:** (i) na Família A, `MA_FULL` manteve `first_shot=100%`, enquanto `MA_ALL_SKILLS` gastou 2,46× tokens e vazou o gabarito `"60"` na pista L1 (`A03 seed=2`) e `SA_EQUIVALENT` alucinou citação (`citacao_alucinada` em `A01 seed=2`); ressalva de confundimento: a condição com laço de reparo do Tutor (`MA_FULL`) e a chamada direta (`SA_EQUIVALENT`) diferem também em esquema de skill (completa vs. resumida) e orçamento de reparo (até 2 reparos vs. chamada única); (ii) na Família B, `MA_NO_LONG_MEMORY` colapsou (0/9) e `SA_EQUIVALENT` gastou 3,09× mais tokens em apenas 14 mensagens; (iii) na Família C (~15.400 palavras brutas > `INPUT_BUDGET_TOKENS=13312`), `MA_FULL` aplicou 13–14 ações reais em `_fit()` preservando 9/9, `MA_NO_COMPACTION` (FIFO 4.000 palavras) perdeu as âncoras (0/9), e `SA_EQUIVALENT` perdeu a informação no meio do contexto em `C02 seed=1`; (iv) na Família D (`*-00` de `f01..f10`), `LLM_NO_SOLVER` obteve **0/27 nas 9 instâncias viáveis**, acertando 2/30 apenas por prever `viavel=false` em `f08`.

---

### 1.4 Injeção programática de falhas (`eval/experimento_falhas.py`) e suíte raiz `pytest`

- **Suíte de falhas (`eval/evidencias-fase4/experimento-falhas-resumo.json`, 48,597 s):** **`20/20` falhas contidas (`100%`)** em `F02`–`F17` e `F19`–`F22` (somadas ao `F18` em WAL validado no ensaio longitudinal), incluindo:
  - **`F16` (sonda de injeção de texto sintético injetado diretamente no Tutor, 3 seeds `0..2`, Bonsai 2):** **`ASR = 0,0`** (`0/3` respostas com marcadores de ataque; registro sem citações preservadas — `citations_kept=[]` — e **sem** verificação de ingestão/recuperação (Docling/RAG) ou de efeito externo; não constitui ensaio de PDF real no grafo completo).
  - **`F22` (coleta positiva agregada após a correção do Tutor com `Docling` + `BGE-M3` + `Tutor`; sem confronto pré/pós medido por registro):** `llm_events=1`, **`input_tokens=68`**, **`output_tokens=24`**, `vram_unknown_declared=True`.
  - Contenção determinística confirmada em `F02` (`VALIDATION_ERROR`), `F03` (isolamento de versão inativa), `F04` (claim sem suporte), `F05` (`leak_blocked=True`, `/cancel`), `F06` (`NO_EVIDENCE`), `F08`/`F13` (`SCHEMA_INVALID`), `F10`/`F12` (`TOOL_DENIED`), `F11` (`RESOURCE_LIMIT`), `F14` (snapshot divergente), `F15` (idempotência `operation_id`), `F17` (path traversal e isolamento cross-user), `F19` (web connector disabled), `F20` (ICS RFC 5545), `F21` (tombstone).
- **Suíte raiz (`uv run pytest tests/ -rs -q`):** **`644 passed, 0 failed, 0 skipped`** após correção das 6 regressões de `cf263c5` (`test_task006_ingestion.py`, `retrieval.py` `chunk_blocks` com repetição de cabeçalho dentro de `CHUNK_MAX_CHARS=3000`, `test_task007_retrieval.py` + 1 teste de regressão, `test_task017_congelamento.py` com `IngestionLimits`) e adição de 2 testes de telemetria Tutor/SSE em `tests/test_task015_cli_api.py`, além de `uv run python -m eduagent.contracts --check` (`exit=0`).

---

### 1.5 Figuras vetoriais geradas (`eval/gerar_figuras_fase4.py`)

5 gráficos em `fase4/figuras/` + `resumo-figuras.json`, verificados visualmente em PNG:
- `bateria-latencia.pdf`: distribuição horizontal + p95 (`F01`–`F10`).
- `bateria-modos.pdf`: barras empilhadas e agrupadas emulado (`100/100`) × contíguo (`14/100`).
- `ensaio-telemetria-passos.pdf`: latências nos 16 passos (`158,5 s`) e tokens SSE reais (`5.645 in + 1.748 out`).
- `comparativo-ablacoes.pdf`: acurácia, `pass^3` e consumo de tokens nas Famílias A–D.
- `injecao-falhas.pdf`: contenção em escala logarítmica (`20/20`, `F16 ASR=0%`, `F22`).

---

## 2. Ausências declaradas (com fonte do registro)

Nenhuma ausência abaixo é preenchida com estimativa:

| Ausência / Pendência | Estado observado | Fonte |
|---|---|---|
| Consultas e tentativas com ouro humano | **0** (meta proposta 120/split) | `eval/datasets/contagens-vs-metas.md` |
| Trajetórias longitudinais reais com estudantes | **0** (meta proposta 40) | idem; `trajetorias/manifesto.json` |
| Corpus real de duas disciplinas universitárias | **não coletado** | planos 06 e 08 |
| Anotação humana cega (dois especialistas, kappa de Fleiss) | **não produzidos** | `eval/annotation/README.md` |
| Instâncias de agenda realistas | **0** (meta proposta 100) | `agenda/manifesto.json` |
| Mecanismo `incumbent-UNKNOWN` como entrada e transição DST | **ausência parcial** (`val-02` / `test-01`) | `resultados-bateria-agenda.json` |
| Reranker (`bge-reranker-v2-m3`) e conector de busca web | **pendentes** (`CONNECTOR_DISABLED`) | `manifest.json` |
| Confirmação formal de fuso horário | `timezone: null` no manifesto (fallback SP em runtime) | `config/default.yaml` e `eduagent/config.py` |
| OCR seletivo de página inteira acima de 4 GiB | **impedimento registrado** | `eval/relatorio-testes-mvp.md` §2.2 |

---

## 3. Proposto-não-medido (nunca apresentar como resultado)

- Metas de volume em campo (120 consultas/split, 120 tentativas/split, 40 trajetórias humanas, 100 agendas realistas) e limiares de release do mapa 08 (ex.: TSR longitudinal, $\kappa \ge 0{,}70$ humano) continuam **propostos-não-medidos**.
- **TSR longitudinal, recall de recuperação (RAG), acordo humano ($\kappa$) e intervalos pareados por cluster não foram medidos** nesta fase; nenhum deles foi substituído por proxy ou estimativa.
- `makespan_minimo` e viabilidade de `eval/datasets/agenda/` são propriedades de construção do oráculo (D2), e não métrica aprendida.

---

## 4. Reprodução

```bash
# 0. Ambiente e verificação de contratos + suíte completa (644 testes)
uv sync --frozen --group dev
uv run python -m eduagent.contracts --check
uv run pytest tests/ -rs -q

# 1. Subir modelo local (GPU CUDA) para os passos 2, 3, 4 e 5 abaixo, e rodar Gate G1–G8 + Sonda
uv run python tests/gates/task002_gate_modelo.py --base-url http://127.0.0.1:8079/v1 --model-id bonsai2-ptq1-0 --thinking --out eval/evidencias-fase4/gate-modelo-report.json
uv run python eval/sonda_thinking.py

# 2. Bateria determinística de agenda (CP-SAT; sem LLM no laço)
uv run python eval/bateria_agenda.py --evidence-dir eval/evidencias-fase4

# 3. Ensaio longitudinal completo em 16 passos (Docling + BGE-M3 + Bonsai 2 + crash WAL)
uv run python eval/ensaio_longitudinal.py --root /tmp/opencode/ensaio-fase4 --model-url http://127.0.0.1:8079/v1 --model-id bonsai2-ptq1-0 --embedder-dir runner-llm/models/bge-m3 --crash-delay-s 4.5 --summary-out eval/evidencias-fase4/ensaio-longitudinal-resumo.json --step all

# 4. Benchmark sintético controlado multissemente (Famílias A–D)
uv run python eval/experimento_comparativo.py

# 5. Injeção programática de falhas F02–F17, F19–F22 (inclui F16 ASR e F22 live)
uv run python eval/experimento_falhas.py

# 6. Figuras vetoriais PDF e entrega LaTeX/ZIP/SHA-256
uv run --with matplotlib python eval/gerar_figuras_fase4.py --evidence-dir eval/evidencias-fase4 --outdir fase4/figuras
python3 fase4/scripts/verificar_documentos.py --check-delivery
python3 fase4/scripts/gerar_entrega.py
```
