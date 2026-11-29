# Task 001: Validar a tabela de métodos por família do documento 07

Estado: aguardando revisão
Depende de: nenhuma
Origem: nenhuma

## Prompt
Conferir item a item a tabela de métodos por família de `fase2/documentos/07_metodologias_de_testagem.md` contra os relatórios de pesquisa completos: (1) cada família de saída O01–O18 está coberta por método(s) com fórmulas/denominadores, procedimentos e oráculos fiéis a `fase2/pesquisa/07a_metodos_qualidade.md` (quatorze fontes); (2) cada família de falha F01–F24 e as capabilities C18/C19 estão cobertas conforme `fase2/pesquisa/07b_metodos_robustez_experimentos.md` (dezesseis fontes) — injeção de falhas, propriedade/estado, comparação e inferência; (3) as referências/bibliotecas citadas (ex.: JiWER, BEIR, ALCE, RAGAs, Prometheus, LongMemEval, AgentDojo, Hypothesis, SciPy) correspondem às usadas nos relatórios; (4) nenhum método presente no documento sem lastro nos relatórios e nenhum método dos relatórios essencial omitido sem registro. Se encontrar desvio de fidelidade, corrigir apenas o documento 07 em dif mínimo com justificativa (os relatórios 07a/07b são fontes, não entregáveis a editar).

Restrições: `fase2/documentos/04_mapa_completo_do_sistema.md`, `05_fluxos_resultados_e_falhas.md`, `06_protocolo_de_avaliacao.md` e os relatórios `07a`/`07b` INTOCADOS; nada apresentado como resultado medido (a síntese é especificação, não revisão sistemática nem experimento); IDs O01–O18, F01–F24 permanentes; prosa em português; `python3 fase2/scripts/verificar_documentos.py` deve passar ao final; commits de entrega e registro separados; submódulo `docs/playground-llmagenticsystem` não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/07_metodologias_de_testagem.md` — documento a validar: tabela de métodos por família (O01–O18, F01–F24, C18/C19).
- `fase2/pesquisa/07a_metodos_qualidade.md` — relatório completo de métodos de qualidade por saída (fonte).
- `fase2/pesquisa/07b_metodos_robustez_experimentos.md` — relatório completo de robustez e experimentos (fonte).
- `fase2/documentos/05_fluxos_resultados_e_falhas.md` — IDs O/F de origem, para conferência de correspondência.

## Corretude
- [ ] C1 — Cobertura completa: todas as famílias de O01–O18 e de F01–F24 mais C18/C19 têm método com lastro em 07a/07b; nenhum ID citado fora dos intervalos permanentes.
- [ ] C2 — Fidelidade: fórmulas/denominadores, procedimentos e oráculos do documento 07 correspondem aos relatórios; bibliotecas citadas corretas; omissões ou acréscimos sem lastro registrados (ou corrigidos em dif mínimo).
- [ ] C3 — Caráter de especificação preservado (não revisão sistemática, não resultado medido); verificador passa ao final; documentos-fonte intocados.

## Execução
- Modelo: GLM-5.3-Flash (via sd2)
- Base: 6c05f1c398deeeb69b7f93c259e74ab6233e95c1 (branch `melhorias-jociclelio`)
- Entrega: sem alteração de artefatos — validação item a item não encontrou desvio de fidelidade; documento 07 e relatórios 07a/07b permanecem intactos.
- Arquivos da entrega: nenhum (task de verificação; apenas este registro foi commitado).
- Evidências:
  - C1 (cobertura): união das famílias da tabela confere O01–O18 completo (linhas 1–8 da tabela) e F01–F24 completo (F01/F02; F03/F04; F05/F06/F23; F07–F09/F21; F13/F14; F15/F18/F20/F21; F16/F17/F19; F11/F12/F22/F24; F10/F14/F15), mais C18/C19; nenhum ID fora dos intervalos permanentes; atribuições O/F consistentes com `05_fluxos_resultados_e_falhas.md` e com a matriz de cobertura de 07a §10.1.
  - C2 (fidelidade): fórmulas/oráculos de cada linha conferidos contra 07a §§3–9 (CER/WER sem teto e normalização preservando sinais; EM crítico; F1 micro/macro; ganho linear recall/MRR/nDCG; claims atômicas com sustentação conjunta/individual; kappa ponderado linear; risco–cobertura; replay por prefixos e corte bitemporal occurred_at/recorded_at; tuplas canônicas ICS; enumeração pequena em minutos originais; vetor objetivo lexicográfico; ledger externo/crashpoints; Brier/log loss só com probabilidade genuína) e contra 07b §§2–8 (metamorfismo de disponibilidade/IDs, históricos com modelo sequencial, watchdog, censura de latência, pares clean/fault, split por parentesco, cluster bootstrap pareado, piloto potência/precisão, margem de não inferioridade).
  - C2 (bibliotecas): JiWER, BEIR, ALCE, RAGAs, Prometheus, `zheng2023judge`, scikit-learn, LongMemEval, `guo2017calibration`, `chen2018metamorphic`, RFC5545, SQLite Testing/WAL, Hypothesis, Porcupine, AgentDojo, AgentBench, BFCL multi-turn, OpenTelemetry, Dror, Field/Welsh, SciPy, Lakens, Pineau — todos com lastro direto em 07a/07b (trilhas de 14 e 16 fontes). MemGPT, OR-Tools, MCP, RFC4791 (`daboo2007caldav`), Docling/OCRmyPDF e YouTube captions (`ytcaptions`) não aparecem em 07a/07b, mas são chaves/antecedentes pré-existentes (pesquisa 3 e doc 04), reuso que o próprio doc 07 declara permitido ("chaves já existentes são reutilizadas"); 07a demove explicitamente Docling/OCRmyPDF de prova de qualidade, e a tabela os lista apenas como referências.
  - C2 (bibliografia consolidada): duplicata `zheng2023judge` existe em `references_avaliacao_qualidade.bib` e `references_robustez.bib`, porém `references.bib` consolidado a contém uma única vez (linha 390, com comentário de entrada preferida); verificador reporta `bibliography_unique: 56`.
  - C2 (correções 1–6): item 1 confirmado em doc 06 linha 22 ("Correção de convenção identificada na pesquisa da etapa7"); itens 2–4 confirmados em doc 04 (§ICS linha 170; redutor linha 156 com três tentativas independentes/decidíveis; commit linha 210 com operation_id antes de expected_version); itens 5–6 compatíveis com doc 04 linha 166 e doc 06 linhas 80/82 (contenção ≠ conclusão; TSR com falhas no denominador).
  - C3: doc 07 declara "Pesquisa dirigida não equivale a revisão sistemática ou reprodução dos experimentos publicados"; nenhum número apresentado como resultado medido; documentos 04/05/06 e relatórios 07a/07b intocados (`git status` limpo antes/depois); `python3 fase2/scripts/verificar_documentos.py` → `status: passed` (exit 0).
  - Observação registrada (não é desvio): cadeias de falhas compostas e efeito de interação (07b §7.1) não são ecoadas no parágrafo de decisões do doc 07; aceitável porque os relatórios completos são declarados parte da entrega e as decisões essenciais (fronteira vs E2E, congelamento de estimandos/clusters/seeds, não inferioridade) estão presentes.

## Notas

### Dificuldade esperada
4/10 — Conferência cruzada densa entre síntese e dois relatórios longos; o risco é validar por amostragem e deixar passar família sem método ou biblioteca trocada.

### Dificuldade sentida
4/10 — Conferência cruzada densa como previsto, mas os dois relatórios são bem estruturados (matriz de cobertura em 07a §10.1 e matriz F01–F24 em 07b §7) e o doc 07 declara sua política de reuso de chaves, o que resolveu as aparentes discrepâncias de bibliotecas (MemGPT/OR-Tools/MCP/RFC4791) sem edição; o risco de validar por amostragem foi mitigado verificando todas as linhas e todas as bibliotecas por grep.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega — não se aplica (sem artefatos); registro revisado `7e7e7ba` (base `6c05f1c`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only sobre fluxo documental, sem recursos compartilhados). Registro de falhas/substituições: `luna` falhou 2× (limite de uso do provider); fallback do pool esgotado (`qwen` ECONNREFUSED; `pickle`, `mimo`, `nemotron-super-vl`, `beam`, `deepseek`, `nemotron-lightning` limite free; `minimax`, `longcat`, `glm-free`, `nemotron-ultra` indisponíveis); rodada válida concluída com a retentativa da `luna` quando o provider recuperou.
- Nota final: 9/10 — validação confirmada independentemente pelos dois revisores (cobertura O01–O18/F01–F24/C18–C19 completa, fidelidade de fórmulas, bibliotecas com lastro, verificador passed); desconto por omissões menores de evidência no registro
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A1 (baixo, registro) lista de bibliotecas omite pyBKT, que tem lastro (07a:188) — sem efeito no artefato; A2 (baixo) Docling/OCRmyPDF citados como antecedentes, política de reuso declarada no doc 07 — não é desvio. GPT-6 Luna (aprovada, 9/10): sem achados; cobertura e fidelidade confirmadas por cruzamento com as matrizes dos relatórios e IDs de origem do doc 05. Divergência essencial: nenhuma; ambos recomendam fechar.
- Decisão: fechar — todos os critérios obrigatórios comprovados; task de verificação sem alteração de artefatos (reversão não se aplica)
- Reversão: não se aplica — sem artefatos
- Próximo passo: liberada a task 002 (validar bibliografias e deduplicação)

Plano: [plan.md](../../plans/07-metodologias-de-testagem/plan.md)
