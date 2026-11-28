# Task 003: Relatório — Seções 1 e 2 (Contexto da Avaliação e Resultados Experimentais)

Estado: pendente
Depende de: 001, 002
Origem: nenhuma

## Prompt
Redigir, em prosa acadêmica em português, as **Seções 1 e 2** do relatório da Fase 4 (`fase4/fase4_relatorio_experimental.tex`), seguindo à letra as instruções do template (elas são critérios de avaliação):

1. **Contexto da Avaliação (Seção \ref{sec:contexto_avaliacao})**: retomar os procedimentos de avaliação definidos na Fase 2 (`fase2/documentos/08_mapa_completo_da_testagem.md` — oráculos O01–O18, condições, seeds, gates), os critérios de sucesso, os baselines considerados e as condições de execução reais desta entrega (modelo Bonsai 2 do `manifest.json`, BGE-M3, Docling, CPU/GPU locais, sem rede externa, `CONNECTOR_DISABLED`); os cenários de teste executados (ensaio longitudinal, bateria de agenda sintética, suíte pytest) e a conexão com o ODS (ODS 4 — Educação de qualidade, conforme o projeto). **Declarar explicitamente o escopo parcial**: ausência de ouro humano (dois avaliadores cegos indisponíveis), consultas/tentativas/trajetórias/casos F01–F24 não coletados, harness completo do plano 08 não implementado — e por que a evidência executável restante ainda sustenta as conclusões apresentadas.
2. **Resultados Experimentais (Seção \ref{sec:resultados})**: apresentar SOMENTE resultados com evidência da task 001: (a) bateria de agenda — tabela esperado × observado por caso, taxas agregadas sobre os executados, latências; (b) ensaio longitudinal — tabela dos 15 passos com resultado observado (recuperação de crash, checkpoint, backup/restore, gates de confirmação); (c) suíte de testes — contagem e cobertura dos gates; (d) resultados **qualitativos**: comportamento dos agentes (abstenção fail-closed do monitor, pistas graduadas, interrupt de confirmação do planejador, citação/abstinência do tutor). Cada número com referência à evidência (arquivo/comando). Gráficos só se gerados por script a partir dos dados.

Restrições: prosa portuguesa acadêmica (padrão das fases anteriores); nenhum valor proposto (thresholds/metas do mapa) apresentado como medido; ausência nunca preenchida com estimativa; usar apenas `\cite`/`\citeonline` sobre chaves existentes em `fase4/references.bib`; página final do PDF ≤ ~6 páginas fora a capa (limite orientado pela clareza, não imposto pelo enunciado); commits de entrega e registro separados.

## Contexto
- `fase4/template-fase4.tex` (instruções das seções 1–2) — critérios de avaliação a cobrir ponto a ponto.
- `eval/RESULTADOS-FASE4.md` (saída da task 001) — fonte única de números com evidência.
- `eval/relatorio-testes-mvp.md` — estatuto e detalhes do ensaio longitudinal.
- `fase2/documentos/08_mapa_completo_da_testagem.md` — procedimentos definidos na Fase 2 a retomar.
- `fase3/fase3_resultado_pratico.tex` — padrão de prosa e citações do projeto.
- `manifest.json` — condições de execução congeladas.

## Corretude
- [ ] C1 — Seção 1 cobre: procedimentos da Fase 2, critérios de sucesso, baselines, condições de execução reais, cenários executados, ODS, e declaração explícita do escopo parcial/ausências.
- [ ] C2 — Seção 2 apresenta apenas resultados com evidência da task 001, distinguindo quantitativo de qualitativo, cada tabela/número rastreável a evidência; nenhum threshold do mapa tratado como resultado.
- [ ] C3 — Compila via `fase4/scripts/gerar_entrega.py` sem referência indefinida nem overfull box; verificador da task 002 passa para as seções preenchidas; prosa em português acadêmico sem placeholders remanescentes nas seções 1–2.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
5/10 — Redação densa com restrição estrita de rastreabilidade; risco principal é vazar metas do mapa como resultados ou omitir a declaração de ausências (critério de honestidade do projeto).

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
