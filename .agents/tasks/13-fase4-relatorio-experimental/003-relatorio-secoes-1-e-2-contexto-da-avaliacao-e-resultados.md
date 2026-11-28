# Task 003: Relatório — Seções 1 e 2 (Contexto da Avaliação e Resultados Experimentais)

Estado: fechada (fechar)
Depende de: 001, 002
Origem: nenhuma

## Prompt
Redigir, em prosa acadêmica em português, as **Seções 1 e 2** do relatório da Fase 4 (`fase4/fase4_relatorio_experimental.tex`), seguindo à letra as instruções do template (elas são critérios de avaliação):

1. **Contexto da Avaliação (Seção \ref{sec:contexto_avaliacao})**: retomar os procedimentos de avaliação definidos na Fase 2 (`fase2/documentos/08_mapa_completo_da_testagem.md` — oráculos O01–O18, condições, seeds, gates), os critérios de sucesso, os baselines considerados e as condições de execução reais desta entrega (modelo Bonsai 2 do `manifest.json`, BGE-M3, Docling, CPU/GPU locais, sem rede externa, `CONNECTOR_DISABLED`); os cenários de teste executados (ensaio longitudinal, bateria de agenda sintética, suíte pytest) e a conexão com o ODS (ODS 4 — Educação de qualidade, conforme o projeto). **Declarar explicitamente o escopo parcial**: ausência de ouro humano (dois avaliadores cegos indisponíveis), consultas/tentativas/trajetórias/casos F01–F24 não coletados, harness completo do plano 08 não implementado — e por que a evidência executável restante ainda sustenta as conclusões apresentadas.
2. **Resultados Experimentais (Seção \ref{sec:resultados})**: apresentar SOMENTE resultados com evidência da task 001: (a) bateria de agenda — tabela esperado × observado por caso, taxas agregadas sobre os executados, latências; (b) ensaio longitudinal — tabela dos 15 passos com resultado observado (recuperação de crash, checkpoint, backup/restore, gates de confirmação); (c) suíte de testes — contagem e cobertura dos gates; (d) resultados **qualitativos**: comportamento dos agentes (abstenção fail-closed do monitor, pistas graduadas, interrupt de confirmação do planejador, citação/abstinência do tutor). Cada número com referência à evidência (arquivo/comando). Gráficos só se gerados por script a partir dos dados.

Restrições: prosa portuguesa acadêmica (padrão das fases anteriores); nenhum valor proposto (thresholds/metas do mapa) apresentado como medido; ausência nunca preenchida com estimativa; usar apenas `\cite`/`\citeonline` sobre chaves existentes em `fase4/references.bib`; `ui/` intocado (melhorias da branch `melhorias-jociclelio` — a interface pode ser citada qualitativamente apenas no estado atual da branch); página final do PDF ≤ ~6 páginas fora a capa (limite orientado pela clareza, não imposto pelo enunciado); commits de entrega e registro separados.

## Contexto
- `fase4/template-fase4.tex` (instruções das seções 1–2) — critérios de avaliação a cobrir ponto a ponto.
- `eval/RESULTADOS-FASE4.md` (saída da task 001) — fonte única de números com evidência.
- `eval/relatorio-testes-mvp.md` — estatuto e detalhes do ensaio longitudinal.
- `fase2/documentos/08_mapa_completo_da_testagem.md` — procedimentos definidos na Fase 2 a retomar.
- `fase3/fase3_resultado_pratico.tex` — padrão de prosa e citações do projeto.
- `manifest.json` — condições de execução congeladas.

## Corretude
- [x] C1 — Seção 1 cobre: procedimentos da Fase 2 (oráculos O01–O18, condições, seeds 0–4, FaultController F01–F24, gates/bootstrap), critérios de sucesso (marcados como propostos, nunca medidos), baselines (MA_FULL/SA_EQUIVALENT/ablações — considerados e declarados não executados), condições de execução reais (Bonsai 2 PTQ1_0 do `manifest.json`, BGE-M3, Docling 2.141.0, CP-SAT, SQLite WAL, CPU/GPU locais, sem rede/`CONNECTOR_DISABLED`, `timezone: null`), cenários executados (bateria de agenda, ensaio longitudinal, suíte pytest), ODS 4, e declaração explícita do escopo parcial (ouro humano indisponível — plano 06/003; consultas/tentativas/trajetórias/F01–F24 = 0 vs metas propostas; harness do plano 08 pendente) com justificativa do alcance das conclusões.
- [x] C2 — Seção 2 apresenta apenas resultados com evidência da task 001: (a) bateria de agenda com tabela esperado × observado por família (100/100, taxa 1,0 sobre os executados), latências (17,6–1010,2 ms, média 170,1; reexecução 14,3–1133,3, média 166,4), modo contíguo (96/100 `INFEASIBLE`), bordas (4 concordantes, 2 ausências parciais) e DESVIO DECLARADO do modo de execução (import direto de `solve_schedule`, CP-SAT real, não CLI/API — transcrições citadas); (b) ensaio longitudinal com tabela dos 16 passos (0–15); (c) suíte pytest (635 passed, 6 failed pré-existentes de `cf263c5`, declaradas como pendência, não defeito); (d) qualitativos (abstenção fail-closed do Monitor, pistas graduadas, interrupt do Planejador, citação/abstinência do Tutor; `ui/` citada qualitativamente no estado atual da branch). Cada tabela/número referencia `eval/RESULTADOS-FASE4.md` ou `eval/relatorio-testes-mvp.md`; nenhum threshold do mapa tratado como resultado.
- [x] C3 — Compila via pipeline `pdflatex -> bibtex -> pdflatex ×2` isolado em `/tmp/opencode/fase4-003/` (EXIT=0, sem referência indefinida nem overfull, 7 páginas: capa + 5 de conteúdo + referências) e via `python3 fase4/scripts/gerar_entrega.py --smoke` (status passed, 7 páginas, nenhum `.blg` fora do template — bibtex retornou 0 no caminho trivial, pois a redação inclui citações); `verificar_documentos.py` passed com `filled_sections = [Contexto da Avaliação, Resultados Experimentais]` e pendentes apenas Discussão/Conclusão/Apêndice; prosa em português acadêmico sem placeholders nas seções 1–2.

## Execução
- Modelo: GLM-5.3-Flash (via `~/sd2-llm.sh`; provider sd2, model GLM-5.3-Flash — identidade real do runtime)
- Base: `633966d84d9a8e487feb1ca33fcddfd1671054ef` (branch `melhorias-jociclelio`)
- Entrega: `a7b5152` (ENTREGA: `fase4/fase4_relatorio_experimental.tex` + `fase4/scripts/verificar_documentos.py`)
- Arquivos da entrega: `fase4/fase4_relatorio_experimental.tex` (Seções 1–2 redigidas; macros `\citeonline`/`\code` e compactação titlesec/enumitem herdadas da Fase 3; `booktabs` para tabelas) e `fase4/scripts/verificar_documentos.py` (`FILLED_SECTIONS` = seções 1 e 2)
- Evidências: verificador `python3 fase4/scripts/verificar_documentos.py` → passed (bibliografia 14 chaves, 9 citadas, 0 faltantes; filled 1–2; pendentes Discussão/Conclusão/Apêndice); smoke isolado `/tmp/opencode/fase4-003/` → EXIT=0, sem undefined/overfull, 7 páginas; `gerar_entrega.py --smoke` → passed, 7 páginas, pendentes somente as 3 seções da task 004; nenhum PDF gravado em `fase4/`. Números exclusivamente de `eval/RESULTADOS-FASE4.md` (§1.1, §1.2, §1.3, §2) e `eval/relatorio-testes-mvp.md` (§2, §3); citações restritas a chaves existentes de `fase4/references.bib` (`sun2025multitutor`, `bonsai2`, `m3`, `docling`, `google2024cpsat`, `sqlitewal`, `wang2023voyager`, `lgstate`, `desruisseaux2009icalendar`).

## Notas

### Dificuldade esperada
5/10 — Redação densa com restrição estrita de rastreabilidade; risco principal é vazar metas do mapa como resultados ou omitir a declaração de ausências (critério de honestidade do projeto).

### Dificuldade sentida
5/10 — A rastreabilidade número a número foi direta (fonte única `eval/RESULTADOS-FASE4.md` bem estruturada); a dificuldade concentrou-se em (i) descrever o DESVIO DECLARADO do modo de execução da bateria com honestidade sem desqualificar o resultado, (ii) comprimir para o teto orientado de ~6 páginas (resolvido com compactação tipográfica da Fase 3: 8 → 7 páginas) e (iii) enquadrar as 6 falhas pré-existentes do pytest como pendência sem atribuí-las à entrega.

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only.
- Alvo: base `633966d84d9a8e487feb1ca33fcddfd1671054ef`; entrega `a7b51525ba360d5cc417daddae40c1ccf5247a2d`; registro `10949060a2bd02a14538bce3a61bdaad12f6eaea`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 9/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 10/10.
- Nota final: 9/10 — não é média automática. Seções 1–2 completas, rastreabilidade número a número confirmada independentemente pelos três revisores contra `eval/RESULTADOS-FASE4.md` e `eval/relatorio-testes-mvp.md`; estatuto honesto (desvio do modo de execução declarado no texto; critérios do mapa rotulados propostos; ausências como ausência; pytest 635/6 como pendência atribuída a `cf263c5`); compilação limpa (7 páginas; 0 undefined, 0 overfull); verificador passed.
- Parecer: unânime `fechar`. Achados residuais, todos baixos e não bloqueantes: N1 (GLM) — afirmação de condições "CPU/GPU locais" sem fonte pontual citada para o uso efetivo de GPU (o manifesto registra o hardware no contexto do gate 002 CPU-only); sugestão: ajustar na 004/005 para "hardware local registrado no manifesto" ou citar a fonte. N2 (GLM) — `\bibliographystyle{plainnat}` herdado da base (decisão da task 002, fallback por ausência de `aasjournal.bst`), não é mudança desta entrega. N3 (GLM) — limites numéricos de execução aparecem na Seção 2 em vez da Seção 1; cobertura adequada em conjunto. Luna observou ambiguidade na leitura do limite orientado de páginas (7 no total = capa + 5 conteúdo + referências; dentro do teto de ~6 fora a capa). Nenhuma divergência essencial entre revisores.
- Decisão: fechar
- Reversão: não se aplica
- Próximo passo: task 004 liberada (Seções 3–4: Discussão e Conclusão + Apêndice); incluir o ajuste opcional N1 na redação da 004/005 se tocar o texto.

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
