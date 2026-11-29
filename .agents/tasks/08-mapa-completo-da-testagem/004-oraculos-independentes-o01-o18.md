# Task 004: Oráculos independentes O01–O18

Estado: aguardando revisão (entrega 6723d5f)
Depende de: 003
Origem: nenhuma

## Prompt
Implementar cada oráculo de saída O01–O18 de forma INDEPENDENTE do SUT (implementação própria no harness, sem importar a lógica avaliada do `eduagent/`), com checks/gates conforme a tabela do mapa §6 — valores do mapa são thresholds propostos, não resultados. Incluir: CP/CR de claims (cobertura e precisão contra IDs de fonte/claim do ouro); abstinência versus recall (abstinência correta não pune recall indevidamente); regra `value=null` com razão registrada quando o denominador é zero; métricas com unidades e domínios preservados (taxas em [0,1]; CER/WER podem exceder 1; kappa em [-1,1]; log loss sem teto); `N/A` somente com motivo. Medição de artefatos ANTES de qualquer sucesso agregado. Cada oráculo com teste unitário próprio e controles positivos/negativos mínimos (a meta-avaliação completa é da task 006).

Restrições: oráculos independentes (reimplementação a partir da especificação do mapa/etapa 7, não chamada de código do SUT); `eduagent/` INTOCADO; nada apresentado como resultado medido (gates são propostas); IDs O01–O18 permanentes; suíte raiz passando; commits entrega/registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — §6 (tabela de oráculos, checks/gates por saída) e §12 (regras de snapshot/demanda/grade/approval para implementação sem depender de outro arquivo).
- `fase2/pesquisa/07a_metodos_qualidade.md` — fórmulas/denominadores e oráculos por saída.
- `eval/oracles/` — diretório criado na task 001.
- `eduagent/` — especificação do comportamento a partir da qual os oráculos são reescritos (leitura apenas).

## Corretude
- [ ] C1 — Dezoito oráculos implementados de forma independente, cobrindo a tabela do mapa §6, com domínios/unidades corretos e `N/A` condicionado a motivo.
- [ ] C2 — CP/CR de claims contra IDs de fonte/claim, abstinência vs. recall e `value=null` com razão em denominador zero implementados conforme mapa.
- [ ] C3 — Cada oráculo com teste unitário e controles mínimos; nenhuma dependência de código interno do SUT na lógica de julgamento; suíte raiz passando.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade informada pelo runtime)
- Base: ecb640d (branch `melhorias-jociclelio`)
- Entrega: 6723d5f
- Arquivos da entrega: `eval/oracles/` — `_metrics.py` (novo: MetricRecord/denominador zero/flag infinite), `documents.py` (O01), `facts.py` (O02), `retrieval.py` (O03 ranking), `claims.py` (O03 CP/CR), `pedagogy.py` (O04–O08), `state.py` (O09/O13), `memory.py` (O10), `schedules.py` (O11/O12), `ical.py` (O14 + smoke da 001), `resources.py` (O15 — módulo NOVO, fora da lista §2, para dar casa ao oráculo de curadoria), `effects.py` (O16), `traces.py` (O17), `bundle.py` (O18), `histories.py` (enumeração de históricos §2/§7), `__init__.py`; testes: `tests/eval/test_task08_004_oraculos_o01_o08.py`, `tests/eval/test_task08_004_oraculos_o09_o18.py`
- Evidências:
  - C1 — 18 oráculos implementados de forma independente (verificado: nenhum `import` de `eduagent/` em `eval/oracles/`; `sys.modules` sem `eduagent` após importar todos os módulos); fórmulas do mapa §6/§12 e pesquisa 7a com domínios preservados (CER/WER sem teto — teste com CER 2.0; kappa −1.0 sem truncamento; log loss infinita serializada como flag `infinite`, nunca JSON Infinity; `N/A` somente com `missing_reason` — `build_metric`/`razao` rejeitam zero automático);
  - C2 — CP/CR de claims contra IDs de fonte/claim (ref inválida entra no denominador com crédito zero; citação relevante = apoia sozinha OU é necessária), abstinência vs recall (queries sem ouro vão ao estrato de abstinência; respondível sem ranking conta 0; abstenção correta não recebe CP=1), `value=null` com razão em denominador zero (schema estrito validado);
  - C3 — controles positivos/negativos por oráculo (mutantes do mapa §8 detectados: página existente errada, sinal trocado, promoção silenciosa, duplicata 1:1, citação irrelevante, erro crítico creditado, gabarito sem origem, verso vazado, early reveal, insistência pós-pedido, κ indefinido ≠ 1, correção ignorada, "com pista" omitido, dura inventada, sobreposição de 1 minuto, duração 17→15, UID/DTSTAMP/VALARM, metadata-only resumido, duplicata/perda, dupla contagem de raciocínio, DB sem WAL); suíte `tests/eval/`: 209 passed (125 anteriores + 84 novos); suíte raiz: 843 passed, 7 failed — as 6 falhas pré-existentes (Docling/chunking, cf263c5) + `test_rlimit_applied_to_subprocess` (flacidez conhecida, 1 passed isolada); nenhuma falha nova;
  - nDCG conferido contra `pytrec_eval` (fixture pequena, dev-dependency); `eduagent/`, `manifest.json`, submódulo, `ui/`, `schemas/` raiz, `fase3/` e `fase4/` intocados (git status confinado a `eval/oracles/` + 2 testes);
  - limitações declaradas: decisões de entailment/rubrica chegam como ENTRADA humana (sem juiz LLM nesta task, meta-avaliação na 006); enumeração O13 limitada por cap → INCONCLUSIVE, nunca certificado; O18 verifica instalação por status LÓGICO (sem apagamento físico); "inclusive assistido" (§12) vs false_favorable independente (7a) resolvido como: favorable aceita assistido, false_favorable exige os três INDEPENDENTES — interpretação documentada no módulo.

## Notas

### Dificuldade esperada
7/10 — Volume alto (18 oráculos) com exigência de independência real da implementação avaliada; o risco é reimplementar por delegação ao código do SUT, invalidando o oráculo.

### Dificuldade sentida
7/10 — Volume real de 18 oráculos em uma task só, com necessidade de extrair as regras de três fontes normativas (mapa §6, §12 e pesquisa 7a) sem contradições automáticas — a tensão "inclusive assistido" (§12) vs "três independentes" (7a) em O09 exigiu decisão interpretativa documentada; o maior risco operacional foram erros próprios de primeira escrita (tupla de retorno em O15, DFS FIFO em históricos, corte de conhecimento em O10) que os próprios testes capturaram antes da entrega. Independência foi trivial de garantir (nenhum momento tentou-se importar o SUT), e a conciliação de fórmulas com domínios não triviais (kappa negativo, log loss infinita, CER > 1) consumiu mais tempo que a mecânica dos oráculos.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `6723d5f` (18 arquivos, +5714/−92); registro revisado `80bab75` (base `ecb640d`)
- Avaliações: GLM-5.3-Flash (sd2): 8/10 (requer correções); GPT-6 Luna (openai): 9/10 (aprovada) — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs).
- Nota final: 8,5/10 — independência real comprovada (grep + sys.modules), 18 oráculos com domínios/unidades corretos, nDCG/recall idênticos a pytrec_eval (sonda independente, max |Δ|≈5.6e-17), CP/CR/abstinência conforme §6, controles +/− por oráculo, 209 passed em tests/eval/ e raiz sem regressão; desconto por A-01/A-02 (gates normativos)
- Parecer: divergência resolvida pela evidência: GLM-5.3-Flash demonstrou A-01 (médio) `eval/oracles/state.py:232-243` — `avalia_replay` compara a mesma função pura com o mesmo input (tautologia; teste não pode falhar; gate "Replay 100%" sem exercício real) e A-02 (médio) `eval/oracles/schedules.py:240-295` — prioridade 1 como posição absoluta no relógio (não proximidade de avaliação confirmada), ramo "≤7 dias" da prioridade 2 ausente, `due` nunca limitado por avaliação confirmada → tabela de O12 diverge do §12 e produzirá falsos falha/sem-check na comparação com o SUT; ambos têm correção delimitada. Achados baixos incluídos na mesma passada: A-03 `ical.py:384` (`"VALUE=DATE" in params` testa chave, sempre falso), A-04 `bundle.py:157` (`is not False` aprova mutante não executado), A-05 teste com nome maior que a prova (stub de tokenizer). GPT-6 Luna (sem achados) confirmou independência, fórmulas de ranking, CP/CR, domínios e a legitimidade de `resources.py` para O15; raiz 844 passed/6 failed no ambiente dela (flacidez ausente).
- Decisão: corrigir — subtask 004-1: (A-01) replay real incremental-com-estado vs. lote, ou renomear/documentar como determinismo e deferir replay de campanha com registro da limitação; (A-02) alinhar a escada de prioridades e o `due` de O12 ao §12 (ou justificar/documentar divergência no módulo); (A-03/A-04/A-05) correções pontuais na mesma passada.
- Reversão: não se aplica — entrega preservada
- Próximo passo: executar 004-1; task 005 liberada após resolução da família 004
- Acompanhamento da família: **resolvida por subtasks** — 004-1 fechada (glm 9/10; luna 8/10 com condição C3 resolvida por verificação do master — rlimit 1 passed isolada; entrega `d0b227c`, registro `2ead4d1`); nota original desta task (8,5/10) e decisão (corrigir) preservadas como histórico; A-06/A-07 cosméticos anotados como opcionais

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
