# Task 004-2: Correção da 004-1 — oração residual de dominância na Conclusão

Estado: aguardando revisão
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
- [x] C1 — Oração reformulada: descreve a distribuição observada dos achados e declara dominância/retorno como não avaliados; nenhuma atribuição causal remanescente no parágrafo; nenhum outro texto alterado além do mínimo. — **Evidência:** diff de 1 linha em `fase4/fase4_relatorio_experimental.tex` (única oração final do parágrafo da Conclusão, ~linha 229); a frase anterior ("nenhuma atribuição causal entre infraestrutura e resultado é alegável") permanece intacta e sem contradição; fonte observada mantida (`eval/relatorio-testes-mvp.md`, §2.1 — verificado: 7 achados, 6 de orquestração/ferramentas); nenhuma citação `\cite` nova.
- [x] C2 — Conclusão sem métrica nova; ausências continuam declaradas. — **Evidência:** a oração substituta apenas descreve distribuição observada e declara "sem que dominância causal ou retorno relativo de investimento entre frentes tenham sido medidos"; nenhum número, threshold ou resultado novo introduzido; parágrafo de "O que não pôde ser avaliado" e demais ausências intocados.
- [x] C3 — `verificar_documentos.py` → `passed`; compilação isolada limpa (0 undefined, 0 overfull); diff limitado a `fase4/fase4_relatorio_experimental.tex`. — **Evidência:** `python3 fase2/scripts/verificar_documentos.py` → `status: passed` (exit 0, 44 citações únicas resolvidas, 39 links locais verificados, `delivery_pending: []`); compilação isolada em `/tmp/opencode/fase4-0042/` (pdflatex → bibtex → pdflatex ×2): PDF de 11 páginas, 0 `undefined references`, 0 citações/referências undefined, 0 `Overfull`, bibtex sem erros; `git status` confirma que o único arquivo modificado rastreado da entrega é o `.tex`.

## Execução
- Modelo: GLM-5.3-Flash (via `~/sd2-llm.sh`; provider `sd2`, model `GLM-5.3-Flash`) — identidade real informada pelo runtime.
- Base: `9f06272` (Cria subtask de correção 004-2; branch `melhorias-jociclelio`)
- Entrega: `c7a0d593b12d840f5c2b01a137561b9f236f47a6` (commit `c7a0d59`, apenas `fase4/fase4_relatorio_experimental.tex`)
- Arquivos da entrega: `fase4/fase4_relatorio_experimental.tex`
- Evidências:
  - **Antes** (~linha 229, oração final): "…a recusa verificável vale mais do que a saída plausível; **orquestração é a fonte dominante de defeitos, e é nela que o investimento de engenharia rendeu.**"
  - **Depois**: "…a recusa verificável vale mais do que a saída plausível; **entre as falhas registradas nesta campanha, a maioria concentrou-se na orquestração e no uso de ferramentas (`eval/relatorio-testes-mvp.md`, §2.1), sem que dominância causal ou retorno relativo de investimento entre frentes tenham sido medidos.**"
  - A lição `\emph{fail-closed}` da mesma frase foi preservada; nenhuma outra oração, seção, citação ou métrica alterada (`git diff` de 1 inserção/1 remoção).
  - Revalidação completa conforme C3; temporários isolados em `/tmp/opencode/fase4-0042/` (cópia do `.tex`, `references.bib` e `template-fase4.tex`; o smoke opcional do `gerar_entrega.py` não foi executado para não sobrescrever artefatos da entrega fora do escopo — a compilação isolada cobre o critério exigido).
- Notas: arquivos preexistentes não relacionados deixados intocados (modificação prévia em `.agents/tasks/.../005-build-final-....md` e não-rastreados diversos já presentes no diretório antes desta execução).

## Notas

### Dificuldade esperada
1/10 — Ajuste de uma oração com formulação sugerida pelos revisores.

### Dificuldade sentida
1/10 — Ajuste de uma oração com formulação sugerida pelos revisores; a única atenção foi calibrar a oração para descrever a distribuição observada sem reintroduzir atribuição causal, e a verificação da fonte (`eval/relatorio-testes-mvp.md`, §2.1) confirmou "a maioria" (6 de 7 achados).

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
