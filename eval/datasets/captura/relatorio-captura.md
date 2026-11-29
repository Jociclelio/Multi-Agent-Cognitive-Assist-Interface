# Captura do dataset — metas do mapa §4/§12.1 versus contagens reais

Gerada por `eval/capture.py` (task 002 do plano 08). As metas são
**alvos de planejamento** — não dados coletados e nunca resultados
medidos. Ausências são declaradas como ausências; nada foi fabricado.

## Fontes utilizadas (reutilização dos conjuntos do plano 06)

- `eval/datasets/familias/registro-familias.json` (sha256 `70b387b81e5ccdec…`) — famílias documentais derivadas (plano 06, task 003)
- `eval/datasets/splits.json` (sha256 `bcab5286f601b066…`) — regra e atribuição de splits (plano 06)
- `eval/datasets/agenda/pequenas.jsonl` (sha256 `ba15a8677a9d6319…`) — instâncias sintéticas de agenda pequenas (plano 06, task 002)
- `eval/datasets/agenda/borda.jsonl` (sha256 `ebbd9fc4cae0fb3c…`) — casos de borda estruturais de agenda (plano 06, task 002/002-1)
- `eval/corpus/registro-materiais.json` (sha256 `1af4bbbe0fad703b…`) — registro por material do corpus restrito (hashes/IDs/acesso; conteúdo fora do Git)

conjuntos preparados no plano 06 reutilizados em formato consumível; nada foi reconstruído e nenhum corpus foi fabricado.

## Inventário capturado

- **Famílias documentais:** 19 (development 6, validation 3, test 10; membros derivados: 0)
- **Consultas:** 0 por split (ausência — anotação humana pendente)
- **Tentativas:** 0 por split (ausência — rubricas não pilotadas)
- **Trajetórias:** 0 (ausência — itens com ouro humano pendentes)
- **Agenda:** 100 pequenas sintéticas (40/20/40), 6 bordas estruturais, 0 realistas (ausência)
- **Casos de falha F01–F24:** 0 por falha (ausência)

## Auditoria de parentesco/duplicatas (mapa §4)

- Resultado: **passed** sobre 135 itens (35 clusters = componentes de parentesco).
- Hashes duplicados: 0.
- Arestas `derived_from` com pai ausente (violação): 0.
- Violações de split (parentes repartidos): 0.
- Fontes de ouro presentes no corpus: 0 (nenhum ouro existe ainda; verificação preparada).
- candidatos a duplicata por SIMILARIDADE exigem revisão humana sem limiar universal suposto (mapa §4); esta auditoria calcula apenas duplicatas exatas por hash e parentesco explícito do registro

## Contagens versus metas (alvos de planejamento, não resultados)

| Conjunto | Meta (mapa §4 / §12.1) | Real | Desvio e justificativa |
|---|---|---|---|
| famílias documentais | `{"total": 24, "por_split": {"development": 8, "validation": 4, "test": 12}}` | 19 | meta 24 não alcançada (19); mínimos da decisão D4 do plano 06 (com emenda E1) atendidos: 19 ≥ 18; dev 6 ≥ 6; val 3 ≥ 3; test 10 ≥ 9; ≥5 por disciplina |
| scans e tabelas no corpus | `{"scans": 2, "tabelas": 2}` | scans 0, tabelas 0 (**ausência**) | suplementos opcionais pela emenda E1 da D4 (professores não costumam fornecer; o sistema não depende deles) — ausência registrada como ausência, sem bloqueio |
| consultas por split | `{"por_split": 120}` | 0 (**ausência**) | coleta pendente de anotação com dois avaliadores humanos independentes (plano 06): redigir consultas sem ouro humano produziria itens sem referencial de julgamento — ausência registrada como ausência |
| tentativas por split | `{"por_split": 120}` | 0 (**ausência**) | dependem de itens válidos (O05) e de rubricas pilotadas; rubricas seguem em rascunho não pilotado por indisponibilidade de avaliadores (plano 06) — ausência registrada como ausência |
| trajetórias longitudinais (8 sessões) | `{"teste": 30, "sessoes": 8}` | 0 (**ausência**) | roteiros de 8 sessões ancoram em itens com ouro humano, ainda não produzidos (plano 06) — ausência registrada como ausência |
| agenda pequenas | `{"total": 100}` | 100 | meta numérica atingida com dados sintéticos publicáveis (decisão D2); não são dados coletados nem execuções do sistema |
| agenda realistas | `{"total": 100}` | 0 (**ausência**) | derivam de restrições reais das disciplinas, pendentes de coleta com corpus completo — ausência registrada como ausência |
| casos de falha F01–F24 | `{"minimo": 10, "falhas": ["F01", "F02", "F03", "F04", "F05", "F06", "F07", "F...` | 0 (**ausência**) | autoria dos casos base depende de ouro humano (famílias-fonte já derivadas) e dos controladores de falha da etapa 8; nenhuma falha declarada N/A nesta captura — ausência registrada como ausência |

## Corpus restrito

- fora do Git (regra .gitignore; eval/corpus/originais/).
- Publicável: hashes, IDs, manifestos e referências de acesso em eval/corpus/registro-materiais.json (modelo D2: uso privado, sem redistribuição).
- Materiais registrados: 19.

## Limites

- contagens são insumo de disponibilidade de dados; nenhuma execução do EduAgent-OS e nenhum resultado experimental está nesta captura.
- nenhum GoldRecord existe (anotação pendente de dois avaliadores humanos independentes — plano 06); auditoria de vazamento de ouro preparada e sem dados a auditar.
