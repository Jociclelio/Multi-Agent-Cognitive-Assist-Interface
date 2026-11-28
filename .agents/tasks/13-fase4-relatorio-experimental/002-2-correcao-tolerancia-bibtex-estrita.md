# Task 002-2: Correção da 002-1 — tolerância de bibtex positiva/estrita

Estado: aguardando revisão
Depende de: 002-1
Origem: 002-1 (correção)

## Prompt
Tornar a tolerância do BibTeX em `fase4/scripts/gerar_entrega.py` **positiva/estrita**, sanando o resíduo demonstrado pela revisão da 002-1 (Terra 7/10, `corrigir`; ACHADO-N1 do GLM sd2 aponta o mesmo desenho), preservando a entrega `e3c16fe` (sem reversão):

1. **Problema:** `run_bibtex_tolerant` (≈ `gerar_entrega.py:36-85`) aceita qualquer `.blg` que contenha `I found no \citation commands` e não case com a lista negativa de marcadores fatais. Demonstração: `.blg` sintético com o diagnóstico tolerado + `Unexpected fatal parser condition` (erro fatal não catalogado) foi ACEITO. Além disso, a fronteira depende da convenção singular/plural do BibTeX 0.99e — o caso positivo real contém `(There was 1 error message)`, que a lista negativa não cobre por sorte do desenho.
2. **Correção exigida — tolerância positiva/estrita:** aceitar o retorno do bibtex **somente** quando o `.blg` corresponde, em estrutura, ao caso único conhecido de esqueleto sem citações: diagnóstico `I found no \citation commands` presente **e** nenhuma outra linha de erro reconhecível — implementar por contagem/estrutura, não por lista negativa: ex., extrair a contagem de erros do resumo do BibTeX (`(There was 1 error message)` / `(There were N error messages)`) e exigir que **exista exatamente 1 erro e ele seja o diagnóstico esperado**; qualquer resíduo de erro não reconhecido, contagem > 1, ou linha de erro fora do padrão conhecido → falha fatal. Manter o caso positivo real verde (testar com o esqueleto atual) e todos os casos negativos reais rejeitados: bib malformada (`Illegal end of database file` + `There were 2 error messages`), `\bibdata{inexistente}`/BIBINPUTS quebrado (`couldn't open` + `There were 3 error messages`), e o novo caso do revisor (diagnóstico + erro fatal não catalogado) — **rejeitado**.
3. **Revalidação completa:** refazer o smoke build isolado em `/tmp/opencode/fase4-correcao-0022/` (esqueleto atual → `passed`, 0 undefined, 0 overfull, `.blg` com somente o diagnóstico); rodar `verificar_documentos.py` (`passed`); executar os casos negativos de bibtex com o bibtex real instalado **e** com `.blg` sintético controlado (o caso do revisor), documentando comando + saída de cada um.
4. Não alterar `verificar_documentos.py` (R002-2 já fechado e verificado por 3) nem qualquer outro arquivo além do mínimo necessário em `gerar_entrega.py`.

Restrições INVIOÁVEIS: `fase4/template-fase4.tex`, `fase4/fase4_relatorio_experimental.tex`, `fase4/references.bib`, `fase4/scripts/verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `data/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase4/scripts/gerar_entrega.py` — `run_bibtex_tolerant` e `compile_report` (objeto único da correção).
- `.agents/tasks/13-fase4-relatorio-experimental/002-1-...md` — seção Revisão consolidada (R002-1R, ACHADO-N1) com as evidências dos revisores.
- `fase4/fase4_relatorio_experimental.tex` + `fase4/references.bib` — caso positivo (esqueleto sem citações; `.blg` real contém `(There was 1 error message)` + diagnóstico).
- Transcrições/evidências da rodada em `/tmp/opencode/review-terra-0021/` e `/tmp/opencode/review-glm-0021/` (se ainda existirem — reconstruir os casos se necessário; a especificação acima é autocontida).

## Corretude
- [x] C1 — Tolerância positiva/estrita implementada: aceita somente contagem de erros == 1 e igual ao diagnóstico de ausência de citações; caso positivo real verde; todos os negativos rejeitados, incluindo diagnóstico + erro não catalogado (sintético) — evidência por comando e saída de cada caso. (Ver tabela na seção Execução.)
- [x] C2 — Smoke build isolado em `/tmp/opencode/fase4-correcao-0022/` verde com o esqueleto atual (0 undefined, 0 overfull); `verificar_documentos.py` `passed`.
- [x] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; template, tex, bib, verificador, `fase3/`, `eduagent/`, `ui/` intocados; commits de entrega e registro separados.

## Execução
- Modelo: GLM-5.3-Flash (provider `sd2`, via `~/sd2-llm.sh`) — identidade informada pelo runtime.
- Base: `1f3c15c` (branch `melhorias-jociclelio`).
- Entrega: `e662572` — "Torna a tolerancia do bibtex da Fase 4 positiva e estrita (contagem e estrutura do .blg)".
- Arquivos da entrega: `fase4/scripts/gerar_entrega.py` (único arquivo; `run_bibtex_tolerant` reescrito + novo `_assert_bibtex_only_missing_citations`).
- Desenho da correção (positiva/estrita, sem lista negativa): com `returncode != 0`, o `.blg` deve ter (i) resumo do BibTeX presente — `(There was 1 error message)` (singular) ou `(There were N error messages)` (plural) — com contagem **exatamente 1**; (ii) corpo do `.blg` (linhas antes das estatísticas `You've used`) integralmente conformante a uma **gramática positiva** de linhas benignas (cabeçalho do BibTeX, `Database file #N:`, avisos `Warning--` e o diagnóstico `I found no \citation commands---...`, este exatamente 1 vez). Qualquer linha fora da gramática (erro fatal não catalogado, contexto de erro `---line N`/` : ...`, blg truncado sem estatísticas) é falha fatal. `returncode == 0` (avisos apenas) segue o caminho trivial; citações indefinidas continuam capturadas por `compile_report` no log do pdflatex (comportamento da 002-1 preservado).
- Evidências (harness em `/tmp/opencode/fase4-correcao-0022/harness.py`, nada gravado em `fase4/`; BibTeX real 0.99e TeX Live 2026 salvo nos casos sintéticos):
  - **Smoke build isolado** (`gerar_entrega.compile_report` com `out=/tmp/opencode/fase4-correcao-0022/smoke`): `passed`, `total_pages: 4`, 0 `Overfull`, 0 `undefined`; `.blg` com somente `I found no \citation commands---while reading file fase4_relatorio_experimental.aux` + `(There was 1 error message)`.
  - **Verificador:** `python3 fase4/scripts/verificar_documentos.py` → `returncode 0`, `"status": "passed"`.
  - Tabela comando→saída (`run_bibtex_tolerant` importado do script corrigido; caso = chamada `run_bibtex_tolerant("bibtex", <base>, <dir>, env)`):
    | # | Caso | Entrada | Saída |
    |---|------|---------|-------|
    | 1 | POSITIVO real (esqueleto atual) | `.aux` real do smoke (sem `\citation`), bibtex real → returncode 2, `.blg` com 1 diagnóstico | **ACEITO** |
    | 2 | NEGATIVO real: bib malformada | `@article{x, ...` sem fechar → returncode 2, `(There were 2 error messages)` + `Illegal end of database file` | **REJEITADO** — `bibtex reportou 2 erros; tolerado somente 1` |
    | 3 | NEGATIVO real: `\bibdata{inexistente}` | returncode 2, `(There were 3 error messages)` + `I couldn't open database file` + `I found no database files` | **REJEITADO** — `bibtex reportou 3 erros; tolerado somente 1` |
    | 4 | NEGATIVO real: `\bibstyle{nao-existe}` | returncode 2, 3 erros sem diagnóstico | **REJEITADO** — `bibtex reportou 3 erros; tolerado somente 1` |
    | 5 | NEGATIVO sintético (revisor): diagnóstico + `Unexpected fatal parser condition`, resumo `(There were 2 error messages)` | `.blg` controlado, returncode simulado 2 | **REJEITADO** — `bibtex reportou 2 erros; tolerado somente 1` |
    | 6 | NEGATIVO sintético adversário (revisor): diagnóstico + `Unexpected fatal parser condition`, resumo `(There was 1 error message)` | `.blg` controlado — prova rejeição **estrutural**, não só por contagem | **REJEITADO** — `linha de erro não reconhecida no .blg: 'Unexpected fatal parser condition---line 1 of file sin.aux'` |
    | 7 | NEGATIVO sintético: `.blg` truncado (sem estatísticas — abort real) | `.blg` controlado | **REJEITADO** — `.blg truncado: estatísticas finais ausentes` |
    | 8 | POSITIVO trivial (002-1): `\citation{outra}` sem entrada | warning, returncode 0 | **ACEITO** (indefinição capturada depois por `compile_report`) |
- Intocáveis confirmados: `git status --porcelain -- fase4/` mostra somente `fase4/scripts/gerar_entrega.py`; template, tex, bib, `verificar_documentos.py`, `fase3/`, `eduagent/`, `ui/` sem modificação. Commits de entrega (`e662572`) e registro separados.

## Notas

### Dificuldade esperada
2/10 — Correção única e bem especificada (tolerância por contagem/estrutura); risco único é o formato exato do resumo do BibTeX 0.99e, resolvido testando com o bibtex real instalado.

### Dificuldade sentida
3/10 — A parte por contagem foi direta (resumo capturado empiricamente com BibTeX real 0.99e: singular `(There was 1 error message)` / plural `(There were N error messages)`). A decisão de desenho foi o que fazer com o caso adversário do revisor quando ele carrega resumo de **1** erro (diagnóstico + `Unexpected fatal parser condition`): contagem sozinha não rejeita. Resolvido com gramática positiva do corpo do `.blg` (whitelist de linhas benignas + diagnóstico exatamente 1×), que rejeita qualquer resíduo sem recorrer a lista negativa — custo é fail-closed para formatos de aviso/erro não observados (ex.: avisos multilinha), aceito como filosofia do projeto e documentado no código. Casos 5–7 do harness cobrem as variantes sintéticas (resumo 2 erros, resumo 1 erro e blg truncado).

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
