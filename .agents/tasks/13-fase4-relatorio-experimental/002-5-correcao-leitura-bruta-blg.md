# Task 002-5: Correção da 002-4 — leitura bruta do `.blg` no caminho real

Estado: pendente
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
- [ ] C1 — Leitura sem transformação de terminadores no caminho real; CRLF/bare-CR REJEITADOS via `run_bibtex_tolerant` (evidência comando → saída real); tabela completa de revalidação via caminho integrado, todos os desfechos conforme.
- [ ] C2 — Smoke build isolado em `/tmp/opencode/fase4-correcao-0025/` verde; `verificar_documentos.py` → `passed`; positivo real aceito pelo caminho corrigido.
- [ ] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; intocáveis preservados; commits de entrega e registro separados.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
1/10 — Correção pontual de uma linha + reexecução da tabela de revalidação via caminho integrado.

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
