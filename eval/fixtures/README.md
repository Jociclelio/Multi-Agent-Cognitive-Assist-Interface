# fixtures/ — Fixtures do harness (mapa etapa 8 §2)

Diretórios por tipo de fixture: `documents/`, `qrels/`, `items/`,
`trajectories/`, `schedules/`, `faults/`, `oracle_controls/`. Arquivos
binários e corpus restrito ficam FORA de JSONL (mapa §3).

Estado: vazios exceto `schedules/rfc5545-smoke.ics` (fixture RFC 5545 do
smoke do parser candidato, mapa §2) e `oracle_controls/` (controles
positivos/negativos do avaliador entrando na task 006). A captura do
dataset é a task 002.

Nenhuma fixture aqui é resultado medido; thresholds do mapa são propostos.
