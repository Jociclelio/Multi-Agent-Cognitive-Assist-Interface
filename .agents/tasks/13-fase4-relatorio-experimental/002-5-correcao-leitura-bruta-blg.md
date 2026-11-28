# Task 002-5: Correção da 002-4 — leitura bruta do `.blg` no caminho real

Estado: fechada (fechar)
Depende de: 002-4
Origem: 002-4 (correção — fecha a família 002)

## Prompt
Sanar o achado R002-4-T1 (Terra, alto, reproduzido) e fechar a família 002, preservando a entrega `9648be3` (sem reversão):

1. **Buraco:** `gerar_entrega.py:232` (aprox.) lê o `.blg` com `Path.read_text(errors="replace")`, que aplica **tradução universal de newline**: `\r\n` e `\r` viram `\n` ANTES de `_assert_bibtex_only_missing_citations`. Resultado: no caminho real de `run_bibtex_tolerant`, um `.blg` CRLF (ou bare-CR) é ACEITO — contrariando o requisito "CRLF fatal" e a tabela do registro da 002-4, que o declara rejeitado (evidência obtida chamando o predicado diretamente, não pelo caminho de leitura).
2. **Correção exigida (mínima):** ler o `.blg` SEM transformação de terminadores — `p.read_bytes().decode(errors="replace")` ou equivalente (`open(..., newline="")`) — antes de invocar o predicado, de modo que a validação bruta (CRLF, bare-CR, EOF sem `\n`, blanks) valha no caminho INTEGRADO. Aproveitar para remover o código morto `_BIBTEX_BLG_TEMPLATE_RES` (A-1 do GLM, baixo) se trivial.
3. **Revalidação obrigatória — TODA a tabela via caminho real** (`run_bibtex_tolerant` sobre arquivo gravado em disco, não chamada direta do predicado), com saída REAL pareada no registro:
   - Positivo real (smoke do esqueleto) → ACEITO; smoke build isolado em `/tmp/opencode/fase4-correcao-0025/` verde (0 undefined, 0 overfull); `verificar_documentos.py` → `passed`.
   - Negativos reais (bibtex instalado): bib malformada (rc=2), `\bibdata{inexistente}`, `\bibstyle{nao-existe}` → REJEITADOS.
   - Sintéticos rc=2 gravados em disco: banner/versão alterados; `Database file #2`/`#999`/segundo `#1`; capacidades inconsistentes; header de contagens divergente; built-ins fora de ordem; diagnóstico com sufixo/duplicado/deslocado; erro pós-estatísticas; resumo duplicado; `(There were 1 error messages)`; truncado; `Warning--`; linha desconhecida; blank no meio/fim → REJEITADOS.
   - **Novos (o objeto desta correção):** `.blg` CRLF integral; só newline final CRLF; bare-CR → TODOS REJEITADOS via caminho real.
   - Positivo trivial (rc=0) → caminho trivial preservado.

Restrições INVIOÁVEIS: `fase4/template-fase4.tex`, `fase4/fase4_relatorio_experimental.tex`, `fase4/references.bib`, `fase4/scripts/verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase4/scripts/gerar_entrega.py` — ponto de leitura do `.blg` em `run_bibtex_tolerant` (≈ linha 232) e `_assert_bibtex_only_missing_citations` (intacto).
- `.agents/tasks/13-fase4-relatorio-experimental/002-4-...md` — Revisão consolidada (R002-4-T1 com o harness de reprodução; A-1 código morto; A-2/A-3 observações).
- `fase4/fase4_relatorio_experimental.tex` + `fase4/references.bib` — fonte do `.blg` positivo real.

## Corretude
- [x] C1 — Leitura sem transformação de terminadores no caminho real (`read_bytes().decode(errors="replace")` em `run_bibtex_tolerant`); CRLF integral, só-newline-final-CRLF e bare-CR REJEITADOS via `run_bibtex_tolerant` (evidência comando → saída real na tabela, casos 27–29); tabela completa de revalidação via caminho integrado (29/29 conformes — TODOS os casos passam por `run_bibtex_tolerant` sobre arquivo `.blg` gravado em disco, nenhum chamando o predicado direto), todos os desfechos conforme.
- [x] C2 — Smoke build isolado em `/tmp/opencode/fase4-correcao-0025/smoke/` verde (4 págs, 0 undefined, 0 overfull, `.blg` real de 48 linhas aceito pelo caminho corrigido com bibtex REAL); `verificar_documentos.py` → rc=0, `status: "passed"`; positivo real aceito (casos 1–3).
- [x] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py` (5 inserções, 4 remoções; inclui remoção do código morto `_BIBTEX_BLG_TEMPLATE_RES`, A-1 do GLM); intocáveis preservados (`git status --porcelain -- fase4/` mostra somente o script); commits de entrega (`2fc1438`) e registro separados; `git add` com path explícito.

## Execução
- Modelo: GLM-5.3-Flash (provider `sd2`, via `~/sd2-llm.sh`) — identidade informada pelo runtime.
- Base: `251bb3e` (branch `melhorias-jociclelio`).
- Entrega: `2fc1438` — "Le o .blg da Fase 4 sem traducao de newline (CRLF/bare-CR fatais no caminho real)".
- Arquivos da entrega: `fase4/scripts/gerar_entrega.py` (único arquivo; ponto de leitura em `run_bibtex_tolerant` trocado de `read_text(errors="replace")` para `read_bytes().decode(errors="replace")` com comentário justificando; `_assert_bibtex_only_missing_citations`, template literal e fluxo de `compile_report`/caminho trivial `returncode == 0` intocados; código morto `_BIBTEX_BLG_TEMPLATE_RES` removido).
- Correção: `read_text` aplica tradução universal de newline (`\r\n`/`\r` → `\n`) ANTES do predicado, então CRLF/bare-CR eram ACEITOS no caminho real (achado R002-4-T1 da Terra, reproduzido). Controle diferencial executado no harness: com a leitura antiga simulada (`read_text`), o `.blg` CRLF integral era ACEITO pelo predicado no caminho integrado; com a leitura nova (`read_bytes().decode`), o `\r` chega ao predicado e é fatal ("terminador CR/CRLF: fail-closed").
- Evidências (harness `/tmp/opencode/fase4-correcao-0025/harness.py`; casos em `cases/`; smoke real em `smoke/`; `resultados.json`; nada gravado em `fase4/`; BibTeX real 0.99e TeX Live 2026):
  - **Smoke build isolado**: `ge.compile_report(out=/tmp/opencode/fase4-correcao-0025/smoke, env)` (bibtex REAL, esqueleto sem `\cite` → rc=2) → `SMOKE OK: 4 páginas, undefined=0, overfull=0, .blg=48 linhas, newline_final=True, tem_CR=False` — o positivo real passou pelo caminho de leitura CORRIGIDO.
  - **Verificador**: `python3 fase4/scripts/verificar_documentos.py` → `rc=0`, `"status": "passed"`.
  - **Tabela comando → saída REAL** (29/29 conformes; todos via `ge.run_bibtex_tolerant(bibtex_bin, base, out, env)` com o `.blg` gravado em disco; bibtex REAL nos casos 1, 4–6; simulador `bibtex-sim` que grava o `.blg` bruto e sai rc=2 nos demais):
    | # | Caso | Comando/entrada | Saída REAL |
    |---|------|-----------------|------------|
    | 1 | POSITIVO real: `.blg` de 48 linhas capturado do smoke | `run_bibtex_tolerant` (bibtex real rc=2) lendo o arquivo em disco | **ACEITO** — sem exceção |
    | 2 | POSITIVO sintético: caminhos distintos (`outro/relatorio_v2.aux`, `bases/minhas-refs.bib`) | idem, com caminhos trocados no `.blg` em disco | **ACEITO** — placeholders de caminho |
    | 3 | POSITIVO trivial: returncode 0 | `run_bibtex_tolerant` com simulador rc=0 | **ACEITO** — caminho trivial preservado, predicado não invocado |
    | 4 | NEGATIVO real: bib malformada | bibtex real → rc=2, `.blg` de 60 linhas em disco | **REJEITADO** — `.blg com 60 linhas; o template literal do caso positivo real tem 48` |
    | 5 | NEGATIVO real: `\bibdata{inexistente}` | bibtex real → rc=2, `.blg` de 53 linhas | **REJEITADO** — `.blg com 53 linhas; ...` |
    | 6 | NEGATIVO real: `\bibstyle{nao-existe}` | bibtex real → rc=2, `.blg` de 57 linhas | **REJEITADO** — `.blg com 57 linhas; ...` |
    | 7 | SINTÉTICO: banner/versão alterados | `Version 7.77z (evil banner)` em disco, rc=2 | **REJEITADO** — fora do template na linha 1 (esperado `Version 0.99e (TeX Live 2026/Arch Linux)`) |
    | 8 | SINTÉTICO: `Database file #2` | idem | **REJEITADO** — fora do template na linha 6 (esperado `Database file #1: {caminho}`) |
    | 9 | SINTÉTICO: `Database file #999` | idem | **REJEITADO** — idem |
    | 10 | SINTÉTICO: segundo `Database file #1` | linha 6 duplicada | **REJEITADO** — `.blg com 49 linhas` |
    | 11 | SINTÉTICO: `max_strings=1` | capacidade alterada | **REJEITADO** — fora do template na linha 2 |
    | 12 | SINTÉTICO: `hash_prime=1` | capacidade alterada | **REJEITADO** — idem |
    | 13 | SINTÉTICO: header divergente (`999 in all`) | idem | **REJEITADO** — fora do template na linha 10 (esperado `33 in all`) |
    | 14 | SINTÉTICO: `write$ -- 8` | contagem divergente | **REJEITADO** — fora do template na linha 47 (esperado `write$ -- 7`) |
    | 15 | SINTÉTICO: built-ins fora de ordem | `write$`/`width$` trocados | **REJEITADO** — fora do template na linha 46 |
    | 16 | SINTÉTICO: diagnóstico com sufixo alterado | `---Unexpected fatal parser condition` no lugar de `---while reading file <aux>` | **REJEITADO** — fora do template na linha 5 |
    | 17 | SINTÉTICO: diagnóstico duplicado | linha 5 duplicada | **REJEITADO** — `.blg com 49 linhas` |
    | 18 | SINTÉTICO: erro pós-estatísticas | linha extra antes do resumo | **REJEITADO** — `.blg com 49 linhas` |
    | 19 | SINTÉTICO: resumo duplicado | `(There was 1 error message)` 2× | **REJEITADO** — `.blg com 49 linhas` |
    | 20 | SINTÉTICO: `(There were 1 error messages)` | plural na linha 48 | **REJEITADO** — fora do template na linha 48 (esperado `(There was 1 error message)`) |
    | 21 | SINTÉTICO: truncado (cabeçalho + diagnóstico) | 5 linhas com newline final | **REJEITADO** — `.blg com 5 linhas; ... tem 48` |
    | 22 | SINTÉTICO: `Warning--` inesperado | aviso antes do resumo | **REJEITADO** — `.blg com 49 linhas` |
    | 23 | SINTÉTICO: linha desconhecida no corpo | idem | **REJEITADO** — `.blg com 49 linhas` |
    | 24 | SINTÉTICO: linha em branco no meio | blank após diagnóstico | **REJEITADO** — `.blg com linha em branco (linha 6): fail-closed` |
    | 25 | SINTÉTICO: linha em branco no fim | `+ "\n"` após o resumo | **REJEITADO** — `.blg com linha em branco (linha 49): fail-closed` |
    | 26 | SINTÉTICO: EOF sem newline final | conteúdo sem `\n` final | **REJEITADO** — `.blg sem newline final (EOF sem LF): fail-closed` |
    | 27 | **NOVO (objeto da correção): .blg CRLF integral** | TODOS os `\n` → `\r\n`, gravado em disco, rc=2 | **REJEITADO** — `.blg com terminador CR/CRLF: fail-closed; o .blg real do BibTeX 0.99e usa somente LF` |
    | 28 | **NOVO: só newline final CRLF** | última linha terminando `\r\n` | **REJEITADO** — mesma mensagem de terminador CR/CRLF |
    | 29 | **NOVO: bare-CR** | TODOS os `\n` → `\r` (separador CR puro) | **REJEITADO** — mesma mensagem de terminador CR/CRLF |
  - Nos casos 27–29 a rejeição vem da checagem de `\r` no predicado — prova de que o CR sobreviveu à leitura corrigida (com `read_text` o `\r` era apagado antes: controle diferencial mostrou ACEITO no caminho antigo).
- Intocáveis confirmados: `git status --porcelain -- fase4/` mostra somente `fase4/scripts/gerar_entrega.py`; template, tex, bib, `verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/`, `.agents/plans/` sem modificação pela task. Commits de entrega (`2fc1438`) e registro separados; `git add` com path explícito.

## Notas

### Dificuldade esperada
1/10 — Correção pontual de uma linha + reexecução da tabela de revalidação via caminho integrado.

### Dificuldade sentida
2/10 — A correção em si é de uma linha; o trabalho real foi na revalidação honesta: (i) construir o simulador de bibtex que grava o `.blg` bruto em disco antes de sair rc=2, para que TODOS os sintéticos passem pelo caminho real de leitura (nenhum caso chama o predicado direto); (ii) dois sintéticos foram inicialmente rejeitados pelo motivo ERRADO (o do diagnóstico com sufixo truncava o arquivo sem intenção e caiu na regra de contagem de linhas; o truncado ficou sem newline final e caiu na regra de EOF antes da contagem) — mutações corrigidas para que o desfecho pareie com o motivo pretendido, como na lição já registrada na 002-4; (iii) adicionar o controle diferencial leitura-antiga vs. leitura-nova para provar que o buraco R002-4-T1 existia e foi fechado (com `read_text` o CRLF integral era ACEITO no caminho integrado; com `read_bytes().decode` o `\r` chega ao predicado e é fatal).

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only.
- Alvo: base `251bb3e`; entrega `2fc1438f2a851f27aed93ed92e93c0de54f6a051`; registro `f0db4c666296760a94f430e4db9126dac3add410`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 8/10 (provisória, inconclusiva); GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9,5/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 9,5/10.
- Nota final: 9/10 — não é média automática. Correção mínima e exata no ponto integrado (leitura → predicado), com controle diferencial (leitura antiga aceitava CRLF; a nova rejeita) reproduzido independentemente por dois revisores.
- Parecer: 2/3 (`fechar`) contra 1/3 (Luna: inconclusiva com recomendação `corrigir`). A lacuna da Luna — falta de evidência independente do positivo real com BibTeX, smoke e verificador — foi coberta dentro do próprio quórum: GLM sd2 e Terra executaram smoke real com BibTeX 0.99e (4 páginas, 0 undefined, 0 overfull, `.blg` de 48 linhas LF aceito pelo caminho corrigido) e `verificar_documentos.py` → `passed`. O núcleo (CR sobrevive à leitura; CRLF integral, newline final CRLF e bare-CR rejeitados via `run_bibtex_tolerant` sobre arquivo em disco, com `raw_has_CR=True` confirmado no predicado) foi reproduzido por Luna, GLM e Terra. Sem achados bloqueantes; limitação declarada: tabela integral de 29 casos verificada por amostragem representativa + equivalência estrutural, não caso a caso. Com o fechamento desta subtask, a família 002 (002 + 002-1 + 002-2 + 002-3 + 002-4 + 002-5) está resolvida: o pipeline de build da Fase 4 rejeita por construção qualquer `.blg` fora do template literal do caso real, com leitura bruta no caminho integrado.
- Decisão: fechar
- Reversão: não se aplica
- Próximo passo: família 002 fechada; task 003 liberada (dependências 001 e 002 resolvidas).

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
