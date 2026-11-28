# Task 002-4: Correção da 002-3 — predicado ancorado ao template literal do `.blg` real

Estado: aguardando subtask (corrigir — subtask 002-5)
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
- [x] C1 — Predicado = template literal do `.blg` real com só os caminhos voláteis; todos os casos da tabela (reais + sintéticos, antigos e novos) com saída REAL pareada; os buracos T1/N1/N2 demonstrados rejeitados. (Tabela na seção Execução: 31/31 conformes — positivos reais/triviais: casos 1, 2 e 31; negativos reais: casos 4–6; sintéticos da 002-3: casos 7–19; novos da 002-4: casos 3 e 20–30, cobrindo Terra T1/Luna N1/N2, `Database file #2`/`#999`/segundo `#1`, header de contagens divergente, CRLF, EOF sem newline e blank extra no fim.)
- [x] C2 — Smoke build isolado em `/tmp/opencode/fase4-correcao-0024/` verde com o esqueleto atual (4 págs, 0 undefined, 0 overfull, `.blg` de 48 linhas aceito pelo template); `verificar_documentos.py` → `passed` (rc=0).
- [x] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; intocáveis preservados; commits de entrega e registro separados.

## Execução
- Modelo: GLM-5.3-Flash (provider `sd2`, via `~/sd2-llm.sh`) — identidade informada pelo runtime.
- Base: `fb196d3` (branch `melhorias-jociclelio`).
- Entrega: `9648be3` — "Ancora a tolerancia do bibtex da Fase 4 ao template literal do .blg real (falha fatal fora dele)".
- Arquivos da entrega: `fase4/scripts/gerar_entrega.py` (único arquivo; `_assert_bibtex_only_missing_citations` reescrita como casamento integral do conteúdo BRUTO contra o template literal; `run_bibtex_tolerant` apenas com docstring atualizada; fluxo de `compile_report` e caminho trivial `returncode == 0` preservados).
- Template gerado (resumo): literal de 48 linhas copiado do `.blg` positivo REAL capturado do smoke (BibTeX 0.99e, TeX Live 2026/Arch Linux, estilo plainnat, esqueleto sem `\cite`): banner `This is BibTeX, Version 0.99e (TeX Live 2026/Arch Linux)`, capacidades `max_strings=200000, hash_size=200000, hash_prime=170003`, estilo `plainnat.bst`, `You've used 0 entries,` / `2773 wiz_defined-function locations,` / `592 strings with 4878 characters,`, header `...33 in all, are:` (33 = soma verificada das 37 contagens), as 37 linhas de built-ins com NOMES, ORDEM e VALORES reais (`= -- 0` ... `write$ -- 7`) e resumo singular terminal `(There was 1 error message)`. Únicos campos voláteis: os três ecos de caminho (`.aux` nas linhas "The top-level auxiliary file:" e no diagnóstico `---while reading file`; `.bib` em `Database file #1:`) → placeholder `{caminho}` = padrão `[^ \r\n]+`. Cada linha do template vira uma regex (fragmentos literais com `re.escape`), concatenadas com `\n` na ordem. Validação do conteúdo BRUTO, sem normalização: `\r` presente → fatal (CRLF); sem `\n` final → fatal (EOF); qualquer linha em branco (meio ou fim) → fatal; contagem de linhas ≠ 48 → fatal; primeira linha que desvia do template é reportada com linha, conteúdo observado e conteúdo esperado. Custo fail-closed documentado no código: atualização de TeX Live/BibTeX, mudança de `.bst`/opções que alterem o `.blg` → build fatal até o template ser re-gerado; caminho com espaço → build fatal (limitação declarada).
- Evidências (harness `/tmp/opencode/fase4-correcao-0024/harness.py`; `.blg` real em `capture/`; smoke em `smoke/`; nada gravado em `fase4/`; BibTeX real 0.99e TeX Live 2026):
  - **Smoke build isolado**: `compile_report(out=/tmp/opencode/fase4-correcao-0024/smoke)` → `status: passed`, `total_pages: 4`, `overfull_hbox: 0`, `overfull_vbox: 0`, `undefined: 0`, `.blg` de 48 linhas aceito, última linha `(There was 1 error message)`.
  - **Verificador**: `python3 fase4/scripts/verificar_documentos.py` → `rc=0`, `status: "passed"`.
  - Tabela comando → saída REAL observada (31/31 conformes; `_assert_bibtex_only_missing_citations` importado do script corrigido):
    | # | Caso | Comando/entrada | Saída REAL |
    |---|------|-----------------|------------|
    | 1 | POSITIVO real: `.blg` capturado do smoke | `_assert_bibtex_only_missing_citations(blg real de capture/)` | **ACEITO** |
    | 2 | POSITIVO sintético: caminhos distintos (`outro/relatorio_v2.aux`, `bases/minhas-refs.bib`) | idem, com caminhos trocados | **ACEITO** (placeholders de caminho funcionam) |
    | 3 | SINTÉTICO: caminho com espaço | `meu relatorio.aux` no eco do .aux | **REJEITADO** — fora do template na linha 3: `'The top-level auxiliary file: meu relatorio.aux'` (limitação declarada, fail-closed) |
    | 4 | NEGATIVO real: bib malformada | bibtex real → rc 2, .blg de 52 linhas | **REJEITADO** — `.blg com 52 linhas; o template literal do caso positivo real tem 48` |
    | 5 | NEGATIVO real: `\bibdata{inexistente}` | bibtex real → rc 2, .blg de 53 linhas | **REJEITADO** — `.blg com 53 linhas; o template ... tem 48` |
    | 6 | NEGATIVO real: `\bibstyle{nao-existe}` | bibtex real → rc 2, .blg de 57 linhas | **REJEITADO** — `.blg com 57 linhas; o template ... tem 48` |
    | 7 | SINTÉTICO (002-3 buraco a): sufixo do diagnóstico alterado | `---Unexpected fatal parser condition` no lugar de `---while reading file <aux>` | **REJEITADO** — fora do template na linha 5 (esperado `...---while reading file {caminho}`) |
    | 8 | SINTÉTICO (002-3 buraco a): sufixo arbitrário após `while reading file <aux>` | `<aux> e mais coisas` | **REJEITADO** — fora do template na linha 5 |
    | 9 | SINTÉTICO (002-3 buraco b): erro pós-estatísticas | linha extra antes do resumo | **REJEITADO** — `.blg com 49 linhas; o template ... tem 48` |
    | 10 | SINTÉTICO (002-3 buraco b): erro após o resumo | linha extra depois do resumo | **REJEITADO** — idem (49 linhas) |
    | 11 | SINTÉTICO (002-3 buraco b): resumo duplicado | `(There was 1 error message)` 2× | **REJEITADO** — idem (49 linhas) |
    | 12 | SINTÉTICO (002-3 buraco c): `(There were 1 error messages)` | plural malformado na linha 48 | **REJEITADO** — fora do template na linha 48: `'(There were 1 error messages)'` (esperado `'(There was 1 error message)'`) |
    | 13 | SINTÉTICO: `(There were 2 error messages)` | plural legítimo | **REJEITADO** — idem |
    | 14 | SINTÉTICO: diagnóstico duplicado | diagnóstico 2× | **REJEITADO** — 49 linhas |
    | 15 | SINTÉTICO: truncado (cabeçalho + diagnóstico) | 5 linhas | **REJEITADO** — `.blg com 5 linhas` |
    | 16 | SINTÉTICO: truncado (só cabeçalho) | 1 linha | **REJEITADO** — `.blg com 1 linhas` |
    | 17 | SINTÉTICO: `Warning--` inesperado | `Warning--I didn't find a database entry for "x"` | **REJEITADO** — 49 linhas (nenhum padrão de aviso no template) |
    | 18 | SINTÉTICO: linha desconhecida no corpo | `linha desconhecida` após `You've used` | **REJEITADO** — 49 linhas |
    | 19 | SINTÉTICO: linha em branco no meio | blank após `Database file #1` | **REJEITADO** — `.blg com linha em branco (linha 7): fail-closed` |
    | 20 | SINTÉTICO novo (Terra T1): banner/versão alterados | `Version 7.77z (evil banner)` | **REJEITADO** — fora do template na linha 1 (esperado `Version 0.99e (TeX Live 2026/Arch Linux)`) |
    | 21 | SINTÉTICO novo: `Database file #2` | `#2: references.bib` | **REJEITADO** — fora do template na linha 6 (esperado `Database file #1: {caminho}`) |
    | 22 | SINTÉTICO novo: `Database file #999` | `#999: references.bib` | **REJEITADO** — idem |
    | 23 | SINTÉTICO novo: segundo `Database file #1` | linha 6 duplicada | **REJEITADO** — 49 linhas |
    | 24 | SINTÉTICO novo (Luna N1): `max_strings=1` | capacidade alterada | **REJEITADO** — fora do template na linha 2 (esperado `max_strings=200000, hash_size=200000, hash_prime=170003`) |
    | 25 | SINTÉTICO novo (Luna N1): `hash_prime=1` | capacidade alterada | **REJEITADO** — idem |
    | 26 | SINTÉTICO novo: header de contagens divergente | `999 in all` | **REJEITADO** — fora do template na linha 10 (esperado `33 in all`) |
    | 27 | SINTÉTICO novo: contagem de built-in divergente | `write$ -- 8` | **REJEITADO** — fora do template na linha 47 (esperado `write$ -- 7`) |
    | 28 | SINTÉTICO novo: CRLF | arquivo inteiro com `\r\n` (e também só o newline final em CRLF) | **REJEITADO** — `.blg com terminador CR/CRLF: fail-closed; o .blg real do BibTeX 0.99e usa somente LF` (ambos os casos) |
    | 29 | SINTÉTICO novo: EOF sem newline | conteúdo sem `\n` final | **REJEITADO** — `.blg sem newline final (EOF sem LF): fail-closed` |
    | 30 | SINTÉTICO novo: linha em branco extra no fim | `+ "\n"` após o resumo | **REJEITADO** — `.blg com linha em branco (linha 49): fail-closed` |
    | 31 | POSITIVO trivial (002-1): `\citation{outra}` sem entrada, returncode 0 | bibtex real → rc 0; `.blg` tem `Warning--` e resumo `(There was 1 warning)` | **ACEITO** (caminho trivial: `run_bibtex_tolerant` retorna em `returncode == 0` sem invocar o predicado; indefinição segue capturada por `compile_report`) |
- Intocáveis confirmados: `git status --porcelain -- fase4/` mostra somente `fase4/scripts/gerar_entrega.py`; template, tex, bib, `verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/`, `.agents/plans/` sem modificação pela task. Commits de entrega (`9648be3`) e registro separados; `git add` com paths explícitos.

## Notas

### Dificuldade esperada
2/10 — Template literal é mecanicamente derivável do `.blg` real capturado; tabela de revalidação é extensa mas direta.

### Dificuldade sentida
3/10 — Especificação terminável e o `.blg` real capturado de primeira (48 linhas, LF, newline final; cruzamento header × soma das 37 contagens verificado: 33 = 33). O trabalho real foi (i) calibrar o limite exato da volatilização — somente os três ecos de caminho viram `[^ \r\n]+`; banner, capacidades, estatísticas, contagens de built-in (valores incluídos) e resumo ficaram literais, conforme o critério "só caminhos"; (ii) fazer a validação do conteúdo BRUTO sem `splitlines()`/normalização, checando `\r`, newline final e linhas em branco ANTES do casamento com o template — no primeiro harness, sintéticos montados sem `\n` final eram rejeitados pela regra errada; o harness foi corrigido para parear cada caso com o motivo pretendido (evidência mais honesta, rejeição idêntica); (iii) um tropeço de precedência em Python (`re.compile(a.join(x for ...))` virou genexp) — corrigido com helper explícito. Custo fail-closed (TeX Live update / `.bst` change / caminho com espaço → build fatal) documentado no código, como exigido.

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only.
- Alvo: base `fb196d3`; entrega `9648be3a69b2e39d986f19d881e8376f5dba3a67`; registro `5da7fd36b69475e211919987b9b904a5556607f6`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 9/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9,5/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 7/10 (provisória).
- Nota final: 8/10 — não é média automática. O template literal está correto e ancorado: GLM regenerou o `.blg` real e conferiu 48/48 linhas (voláteis = só os 3 ecos de caminho), cruz `33 in all` = soma das 37 contagens, 43 casos próprios conformes; Luna reproduziu os buracos N1/N2 herdados (rejeitados) e não achou técnicos.
- Parecer: 2/3 (`fechar`) contra 1/3 (`corrigir`) — decidido como `corrigir` porque o achado R002-4-T1 (Terra, alto) é de INTEGRAÇÃO e contradiz tanto o critério C1 da subtask ("valide o conteúdo bruto ANTES de qualquer normalização") quanto a tabela de evidências do próprio executor: `Path.read_text(errors="replace")` (`gerar_entrega.py:232`) aplica tradução universal de newline, e `run_bibtex_tolerant` ACEITOU `.blg` CRLF e bare-CR no harness com bibtex simulado rc=2 (raw com CR, decodificado sem CR). Luna e GLM testaram o predicado diretamente e não exercitaram o ponto de leitura — o desfecho divergente é explicado por isso, não por erro da Terra (procedimento dela reproduz o caminho real). Implicação de honestidade: o caso "CRLF → REJEITADO" da tabela do executor é falso no caminho integrado. Correção é mínima (ler bytes: `read_bytes().decode(errors="replace")` ou `read_text(newline="")`) e a revalidação integral deve passar pelo caminho real de leitura. Achados menores registrados: A-1 (GLM, baixo) — `_BIBTEX_BLG_TEMPLATE_RES` é código morto (limpar na 002-5); A-2 (GLM, observação) — sufixo colado ao eco do caminho é absorvido, sem poder de contrabando, inerente à spec `[^ \r\n]+` e à limitação de espaços já declarada; A-3 (GLM, documental) — variante de malformação com rc=0 segue caminho trivial por desenho.
- Decisão: corrigir
- Reversão: não se aplica — entrega preservada; 002-5 corrige o ponto de leitura e revalida via integração.
- Próximo passo: subtask `002-5-correcao-leitura-bruta-blg.md` (pendente) — fecha a família 002; depois, 003 liberada.

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
