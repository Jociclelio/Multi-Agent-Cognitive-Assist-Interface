# Plano: Entrega da Fase 4 — Resultado Experimental (MO810A/MC959A)

Estado: aprovado (escopo confirmado pelo usuário em 28/11: campanha parcial sem avaliadores; prazo de submissão domingo 30/11)

## Objetivo
Produzir a entrega da **Fase 4 — Resultado Experimental** (`fase4/MO810_2026-Fase4.pdf`, `fase4/template-fase4.tex`): relatório PDF (`fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`) com as seções obrigatórias (Contexto da Avaliação, Resultados Experimentais, Discussão, Conclusão, Apêndice opcional) apresentando os resultados obtidos com o MVP congelado do **EduAgent-OS v0.1**, além do repositório atualizado com dados, scripts de experimentação e instruções de execução, pronto para submissão via Classroom até **30/11/2026 (domingo)**.

## Abordagem
1. **Escopo quantitativo decidido (28/11): campanha parcial sem avaliadores humanos.** A anotação com ouro humano (plano 06/003) permanece bloqueada por indisponibilidade de dois avaliadores cegos; consultas, tentativas, trajetórias e casos F01–F24 com ouro **não serão produzidos** e serão **declarados como ausência** no relatório — nunca preenchidos com estimativas. As tasks 001–011 do plano 08 (harness completo) **não** são pré-requisito desta entrega; seguem pendentes como trabalho futuro.
2. A evidência experimental do relatório é: (a) o **ensaio longitudinal offline** já executado (`eval/ensaio_longitudinal.py`, `eval/relatorio-testes-mvp.md` — 15 passos, modelo real Bonsai 2, BGE-M3 e Docling reais, recuperação de crash SIGKILL, backup/restore); (b) uma **bateria determinística executável sem avaliadores** a ser consolidada na task 001: o conjunto de **100 agendas sintéticas + 6 bordas** (`eval/datasets/agenda/`), cujo ótimo/viabilidade é conhecido **por construção** (decisão D2 do plano 06), executado contra o solver CP-SAT real do SUT; (c) a **suíte raiz pytest (591+ testes)** e os gates; (d) observações qualitativas do comportamento dos agentes (gates de confirmação, abstenção do monitor, pistas graduadas).
3. O relatório é escrito a partir de `fase4/template-fase4.tex` (seções obrigatórias são critérios de avaliação), com `references.bib` herdado/adaptado da Fase 3, `\cite`/`\citeonline` (nunca `\citep`/`\citet`), e build reaproveitando o padrão de `fase3/scripts/gerar_entrega.py` (validação → pdflatex/bibtex → verificação de referências indefinidas e overfull boxes → checksums).
4. Toda execução experimental ocorre no ambiente congelado do SUT (`uv sync --frozen`, modelo Bonsai 2 do manifesto, sem rede externa); nada é apresentado como resultado medido que não tenha sido efetivamente executado nesta entrega ou registrado com evidência executável.

## Escopo
- **Incluído:** consolidação/execução da bateria determinística de agenda e consolidação de evidências (`eval/`); `fase4/fase4_relatorio_experimental.tex`, `fase4/references.bib`, `fase4/scripts/verificar_documentos.py`, `fase4/scripts/gerar_entrega.py`, `fase4/README-entrega.md`, PDFs finais nomeados conforme o enunciado, `SHA256SUMS.txt`; atualização de instruções de execução no `README.md` (seção de experimentos da Fase 4).
- **Excluído:** implementação do harness completo do plano 08 (tasks 001–011 permanecem pendentes); destravamento da anotação humana (plano 06/003 — impedimento dependente de usuário, mantido como ausência); alterações funcionais em `eduagent/`, `ui/`, `schemas/`; modificação de `manifest.json` e `uv.lock`; execução de ablações `MA_FULL`/`SA_EQUIVALENT` completas.
- **Estado a preservar (proibido desfazer):** as melhorias de interface já commitadas nesta branch de trabalho (`melhorias-jociclelio`: card de provas na Conversa Geral, leitura da grade de horários do Relatório de Matrícula, nomeação/sugestão de horário de provas, renovação do card por decisão individual, correção do render do histórico — commits `018f546`…`4c35a71` e derivados). Nenhuma task deste plano pode reverter, sobrescrever ou regredir esses commits; `ui/` é intocado por todas as tasks, e atualizações de `README.md` (task 005) devem descrever a interface **no estado atual da branch**, nunca o comportamento anterior.

## Contexto
- `fase4/MO810_2026-Fase4.pdf` — enunciado oficial (requisitos de relatório, nomeação e submissão).
- `fase4/template-fase4.tex` — template oficial; as instruções em cada seção são critérios de avaliação.
- `eval/relatorio-testes-mvp.md`, `eval/ensaio_longitudinal.py` — evidência executável já existente (estatuto: não é a etapa 8; ausências declaradas).
- `eval/datasets/agenda/`, `eval/datasets/contagens-vs-metas.md` — conjunto sintético com ótimo conhecido por construção (D2) e registro de ausências.
- `fase3/fase3_resultado_pratico.tex`, `fase3/references.bib`, `fase3/scripts/gerar_entrega.py` — base de estilo, bibliografia e pipeline de build a reaproveitar.
- `fase2/documentos/08_mapa_completo_da_testagem.md` — fonte normativa dos procedimentos de avaliação definidos na Fase 2 (retomados no Contexto da Avaliação).
- `manifest.json` — condições de execução congeladas (modelo, embedder, extrator, versões).

## Critérios de conclusão
- `fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf` compilado, com as 4 seções obrigatórias (+ apêndice se usado), zero referências indefinidas e zero overfull boxes, e nomeação exata do enunciado.
- Todo número apresentado como resultado tem evidência executável registrada (comando, dataset, saída); ausências (consultas, tentativas, trajetórias, ouro humano, ablações completas) declaradas como ausência.
- `python3 fase4/scripts/verificar_documentos.py` retorna `status: passed`.
- Repositório com instruções de execução dos experimentos atualizadas; `uv run pytest tests/` integral passando; `eduagent/`, `manifest.json` e `uv.lock` intocados.

## Questões abertas
- Nenhuma bloqueante. Decisão de escopo registrada: campanha parcial sem avaliadores (28/11); se o usuário destravar avaliadores antes de 30/11, o escopo pode ser estendido, mas o plano otimiza para o prazo atual.

## Tasks
1. [001-bateria-deterministica-agenda-e-consolidacao-de-evidencias.md](../../tasks/13-fase4-relatorio-experimental/001-bateria-deterministica-agenda-e-consolidacao-de-evidencias.md) — depende de: nenhuma — estado: resolvida por subtasks (nota 7/10, decisão corrigir preservada)
   - [001-1-correcao-superficie-de-invocacao-e-registro.md](../../tasks/13-fase4-relatorio-experimental/001-1-correcao-superficie-de-invocacao-e-registro.md) — subtask de correção da 001 — depende de: 001 — estado: fechada (unânime, nota final 9/10)
2. [002-esqueleto-do-relatorio-pipeline-de-build-e-bibliografia.md](../../tasks/13-fase4-relatorio-experimental/002-esqueleto-do-relatorio-pipeline-de-build-e-bibliografia.md) — depende de: nenhuma — estado: resolvida por subtasks (nota 8/10, decisão corrigir preservada; família reaberta para 002-6 e fechada)
   - [002-1-correcao-escapes-de-validacao.md](../../tasks/13-fase4-relatorio-experimental/002-1-correcao-escapes-de-validacao.md) — subtask de correção da 002 — depende de: 002 — estado: fechada (corrigir → resolvida; nota final 8/10)
   - [002-2-correcao-tolerancia-bibtex-estrita.md](../../tasks/13-fase4-relatorio-experimental/002-2-correcao-tolerancia-bibtex-estrita.md) — subtask de correção da 002-1 — depende de: 002-1 — estado: fechada (corrigir → resolvida; nota final 7/10)
   - [002-3-correcao-gramatica-blg-completa.md](../../tasks/13-fase4-relatorio-experimental/002-3-correcao-gramatica-blg-completa.md) — subtask de correção da 002-2 — depende de: 002-2 — estado: fechada (corrigir → resolvida; nota final 7/10)
   - [002-4-correcao-template-blg-literal.md](../../tasks/13-fase4-relatorio-experimental/002-4-correcao-template-blg-literal.md) — subtask de correção da 002-3 — depende de: 002-3 — estado: fechada (corrigir → resolvida; nota final 8/10)
   - [002-5-correcao-leitura-bruta-blg.md](../../tasks/13-fase4-relatorio-experimental/002-5-correcao-leitura-bruta-blg.md) — subtask de correção da 002-4 — depende de: 002-4 — estado: fechada (unânime; nota final 9/10)
   - [002-6-correcao-regex-paginas.md](../../tasks/13-fase4-relatorio-experimental/002-6-correcao-regex-paginas.md) — subtask de correção da 002-5 — depende de: 002-5 — estado: fechada (unânime; nota final 9/10)
3. [003-relatorio-secoes-1-e-2-contexto-da-avaliacao-e-resultados.md](../../tasks/13-fase4-relatorio-experimental/003-relatorio-secoes-1-e-2-contexto-da-avaliacao-e-resultados.md) — depende de: 001 (família fechada), 002 (família fechada) — estado: fechada (unânime; nota final 9/10)
4. [004-relatorio-secoes-3-e-4-discussao-e-conclusao-apendice.md](../../tasks/13-fase4-relatorio-experimental/004-relatorio-secoes-3-e-4-discussao-e-conclusao-apendice.md) — depende de: 003 — estado: resolvida por subtasks (nota 8,5/10, decisão corrigir preservada)
   - [004-1-correcao-enunciados-analiticos.md](../../tasks/13-fase4-relatorio-experimental/004-1-correcao-enunciados-analiticos.md) — subtask de correção da 004 — depende de: 004 — estado: fechada (corrigir → resolvida; nota final 8/10)
   - [004-2-correcao-dominancia-residual.md](../../tasks/13-fase4-relatorio-experimental/004-2-correcao-dominancia-residual.md) — subtask de correção da 004-1 — depende de: 004-1 — estado: fechada (unânime; nota final 9/10)
5. [005-build-final-verificacao-nomeacao-e-pacote-de-submissao.md](../../tasks/13-fase4-relatorio-experimental/005-build-final-verificacao-nomeacao-e-pacote-de-submissao.md) — depende de: 004 (família fechada), 002 (família fechada) — estado: fechada (2/3 fechar; nota final 9/10)

### Revisão posterior da entrega

6. [006-ajusta-alcance-das-evidencias.md](../../tasks/13-fase4-relatorio-experimental/006-ajusta-alcance-das-evidencias.md) — depende de: 005 — família concluída após a revisão independente da 006-2.
   - [006-1-retira-atribuicao-causal-residual.md](../../tasks/13-fase4-relatorio-experimental/006-1-retira-atribuicao-causal-residual.md) — correção pontual da redação após revisão independente da 006.
   - [006-2-distingue-observacoes-do-f06.md](../../tasks/13-fase4-relatorio-experimental/006-2-distingue-observacoes-do-f06.md) — fechada (2/3 fechar; média 8,50/10); PDF de submissão atualizado com 14 páginas, checksums 16/16 e ZIP local de 17 entradas.

## Conclusão do plano
Estado: **CONCLUÍDO (30/11/2026)** — todas as 5 famílias resolvidas (001: 2 tasks; 002: 7; 003: 1; 004: 3; 005: 1). Entrega final: `fase4/fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf` (11 páginas, nomeação do enunciado, checksums 10/10, verificador `passed` com `--check-delivery`).
Ressalvas honestas registradas (ausências/impedimentos, nunca silenciados):
1. Suíte raiz `uv run pytest tests/`: 635 passed / **6 failed pré-existentes** (`cf263c5`, 15/11 — Docling/chunking em `test_task006/007/017`) — fora do escopo do plano (`eduagent/` intocável); pendência para o usuário.
2. README.md descreve o ensaio como "15 passos"; o PDF (fonte: tabela do documento de ensaio) registra 16 (0–15) — uniformizar antes da submissão (uma palavra; README não entra no SHA256SUMS).
3. Residual R0042-01: `fase4_relatorio_experimental.tex:212` atribui à literatura a afirmação "domina o custo de integração" — formulação disputada entre revisores (GLM: atribuída à referência; Terra: dominância geral não estabelecida); ajuste opcional pré-submissão.
4. Emenda documental opcional: evidência C3 do registro da 004-2 cita o verificador `fase2/` em vez do `fase4/` (ambos passam).
5. Ação física de submissão (Classroom, um membro da dupla, até 30/11) cabe ao usuário.
