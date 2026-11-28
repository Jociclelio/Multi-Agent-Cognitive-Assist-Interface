# Task 004-1: Correção da 004 — enunciados analíticos além da evidência

Estado: pendente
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
- [ ] C1 — Os três enunciados reformulados restritos à evidência (sem atribuição causal/comparativa não medida; latência reportada como observada com qualificação explícita; generalização removida); nenhum outro parágrafo alterado além do mínimo para coerência.
- [ ] C2 — Conclusão sem métrica nova; ausências continuam declaradas como ausência.
- [ ] C3 — `verificar_documentos.py` → `passed`; compilação isolada limpa (0 undefined, 0 overfull); diff limitado a `fase4/fase4_relatorio_experimental.tex`.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
2/10 — Revisão textual pontual de três enunciados com formulações sugeridas pelos revisores.

### Dificuldade sentida
_/10 — <Justificativa do executor, na mesma escala.>

### Revisão
- Orquestrador: —
- Alvo: <SHAs da entrega e versão do registro revisado>
- Avaliações: <modelo A: _/10; modelo B: _/10; modelo C: _/10>
- Nota final: _/10
- Parecer: <síntese dos achados, evidências, divergências e Corretude pendente>
- Decisão: <fechar | corrigir | reiniciar | repartir; pendente se bloqueada>
- Reversão: <SHA ou não se aplica>
- Próximo passo: <subtasks em ordem ou próxima task liberada>

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
