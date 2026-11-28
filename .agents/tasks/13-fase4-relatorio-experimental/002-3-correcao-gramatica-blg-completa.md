# Task 002-3: Correção da 002-2 — gramática completa do `.blg` até o EOF

Estado: pendente
Depende de: 002-2
Origem: 002-2 (correção)

## Prompt
Fechar a classe de defeito "tolerância excessiva" no predicado do BibTeX em `fase4/scripts/gerar_entrega.py`, sanando os três buracos demonstrados pela revisão da 002-2 (Luna N1, GLM A6/A7, Terra T1), preservando a entrega `e662572` (sem reversão). **Esta correção deve ser terminável**: em vez de estender listas/gramáticas parciais, a tolerância passa a aceitar **somente a estrutura completa observada do caso positivo real**, validada até o EOF.

1. **Buracos a sanar (todos com evidência nos pareceres da 002-2):**
   a. Sufixo arbitrário após o diagnóstico aceito: `I found no \citation commands---<qualquer coisa>` passa porque a regex usa `---.*` sem âncora no formato real.
   b. Conteúdo a partir do primeiro `You've used` é descartado por inteiro: erro fatal após as estatísticas e resumo duplicado (`(There was 1 error message)` duas vezes) são ACEITOS.
   c. `(There were 1 error messages)` é aceito, contradizendo o comentário do código (plural deveria implicar N > 1).
2. **Correção exigida — gramática positiva completa:**
   - Capture o `.blg` REAL do caso positivo (smoke do esqueleto atual, bibtex 0.99e instalado) e modele-o como gramática completa: cada linha deve casar com um padrão do conjunto observado, **na ordem observável**, com os únicos campos volatilizados sendo os caminhos de arquivo (`.aux`/`.bib`) que o BibTeX ecoa.
   - Exija: exatamente 1 ocorrência do diagnóstico, no formato real integral (incluindo o trecho `---while reading file ...` ou equivalente observado — ancore o formato, não `.*` genérico); exatamente 1 bloco de resumo `(There was 1 error message)`; resumo e estatísticas como **últimas linhas não vazias** do arquivo (nada além delas); plural `(There were N error messages)` só com N ≥ 2 e sempre fatal; linhas `Warning--...` tratadas conforme o caso real positivo (se o `.blg` real positivo não tiver `Warning--`, qualquer `Warning--` é fatal — decida pelo que o caso real mostra e documente).
   - Qualquer desvio da gramática (linha desconhecida, ordem impossível, ocorrência extra, conteúdo após as estatísticas) → falha fatal. Fail-closed por construção, sem exceções não observadas no caso real.
3. **Revalidação obrigatória (tabela comando → saída no registro):**
   - Positivo real: smoke do esqueleto → ACEITO; `verificar_documentos.py` → `passed`.
   - Negativos reais (bibtex instalado): bib malformada; `\bibdata{inexistente}`/BIBINPUTS quebrado; `\bibstyle{nao-existe}` → REJEITADOS.
   - Sintéticos (harness com bibtex simulado, rc=2): diagnóstico + sufixo arbitrário (`---Unexpected fatal parser condition`); erro fatal após as estatísticas; resumo duplicado; `(There were 1 error messages)`; diagnóstico duplicado; `.blg` truncado; `Warning--` inesperado se o positivo real não o tiver → TODOS REJEITADOS.
   - Smoke build isolado em `/tmp/opencode/fase4-correcao-0023/` verde (0 undefined, 0 overfull).

Restrições INVIOÁVEIS: `fase4/template-fase4.tex`, `fase4/fase4_relatorio_experimental.tex`, `fase4/references.bib`, `fase4/scripts/verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`. No registro, pareie cada caso de teste com a saída REAL observada (não a esperada) — imprecisões de evidência foram apontadas na revisão da 002-2 e não se repetem.

## Contexto
- `fase4/scripts/gerar_entrega.py` — `_assert_bibtex_only_missing_citations` e `run_bibtex_tolerant` (objetos únicos da correção).
- `.agents/tasks/13-fase4-relatorio-experimental/002-2-...md` — seção Revisão consolidada (Luna N1, GLM A6/A7, Terra T1) com os procedimentos exatos dos buracos.
- `fase4/fase4_relatorio_experimental.tex` + `fase4/references.bib` — fonte do `.blg` positivo real.

## Corretude
- [ ] C1 — Gramática positiva completa implementada (validação até EOF, diagnóstico ancorado no formato real, resumo único e terminal, plural N≥2 sempre fatal); todos os casos da tabela de revalidação com saída REAL pareada; os 3 buracos (a, b, c) demonstrados rejeitados.
- [ ] C2 — Smoke build isolado em `/tmp/opencode/fase4-correcao-0023/` verde com o esqueleto atual (0 undefined, 0 overfull, `.blg` aceito pela nova gramática); `verificar_documentos.py` → `passed`.
- [ ] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; intocáveis preservados; commits de entrega e registro separados.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
3/10 — Gramática completa exige capturar e modelar o `.blg` real linha a linha; especificação é terminável (não há mais lista a estender: ou casa com o caso real integral ou é fatal).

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
