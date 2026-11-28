# Task 002-1: Correção da 002 — escapes de validação no verificador e no pipeline

Estado: aguardando subtask (corrigir — subtask 002-2)
Depende de: 002
Origem: 002 (correção)

## Prompt
Sanar os dois escapes de validação demonstrados pela revisão da task 002 (Terra 7/10, reproduzidos em cópia isolada; ACHADO-1 do GLM sd2 é da mesma família), preservando a entrega `0435684` (sem reversão):

1. **`fase4/scripts/gerar_entrega.py` — tolerância do bibtex (R002-1, alto; ACHADO-1 GLM):** `run_bibtex_tolerant` (≈ linhas 40-59) aceita qualquer falha que contenha "I found no \citation commands", mesmo acompanhada de outros erros. Demonstrações de escape: (i) entrada BibTeX malformada → "There were 2 error messages" passou como sucesso; (ii) `BIBINPUTS` ausente → "I couldn't open database file" + "I found no database files" passaria. Corrigir o predicado para aceitar **exclusivamente** o diagnóstico único e completo de ausência de citações do esqueleto: presença de "i found no \citation commands" **e** ausência de qualquer outra mensagem de erro no `.blg` (rejeitar "there were N error messages" com N>0, "couldn't open database", "i found no database files", "i didn't find", "while executing" etc.). Qualquer outro erro continua fatal.
2. **`fase4/scripts/verificar_documentos.py` — regex de citações (R002-2, médio):** as regex (≈ linhas 94-103) não cobrem argumentos opcionais: `\cite[antes][depois]{chave}` não é coletado e `\citep[cf.]{chave}` não é detectado como proibido. Corrigir a coleta de `\cite`/`\citeonline` e a proibição de `\citep`/`\citet` para reconhecer zero ou mais argumentos opcionais `[...]` entre o comando e a chave.
3. **Revalidação obrigatória:** rodar o verificador na árvore (`passed`), repetir os testes negativos originais (marcador `%isso deve ser removido`; `\cite{chave-inexistente}`) **e** os novos casos negativos: `\cite[a][b]{chave-inexistente-xyz}`, `\citep[cf.]{qualquer}`, entrada BibTeX malformada no smoke, `BIBINPUTS` quebrado — todos devem ser **rejeitados**. Refazer um smoke build isolado em `/tmp/opencode/fase4-correcao-002/` (não gravar em `fase4/`; o smoke da entrega não é commitado) provando que o pipeline segue verde com o esqueleto atual.
4. **Opcional (ACHADO-2, baixo):** remover a escrita duplicada de `verificacao_documental.json` em `gerar_entrega.py` (grava antes e depois da compilação) — faça só se não complicar o fluxo de validação prévia.

Restrições INVIOÁVEIS: `fase4/template-fase4.tex`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase4/scripts/gerar_entrega.py` — `run_bibtex_tolerant` e `compile_report` (objetos da correção).
- `fase4/scripts/verificar_documentos.py` — regex de citações e detecção de marcadores (objeto da correção).
- `.agents/tasks/13-fase4-relatorio-experimental/002-...md` — seção Revisão consolidada (R002-1, R002-2, ACHADO-1/2) e critérios originais.
- `fase4/fase4_relatorio_experimental.tex`, `fase4/references.bib` — intocados nesta correção (servem de caso positivo).
- `fase4/README-entrega.md` — atualizar apenas se o comportamento documentado do bibtex tolerante mudar semanticamente.

## Corretude
- [x] C1 — `run_bibtex_tolerant` aceita somente o diagnóstico único de ausência de citações; casos negativos (bib malformada, BIBINPUTS quebrado, outros erros no `.blg`) são rejeitados com falha do build — evidência por comando e saída.
- [x] C2 — Verificador detecta `\cite[a][b]{inexistente}` e `\citep[cf.]{x}` (teste negativo com saída de falha), mantendo `passed` no caso positivo e nos testes negativos originais — evidência por comando e saída.
- [x] C3 — Smoke build isolado em `/tmp/opencode/fase4-correcao-002/` verde (0 referências indefinidas, 0 overfull) com o esqueleto atual; diff limitado a `fase4/scripts/gerar_entrega.py`, `fase4/scripts/verificar_documentos.py` (e `fase4/README-entrega.md` se aplicável); template e `fase3/` intocados.

## Execução
- Modelo: GLM-5.3-Flash (provider `sd2`, via `~/sd2-llm.sh`) — identidade informada pelo runtime.
- Base: `dc765bb` (branch `melhorias-jociclelio`).
- Entrega: `e3c16fe` — "Corrige escapes de validacao no verificador de documentos e no bibtex tolerante da Fase 4".
- Arquivos da entrega: `fase4/scripts/gerar_entrega.py`, `fase4/scripts/verificar_documentos.py` (`fase4/README-entrega.md` não exigiu mudança: o comportamento de tolerância do bibtex não está documentado semanticamente nele).
- Evidências (todas em cópia isolada sob `/tmp/opencode/fase4-correcao-002/`, nada gravado em `fase4/` além dos scripts):
  - **Correção 1 (`run_bibtex_tolerant`):** novo predicado exige o diagnóstico `I found no \citation commands` presente **e** nenhum outro erro no `.blg`: todo "I found no ..." restante após remover o diagnóstico é fatal, e `_BIBTEX_FATAL_MARKERS` rejeita `there were \d+ error messages`, `couldn't open`, `i didn't find`, `while executing`, `you're missing`, `i'm skipping`, `aborted`, `illegal` etc. Testes (aux sintético + `bibtex` real):
    - aux sem `\citation` → **ACEITO** (blg: apenas `I found no \citation commands`);
    - bib malformada (`@article{x, ...` sem fechar) → **REJEITADO** (RuntimeError; antes passava como "There were 2 error messages");
    - `\bibdata{inexistente}` / BIBINPUTS quebrado → **REJEITADO** (`I couldn't open database file inexistente.bib` + `I found no database files`; antes passaria);
    - `\citation{outra}` sem entrada (só warning, `returncode=0`) → ACEITO pelo caminho trivial, correto: a citação indefinida é capturada depois por `compile_report` no log do pdflatex.
  - **Correção 2 (regex de citações):** `CITATION_RE` e `FORBIDDEN_CITE_RE` com `(?:\s*\[[^\]]*\])*` (zero ou mais argumentos opcionais). Sanity de regex: `\cite[a][b]{a,b}`, `\citeonline[cf.]{c}`, `\cite{d}` coletam `a,b,c,d`; `\citep[cf.]{x}`, `\citet[see][p. 5]{y}`, `\citep{x}`, `\citep*{z}` detectados como proibidos; `\citep{x}` não é coletado como citação válida. Testes negativos do verificador (cópias com `.tex` modificado, `python3 verificar_documentos.py --root <cópia>`):
    - `%isso deve ser removido` em seção preenchida (via `filled_sections={"Contexto da Avaliação"}`) → `AssertionError: Instrução '%isso deve ser removido' remanescente...` (REJEITADO);
    - `\cite{chave-inexistente}` → `Citação sem entrada no references.bib: ['chave-inexistente']` (REJEITADO);
    - `\cite[a][b]{chave-inexistente-xyz}` → `Citação sem entrada no references.bib: ['chave-inexistente-xyz']` (REJEITADO — antes passava);
    - `\citep[cf.]{attilio2026}` → `Usar apenas \cite ou \citeonline no corpo` (REJEITADO — antes passava).
  - **Caso positivo (árvore):** `python3 fase4/scripts/verificar_documentos.py` → `"status": "passed"` (14 chaves, 0 citações pendentes, exit 0).
  - **Smoke build isolado:** `compile_report` com `out=/tmp/opencode/fase4-correcao-002/smoke` e `BIBINPUTS` da cópia → `{"status": "passed", "total_pages": 4}`; log com 0 `Overfull` e 0 `undefined`; `.blg` contém somente o diagnóstico tolerado.
  - **Intocáveis confirmados:** `git status --porcelain -- fase4/` mostra somente os dois scripts; template, `fase3/`, `fase4_relatorio_experimental.tex` e `references.bib` sem modificação.
- Correção opcional aplicada (ACHADO-2, baixo risco): escrita duplicada de `verificacao_documental.json` removida — o JSON passa a ser gravado uma única vez, após a compilação bem-sucedida e com metadados de compilação; a verificação pré-compilação continua servindo de porte.

## Notas

### Dificuldade esperada
2/10 — Correções pontuais e bem especificadas pelos revisores, com casos de teste prontos; risco único é regressão do caso positivo (esqueleto sem citações), coberto pelo smoke.

### Dificuldade sentida
2/10 — Correções bem especificadas; única dificuldade foi de instrumentação dos testes de bibtex (primeira rodada do harness usou `BIBINPUTS` relativo e produziu falso negativo no caso "ok", refeito com caminho absoluto), e a definição de "nenhuma outra mensagem de erro" exigiu decisão de desenho: lista explícita de marcadores fatais + regra genérica de que todo "I found no ..." residual (além do diagnóstico) é fatal, o que cobre mensagens não listadas como `I found no \bibdata command`.

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only (mesmo protocolo da rodada da 002).
- Alvo: base `dc765bb`; entrega `e3c16fe0968630e4072b0ac547f4b5b688dff9d3`; registro `353d82acfd7d2880d2b7d2abb901a52e2dc34212`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 9/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 7/10.
- Nota final: 8/10 — não é média automática. Os dois escapes REAIS demonstrados na revisão da 002 (bib malformada, BIBINPUTS quebrado, `\cite[a][b]{inexistente}`, `\citep[cf.]{x}`) foram sanados e verificados por três revisores com contraprova antigo-vs-novo (o código de `0435684` passava; o de `e3c16fe` rejeita, com BibTeX real 0.99e). O resíduo que impede o fechamento é estrutural: a tolerância do bibtex continua baseada em lista negativa de marcadores.
- Parecer: convergência 2/3 (`fechar`) contra 1/3 (`corrigir`) — resolvida como corrigir pelo critério literal da própria subtask ("aceita exclusivamente o diagnóstico único... qualquer outro erro continua fatal"), que a Terra demonstrou não estar implementado: em harness isolado, `.blg` sintético com diagnóstico tolerado + `Unexpected fatal parser condition` (erro fatal não catalogado) foi ACEITO (`gerar_entrega.py:77-81`). O achado é concreto e reproduzido, ainda que sintético (não é mensagem conhecida do BibTeX 0.99e instalado). O ACHADO-N1 do GLM sd2 (baixo) é da mesma família: dependência da convenção singular/plural (`(There was 1 error message)` no caso positivo) e recomendação explícita de tolerância positiva/estrita (contagem de erros == 1 e igual ao diagnóstico). C2 (regex de citações com argumentos opcionais) verificado por 3, sem achados; C3 (smoke isolado verde, isolamento do diff nos 2 scripts) verificado por 3; ACHADO-2 opcional (escrita única do JSON) aplicado corretamente. Luna validou os diagnósticos sinteticamente (limitação declarada); GLM e Terra usaram bibtex real.
- Decisão: corrigir
- Reversão: não se aplica — entrega preservada; correção delimitada ao predicado de tolerância do bibtex.
- Próximo passo: subtask `002-2-correcao-tolerancia-bibtex-estrita.md` (pendente) — tornar a tolerância positiva/estrita; depois, família 002 fechada libera 003.

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
