# Task 004: Validar decisões do testbed, remissão à etapa 8 e consolidar

Estado: pendente
Depende de: 003
Origem: nenhuma

## Prompt
Fechar a etapa 7 (consolidação final do plano): (1) Conferir que as decisões para a implementação do testbed estão presentes e fiéis aos relatórios no documento 07: verificadores determinísticos e fixtures positivas/negativas primeiro, avaliações semânticas depois; validação de avaliadores com mutações conhecidas; instrumentação de sistema e controlador; separação de teste de fronteira, E2E, mock conectado e smoke real; congelamento de estimandos, clusters, thresholds/margens e seeds antes do teste final; não-inferioridade exigida por IC compatível com a margem (não apenas p>.05). (2) Conferir que a remissão "a etapa 8 (mapa normativo de testagem) fixa contratos, registro, comandos e plano de execução" é coerente com `fase2/documentos/08_mapa_completo_da_testagem.md` e que o documento 07 NÃO reproduz decisões que pertencem à etapa 8. (3) Registrar na task o resumo consolidado das conferências 001–003 e as pendências herdadas (decisões operacionais na etapa 8; nenhum limiar apresentado como medido). (4) Conferir o registro do documento 07 no índice da entrega `fase2/documentos/11_indice_da_entrega.md`, ajustando apenas se necessário. (5) Rodar `python3 fase2/scripts/verificar_documentos.py` (e `--check-delivery` apenas se houver alteração documental pendente de publicação).

Restrições: documentos das etapas 1–6, relatórios 07a/07b e `08_mapa_completo_da_testagem.md` INTOCADOS; correções no documento 07 e no índice somente em dif mínimo com justificativa; nada apresentado como resultado medido; prosa em português; verificador deve passar ao final; commits de entrega e registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/07_metodologias_de_testagem.md` — documento consolidado (entregável): decisões do testbed e remissão à etapa 8.
- `fase2/pesquisa/07a_metodos_qualidade.md` e `fase2/pesquisa/07b_metodos_robustez_experimentos.md` — fontes das decisões (intocados).
- `fase2/documentos/08_mapa_completo_da_testagem.md` — etapa 8, para conferência de não-duplicação e não-contradição (intocado).
- `fase2/documentos/11_indice_da_entrega.md` — índice da entrega (entrada da etapa 7).
- `fase2/scripts/verificar_documentos.py` — verificação documental.

## Corretude
- [x] C1 — Decisões do testbed presentes e fiéis aos relatórios (ordem determinístico→semântico, mutações, instrumentação, níveis de teste, congelamento pré-teste, não-inferioridade por IC).
- [x] C2 — Remissão à etapa 8 coerente e sem duplicação de conteúdo normativo do mapa; índice da entrega correto.
- [x] C3 — Resumo consolidado das conferências 001–003 registrado com pendências como ausência; verificador passa; commits entrega/registro separados; documentos-fonte intocados.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2)
- Base: 09d4b6abba7b5ef761069e1fcf0603fca287042b (branch `melhorias-jociclelio`)
- Entrega: sem alteração de artefatos — as decisões do testbed no documento 07 estão presentes e fiéis aos relatórios, a remissão à etapa 8 é coerente sem duplicação, e o índice da entrega já registra a etapa 7 corretamente; nenhuma correção foi necessária.
- Arquivos da entrega: nenhum (task de verificação; apenas este registro foi commitado).
- Evidências:
  - C1 (decisões do testbed, doc 07 linha 38, conferidas contra 07a/07b intocados):
    (a) "verificadores determinísticos e fixtures positivas/negativas primeiro; só depois avaliações semânticas" — 07a:37 ("Executar primeiro todos os checks determinísticos baratos"), 07a:319 (controles com casos conhecidos), 07b:58 ("controles positivos/negativos" dos oráculos), 07a:105 e 07a:358 (humanos/semântica após verificadores e meta-avaliação); "fixtures positivas/negativas" é formulação equivalente de "controles positivos/negativos".
    (b) "validar o avaliador com mutações conhecidas" — 07a:319 ("Oráculo que não rejeita a mutação deve ser corrigido antes da execução final") e 07b:58 ("Mutation testing focalizado testa sensibilidade dos verificadores").
    (c) "instrumentar tanto o sistema quanto o controlador para detectar subcontagem" — 07b:53–55 (ledger do controlador; telemetria com "contadores e relógio do harness/proxy de fronteiras" contra "não somar somente os spans que o sistema escolheu emitir") e 07b:165 (contador ausente detectado pelo auditor, não "consertado").
    (d) "separar teste de fronteira, E2E, mock conectado e smoke real" — 07b:31 (fronteira controlada), 07b:274 ("duas camadas de falha (fronteira e ponta a ponta)"), 07b:236 ("Offline, connected com mocks/snapshots e smoke real permanecem condições identificáveis") e 07b:153/175 (smoke real como evidência de integração distinta).
    (e) "congelar estimandos, clusters, thresholds/margens e seeds antes do teste final" — 07a:317/160 (congelar política, tolerâncias, limiares), 07b:234 ("congelar essa escolha antes de executar", seeds), 07b:248 (estimando micro/macro com pesos congelados, reamostragem por cluster), 07b:250 (método de IC avaliado antes do congelamento) e 07b:270 (margens e regra congeladas).
    (f) "não inferioridade requer IC compatível com a margem, não apenas p>.05" — 07b:270 ("exigir que o IC pertinente exclua perdas inaceitáveis"; "p>.05 numa comparação de qualidade não prova preservação").
  - C2 (remissão à etapa 8): a frase final do doc 07 ("A etapa8 fixa contratos, registro, comandos e plano de execução") corresponde exatamente à estrutura do mapa 08: contratos (§1 SUTAdapter, §7 FaultPlan), registro (§3 schemas CaseRecord/GoldRecord/RunRecord/MetricRecord/AnnotationRecord), comandos (§10 CLI `eval.cli`) e plano de execução (§5 algoritmo do runner, com `freeze` em §10). Negação de duplicação por grep: doc 07 não contém SUTAdapter, schemas, comandos, thresholds/margens/seeds numéricos nem plano de execução — apenas princípios de método delegados à etapa 8. Não-contradição: cada decisão do doc 07 tem análogo operacional em 08 (oráculos determinísticos independentes e controles em §2/§8; mutantes conhecidos detectados em §8; controlador com reached/injected/count em §7; fronteira vs E2E em §7; smoke offline/restore em §10; congelamento por `freeze` em §10; IC unilateral com margem e "p>.05 não demonstra equivalência" em §9).
  - C2 (índice): `11_indice_da_entrega.md` linha 13 registra "Metodologias de testagem (07...), com qualidade das saídas (07a) e robustez/experimentos (07b)" com links relativos corretos (`../pesquisa/...` a partir de `documentos/`); coerente com a "ordem recomendada de leitura" (linha 21, que fundamenta decisões em pesquisas 3a/3b/7a/7b). Nenhum ajuste necessário.
  - C3 (resumo consolidado 001–003): task 001 (base 6c05f1c; entrega vazia) validou a tabela de métodos por família — cobertura completa O01–O18, F01–F24 e C18/C19 com fidelidade de fórmulas/oráculos a 07a §§3–9 e 07b §§2–8, bibliotecas com lastro (MemGPT/OR-Tools/MCP/RFC4791/Docling/OCRmyPDF/YouTube captions como reuso declarado de chaves pré-existentes), verificador passed; revisão glm+luna 9/10, fechada. Task 002 (base a40d3c7; entrega vazia) validou o estado bibliográfico — 8 entradas em `references_avaliacao_qualidade.bib` e 13 em `references_robustez.bib`, toda citação do doc 07 rastreável, `zheng2023judge` única na consolidada (entrada com DOI/primaryClass, mantida em `references_robustez.bib` como trilha de consulta do 07b), reuso de chaves registrado, unicidade case-sensitive verificada, verificador passed; revisão glm+luna 9/10, fechada. Task 003 (base ec609ea; entrega 5a57a31, dif mínimo no doc 07: itens 5–6 passaram a identificar a etapa afetada e o item 3 ganhou "aceitas") validou as seis correções exigidas — presentes e fiéis a 07a/07b, sem contradição com docs 04/05/06 e coerentes com o código da v0.1 (`effects.py`, `calendar.py`, `scheduling.py`, `assessment.py`), verificador passed antes e depois; revisão glm+luna 9/10, fechada.
  - C3 (pendências herdadas, registradas como ausência — nada apresentado como medido): as decisões operacionais do testbed (valores de thresholds/margens/seeds, N, orçamento, parser ICS pinado, política de abstinência) pertencem à etapa 8 e lá constam como propostas de ensaio a congelar após piloto (doc 08 §5 "Valores são ensaio e serão congelados depois do piloto"; §9 margem proposta ".03 ... confirmada com especialistas antes do congelamento"); nenhuma foi medida aqui. O mapa 08 declara explicitamente que "PDF/LaTeX experimental não deve preencher resultados antes de execução" e que metas amostrais "não são N comprovadamente suficientes". A etapa 10 (auditoria fina de identidade bibliográfica por chave) permanece pendente por escopo, conforme registrado na task 002.
  - C3 (verificador): `python3 fase2/scripts/verificar_documentos.py` executado na base e ao final — status "passed", exit 0, 39 links locais verificados, `delivery_pending: []` (saídas em /tmp/opencode/verificador_base_004.json). Decisão sobre `--check-delivery`: não executado, pois não houve alteração documental pendente de publicação (nenhum artefato editado nesta task; o verificador já reporta `delivery_pending` vazio). Documentos das etapas 1–6, relatórios 07a/07b, doc 08 e índice intocados (`git status` limpo antes/depois, exceto arquivos não rastreados preexistentes do usuário).

## Notas

### Dificuldade esperada
3/10 — Consolidação sobre conferências anteriores; o risco é deixar passar fronteira difusa entre decisão de método (etapa 7) e contrato de execução (etapa 8).

### Dificuldade sentida
3/10 — Conferência de consolidação sobre duas fontes longas e um mapa normativo, mas direta: cada decisão do parágrafo final do doc 07 tem âncora textual clara em 07a/07b (verificadas por grep + leitura dos trechos), e o risco apontado na dificuldade esperada (fronteira difusa entre decisão de método e contrato de execução) foi controlado pela negação por grep — o doc 07 não contém nenhum artefato normativo da etapa 8 (SUTAdapter, schemas, CLI, valores numéricos). Nenhuma correção foi necessária, o que também reduziu a dificuldade em relação às tasks 001–003.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega — não se aplica (sem artefatos); registro revisado `d286cd4` (base `09d4b6a`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 (após esclarecimento do R1) — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only sobre fluxo documental).
- Nota final: 9/10 — seis decisões do testbed com âncora fiel em 07a/07b, remissão à etapa 8 coerente e sem duplicação (negação por grep independente), resumo 001–003 conferido contra os registros primários, índice correto, verificador passed; desconto por A-01/R1 (cosmético/herdado, resolvido)
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A-01 (baixo, herdado, fora do intervalo) headers `Estado: aguardando revisão` nas tasks 07-001/002/003 vs. decisão `fechar` nos blocos de Revisão — higiene de registro, absorvível em escrita futura. GPT-6 Luna (inconclusiva 7/10 provisória → esclarecimento → aprovada 9/10 final): R1 (médio) resumo 001–003 não validado por não localizar os registros; esclarecido com os paths exatos — bases, entregas (001/002 vazias; 003 `5a57a31`), notas e pendências conferem; R1 resolvido sem divergência restante. Divergência essencial: nenhuma após esclarecimento; ambos recomendam fechar.
- Decisão: fechar — todos os critérios comprovados; entrega vazia legítima; plano 07 concluído com esta task
- Reversão: não se aplica — sem artefatos
- Próximo passo: plano 07 concluído (4/4 tasks fechadas); pendências herdadas registradas (decisões operacionais na etapa 8 como propostas de ensaio; auditoria fina bibliográfica na etapa 10)

Plano: [plan.md](../../plans/07-metodologias-de-testagem/plan.md)
