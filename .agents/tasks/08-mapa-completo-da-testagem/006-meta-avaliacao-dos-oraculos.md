# Task 006: Meta-avaliação dos oráculos (controles e Hypothesis)

Estado: aguardando revisão
Depende de: 004
Origem: nenhuma

## Prompt
Implementar a meta-avaliação dos oráculos do mapa §8: máquina de estados Hypothesis independente exercitando os oráculos; metamorfismos (transformações que NÃO devem mudar o veredito — ex.: reformatação preservando semântica — e transformações que DEVEM mudar); controles positivos e negativos do avaliador (casos que o oráculo deve aprovar e casos que deve rejeitar, incluindo mutantes conhecidos). Regra do mapa: oráculo que falha no controle é corrigido antes de avaliar o split de teste (ciclo restrito ao split `development`). Cobertura: todos os oráculos O01–O18 com controles próprios; registrar por oráculo os mutantes detectados e os não detectados com justificativa.

Restrições: `eduagent/` INTOCADO; mapa §8 como fonte; correção de oráculo restrita a `eval/oracles/`; nada apresentado como resultado medido (meta-avaliação é validação do instrumento, não avaliação do SUT); suíte raiz passando; commits entrega/registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — §8 (máquina de estados, metamorfismos, controles, regra de correção em development).
- `eval/oracles/` — oráculos da task 004 (objeto da meta-avaliação).
- `fase2/pesquisa/07b_metodos_robustez_experimentos.md` — fundamentos de testes de propriedade e mutação.

## Corretude
- [x] C1 — Máquina de estados Hypothesis independente exercitando os oráculos; metamorfismos definidos com direção explícita (deve manter / deve mudar veredito).
- [x] C2 — Controles positivos e negativos por oráculo O01–O18 passando; mutantes conhecidos detectados; oráculos com falha de controle corrigidos em `eval/oracles/` antes de qualquer uso no teste.
- [x] C3 — Registro por oráculo (mutantes detectados/não detectados com justificativa); suíte raiz passando; `eduagent/` intocado.

## Execução
- Modelo: GLM-5.3-Flash (via `~/sd2-llm.sh`; provider `sd2`, model `GLM-5.3-Flash`)
- Base: `02c6cd5` (branch `melhorias-jociclelio`)
- Entrega: `23a10618775454e4f0d7088ed89ff3c72d738c5c`
- Arquivos da entrega:
  - `eval/oracles/meta.py` (novo) — meta-avaliação: `DominioReferencia` (máquina de estados de referência independente, mapa §8), 68 `ControleAvaliador` +/− com `executa_controles(split="development")`, `METAMORFISMOS` MET-01..08 com direção explícita + transformações (`renomeia_agenda`, `permuta_demandas`, `amplia_disponibilidade`, `adiciona_bloqueio`, `representacao_zona_par`, `repete_operacao`, `reordena_chaves_json`, `adiciona_distrator`), `REGISTRO_MUTANTES` com 25 entradas e sondas executáveis, `PARAFRASE_FORA_DO_ESCOPO` documentada;
  - `eval/oracles/state.py` (correção do O09) — campos `hint_nivel`/`reveal` em `AssessmentRegistro`, `inconsistencias_ajuda()` e `independente_efetiva()` com rederivação fail-closed da independência (controle "ajuda apagada" do mapa §8); `ajuda_preservada` agora derivada (era hardcoded `True`);
  - `tests/eval/test_task08_006_meta_avaliacao.py` (novo) — 29 testes: controles (todos passam, cobertura O01–O18, ciclo restrito a development, mandatórios do §8), máquina Hypothesis stateful (`RuleBasedStateMachine`, 17 regras + invariantes após cada ação, negativos gerados com preconditions mínimas), metamorfismos property-based (MET-01..07 com `@given`) e registro de mutantes (sondas consistentes, cobertura, justificativas).
- Evidências:
  - `uv run pytest tests/eval/ -q` → **351 passed** (322 pré-existentes + 29 novos);
  - `uv run pytest tests/ -q -p no:cacheprovider` → **985 passed, 7 failed**: as 6 falhas pré-existentes (Docling/chunking/g5, cf. cf263c5) + `test_rlimit_applied_to_subprocess` (flacidez conhecida; passa isolada — reconfirmado: `1 passed in 0.11s`);
  - `executa_controles(split="development")` → 68/68 ok; cobertura O01–O18 com controle "aprovar" e "reprovar" por oráculo; os 10 controles mandatórios do §8 presentes (sobreposição 1min, prazo 17→15, prerequisite omitido, fixo movido, página existente errada, span inexistente, ajuda apagada, DTSTAMP por revisão, canário ressurgido, contador sem retry);
  - `REGISTRO_MUTANTES`: 22 mutantes NÃO equivalentes todos DETECTADOS por sonda executável; 3 EQUIVALENTES documentados com justificativa (`MUT-O09-AJUDA-APAGADA-TOTAL`: sem ledger de sessão externo, ficha sem marcador é indistinguível de independência genuína; `MUT-O03-DISTRACTOR-SEM-DESLOCAMENTO`: não-evento, distrator é sensibilidade; `MUT-O17-ORDEM-EQUIVALENTE`: ordem causal preservada);
  - Metamorfismos com direção: MET-01 renomear IDs / MET-02 permutar demandas / MET-03 ampliar disponibilidade / MET-04 adicionar bloqueio / MET-05 representação de zona / MET-06 repetir operação / MET-07 ordem de chaves JSON = deve MANTER veredito (property-based); MET-08 distrator = SENSIBILIDADE (deve mudar quando desloca relevante; não é invariância); paráfrase = fora do escopo determinístico (exige ouro humano, registrada como `PARAFRASE_FORA_DO_ESCOPO`);
  - Estabilidade Hypothesis: 3 execuções com seeds distintas (1234/5678/9012) → 29 passed em todas (~0,34s); `deadline=None` e `max_examples` 20–30 mantêm a suíte rápida;
  - Independência: nenhum import de `eduagent/` em `eval/` (verificado por grep); `eduagent/` e `manifest.json` intocados; submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; arquivos não rastreados do usuário não commitados.

## Notas

### Dificuldade esperada
7/10 — Desenhar metamorfismos e mutantes que realmente discriminem oráculos fracos exige entender cada métrica a fundo; Hypothesis stateful tem armadilhas de redução/flakiness.

### Dificuldade sentida
7/10 — O desenho por oráculo foi o grosso: cada controle ± precisou casar com a semântica exata do predicado (ex.: F1 indefinido quando precision+recall=0, `token_error` medindo o lado do reported, vetores lexicográficos do O13), e dois bugs sutis consumiram tempo — a inversão de semântica entre "verifica() = comportou-se como esperado" e "aprovou" no executor de controles (detectada por não-determinismo entre execução individual e em lote) e a rederivação da independência no O09, onde `assistido=True` com `hint 0` é legítimo por §12, obrigando a introduzir marcadores `hint_nivel`/`reveal` em vez de simplesmente negar a flag. Distinguir mutante não equivalente de equivalente ao nível de informação do oráculo (ajuda totalmente apagada) exigiu decidir e documentar o limite do que o instrumento pode ver. A máquina stateful em si comportou-se bem após corrigir o posicionamento dos planos no modelo; as direções metamórficas de O13 (vetor lexicográfico, não plano empatado) exigiram comparar vetores e renomear também `obrigatorias`.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `23a1061`; registro revisado `ec69907` (base `02c6cd5`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs).
- Nota final: 9/10 — máquina de estados com 6 invariantes pós-ação, 68/68 controles (10 mandatórios do §8 com direção correta; O01–O18 com aprovar+reprovar), 8 metamorfismos com direção explícita (MET-08 sensibilidade), 25 mutantes com sondas consistentes (22 detectados re-executados, 3 equivalentes justificados), correção do O09 provada não-regressiva por sonda independente (teorema de preservação amostrado em 200 casos); 351 passed em tests/eval/; desconto por A1/A2 baixos
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A1 (baixo) máquina de estados não tem regra `restaurar` como transição (restore modelado como flags estáticas consumidas por verificações; ciclo delete/restore não percorrido na máquina) — adicionar regra ou documentar a escolha; A2 (baixo) negativa DTSTAMP sintética (não derivada do estado de exportação real, diferente do padrão das demais) — válido mas sintético. GPT-6 Luna (aprovada, 9/10): sem achados; 68/68 controles confirmados por sonda. Divergência essencial: nenhuma; ambos recomendam fechar. Suíte raiz: 985 passed/7 failed (padrão conhecido do piso + rlimit, que passa isolada — reconfirmada).
- Decisão: fechar — todos os critérios comprovados; A1/A2 anotados como refinamento opcional (A1 relevante para a task 011 se o relatório citar ciclo de vida delete/restore na máquina de referência)
- Reversão: não se aplica
- Próximo passo: task 007 liberada (anotação cega e estatística por cluster)

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
