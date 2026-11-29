# Task 007-1: Semântica de flip/decisão do juiz e probabilidade realizada de amostragem

Estado: aguardando revisão
Depende de: 007 (entrega `73307ac` preservada)
Origem: `.agents/tasks/08-mapa-completo-da-testagem/007-anotacao-cega-e-estatistica-por-cluster.md` — correção (revisão: glm 8/10 + luna 7/10, decisão corrigir, registro `1de9a33`)

## Prompt
Corrigir a entrega da task 007 preservando-a, em dois pontos delimitados dos achados de revisão:

1. **A1 (alto) — semântica de flip/decisão do juiz secundário** (`eval/annotation/judge.py:145-166` `comparar`; propagada para `controle_length`/`controle_parafraze` ~168-214; testes `tests/eval/test_task08_007_anotacao_estatistica.py:299-352`): hoje a comparação `resposta_ab != resposta_ba` compara RÓTULOS POSICIONAIS sem mapear de volta para a identidade do item — sonda da revisão: juiz perfeitamente consistente (prefere sempre o item a1; responde "A" na ordem AB e "B" na ordem BA) é reportado como `flip=True, decisao=None`; juiz com viés de posição (responde sempre "A") é reportado como `flip=False, decisao="A"` — exatamente o inverso do que "reportar flips/length effects" significa no mapa §9. Corrigir: normalizar a resposta para identidade do item antes de comparar (ordem AB: "A"→item_a, "B"→item_b; ordem BA: "A"→item_b, "B"→item_a); `decisao` retorna a identidade/vencedor normalizado; flip = vencedores divergentes entre ordens; documentar no módulo o contrato do backend (rótulo posicional vs. conteúdo — o parser deve lidar com o formato declarado no `JudgeConfig`); corrigir os testes que consagram a semântica invertida, adicionando caso do juiz consistente (flip=False) e do viesado por posição (flip=True, decisao=identidade do item favorecido).
2. **A2 (baixo) — probabilidade de inclusão realizada por estrato** (`eval/annotation/blind_export.py:148-152`): `probabilidade_inclusao` declara a fração-alvo (`fracao_aparentemente_bons`), mas a amostragem com `ceil` produz probabilidade realizada n/N diferente em estratos pequenos (ex.: 3 itens, fração .20 → ceil(.6)=1 → realizada 1/3 ≈ .333). Corrigir: reportar a probabilidade de inclusão REALIZADA (`n_selecionados/populacao_estrato`) por estrato no pacote cego/manifesto (o mapa §9 exige "declarar probabilidade/estrato" — a declarada deve corresponder à real do desenho), mantendo a fração-alvo como campo separado.

Restrições: preservar a entrega `73307ac` (não reverter nada); fail-closed do juiz (sem calibração válida → recusa) mantido; nenhum modelo executado nesta correção; `eduagent/` e `manifest.json` INTOCADOS; submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; nenhum import de `eduagent/` em `eval/`; valores propostos continuam marcados; nada apresentado como resultado medido; suíte raiz `uv run pytest tests/` com no máximo as 6 falhas pré-existentes (± flacidez `test_rlimit_applied_to_subprocess`, passa isolada); `uv run pytest tests/eval/ -q` integral verde (≥429 passed); commits de entrega e registro separados; temporários em `/tmp/opencode`; branch `melhorias-jociclelio`; nunca `git add -A`.

## Contexto
- `eval/annotation/judge.py`, `eval/annotation/blind_export.py`, `tests/eval/test_task08_007_anotacao_estatistica.py` — alvos (entrega da task 007).
- `fase2/documentos/08_mapa_completo_da_testagem.md` §9 (order A/B e B/A nas comparações, reportar flips/length effects; "declarar probabilidade/estrato").
- `.agents/tasks/08-mapa-completo-da-testagem/007-anotacao-cega-e-estatistica-por-cluster.md` — seção Revisão com os achados completos (sonda do glm com evidência).

## Corretude
- [x] C1 — Juiz: comparação por identidade normalizada; juiz consistente → flip=False; viés de posição → flip=True com decisao = identidade do item favorecido; controles length/paráfraze herdam a semântica corrigida; contrato do backend documentado; testes atualizados com os dois casos.
- [x] C2 — Export cego reporta probabilidade de inclusão realizada (n/N) por estrato, com fração-alvo como campo separado; teste cobre estrato pequeno com divergência ceil.
- [x] C3 — `uv run pytest tests/eval/ -q` verde; suíte raiz com apenas as falhas pré-existentes (± flacidez conhecida); fail-closed do juiz preservado; `eduagent/` e `manifest.json` intocados; commits entrega/registro separados.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash)
- Base: `b88b3d0`
- Entrega: `bad614a`
- Arquivos da entrega: `eval/annotation/judge.py`, `eval/annotation/blind_export.py`, `tests/eval/test_task08_007_anotacao_estatistica.py`
- Evidências:
  - Sonda antes/depois (`/tmp/opencode/sonda-007-1/`, backend injetado, nenhum modelo executado) — ANTES (`73307ac`): juiz consistente (prefere sempre item a1; "A" na ordem AB, "B" na BA) → `flip=True, decisao=None`; viés de posição (sempre "A") → `flip=False, decisao='A'` (inverso do §9, reproduz a sonda da revisão). DEPOIS (`bad614a`): consistente → `flip=False, decisao='item_a'`; viés de posição → `flip=True, decisao=None` com `vencedor_ordem_ab='item_a'`/`vencedor_ordem_ba='item_b'`.
  - A1: `_resolver_resposta` normaliza rótulo posicional ("A"=primeiro apresentado, "B"=segundo) para identidade do item (`item_a`/`item_b`) ANTES de cruzar ordens; `flip` = vencedores divergentes entre ordens; `decisao` = identidade do vencedor quando convergente, senão None; campos `vencedor_ordem_ab`/`vencedor_ordem_ba` expostos; controles length/paráfraze herdam a semântica (testes reescritos: dados consagrando rótulos posicionais foram corrigidos — juiz consistente responde "A"/"B" entre ordens). Contrato do backend documentado no módulo e em `JudgeConfig.formato_resposta` (`"posicional"` padrão | `"conteudo"`), validado na configuração; resposta não interpretável levanta `ValueError` (fail-closed). Calibração exigida ANTES do uso — preservada.
  - A2: `amostragem_por_estrato[estrato]["probabilidade_inclusao"]` = realizada `n/N` (ex.: 3 itens, fração .20 → 1/3 ≈ .333); `fracao_alvo` em campo separado; pacote cego individual carrega a probabilidade realizada do seu estrato; críticos 1.0 (realizada = alvo).
  - `uv run pytest tests/eval/test_task08_007_anotacao_estatistica.py -q` → 82 passed. `uv run pytest tests/eval/ -q` → 433 passed (≥429 exigido; 4 testes novos).
  - `uv run pytest tests/ -q` → 1067 passed / 7 failed: as 6 falhas pré-existentes conhecidas (docling/chunking/g5-smoke) + `test_rlimit_applied_to_subprocess` (flacidez sob carga) — reexecutada isolada: 1 passed.
  - `git diff` confina-se aos 3 arquivos da entrega; `eduagent/`, `manifest.json`, submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; nenhum import de `eduagent/` em `eval/`; nenhum modelo executado; nada apresentado como resultado medido.

## Notas

### Dificuldade esperada
3/10 — Duas correções pontuais com sonda de referência da revisão; o cuidado é não quebrar o fail-closed e os testes existentes que não consagram a semântica invertida.

### Dificuldade sentida
4/10 — Correções pontuais bem delimitadas pela sonda da revisão, mas com duas armadilhas: (i) a identidade do vencedor não pode ser o conteúdo textual do item (a versão alongada do controle de length mudaria de "identidade" e geraria falso length_effect) — adotou-se identidade simbólica por par comparado (`item_a`/`item_b`); (ii) três testes existentes consagravam a semântica invertida com dados que, sob a semântica correta, descrevem juiz com viés de posição — reescrever os dados mantendo a intenção de cada teste exigiu recalcular os rótulos esperados por ordem.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `bad614a`; registro revisado `660a23e` (base `b88b3d0`)
- Avaliações: GLM-5.3-Flash (sd2): 9/10; GPT-6 Luna (openai): 9/10 — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs).
- Nota final: 9/10 — ambos os itens verificados com sondas próprias independentes (réplica da lógica antiga confirma a inversão corrigida: juiz consistente flip=False, viés posicional flip=True; probabilidade realizada n/N com fracao_alvo separada); fail-closed em três camadas; 433 passed em tests/eval/; isolamento perfeito; desconto por A-1 baixo
- Parecer: GLM-5.3-Flash (aprovada, 9/10): A-1 (baixo) `judge.py:250-272` — sub-detecção teórica de length bias num subcaso com identidade simbólica (escolha deliberada documentada: identidade por conteúdo geraria falso length_effect); nota de docstring antes da campanha, não bloqueia. GPT-6 Luna (aprovada, 9/10): sem achados; C1/C2 verificados. Divergência essencial: nenhuma; ambos recomendam fechar. Suíte raiz: 1067 passed/7 failed (padrão conhecido do piso + rlimit, que passa isolada — reconfirmada). Nota do master: imports de `eduagent/` em `eval/adapters.py` são por desenho (o adapter opera o SUT); a regra de independência vale para `eval/oracles/` e `eval/annotation/`.
- Decisão: fechar — família 007 resolvida por subtasks (007 preservada com nota 8/10 e decisão corrigir como histórico); A-1 anotado como nota de docstring opcional antes da campanha
- Reversão: não se aplica
- Próximo passo: família 007 fechada; task 008 liberada (CLI, freeze e gates)

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
