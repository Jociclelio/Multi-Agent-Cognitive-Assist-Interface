# Task 002-6: Correção da 002-5 — regex de contagem de páginas tolera quebra de linha

Estado: pendente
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
- [ ] C1 — Regex tolera contagem de páginas com 1/2/3 dígitos, na mesma linha ou quebrada; casos sintéticos com saída REAL pareada; sem match continua RuntimeError.
- [ ] C2 — Smoke oficial `gerar_entrega.py --smoke` → `passed` com `total_pages: 11`; `verificar_documentos.py` → `passed`; gate do `.blg` intocado.
- [ ] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; intocáveis preservados; commits de entrega e registro separados.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
1/10 — Correção pontual de regex com casos de teste diretos.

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
