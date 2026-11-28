# Task 001: Bateria determinística de agenda e consolidação de evidências

Estado: pendente
Depende de: nenhuma
Origem: nenhuma

## Prompt
Executar e consolidar, com evidência executável, a evidência quantitativa **executável sem avaliadores humanos** para o relatório da Fase 4, em três frentes:

1. **Bateria de agenda sintética** (principal resultado quantitativo novo): executar o conjunto `eval/datasets/agenda/` (100 sintéticas com ótimo/viabilidade conhecidos **por construção**, decisão D2 do plano 06 + 6 bordas estruturais) contra o solver CP-SAT real do SUT, via CLI/API loopback do EduAgent-OS no ambiente congelado (`uv sync --frozen`, modelo do `manifest.json`). Registrar por caso: status do solver (OPTIMAL/INFEASIBLE/etc.), concordância com o esperado por construção, latência e contagens de blocos. Casos de borda (meio-slot, duração não múltipla, ciclo, UNKNOWN, zona DST, prazo na borda) devem ser executados individualmente com resultado observado registrado (esperado estrutural ≠ resultado; nunca apresentar a especificação como execução). Implementar o driver em `eval/` (ex.: `eval/bateria_agenda.py`) sem tocar `eduagent/`.
2. **Consolidação do ensaio longitudinal**: extrair de `eval/relatorio-testes-mvp.md` + `eval/ensaio_longitudinal.py` os resultados já medidos (15 passos, tempos, correções pós-ensaio) em formato de tabela pronta para o relatório, preservando o estatuto declarado naquele documento.
3. **Registro de ausências e inventário de evidências**: atualizar `eval/datasets/contagens-vs-metas.md` ou criar `eval/RESULTADOS-FASE4.md` consolidando: o que foi executado (com comando/dataset/saída), o que é ausência declarada (consultas 0/120, tentativas 0/120, trajetórias 0/34, casos F01–F24 com ouro 0, anotação/kappa bloqueados — plano 06/003, ablações completas não executadas, plano 08 pendente). Ausência é ausência: nenhum número estimado.

Restrições: `eduagent/`, `manifest.json`, `uv.lock` INTOCADOS; thresholds/metas permanecem propostas, não resultados; suíte raiz `uv run pytest tests/` integral passando; execução local sem rede externa; commits de entrega e registro separados; temporários/evidências JSON em `/tmp/opencode` (referenciar caminhos, não commitar dados não autorizados).

## Contexto
- `eval/datasets/agenda/` (manifesto, gerador, casos) e `eval/datasets/contagens-vs-metas.md` — conjunto com ótimo conhecido por construção e registro de metas/ausências.
- `eval/ensaio_longitudinal.py`, `eval/relatorio-testes-mvp.md` — evidência já executada a consolidar (preservar, não reescrever).
- `eduagent/cli.py`, `eduagent/api.py` — superfície de operação do SUT (via subprocess/loopback, sem modificar).
- `manifest.json` — condições de execução congeladas a citar no protocolo.
- `.agents/tasks/06-protocolo-de-avaliacao/003-anotacao-ouro-e-congelamento.md` — registro do bloqueio de avaliadores (fonte da declaração de ausência).

## Corretude
- [ ] C1 — Bateria de agenda executada contra o solver real com resultado por caso registrado (esperado × observado, latência); taxas agregadas calculadas apenas sobre os casos efetivamente executados; casos de borda executados com resultado observado individual.
- [ ] C2 — Driver versionado em `eval/` sem alterar `eduagent/`, `manifest.json` ou `uv.lock`; suíte raiz integral passando; evidências brutas preservadas (caminho referenciado).
- [ ] C3 — `eval/RESULTADOS-FASE4.md` (ou equivalente) distingue: executado com evidência, ausência declarada (com fonte do registro), e proposto-não-medido; nenhum número sem evidência executável; reprodutível por comando documentado.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
4/10 — Execução mecânica sobre superfície CLI existente; riscos: ambiente de modelo local indisponível e formato variável dos casos de agenda; mitigação: registrar impedimento como ausência parcial em vez de fabricar execução.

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
