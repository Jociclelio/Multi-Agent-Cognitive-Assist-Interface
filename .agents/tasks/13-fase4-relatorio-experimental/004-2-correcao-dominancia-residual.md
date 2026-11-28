# Task 004-2: Correção da 004-1 — oração residual de dominância na Conclusão

Estado: pendente
Depende de: 004-1
Origem: 004-1 (correção — fecha a família 004)

## Prompt
Remover a atribuição residual de dominância/retorno na Conclusão do relatório (`fase4/fase4_relatorio_experimental.tex`, ~linha 229), sanando o achado convergente Luna A1 / Terra R0041-01 (médio), preservando a entrega `2371b7a` (sem reversão):

1. **Buraco:** o parágrafo declara "sem o comparativo `MA_FULL` contra `SA_EQUIVALENT` nem ablações, **nenhuma atribuição causal entre infraestrutura e resultado é alegável**" e, na mesma frase final, afirma "**orquestração é a fonte dominante de defeitos, e é nela que o investimento de engenharia rendeu**" — contradição interna: atribui dominância causal e retorno de investimento que os comparativos ausentes não permitem medir.
2. **Correção exigida (uma oração):** restringir ao ensaio observado e remover a atribuição de dominância/retorno, ex.: "entre as falhas registradas nesta campanha, a maioria concentrou-se na orquestração e no uso de ferramentas (`eval/relatorio-testes-mvp.md`, §2.1); o retorno relativo de investimento entre orquestração e outras frentes não foi avaliado." — ou formulação equivalente que (a) descreva a distribuição observada dos achados, (b) declare explicitamente que dominância causal e retorno de investimento não foram medidos. Manter a fonte citada; nenhuma citação nova; nenhum outro texto alterado.
3. **Revalidação:** `python3 fase4/scripts/verificar_documentos.py` → `passed`; compilação manual isolada em `/tmp/opencode/fase4-0042/` (pdflatex→bibtex→pdflatex×2: 0 undefined, 0 overfull, ~11 páginas). Smoke oficial opcional como confirmação (`gerar_entrega.py --smoke`, agora funcional após a 002-6).

Restrições INVIOÁVEIS: `fase4/template-fase4.tex`, `fase4/references.bib`, `fase4/scripts/gerar_entrega.py`, `fase4/scripts/verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/`, `eval/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase4/fase4_relatorio_experimental.tex` ~linha 229 — parágrafo da Conclusão (objeto único da correção).
- `.agents/tasks/13-fase4-relatorio-experimental/004-1-...md` — Revisão consolidada (Luna A1, Terra R0041-01, GLM observação de escopo).
- `eval/relatorio-testes-mvp.md` §2.1 — distribuição dos 7 achados (6 de orquestração) para a descrição observada.

## Corretude
- [ ] C1 — Oração reformulada: descreve a distribuição observada dos achados e declara dominância/retorno como não avaliados; nenhuma atribuição causal remanescente no parágrafo; nenhum outro texto alterado além do mínimo.
- [ ] C2 — Conclusão sem métrica nova; ausências continuam declaradas.
- [ ] C3 — `verificar_documentos.py` → `passed`; compilação isolada limpa (0 undefined, 0 overfull); diff limitado a `fase4/fase4_relatorio_experimental.tex`.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
1/10 — Ajuste de uma oração com formulação sugerida pelos revisores.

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
