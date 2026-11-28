# Task 004-1: Correção da 004 — enunciados analíticos além da evidência

Estado: aguardando subtask (corrigir — subtask 004-2)
Depende de: 004
Origem: 004 (correção)

## Prompt
Revisar textualmente os três enunciados da entrega `4900346` que excedem a evidência (achados convergentes dos revisores: Terra R004-01 médio / R004-02 baixo; GLM A1 baixo; Luna A1 baixo), preservando a entrega (sem reversão). A task 004 proíbe "reivindicar conclusões que a evidência não sustenta":

1. **`fase4/fase4_relatorio_experimental.tex:229` (R004-01, médio):** a Conclusão atribui causalidade/comparação — "o valor agregado pela arquitetura multiagente não esteve no poder de geração do modelo", "foi essa infraestrutura, e não o modelo" — que a própria entrega declara não avaliada (sem `MA_FULL`×`SA_EQUIVALENT` nem ablações). Reescrever restringindo ao ensaio observado, ex.: as estruturas de controle **expuseram e contiveram os casos de falha observados no ensaio**; o valor relativo entre arquitetura, modelo e alternativas **permanece não avaliado** na ausência de ablações/comparativo (declarado como ausência).
2. **`fase4/fase4_relatorio_experimental.tex:208` (R004-02/A1, baixo):** "latência compatível com uso interativo" — não há critério de aceitabilidade nem avaliação de usabilidade. Reescrever reportando a faixa/média observada (fonte: `eval/RESULTADOS-FASE4.md` §1.1) e qualificando explicitamente que a adequação a uso interativo não foi avaliada contra orçamento de interatividade.
3. **`fase4/fase4_relatorio_experimental.tex:210` (A1 Luna, baixo):** "convertem o modo de falha dominante de sistemas com modelos de linguagem" — generalização além do observado. Restringir aos mecanismos e falhas observados no EduAgent-OS.
4. Opcional (A2 GLM, baixo): alinhar o anúncio "sete achados" na Discussão com os 6 detalhados em prosa (ex.: "sete achados (Tabela do Apêndice; seis discutidos a seguir)") — só se a edição for limpa.

NENHUM outro texto deve ser alterado; nenhuma métrica nova; nenhuma citação nova (chaves existentes apenas). Revalidar: `python3 fase4/scripts/verificar_documentos.py` → `passed`; compilação manual isolada em `/tmp/opencode/fase4-0041/` (pdflatex→bibtex→pdflatex×2: 0 undefined, 0 overfull) — o smoke oficial já está verde após a 002-6 e pode ser usado como confirmação (`total_pages` pode variar ±0).

Restrições INVIOÁVEIS: `fase4/template-fase4.tex`, `fase4/references.bib`, `fase4/scripts/gerar_entrega.py`, `fase4/scripts/verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/`, `eval/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase4/fase4_relatorio_experimental.tex` — linhas ~208, ~210, ~229 (objetos da correção).
- `.agents/tasks/13-fase4-relatorio-experimental/004-...md` — Revisão consolidada (R004-01, R004-02, A1 Luna, A1/A2 GLM).
- `eval/RESULTADOS-FASE4.md` §1.1 — latências observadas para a reformulação do item 2.

## Corretude
- [x] C1 — Os três enunciados reformulados restritos à evidência (sem atribuição causal/comparativa não medida; latência reportada como observada com qualificação explícita; generalização removida); nenhum outro parágrafo alterado além do mínimo para coerência. **Evidência:** (1) Conclusão: "o valor agregado... não esteve no poder de geração" e "Foi essa infraestrutura, e não o modelo" removidos — reescrito como "No ensaio observado, o que se destacou foram as estruturas que cercam o modelo... Essas estruturas de controle expuseram e contiveram os casos de falha observados no ensaio" + nova frase declarando o valor relativo arquitetura×modelo×alternativas como não avaliado ("sem o comparativo `MA_FULL` contra `SA_EQUIVALENT` nem ablações, nenhuma atribuição causal entre infraestrutura e resultado é alegável"); (2) "latência compatível com uso interativo" → "latência por caso observada entre 17,6 e 1010,2 ms (média de 170,1 ms; `eval/RESULTADOS-FASE4.md`, §1.1...)" + "A adequação dessa latência a uso interativo não foi avaliada: nenhum orçamento de interatividade foi definido ou testado nesta campanha"; (3) "convertem o modo de falha dominante de sistemas com modelos de linguagem" → "converteram as falhas observadas no EduAgent-OS nesta campanha em erro tipado visível". Opcional A2 aplicado: "sete achados corrigidos (§2.1; seis discutidos a seguir e síntese na Tabela `tab:apendice-correcoes` do Apêndice)". Diff total: 4 parágrafos no mesmo arquivo, sem métrica fora de `eval/RESULTADOS-FASE4.md` §1.1.
- [x] C2 — Conclusão sem métrica nova; ausências continuam declaradas como ausência. **Evidência:** a Conclusão introduz apenas a declaração de não-avaliabilidade (sem número); os únicos valores novos do documento (17,6/1010,2/170,1 ms) estão na Discussão, citados textualmente de `eval/RESULTADOS-FASE4.md` §1.1 (que também registra a variação por execução/máquina, referida no texto); ausências (qualidade pedagógica, recall/precisão, F01–F24, MA_FULL×SA_EQUIVALENT, ablações) permanecem declaradas.
- [x] C3 — `verificar_documentos.py` → `passed`; compilação isolada limpa (0 undefined, 0 overfull); diff limitado a `fase4/fase4_relatorio_experimental.tex`. **Evidência:** verificador → `status: passed`, `cited_unique: 11`, `missing_citations: []`, `filled_sections: 5`, `pending_sections: []`. Build isolado `/tmp/opencode/fase4-0041/` (pdflatex→bibtex→pdflatex×2): 0 undefined, 0 overfull, **11 páginas** (igual à entrega da 004; `total_pages` variação ±0), `.blg` sem `Warning--`. `git diff` da entrega confinado a `fase4/fase4_relatorio_experimental.tex` (4 linhas alteradas).

## Execução
- Modelo: GLM-5.3-Flash (provider sd2, via `~/sd2-llm.sh`) — identidade informada pelo runtime
- Base: b80760d (commit de criação da subtask 004-1; pai da entrega `4900346` na árvore atual)
- Entrega: 2371b7a
- Arquivos da entrega: `fase4/fase4_relatorio_experimental.tex` (3 enunciados reformulados + alinhamento opcional "sete achados")
- Evidências: verificador `passed` (JSON no log da execução); build isolado `/tmp/opencode/fase4-0041/` limpo (0 undefined, 0 overfull, 11 páginas, bibtex sem avisos); intocados template-fase4.tex, references.bib, fase3/, eduagent/, ui/, schemas/, manifest.json, uv.lock, data/, eval/

## Notas

### Dificuldade esperada
2/10 — Revisão textual pontual de três enunciados com formulações sugeridas pelos revisores.

### Dificuldade sentida
2/10 — Revisão textual pontual com formulações sugeridas pelos revisores; a única decisão de redação foi inserir a qualificação explícita de não-avaliabilidade da interatividade sem inflar o parágrafo, e confirmar que a faixa/média de latência veio textualmente de `eval/RESULTADOS-FASE4.md` §1.1 (inclusive a ressalva de variação por execução/máquina).

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only.
- Alvo: base `b80760d7f34e10ffb1e3e920d8b49ed14e985eec`; entrega `2371b7afe475ed924aeb807f5c2addc8f7861793`; registro `83e8521c58c26d1142de0f02376638e3a6816f42`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 8/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 8/10.
- Nota final: 8/10 — não é média automática. As três reformulações exigidas foram aplicadas e verificadas linha a linha contra as fontes pelos três revisores (R004-02 e A1 da rodada anterior sanados; A2 opcional aplicado de forma limpa; diff mínimo de 4 parágrafos em 1 arquivo; compilação 11 páginas ±0; verificador passed).
- Parecer: 2/3 (`corrigir`) contra 1/3 (`fechar`). Resíduo convergente de Luna (A1) e Terra (R0041-01, médio): o parágrafo `:229` declara "nenhuma atribuição causal entre infraestrutura e resultado é alegável" e, na mesma frase final, afirma "orquestração é a fonte dominante de defeitos, e é nela que o investimento de engenharia rendeu" — contradição interna com a delimitação introduzida por esta própria entrega, e atribuição de dominância/retorno não medida. O GLM classificou a oração como pré-existente e fora do escopo ("NENHUM outro texto deve ser alterado"), sustentável no escopo observado (6/7 achados de orquestração) — argumento procedimental válido, mas a oração está dentro do parágrafo-alvo da correção e a contradição interna é substantiva. Correção mínima: restringir a oração às falhas observadas na campanha e remover dominância/retorno (ou declará-los não avaliados). Verificação pró-ativa do GLM confirmou que nenhuma OUTRA edição introduziu enunciado além da evidência.
- Decisão: corrigir
- Reversão: não se aplica — entrega preservada; 004-2 é ajuste textual de uma oração.
- Próximo passo: subtask `004-2-correcao-dominancia-residual.md` (pendente); depois, família 004 fechada e 005 liberada.

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
