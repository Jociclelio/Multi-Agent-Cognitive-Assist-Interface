# Task 002: Esqueleto do relatório, pipeline de build e bibliografia

Estado: pendente
Depende de: nenhuma
Origem: nenhuma

## Prompt
Preparar a infraestrutura documental da Fase 4 para que as tasks de redação (003/004) só escrevam conteúdo:

1. **Relatório**: criar `fase4/fase4_relatorio_experimental.tex` a partir de `fase4/template-fase4.tex`, preservando a estrutura oficial (capa com título do projeto, alunos/RA, seções `Contexto da Avaliação`, `Resultados Experimentais`, `Discussão`, `Conclusão`, `Apêndice*`), removendo as instruções em itálico (`%isso deve ser removido`) somente das seções que forem preenchidas nesta task — as demais ficam com placeholder visível até a redação. Usar `natbib` com `\cite`/`\citeonline` (nunca `\citep`/`\citet`), exatamente um `\bibliography{references}`.
2. **Bibliografia**: criar `fase4/references.bib` herdando/adaptando as entradas relevantes de `fase3/references.bib` (mesmas chaves, case-sensitive, únicas); acrescentar somente referências efetivamente citadas no texto final das tasks 003/004. `bibliographystyle`: `aasjournal` se disponível, senão `plainnat`.
3. **Verificador**: criar `fase4/scripts/verificar_documentos.py` (stdlib-only) adaptado da Fase 3: citações declaradas × citadas, seções obrigatórias presentes, IDs, links locais, e checagem de que nenhum marcador de instrução do template (`$<$...$>$`, `%isso deve ser removido` em seção preenchida) sobrou.
4. **Build**: criar `fase4/scripts/gerar_entrega.py` e `fase4/README-entrega.md` adaptando o padrão de `fase3/scripts/gerar_entrega.py`: validação prévia, `pdflatex → bibtex → pdflatex → pdflatex` em diretório temporário (`/tmp/opencode/`), rejeição de referências indefinidas e overfull boxes, geração do PDF final com nomeação do enunciado (`fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`), `SHA256SUMS.txt` e validação de ZIP/checksums. Compilar uma versão de smoke (placeholders) para provar o pipeline.

Restrições: não alterar `fase4/template-fase4.tex` (manter como original da disciplina); não tocar `fase3/` (copiar/adaptar, não referenciar em escrita); commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase4/template-fase4.tex` — estrutura oficial a preservar (não modificar o arquivo).
- `fase3/fase3_resultado_pratico.tex`, `fase3/references.bib`, `fase3/scripts/verificar_documentos.py`, `fase3/scripts/gerar_entrega.py`, `fase3/README-entrega.md` — base comprovada a adaptar.
- `fase4/MO810_2026-Fase4.pdf` — nomeação e requisitos de submissão.
- `AGENTS.md` (raiz) — regras LaTeX (`\cite`/`\citeonline`, um `\bibliography{references}`, chaves únicas).

## Corretude
- [ ] C1 — `fase4_relatorio_experimental.tex` compila (smoke) com o pipeline `gerar_entrega.py`: zero referências indefinidas, zero overfull boxes, PDF gerado com a capa correta e seções obrigatórias presentes.
- [ ] C2 — `python3 fase4/scripts/verificar_documentos.py` executa (stdlib-only) e detecta corretamente, em teste negativo, instruções de template remanescentes e citação não declarada.
- [ ] C3 — `references.bib` com chaves únicas case-sensitive, herdadas da Fase 3 sem alteração de significado; `fase3/` e `fase4/template-fase4.tex` intocados no diff.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
2/10 — Adaptação de pipeline já validado na Fase 3; único risco é diferença de pacotes TeX entre as fases (template usa `babelbib`).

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
