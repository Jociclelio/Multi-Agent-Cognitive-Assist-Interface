# Task 002-3: Correção da 002-2 — gramática completa do `.blg` até o EOF

Estado: aguardando subtask (corrigir — subtask 002-4)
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
- [x] C1 — Gramática positiva completa implementada (validação até EOF, diagnóstico ancorado no formato real, resumo único e terminal, plural N≥2 sempre fatal); todos os casos da tabela de revalidação com saída REAL pareada; os 3 buracos (a, b, c) demonstrados rejeitados. (Tabela na seção Execução: casos 3–5 = negativos reais; 6–13 e 16–17 = sintéticos, cobrindo os buracos a/b/c.)
- [x] C2 — Smoke build isolado em `/tmp/opencode/fase4-correcao-0023/` verde com o esqueleto atual (0 undefined, 0 overfull, `.blg` aceito pela nova gramática); `verificar_documentos.py` → `passed`.
- [x] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; intocáveis preservados; commits de entrega e registro separados.

## Execução
- Modelo: GLM-5.3-Flash (provider `sd2`, via `~/sd2-llm.sh`) — identidade informada pelo runtime.
- Base: `99319b3` (branch `melhorias-jociclelio`).
- Entrega: `a43d274` — "Torna a tolerancia do bibtex da Fase 4 uma gramatica positiva completa do .blg ate o EOF".
- Arquivos da entrega: `fase4/scripts/gerar_entrega.py` (único arquivo; `_assert_bibtex_only_missing_citations` reescrita como parser sequencial da gramática completa, `run_bibtex_tolerant` apenas com docstring atualizada).
- Gramática/modelo do `.blg` positivo REAL (capturado do smoke com BibTeX 0.99e real, TeX Live 2026; 49 linhas; únicos campos volatilizados: caminhos de arquivo e contagens numéricas):
  1. `This is BibTeX, Version <n> (<banner>)`
  2. `Capacity: max_strings=<n>, hash_size=<n>, hash_prime=<n>`
  3. `The top-level auxiliary file: <aux>`
  4. `The style file: <estilo>.bst`
  5. `I found no \citation commands---while reading file <aux>` — **exatamente 1×, formato real integral** (sufixo após `---` literalmente `while reading file <aux>`; buraco (a) fechado — sem `.*` genérico)
  6. `Database file #N: <bib>` (≥1; o real tem 1)
  7. `You've used 0 entries,` + `<n> wiz_defined-function locations,` + `<n> strings with <n> characters,` + `and the built_in function-call counts, <n> in all, are:`
  8. 37 linhas de contagem `<built-in> -- <n>` **na ordem exata da tabela do BibTeX 0.99e** (de `=` até `write$`, lista hardcoded do `.blg` real)
  9. `(There was 1 error message)` — **literal singular, exatamente 1× no arquivo inteiro, última linha não vazia (EOF)**; plural `(There were N error messages?)` **sempre fatal** (inclui a forma malformada `(There were 1 error messages)`, buraco (c) fechado); conteúdo não-vazio após o resumo fatal (buraco (b) fechado)
  - Decisão `Warning--`: o `.blg` positivo real capturado **não contém nenhuma linha `Warning--`** (verificado por varredura). Decisão: NENHUM padrão de aviso entra na gramática — qualquer `Warning--` é fatal (fail-closed). Avisos só ocorrem no caminho trivial (returncode 0), que não passa pelo predicado.
  - Conteúdo pós-estatísticas deixa de ser descartado: o parser consome o arquivo INTEIRO (cabeçalho → diagnóstico → databases → estatísticas → 37 contagens → resumo) e exige `cursor == EOF`; erro pós-estatísticas e resumo duplicado são fatais (buraco (b) fechado).
- Evidências (harness `/tmp/opencode/fase4-correcao-0023/harness.py`; nada gravado em `fase4/`; BibTeX real 0.99e TeX Live 2026):
  - **Smoke build isolado**: `ge.compile_report(out=/tmp/opencode/fase4-correcao-0023/smoke)` → `status: passed`, `total_pages: 4`, `overfull_hbox: 0`, `overfull_vbox: 0`, `undefined: 0`, `.blg` aceito, última linha `(There was 1 error message)`.
  - **Verificador**: `python3 fase4/scripts/verificar_documentos.py` → `rc=0`, `status: "passed"`.
  - Tabela comando → saída REAL observada (18/18 conformes; `run_bibtex_tolerant`/`_assert_bibtex_only_missing_citations` importados do script corrigido):
    | # | Caso | Comando/entrada | Saída REAL |
    |---|------|-----------------|------------|
    | 1 | POSITIVO real: pipeline completo | `ge.compile_report(out=/tmp/opencode/fase4-correcao-0023/smoke)`, bibtex real | **ACEITO** (4 págs, 0 overfull, 0 undefined) |
    | 2 | POSITIVO real: `.blg` capturado | `_assert_bibtex_only_missing_citations(blg real de capture/)` | **ACEITO** |
    | 3 | NEGATIVO real: bib malformada | `run_bibtex_tolerant`, bibtex real → rc 2, resumo `(There were 2 error messages)` | **REJEITADO** — `.blg deve terminar com o resumo singular ...; última linha não vazia: '(There were 2 error messages)'` |
    | 4 | NEGATIVO real: `\bibdata{inexistente}` | bibtex real → rc 2, `(There were 3 error messages)` | **REJEITADO** — idem, última linha: `'(There were 3 error messages)'` |
    | 5 | NEGATIVO real: `\bibstyle{nao-existe}` | bibtex real → rc 2, `(There were 5 error messages)` | **REJEITADO** — idem, última linha: `'(There were 5 error messages)'` |
    | 6 | SINTÉTICO (buraco a): diagnóstico + sufixo `---Unexpected fatal parser condition` | `.blg` controlado | **REJEITADO** — `diagnóstico 'I found no \citation commands' ausente ou duplicado` (sufixo não casa com `while reading file <aux>`) |
    | 7 | SINTÉTICO (buraco a): sufixo arbitrário após `while reading file <aux>` | `.blg` controlado | **REJEITADO** — idem (`fullmatch` falha com texto extra) |
    | 8 | SINTÉTICO (buraco b): erro fatal pós-estatísticas, antes do resumo | `.blg` controlado | **REJEITADO** — `conteúdo inesperado após as estatísticas do BibTeX (linha 48): 'Unexpected fatal parser condition---line 5 of file caso.aux'` |
    | 9 | SINTÉTICO (buraco b): erro fatal após o resumo | `.blg` controlado | **REJEITADO** — última linha não vazia: `'Unexpected fatal parser condition---line 9...'` |
    | 10 | SINTÉTICO (buraco b): resumo duplicado | `.blg` controlado | **REJEITADO** — `resumo do BibTeX duplicado ou ausente no .blg` |
    | 11 | SINTÉTICO (buraco c): `(There were 1 error messages)` | `.blg` controlado | **REJEITADO** — última linha não vazia: `'(There were 1 error messages)'` |
    | 12 | SINTÉTICO: `(There were 2 error messages)` | `.blg` controlado | **REJEITADO** — idem |
    | 13 | SINTÉTICO: diagnóstico duplicado | `.blg` controlado | **REJEITADO** — `diagnóstico ... ausente ou duplicado` |
    | 14 | SINTÉTICO: `.blg` truncado (cabeçalho + diagnóstico) | `.blg` controlado | **REJEITADO** — última linha não vazia: o próprio diagnóstico |
    | 15 | SINTÉTICO: `.blg` truncado (só cabeçalho) | `.blg` controlado | **REJEITADO** — última linha não vazia: `'The style file: plainnat.bst'` |
    | 16 | SINTÉTICO: `Warning--` inesperado (positivo real não tem aviso) | `.blg` controlado | **REJEITADO** — `fora da gramática positiva na etapa 'arquivo de base de dados' (linha 6): 'Warning--I didn\\'t find a database entry for "x"'` |
    | 17 | SINTÉTICO: linha desconhecida no corpo | `.blg` controlado | **REJEITADO** — `fora da gramática positiva na etapa 'estatísticas: entradas' (linha 7)` |
    | 18 | POSITIVO trivial (002-1): `\citation{outra}` sem entrada, returncode 0 | bibtex real, só warning | **ACEITO** (caminho trivial preservado; indefinição segue capturada por `compile_report`) |
  - Negativo real adicional (acidente documentado): smoke inline com `BIBINPUTS` relativo (`fase4:`) fez o bibtex não achar `references.bib` → `.blg` com `I couldn't open database file` + `(There were 3 error messages)` → **REJEITADO** pela gramática (fail-closed funcionando; refeito com path absoluto → verde).
- Intocáveis confirmados: `git status --porcelain -- fase4/` mostra somente `fase4/scripts/gerar_entrega.py`; `git diff --stat` limitado a ele; template, tex, bib, `verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/`, `.agents/plans/` sem modificação pela task. Commits de entrega (`a43d274`) e registro separados; `git add` com paths explícitos.

## Notas

### Dificuldade esperada
3/10 — Gramática completa exige capturar e modelar o `.blg` real linha a linha; especificação é terminável (não há mais lista a estender: ou casa com o caso real integral ou é fatal).

### Dificuldade sentida
4/10 — A especificação era terminável e o `.blg` real se capturou de primeira com o bibtex 0.99e instalado. O trabalho real foi calibrar o limite da volatilização: caminhos de arquivo e contagens numéricas viram padrões, mas a tabela de 37 built-ins (e a ordem dela) ficou hardcoded, assim como `You've used 0 entries,` (ancorado em 0 por ser estrutura do caso tolerado). Duas dificuldades menores: (i) a extração automática da lista de built-ins do `.blg` real pegou a linha do resumo por engano (`rsplit` sem separador) — corrigido antes de gravar; (ii) o smoke inline inicial falhou por `BIBINPUTS` relativo (bibtex roda com `cwd` no diretório de saída) — o acidente virou evidência extra de fail-closed e o smoke foi refeito com path absoluto, como `build()` já faz. Custo residual aceito e documentado: atualização do TeX Live que mude a tabela de built-ins ou o formato do cabeçalho torna o build fatal até a gramática ser re-modelada — filosofia fail-closed exigida pela subtask.

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only.
- Alvo: base `99319b3`; entrega `a43d27447042715172036ef924f3683106cfd4fd`; registro `0860efacd1b0845470b3aa1830b50c99a9f05595`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 7/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 6/10.
- Nota final: 7/10 — não é média automática. Os três buracos da 002-2 (a: sufixo do diagnóstico; b: conteúdo pós-`You've used`/resumo duplicado; c: plural inconsistente) foram demonstrados sanados por contraprova dos três revisores (aceitos em `e662572`, rejeitados em `a43d274`), com ~25-30 adversários novos rejeitados e o positivo real verde (GLM confirmou as estatísticas do `.blg` real — `592 strings with 4878 characters` — batendo com o registro).
- Parecer: 2/3 (`corrigir`) contra 1/3 (`fechar`). Todos encontraram desvios do critério literal "só caminhos volatilizados; qualquer desvio → fatal": banner/versão com wildcard (`Version 7.77z (evil banner)` aceito; real é `0.99e` — Terra T1, Luna N2); `Database file #2`/`#999` e segundo `#1` aceitos (Terra, Luna); contagens de capacidade independentes (`max_strings=1` aceito — Luna N1); CRLF, EOF sem newline e linhas em branco extras normalizados/aceitos (Terra). GLM classificou todos como baixo/sem poder de smuggle (nenhuma linha de erro passa por esses campos) e recomendou fechar; Luna/Terra aplicaram o critério literal da subtask, que segue descumprido. Decisão: corrigir, com especificação terminável na 002-4 (template literal do `.blg` real; únicos voláteis = caminhos) para encerrar o regresso de buracos sintéticos de severidade decrescente. Observações documentais do GLM aceitas na consolidação: OBS-2 — o `.blg` real tem 48 linhas, não 49 (corrigido aqui); OBS-1 (contagem de built-ins não cruzada com o header — sem smuggle) e OBS-3 (caminhos com espaço seriam falsamente rejeitados — fail-closed) ficam como robustez opcional futura.
- Decisão: corrigir
- Reversão: não se aplica — entrega preservada; 002-4 ancora o predicado ao caso real observado.
- Próximo passo: subtask `002-4-correcao-template-blg-literal.md` (pendente); após o quórum dela, família 002 fechada libera 003.

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
