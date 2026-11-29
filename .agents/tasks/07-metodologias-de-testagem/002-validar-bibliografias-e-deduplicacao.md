# Task 002: Validar bibliografias novas, reutilização de chaves e deduplicação

Estado: aguardando revisão
Depende de: 001
Origem: nenhuma

## Prompt
Conferir o estado bibliográfico da etapa 7: (1) as referências novas da pesquisa estão em `fase2/pesquisa/references_avaliacao_qualidade.bib` e `fase2/pesquisa/references_robustez.bib` e toda citação do documento 07 tem entrada rastreável; (2) chaves reutilizadas de bibliografias anteriores (`references_arquitetura.bib`, `references_pedagogia.bib`) não são contadas como evidência independente nos relatórios/documento (registro de reuso presente); (3) a duplicata `zheng2023judge` está removida da bibliografia consolidada `fase2/references.bib`, prevalecendo a entrada de `references_avaliacao_qualidade.bib` (com DOI e `primaryClass`); (4) chaves únicas e case-sensitive em todos os `.bib` envolvidos, sem entradas órfãs citadas sem entrada no `.tex` (a auditoria fina de identidade é da etapa 10 — aqui confere-se deduplicação e unicidade, não o parecer por chave). Correção (se necessária) em dif mínimo no arquivo afetado, com justificativa.

Restrições: relatórios `07a`/`07b` e documentos das etapas 1–6 INTOCADOS; edição restrita aos `.bib` e, se indispensável, ao documento 07 em dif mínimo; prosa em português; `python3 fase2/scripts/verificar_documentos.py` deve passar ao final (inclui unicidade case-sensitive de chaves); commits de entrega e registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/pesquisa/references_avaliacao_qualidade.bib` e `fase2/pesquisa/references_robustez.bib` — bibliografias novas da pesquisa 7 (entradas de origem).
- `fase2/pesquisa/references_arquitetura.bib` e `fase2/pesquisa/references_pedagogia.bib` — bibliografias anteriores (chaves reutilizadas).
- `fase2/references.bib` — bibliografia consolidada do relatório (duplicata `zheng2023judge` removida).
- `fase2/documentos/07_metodologias_de_testagem.md` — citações do documento 07 (cobertura de entrada).
- `fase2/scripts/verificar_documentos.py` — verificação de chaves únicas case-sensitive.

## Corretude
- [ ] C1 — Toda citação do documento 07 tem entrada rastreável nos `.bib` de origem; referências novas presentes nos dois arquivos dedicados.
- [ ] C2 — `zheng2023judge` aparece uma única vez na consolidada, com a entrada de `references_avaliacao_qualidade.bib` (DOI e `primaryClass`); reuso de chaves antigas registrado como não-evidência-independente.
- [ ] C3 — Chaves únicas e case-sensitive em todos os `.bib`; verificador passa ao final; correções em dif mínimo com justificativa.

## Execução
- Modelo: GLM-5.3-Flash (provider sd2, via ~/sd2-llm.sh)
- Base: a40d3c76b0676bbcaebb780478584ef33c6989bb
- Entrega: sem alteração de artefatos (estado bibliográfico já conforme os critérios; nenhuma correção necessária)
- Arquivos da entrega: —
- Evidências: auditoria mecânica via Python (regex de chaves BibTeX) sobre os cinco `.bib`: avaliacao 8 entradas, robustez 13, arquitetura 18, pedagogia 18, consolidada 56 — sem duplicata intra-arquivo e sem colisão case-insensitive em nenhum deles. C1: `references_avaliacao_qualidade.bib` (8 novas) e `references_robustez.bib` (13 entradas, incluindo `zheng2023judge` reconsultada pela frente de robustez) presentes; todo backtick do doc 07 casa com chave de algum `.bib` (cheque automatizado: zero sem correspondência), e menções textuais (JiWER, Prometheus, LongMemEval, MemGPT, pyBKT, OR-Tools, RFC5545/4791, SQLite Testing/WAL, Hypothesis, MCP, YouTube captions, Porcupine, Dror, Field/Welsh, SciPy, Lakens, Pineau) mapeiam para entradas existentes. C2: `zheng2023judge` aparece exatamente 1× em `fase2/references.bib`, na entrada de `references_avaliacao_qualidade.bib` com `doi = {10.48550/arXiv.2306.05685}` e `primaryClass = {cs.CL}` (consolidada linhas 346–347 e 390–398; comentário registra a preferência sobre a duplicata de robustez — a entrada permanece em `references_robustez.bib` por ser registro de consulta da frente 07b, cujo relatório, intocado, a lista como fonte 16). Registro de reuso presente e verificado: doc 07 linha 10 ("chaves já existentes são reutilizadas, não fontes contadas como evidência independente"); 07a §9 marca 6 chaves "reutilizada, pedagogia/arquitetura"; 07b §10.2 marca 3 chaves "existente ... sem duplicação"; comentários de cabeçalho dos dois `.bib` novos declaram as reutilizadas, e todas (kim2024prometheus, wu2025longmemeval, google2024cpsat, desruisseaux2009icalendar em pedagogia; sqlitewal, oteltrace em arquitetura) foram confirmadas presentes nas bibliografias anteriores. C3: `python3 fase2/scripts/verificar_documentos.py` → passed (bibliography_unique: 56, missing_citations: [], 39 links locais verificados, exit 0). Árvore limpa ao final, exceto arquivos não rastreados preexistentes do usuário (não tocados). Auditoria de identidade fina por chave permanece para a etapa 10, conforme escopo da task.

## Notas

### Dificuldade esperada
3/10 — Conferência bibliográfica mecânica; o risco é confundir duplicata de chave com entrada legítima de obra distinta com chave parecida.

### Dificuldade sentida
2/10 — Conferência mecânica e direta: o estado já estava conforme (deduplicação da consolidada e registros de reuso feitos na pesquisa/etapa 7). O único ponto que exigiu cuidado foi interpretar a duplicata `zheng2023judge` entre os dois `.bib` de pesquisa: mantê-la em `references_robustez.bib` é correto (registro de consulta da frente 07b, relatório intocado), a deduplicação exigida é apenas na consolidada — risco apontado na dificuldade esperada (confundir duplicata de chave com obra distinta) não se materializou.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega — não se aplica (sem artefatos); registro revisado `9f2eff2` (base `a40d3c7`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only sobre fluxo documental).
- Nota final: 9/10 — estado bibliográfico confirmado independentemente pelos dois revisores (cobertura de citações, deduplicação da consolidada, unicidade case-sensitive, verificador passed); desconto por A1 (imprecisão narrativa no registro)
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A1 (baixo, registro) narrativa diz "fonte 16" mas 07b:315 numera `zheng2023judge` como fonte 15 — imprecisão apenas narrativa, sem efeito em artefatos; interpretação do executor sobre a entrada permanecer em `references_robustez.bib` validada como correta (removê-la quebraria a trilha do 07b, cuja bibliografia combinada declarada em 07b:318 inclui `robustez`). GPT-6 Luna (aprovada, 9/10): sem achados; C1–C3 verificadas, mesma interpretação da ocorrência em `references_robustez.bib`. Divergência essencial: nenhuma; ambos recomendam fechar.
- Decisão: fechar — todos os critérios comprovados; entrega vazia legítima (estado já conforme); A1 a ser absorvido numa próxima escrita de task, sem novo ciclo de correção
- Reversão: não se aplica — sem artefatos
- Próximo passo: liberada a task 003 (validar as seis correções exigidas em etapas anteriores)

Plano: [plan.md](../../plans/07-metodologias-de-testagem/plan.md)
