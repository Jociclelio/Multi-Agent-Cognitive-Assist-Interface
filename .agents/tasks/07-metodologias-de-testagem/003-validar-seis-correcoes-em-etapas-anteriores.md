# Task 003: Validar as seis correções exigidas em etapas anteriores

Estado: aguardando revisão
Depende de: 002
Origem: nenhuma

## Prompt
Conferir que as seis correções que a pesquisa metodológica exige em etapas anteriores estão corretamente registradas no documento 07, com conteúdo fiel aos relatórios 07a/07b: (1) faixas de CER/WER/kappa/log loss (domínios e interpretação); (2) semântica de DTSTAMP vs. CREATED na etapa 4; (3) definição implementável de "contradição recente"; (4) ordem de conferência de `operation_id` no retry idempotente; (5) alcance do diagnóstico INFEASIBLE da grade; (6) denominadores completos de disponibilidade/TSR e a regra de que "contenção segura não é conclusão original". Para cada correção: (a) confirmar que o documento 07 registra a correção e a etapa afetada; (b) confirmar que a redação não contradiz o texto atual do documento da etapa afetada (`04_mapa_completo_do_sistema.md`, `05_fluxos_resultados_e_falhas.md`, `06_protocolo_de_avaliacao.md`) — a correção é exigência registrada para evolução/reexecução, não edição silenciosa destes documentos neste plano; (c) confirmar coerência com o código da v0.1 quando a correção toca comportamento implementado (ex.: `operation_id` conferido antes de `expected_version` em `eduagent/services/`), registrando na task qualquer divergência encontrada como achado, sem alterar código neste plano.

Restrições: documentos das etapas 1–6, relatórios 07a/07b e código `eduagent/` INTOCADOS; edição restrita ao documento 07 em dif mínimo com justificativa; nada apresentado como resultado medido; prosa em português; verificador deve passar ao final; commits de entrega e registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/07_metodologias_de_testagem.md` — registro das seis correções exigidas (objeto da conferência).
- `fase2/pesquisa/07a_metodos_qualidade.md` (§ de correções) e `fase2/pesquisa/07b_metodos_robustez_experimentos.md` (§ de correções) — fonte de cada exigência.
- `fase2/documentos/04_mapa_completo_do_sistema.md` — etapa 4 (DTSTAMP/CREATED, operation_id, INFEASIBLE), intocado.
- `eduagent/services/` — comportamento implementado citável como evidência (idempotência, efeitos), sem alteração.

## Corretude
- [ ] C1 — As seis correções estão presentes no documento 07, cada uma identificando a etapa afetada, fiéis aos relatórios 07a/07b.
- [ ] C2 — Nenhuma correção contradiz o texto vigente das etapas 1–6; divergências com o código da v0.1 (quando aplicável) registradas como achado, sem alteração de código.
- [ ] C3 — Verificador passa ao final; correções no documento 07 em dif mínimo com justificativa; nada como resultado medido.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2)
- Base: ec609ea
- Entrega: 5a57a31 (documento 07 em dif mínimo; ver detalhe em Evidências)
- Arquivos da entrega: `fase2/documentos/07_metodologias_de_testagem.md`
- Evidências: conferência cruzada das seis correções entre o documento 07, os relatórios 07a/07b (07a §2.2 linhas 29–32; 07a §12 itens 4–6; 07b §5/M05 linha 131 e §9 pendência 4; 07b §2.2 linha 216), os documentos vigentes das etapas afetadas (doc 04 linhas 156, 170, 210; doc 06 linhas 22, 80, 82) e o código da v0.1 (leitura apenas): `eduagent/services/effects.py` (commit idempotente confere operation_id antes de expected_version), `eduagent/services/assessment.py` (linhas 503–506 e 696–700; redutor da sequência de três tentativas independentes/aceitas/decidíveis), `eduagent/services/calendar.py` (CREATED=created_at; DTSTAMP/LAST-MODIFIED=modified_at, estáveis em retry), `eduagent/services/scheduling.py` (`_CONSERVATIVE_GRID_MESSAGE`: "inviável na grade conservadora de {slot} min; viabilidade contínua não determinada"). Resultado por correção: (1) registrada; etapa 6 já vigente com a convenção corrigida (doc 06 linha 22, "Correção de convenção identificada na pesquisa da etapa7"); sem contradição; sem comportamento implementado afetado (métricas de avaliação são do testbed, etapa 8 em andamento). (2) registrada; fiel a 07a §12 item 6; coerente com doc 04 linha 170 e com calendar.py; sem divergência. (3) registrada; fiel a 07a §12 item 4 e a 07a linha 186 ("contradição vigente"); coerente com doc 04 linha 156 e com o redutor em assessment.py; ajuste de fidelidade aplicado (adição de "aceitas"). (4) registrada; fiel a 07b linha 131 e pendência 4 de §9; coerente com doc 04 linha 210 ("primeiro verifica operation_id") e com effects.py/assessment.py; sem divergência. (5) registrada; fiel a 07a §12 item 5; coerente com doc 04 linha 166 ("INFEASIBLE é conflito provado para modelo") e com scheduling.py (mensagem conservadora de grade); identificação da etapa afetada adicionada. (6) registrada; fiel a 07a §2.2 (denominadores completos; timeout/ausência não é retirado do TSR) e a 07b linhas 13/216 (contenção segura não é conclusão original); coerente com doc 06 linhas 22/80/82; identificação da etapa afetada adicionada. Nenhuma divergência código-versus-correção encontrada; correções 1 e 6 não tocam comportamento implementado de serviço na v0.1 (pertencem ao protocolo/testbed). Nada apresentado como resultado medido; nenhum documento de etapa, relatório de pesquisa ou código alterado. Edição do documento 07 justificada: itens 5 e 6 não identificavam a etapa afetada (C1) e o item 3 resumia a sequência da etapa 4 omitindo "aceitas", presente no texto vigente do doc 04. Verificador `python3 fase2/scripts/verificar_documentos.py` executado antes e depois: status "passed" (exit 0; saídas em /tmp/opencode/verificador_base_003.json e verificador_final_003.json).

## Notas

### Dificuldade esperada
5/10 — Exige leitura cruzada de especificação, pesquisa e código; o risco é marcar correção como "aplicada" quando ela é apenas "registrada como exigência".

### Dificuldade sentida
4/10 — A leitura cruzada foi direta porque os documentos das etapas 1–6 já incorporam as correções (com marcas explícitas "identificada na pesquisa da etapa7") e o código da v0.1 implementa as correções 2–5. O principal cuidado foi não confundir "correção registrada como exigência" com "correção já medida/aplicada em experimento": nada foi apresentado como resultado medido, e a única edição (documento 07) ficou restrita a identificar a etapa afetada nos itens 5–6 e completar "aceitas" no item 3.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `5a57a31` (dif mínimo no doc 07, 3+/3−); registro revisado `92727f5` (base `ec609ea`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only sobre fluxo documental).
- Nota final: 9/10 — as seis correções verificadas independentemente (presentes, fiéis a 07a/07b, sem contradição com docs 04/05/06, coerentes com o código v0.1); dif mínimo fiel e justificado; verificador passed; desconto por nuances menores de redação
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A-01 (baixo) enumeração do item 3 tem fonte no doc 04:156 e no redutor (`assessment.py:28`), não literalmente em 07a §12 item 4 — redação mais fiel ao estado normativo vigente, desejável; opcionalmente citar doc 04:156. A-02 (baixo, pré-existente e fora do dif) espaço faltante em "a[0,1]" no doc 07:29. GPT-6 Luna (aprovada, 9/10): sem achados; C1–C3 verificadas, coerência confirmada em `effects.py`/`calendar.py`/`scheduling.py`/`assessment.py`. Divergência essencial: nenhuma; ambos recomendam fechar.
- Decisão: fechar — todos os critérios comprovados; nenhuma divergência código-versus-correção encontrada
- Reversão: não se aplica
- Próximo passo: liberada a task 004 (validar decisões do testbed, remissão à etapa 8 e consolidar — fechamento do plano 07)

Plano: [plan.md](../../plans/07-metodologias-de-testagem/plan.md)
