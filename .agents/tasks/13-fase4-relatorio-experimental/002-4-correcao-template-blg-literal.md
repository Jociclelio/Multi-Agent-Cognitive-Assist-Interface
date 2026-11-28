# Task 002-4: Correção da 002-3 — predicado ancorado ao template literal do `.blg` real

Estado: pendente
Depende de: 002-3
Origem: 002-3 (correção — fecha a família 002)

## Prompt
Encerrar a família 002 substituindo a gramática parametrizada de `_assert_bibtex_only_missing_citations` (em `fase4/scripts/gerar_entrega.py`) por **template literal do `.blg` positivo real**, preservando a entrega `a43d274` (sem reversão). Esta subtask encerra o regresso de buracos sintéticos: depois dela, qualquer desvio do template é fatal por construção e não há campos permissivos além dos caminhos de arquivo.

1. **Buracos a sanar (evidência nos pareceres da 002-3: Terra T1, Luna N1/N2; GLM OBS-1/3 como contexto):**
   - Banner/versão com wildcard: `This is BibTeX, Version 7.77z (evil banner)` aceito; o real é `Version 0.99e (TeX Live 2026)` — ancore versão e banner ao literal observado.
   - `Database file #2`/`#999` e segundo `Database file #1` aceitos — ancore a exatamente um `Database file #1: <caminho>`.
   - Contagens de capacidade independentes (`max_strings=1` aceito) e header de contagens com total divergente (`999 in all`) — ancore os valores observados no `.blg` real (`max_strings=200000`, etc.; header `... <n> in all, are:` com o `<n>` observado; e, se trivial, cruze o total com a soma das 37 contagens — opcional).
   - CRLF, EOF sem newline final e linhas em branco extras normalizados/aceitos — o real é LF com newline final e sem linhas em branco extras: exija isso (valide o conteúdo bruto ANTES de qualquer normalização).
2. **Especificação do predicado final:**
   - Capture o `.blg` positivo real (smoke do esqueleto atual, bibtex 0.99e, TeX Live 2026) e gere dele um TEMPLATE: string literal com os únicos campos voláteis sendo os caminhos de arquivo ecoados pelo BibTeX (`.aux`, `.bib` — substituídos por placeholders casando com caminhos arbitrários sem espaço, `[^ \r\n]+`).
   - O predicado aceita somente `.blg` cujo conteúdo bruto casa com o template INTEIRO, na ordem, sem linhas extras, sem normalização de terminadores (LF obrigatório, newline final obrigatório, CRLF fatal).
   - Documente no código o custo deliberado (filosofia fail-closed): atualização de TeX Live, mudança de `.bst` ou de opções que alterem o `.blg` tornam o build fatal até o template ser re-gerado; e caminhos com espaço são rejeitados (limitação declarada).
   - O caminho trivial (`returncode == 0`) e o fluxo de `compile_report` permanecem como estão.
3. **Revalidação obrigatória (tabela comando → saída REAL no registro):**
   - Positivo real: smoke do esqueleto → ACEITO (`.blg` real casa com o template); `verificar_documentos.py` → `passed`.
   - Negativos reais (bibtex instalado): bib malformada; `\bibdata{inexistente}`; `\bibstyle{nao-existe}` → REJEITADOS.
   - Sintéticos (bibtex simulado rc=2): TODOS os casos da 002-3 (sufixo no diagnóstico, erro pós-estatísticas, resumo duplicado, plural `(There were 1 error messages)`, diagnóstico duplicado, truncado, `Warning--` inesperado, built-ins fora de ordem, diagnóstico deslocado, blanks no meio) → REJEITADOS; MAIS os novos: banner/versão alterados; `Database file #2`/`#999`; segundo `#1`; capacidades inconsistentes; header de contagens divergente; CRLF; EOF sem newline; linha em branco extra no fim → TODOS REJEITADOS.
   - Smoke build isolado em `/tmp/opencode/fase4-correcao-0024/` verde (0 undefined, 0 overfull).

Restrições INVIOÁVEIS: `fase4/template-fase4.tex`, `fase4/fase4_relatorio_experimental.tex`, `fase4/references.bib`, `fase4/scripts/verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`. Pareie cada caso com a saída REAL observada.

## Contexto
- `fase4/scripts/gerar_entrega.py` — `_assert_bibtex_only_missing_citations` (objeto único da correção).
- `.agents/tasks/13-fase4-relatorio-experimental/002-3-...md` — Revisão consolidada (Terra T1, Luna N1/N2, GLM OBS-1/2/3) com os procedimentos exatos.
- `fase4/fase4_relatorio_experimental.tex` + `fase4/references.bib` — fonte do `.blg` positivo real (48 linhas, LF final).

## Corretude
- [ ] C1 — Predicado = template literal do `.blg` real com só os caminhos voláteis; todos os casos da tabela (reais + sintéticos, antigos e novos) com saída REAL pareada; os buracos T1/N1/N2 demonstrados rejeitados.
- [ ] C2 — Smoke build isolado em `/tmp/opencode/fase4-correcao-0024/` verde; `verificar_documentos.py` → `passed`.
- [ ] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; intocáveis preservados; commits de entrega e registro separados.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
2/10 — Template literal é mecanicamente derivável do `.blg` real capturado; tabela de revalidação é extensa mas direta.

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
