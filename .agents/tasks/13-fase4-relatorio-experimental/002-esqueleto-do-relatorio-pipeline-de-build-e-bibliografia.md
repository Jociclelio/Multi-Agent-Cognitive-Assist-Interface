# Task 002: Esqueleto do relatório, pipeline de build e bibliografia

Estado: aguardando revisão
Depende de: nenhuma
Origem: nenhuma

## Prompt
Preparar a infraestrutura documental da Fase 4 para que as tasks de redação (003/004) só escrevam conteúdo:

1. **Relatório**: criar `fase4/fase4_relatorio_experimental.tex` a partir de `fase4/template-fase4.tex`, preservando a estrutura oficial (capa com título do projeto, alunos/RA, seções `Contexto da Avaliação`, `Resultados Experimentais`, `Discussão`, `Conclusão`, `Apêndice*`), removendo as instruções em itálico (`%isso deve ser removido`) somente das seções que forem preenchidas nesta task — as demais ficam com placeholder visível até a redação. Usar `natbib` com `\cite`/`\citeonline` (nunca `\citep`/`\citet`), exatamente um `\bibliography{references}`.
2. **Bibliografia**: criar `fase4/references.bib` herdando/adaptando as entradas relevantes de `fase3/references.bib` (mesmas chaves, case-sensitive, únicas); acrescentar somente referências efetivamente citadas no texto final das tasks 003/004. `bibliographystyle`: `aasjournal` se disponível, senão `plainnat`.
3. **Verificador**: criar `fase4/scripts/verificar_documentos.py` (stdlib-only) adaptado da Fase 3: citações declaradas × citadas, seções obrigatórias presentes, IDs, links locais, e checagem de que nenhum marcador de instrução do template (`$<$...$>$`, `%isso deve ser removido` em seção preenchida) sobrou.
4. **Build**: criar `fase4/scripts/gerar_entrega.py` e `fase4/README-entrega.md` adaptando o padrão de `fase3/scripts/gerar_entrega.py`: validação prévia, `pdflatex → bibtex → pdflatex → pdflatex` em diretório temporário (`/tmp/opencode/`), rejeição de referências indefinidas e overfull boxes, geração do PDF final com nomeação do enunciado (`fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`), `SHA256SUMS.txt` e validação de ZIP/checksums. Compilar uma versão de smoke (placeholders) para provar o pipeline.

Restrições: não alterar `fase4/template-fase4.tex` (manter como original da disciplina); não tocar `fase3/` (copiar/adaptar, não referenciar em escrita); `ui/` intocado (melhorias de interface da branch `melhorias-jociclelio` preservadas); commits de entrega e registro separados (staging apenas dos arquivos próprios da task); temporários em `/tmp/opencode`.

## Contexto
- `fase4/template-fase4.tex` — estrutura oficial a preservar (não modificar o arquivo).
- `fase3/fase3_resultado_pratico.tex`, `fase3/references.bib`, `fase3/scripts/verificar_documentos.py`, `fase3/scripts/gerar_entrega.py`, `fase3/README-entrega.md` — base comprovada a adaptar.
- `fase4/MO810_2026-Fase4.pdf` — nomeação e requisitos de submissão.
- `AGENTS.md` (raiz) — regras LaTeX (`\cite`/`\citeonline`, um `\bibliography{references}`, chaves únicas).

## Corretude
- [x] C1 — Compilação smoke comprovada: `python3 fase4/scripts/gerar_entrega.py --smoke` retornou `status: passed` (pdflatex → bibtex → pdflatex → pdflatex em `/tmp/opencode/fase4-smoke/`; PDF de 4 páginas, 0 ocorrências de "Overfull", 0 "undefined" no log; capa com título "EduAgent-OS v0.1: Sistema Multiagente Local para Tutoria Ativa e Gestão Longitudinal de Estudos", alunos/RA e as 4 seções + Apêndice confirmadas via `pdftotext`; nenhum artefato gravado em `fase4/`). Observação: com o esqueleto sem citações, o bibtex termina com "I found no \citation commands" (caso tolerado explicitamente no `run_bibtex_tolerant`; qualquer outro erro de bibtex é fatal).
- [x] C2 — `python3 fase4/scripts/verificar_documentos.py` executa stdlib-only com `status: passed`. Teste negativo (`/tmp/opencode/teste_negativo_verificador_fase4.py`): detectou (1) `%isso deve ser removido` em seção marcada como preenchida (`Discussão` em `FILLED_SECTIONS`) — AssertionError apropriado; (2) `\cite{chave-inexistente-xyz}` sem entrada no `.bib` — AssertionError apropriado; verificação positiva da árvore real permanece `passed`.
- [x] C3 — `fase4/references.bib` com 14 chaves únicas case-sensitive, herdadas de `fase3/references.bib` sem alteração de significado (diff das entradas vs. Fase 3: idênticas; diferenças apenas no comentário de cabeçalho e uma linha em branco final). `git diff HEAD -- fase3/ fase4/template-fase4.tex` vazio (intocados). `bibliographystyle{plainnat}` porque `kpsewhich aasjournal.bst` não encontra o estilo no TeX Live local (fallback previsto na task).

## Execução
- Modelo: GLM-5.3-Flash (provider `sd2`, via `~/sd2-llm.sh`)
- Base: `b73ca88922914c76da943a7b4c46bed6d917cfaa`
- Entrega: `04356843962200433a3c82dfa692a4470112d0e7`
- Arquivos da entrega: `fase4/fase4_relatorio_experimental.tex`, `fase4/references.bib`, `fase4/scripts/verificar_documentos.py`, `fase4/scripts/gerar_entrega.py`, `fase4/README-entrega.md`
- Evidências: smoke build — `python3 fase4/scripts/gerar_entrega.py --smoke` → `status: passed`, PDF e log em `/tmp/opencode/fase4-smoke/fase4_relatorio_experimental.{pdf,log}` (4 páginas, capa correta, 0 overfull, 0 undefined); teste negativo do verificador — `/tmp/opencode/teste_negativo_verificador_fase4.py` (2 detecções OK + positivo `passed`); verificador — `python3 fase4/scripts/verificar_documentos.py` → `status: passed` (14 chaves únicas, 4 seções obrigatórias + Apêndice, 5 labels, 7 links locais checados). Suíte raiz `uv run pytest tests/`: 635 passed, 6 failed — falhas pré-existentes no estado da base (Docling/chunking em `test_task006`, `test_task007`, `test_task017`), sem relação causal com esta entrega: `tests/` não referencia `fase4/` (grep sem ocorrências) e `git diff HEAD -- eduagent/ tests/` é vazio; queda de 591→641 testes decorre do avanço do branch desde o congelamento da task 017.

## Notas

### Dificuldade esperada
2/10 — Adaptação de pipeline já validado na Fase 3; único risco é diferença de pacotes TeX entre as fases (template usa `babelbib`).

### Dificuldade sentida
3/10 — Adaptação do pipeline foi direta, mas o esqueleto sem citações revelou comportamento não documentado do bibtex (erro "I found no \citation commands" com exit code 2 e ainda gravando .bbl vazio válido), exigindo tolerância explícita e parametrizada no `gerar_entrega.py` para não mascarar erros reais de bibliografia; além disso, o `aasjournal.bst` não existe no TeX Live local (fallback para `plainnat` aplicado conforme a task) e a suíte raiz apresenta 6 falhas pré-existentes que exigiram prova de não-causalidade antes do commit.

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
