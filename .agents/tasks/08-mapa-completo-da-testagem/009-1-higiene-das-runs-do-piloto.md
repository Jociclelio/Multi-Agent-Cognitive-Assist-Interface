# Task 009-1: Higiene das runs do piloto (órfãos de traces/resources e valor de horas_exec)

Estado: aguardando revisão
Depende de: 009 (entregas `35bea3d` + `6ceb6fe` preservadas)
Origem: `.agents/tasks/08-mapa-completo-da-testagem/009-piloto-e-aprovacao-de-orcamento.md` — correção (revisão: glm 8/10 + luna 8/10, decisão corrigir, registro `37f88d2`)

## Prompt
Corrigir a entrega da task 009 preservando-a, em dois pontos de higiene delimitados:

1. **A1 (médio) — artefatos órfãos das runs do piloto** (`eval/runs/pilot-development/traces/` e `eval/runs/pilot-development/resources/`): o commit `6ceb6fe` removeu apenas os 20 ledgers órfãos da primeira tentativa; ainda há **20 traces + 20 resources órfãos** commitados (órfãos com `started_at < 13:34:30Z`; os referenciados pelos records, ≥ 13:34:35Z; resources órfãos com `watchdog.active_s` distintos). Nenhum consumo do pipeline lê esses diretórios (`ler_records` lê só `records/RUN-*.json`; `release.py` não faz glob de traces/resources), mas a árvore deve ficar coerente com a execução final. Correção: remover os 40 arquivos órfãos (criterioso: remover SOMENTE os não referenciados por nenhum `RUN-*.json` — validar programaticamente que os 20 records continuam resolvendo todos os seus refs) — ou, se preferir preservar histórico, movê-los para subdiretório `historico-primeira-tentativa/` com README de uma linha explicando. Registrar no registro da task 009 (linha da correção) a extension da limpeza.
2. **A2 (baixo) — valor de `horas_exec` na prosa do registro** (`.agents/tasks/08-mapa-completo-da-testagem/009-piloto-e-aprovacao-de-orcamento.md`, linha ~31 da Execução): corrigir `0,00125 h` → `0,000988 h` (soma dos `active_s` da execução final: 3,5566 s), alinhando a prosa ao `eval/manifests/pilot-report.json` commitado. Esta correção entra no commit de REGISTRO desta subtask (a task 009 é documento de acompanhamento).

Restrições: preservar as entregas `35bea3d`/`6ceb6fe` (não re-executar o piloto); `eduagent/` e `manifest.json` INTOCADOS; submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; rotulagem do piloto inalterada (insumo de planejamento, não-aprovável para orçamento; aprovação humana PENDENTE); suíte raiz com no máximo as 6 falhas pré-existentes (± flacidez `test_rlimit_applied_to_subprocess`, passa isolada); `tests/eval/` integral verde (462 passed); commits de entrega e registro separados; temporários em `/tmp/opencode`; branch `melhorias-jociclelio`; nunca `git add -A`.

## Contexto
- `eval/runs/pilot-development/` — árvore de runs do piloto (entrega da task 009).
- `.agents/tasks/08-mapa-completo-da-testagem/009-piloto-e-aprovacao-de-orcamento.md` — seção Revisão com os achados A1/A2 completos e o campo Execução a corrigir (item 2).

## Corretude
- [ ] C1 — Árvore de runs coerente: todos os `RUN-*.json` resolvem `trace_ref`/`resource_ref`/`ledger_ref` para arquivos existentes; zero órfãos remanescentes em `traces/`/`resources/`/`ledger/` (ou órfãos explicitamente isolados em subdiretório histórico com README).
- [ ] C2 — Prosa do registro da 009 com `horas_exec = 0,000988 h` alinhada ao artefato commitado; rotulagem do piloto inalterada.
- [ ] C3 — `uv run pytest tests/eval/ -q` verde (462 passed); suíte raiz com apenas as falhas pré-existentes (± flacidez conhecida); `eduagent/` e `manifest.json` intocados; commits entrega/registro separados.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade real informada pelo runtime)
- Base: 880ee20804556bce898f9d3357fda09f25b2205f (branch melhorias-jociclelio)
- Entrega: a670f00f57a09353a737bd68ec2f09734cdc421b
- Arquivos da entrega: `eval/runs/pilot-development/traces/` (−20 órfãos) e `eval/runs/pilot-development/resources/` (−20 órfãos); correção do item 2 no REGISTRO: `.agents/tasks/08-mapa-completo-da-testagem/009-piloto-e-aprovacao-de-orcamento.md` (1 linha de prosa).
- Evidências:
  - **Item 1 (A1) — limpeza criteriosa com validação programática** (script `/tmp/opencode/task009-1/validar_refs.py`): união conservadora de TODOS os valores `sha256:*` presentes em qualquer campo dos 20 `RUN-*.json` (não só `trace_ref`/`resource_ref`/`ledger_ref` — inclui `output_refs`, `manifest_hash`, `initial_snapshot_hash`); 63 hashes referenciados no total. ANTES: traces/ 40 arquivos (20 órfãos, 20 referenciados), resources/ 40 (20 órfãos, 20 referenciados), 0 falhas de resolução. Remoção via `git rm` dos 40 paths exatos (lista em `/tmp/opencode/task009-1/orfaos.txt`). DEPOIS (`/tmp/opencode/task009-1/refs-depois.txt`): 20/20 em traces/ e resources/, zero órfãos, e os 20 records continuam resolvendo `trace_ref`, `resource_ref` e `ledger_ref` (verificação 1-a-1; ledger: 20 arquivos `<hash>-RUN-*.jsonl` referenciados + `experiment-preflight-0000.jsonl`, preflight acumulado deliberadamente preservado por `6ceb6fe` — não é órfão de run, fora do escopo dos 40). Entregas `35bea3d`/`6ceb6fe` preservadas; piloto NÃO re-executado; `eduagent/` e `manifest.json` intocados (verificado por `git diff` vazio).
  - **Item 2 (A2) — prosa da task 009 corrigida**: `horas_exec = 0,00125 h` → `0,000988 h` (linha ~31 da Execução), alinhada ao artefato commitado `eval/manifests/pilot-report.json` (`horas_exec.valor = 0.000988`; conferido também no script: soma dos `active_s` da execução final = 3,5566 s → 0,000988 h). Rotulagem do piloto inalterada (insumo de planejamento, não-aprovável para orçamento, aprovação humana PENDENTE).
  - **Suítes**: `uv run pytest tests/eval/ -q` → **462 passed** em 17,12 s; `uv run pytest tests/ -q` → 1096 passed / 7 failed = as 6 falhas pré-existentes (Docling ×3, chunking ×2, G5 smoke) + `test_rlimit_applied_to_subprocess` (flacidez conhecida sob carga; **passa isolada: 1 passed reconfirmado**). Nenhuma falha nova introduzida.
  - Extensão da limpeza (item 1): 40 arquivos removidos definitivamente (não movidos para subdiretório histórico — os originais permanecem recuperáveis pelo commit `35bea3d`).

## Notas

### Dificuldade esperada
2/10 — Limpeza criteriosa com validação programática de refs e correção de 1 linha na prosa.

### Dificuldade sentida
2/10 — Execução direta e conforme o esperado. O único ponto que exigiu cuidado foi a extração programática da lista de órfãos (o primeiro nome de arquivo de cada grupo saía colado ao marcador `ORPHAN:` no output do script; o parser inicial perdeu 2 paths e o `git rm` foi abortado antes de remover qualquer coisa — nada foi deletado incorretamente). A decisão de escopo sobre `experiment-preflight-0000.jsonl` (único arquivo de ledger/ sem record apontando para ele) foi tomada a favor de PRESERVAR: a mensagem de `6ceb6fe` explica que é o preflight acumulado com linhas idênticas entre execuções (plano determinístico), não um órfão da primeira tentativa — removê-lo excederia o escopo dos 40 órfãos de traces/resources e contradiria a entrega preservada.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `a670f00`; registro revisado `c5ac0f4` (com correções documentais `60f5e69`/`699dfdc`; base `880ee20`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, sondas em /tmp/opencode).
- Nota final: 9/10 — sonda própria do glm: 63 hashes da união conservadora dos records, 0 órfãos em traces/resources/ledger, 0 falhas de resolução 1-a-1; luna confirmou zero refs inválidas e 462 passed + raiz 1096/7 (padrão conhecido); prosa da 009 alinhada ao artefato (0,000988 h = Σ active_s 3,5566 s); rotulagem do piloto inalterada; desconto por F1 e ruído de processo dos commits de transcrição
- Parecer: GLM-5.3-Flash (aprovada, 9/10): F1 (baixo) extensão da limpeza registrada só no registro da 009-1, não na task 009 (letra da instrução; rastreabilidade preservada) — 1 linha opcional na próxima edição documental; F2 (informativo) correções de transcrição de SHA transparentes e auditáveis, sem ocultação. GPT-6 Luna (aprovada, 9/10): sem achados; C3 concluída ao final da sessão dela (462 passed; raiz 1096/7). Divergência essencial: nenhuma; ambos recomendam fechar.
- Decisão: fechar — família 009 resolvida por subtasks (009 preservada com nota 8/10 e decisão corrigir como histórico); F1 anotado como correção documental opcional
- Reversão: não se aplica
- Próximo passo: família 009 fechada; ciclo PARA antes da 010 (aprovação humana de orçamento — fora do escopo); 011 avalia consolidação do existente

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
