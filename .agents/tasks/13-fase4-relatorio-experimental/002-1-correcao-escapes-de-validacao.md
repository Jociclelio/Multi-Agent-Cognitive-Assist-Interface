# Task 002-1: Correção da 002 — escapes de validação no verificador e no pipeline

Estado: pendente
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
- [ ] C1 — `run_bibtex_tolerant` aceita somente o diagnóstico único de ausência de citações; casos negativos (bib malformada, BIBINPUTS quebrado, outros erros no `.blg`) são rejeitados com falha do build — evidência por comando e saída.
- [ ] C2 — Verificador detecta `\cite[a][b]{inexistente}` e `\citep[cf.]{x}` (teste negativo com saída de falha), mantendo `passed` no caso positivo e nos testes negativos originais — evidência por comando e saída.
- [ ] C3 — Smoke build isolado em `/tmp/opencode/fase4-correcao-002/` verde (0 referências indefinidas, 0 overfull) com o esqueleto atual; diff limitado a `fase4/scripts/gerar_entrega.py`, `fase4/scripts/verificar_documentos.py` (e `fase4/README-entrega.md` se aplicável); template e `fase3/` intocados.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
2/10 — Correções pontuais e bem especificadas pelos revisores, com casos de teste prontos; risco único é regressão do caso positivo (esqueleto sem citações), coberto pelo smoke.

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
