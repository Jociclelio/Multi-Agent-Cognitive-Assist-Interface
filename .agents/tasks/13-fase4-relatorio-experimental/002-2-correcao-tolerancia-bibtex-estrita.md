# Task 002-2: Correção da 002-1 — tolerância de bibtex positiva/estrita

Estado: pendente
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
- [ ] C1 — Tolerância positiva/estrita implementada: aceita somente contagem de erros == 1 e igual ao diagnóstico de ausência de citações; caso positivo real verde; todos os negativos rejeitados, incluindo diagnóstico + erro não catalogado (sintético) — evidência por comando e saída de cada caso.
- [ ] C2 — Smoke build isolado em `/tmp/opencode/fase4-correcao-0022/` verde com o esqueleto atual (0 undefined, 0 overfull); `verificar_documentos.py` `passed`.
- [ ] C3 — Diff limitado a `fase4/scripts/gerar_entrega.py`; template, tex, bib, verificador, `fase3/`, `eduagent/`, `ui/` intocados; commits de entrega e registro separados.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
2/10 — Correção única e bem especificada (tolerância por contagem/estrutura); risco único é o formato exato do resumo do BibTeX 0.99e, resolvido testando com o bibtex real instalado.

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
