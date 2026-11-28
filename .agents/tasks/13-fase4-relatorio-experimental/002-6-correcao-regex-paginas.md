# Task 002-6: Correção da 002-5 — regex de contagem de páginas tolera quebra de linha

Estado: fechada (fechar)
Depende de: 002-5
Origem: 002-5 (correção — defeito latente descoberto por uso real na task 004)

## Prompt
Sanar o impedimento registrado pelo executor da task 004: com o relatório passando a 11 páginas (2 dígitos), o smoke oficial `gerar_entrega.py --smoke` falha em `compile_report` com RuntimeError "Não foi possível determinar o total de páginas do PDF" — a regex de `gerar_entrega.py:276` (`Output written on .*?\((\d+)\s+pages?`) não tolera a quebra de linha que o pdflatex insere no log, partindo `"(11 pages"` em `"(1\n1 pages"` (`(\d+)` captura "1", `\s+` consome o `\n`, e o literal " pages" não casa com "1 pages"). Preservar a entrega `2fc1438` (sem reversão):

1. **Correção (≈2 linhas em `gerar_entrega.py:276`):** tornar a captura do número tolerante a whitespace interno — ex.: `Output written on .*?\(([\d\s]+?)pages?` seguido de `re.sub(r"\s", "", grupo)` para reconstruir o inteiro; ou capturar `(\d+)\s+(\d+)\s+pages` como variante. Deve funcionar para: contagem na mesma linha (1 e 2+ dígitos), contagem quebrada em 2 linhas (ex.: "(1\n1 pages"), e não aceitar lixo (letras) no número.
2. **Revalidação obrigatória (tabela comando → saída REAL no registro):**
   - Smoke oficial `python3 fase4/scripts/gerar_entrega.py --smoke` → `passed`, `total_pages: 11` (documento atual com seções 1–4 + apêndice), 0 undefined, 0 overfull; nada gravado em `fase4/`.
   - Casos sintéticos de log (função de extração chamada diretamente sobre strings de log fabricadas): 1 dígito mesma linha; 2 dígitos mesma linha; 2 dígitos quebrados ("(1\n1 pages"); 3 dígitos; sem match → RuntimeError preservado.
   - `verificar_documentos.py` → `passed` (regressão nula).
   - Gate do `.blg` da família 002 intacto: com o corpo atual citando, o bibtex segue rc=0 (caminho trivial) — confirmar que nada na correção toca `_assert_bibtex_only_missing_citations` nem o ponto de leitura `read_bytes().decode`.

Restrições INVIOÁVEIS: `fase4/template-fase4.tex`, `fase4/fase4_relatorio_experimental.tex`, `fase4/references.bib`, `fase4/scripts/verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode` (o smoke oficial grava só em `/tmp/opencode/fase4-smoke/`).

## Contexto
- `fase4/scripts/gerar_entrega.py:276` — regex de contagem de páginas em `compile_report` (objeto único da correção).
- `.agents/tasks/13-fase4-relatorio-experimental/004-...md` — registro do impedimento pelo executor da 004.
- `fase4/fase4_relatorio_experimental.tex` — documento atual de 11 páginas que dispara o caso.

## Corretude
- [x] C1 — Regex tolera contagem de páginas com 1/2/3 dígitos, na mesma linha ou quebrada; casos sintéticos com saída REAL pareada; sem match continua RuntimeError.
- [x] C2 — Smoke oficial `gerar_entrega.py --smoke` → `passed` com `total_pages: 11`; `verificar_documentos.py` → `passed`; gate do `.blg` intocado.
- [x] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; intocáveis preservados; commits de entrega e registro separados.

## Execução
- Modelo: GLM-5.3-Flash (provider sd2, via ~/sd2-llm.sh)
- Base: b15ca0082661880017fb2475b9432948a29a9dca
- Entrega: 7935cf534416d2d8592bb9600a3087780e72f09b
- Arquivos da entrega: `fase4/scripts/gerar_entrega.py` (único; +5/−2 em `compile_report` ~linha 276)
- Evidências:
  - **Correção aplicada** (`gerar_entrega.py:276`): regex `Output written on .*?\((\d[\d\s]*?)pages?` + `total_pages = int(re.sub(r"\s", "", page_match.group(1))) if page_match else 0`. Desvio consciente do exemplo da task (`([\d\s]+?)`): em teste, `( pages` (número ausente) produzia grupo vazio → `ValueError` em vez do `RuntimeError` contratado; o `\d` inicial exige ao menos um dígito. Sem match → `total_pages == 0` → `RuntimeError` preservado.
  - **Casos sintéticos de log** (harness `/tmp/opencode/t002-6/teste_regex_paginas.py` extrai o padrão via regex do PRÓPRIO módulo — testa a regex real, sem cópia manual; extrator replica as linhas do módulo):

    | Caso | Log fabricado | Extraído | Esperado |
    |---|---|---|---|
    | 1 dígito mesma linha | `Output written on fase4_relatorio_experimental.pdf (1 page` | `1` | `1` — OK |
    | 2 dígitos mesma linha | `... (11 pages` | `11` | `11` — OK |
    | 2 dígitos quebrados | `... (1\n1 pages` | `11` | `11` — OK |
    | 3 dígitos | `... (105 pages` | `105` | `105` — OK |
    | sem match (sem "Output written") | `outro conteudo do log sem contagem` | `RuntimeError` | `RuntimeError` — OK |
    | lixo no número | `... (1a2 pages` | `RuntimeError` | `RuntimeError` — OK |
    | sem match (número ausente) | `... ( pages` | `RuntimeError` | `RuntimeError` — OK |

    Resultado: `TODOS OK` (7/7).
  - **Smoke oficial** `python3 fase4/scripts/gerar_entrega.py --smoke` → exit 0, `status: "passed"`, `total_pages: 11`, `placeholders_pending: []`, PDF em `/tmp/opencode/fase4-smoke/`; `git status fase4/` após o smoke: somente a modificação da entrega, nada gravado em `fase4/` pelo build.
  - **Defeito confirmado no log REAL do smoke**: `Output written on /tmp/opencode/fase4-smoke/fase4_relatorio_experimental.pdf (1$` + linha seguinte `1 pages, 282619 bytes).$` — a contagem de 11 páginas veio quebrada exatamente como descrito na origem; a regex antiga falharia aqui.
  - **verificar_documentos.py** → exit 0, `status: "passed"`, 0 missing citations, 4/4 required sections, apêndice presente (regressão nula).
  - **Gate do `.blg` intacto**: diff da entrega não toca `_assert_bibtex_only_missing_citations` nem o ponto de leitura `read_bytes().decode` (linhas ~233–239); o smoke passed já exercitou o gate no caminho real (bibtex rc=0, `.blg` em `/tmp/opencode/fase4-smoke/` sem erros).
  - Intocáveis verificados via `git status`/`git diff`: nenhum arquivo além de `fase4/scripts/gerar_entrega.py` alterado pela entrega.

## Notas

### Dificuldade esperada
1/10 — Correção pontual de regex com casos de teste diretos.

### Dificuldade sentida
2/10 — Correção em si trivial, mas o caso sintético "( pages" revelou que o exemplo exato da task (`([\d\s]+?)`) deixaria passar grupo vazio como `ValueError` em vez do `RuntimeError` contratado; exigiu refinar a regex para `(\d[\d\s]*?)` e documentar o desvio. Harness de teste feito para extrair a regex do próprio módulo, evitando validar uma cópia divergente.

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only.
- Alvo: base `b15ca0082661880017fb2475b9432948a29a9dca`; entrega `7935cf534416d2d8592bb9600a3087780e72f09b`; registro `64d9ff49441806a0dfd2505c8cd2dcd41ba5ef9f`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 9/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 10/10.
- Nota final: 9/10 — não é média automática. Correção mínima e correta no ponto exigido, com desvio documentado e justificado do exemplo da task (`(\d[\d\s]*?)` em vez de `([\d\s]+?)` — evita `ValueError` em grupo vazio e preserva o `RuntimeError` contratado).
- Parecer: unânime `fechar`. Verificação independente: 18 casos adversários próprios do GLM (contagens 1/2/3 dígitos, quebras múltiplas, tabs internos, lixo, negativo, singular, dígitos pós-"pages" sem vazamento) — todos conformes; Terra chamou `compile_report` do módulo real com logs fabricados e compilação mockada; smoke oficial real → `passed`, `total_pages: 11` (o log real exibe o caso-defeito `"(1\n1 pages"`), `verificar_documentos.py` → `passed`; gate `_assert_bibtex_only_missing_citations` e leitura `read_bytes().decode` intocados no diff. Único achado residual (A1 GLM, baixo, sem consequência prática): a regex nova não exige whitespace entre o número e "pages" — produtor único e conhecido do log, registrado como robustez opcional futura. Ressalva de Luna sobre isolamento de `ui/` refere-se ao estado compartilhado da árvore (arquivos alheios não rastreados), não ao commit revisado — `git diff` do alvo confirma isolamento.
- Decisão: fechar
- Reversão: não se aplica
- Próximo passo: família 002 (002 + 002-1…002-6) RESOLVIDA; task 005 liberada quando a família 004 (004 + 004-1) fechar.

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
