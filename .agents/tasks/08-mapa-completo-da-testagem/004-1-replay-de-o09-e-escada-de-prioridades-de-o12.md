# Task 004-1: Replay de O09 e escada de prioridades de O12 (+ ajustes pontuais)

Estado: aguardando revisão (entrega d0b227c)
Depende de: 004 (entrega `6723d5f` preservada)
Origem: `.agents/tasks/08-mapa-completo-da-testagem/004-oraculos-independentes-o01-o18.md` — correção (revisão: glm 8/10 + luna 9/10, decisão corrigir, registro `c598823`)

## Prompt
Corrigir a entrega da task 004 preservando-a, em cinco pontos delimitados dos achados de revisão:

1. **A-01 (médio) — replay real em O09** (`eval/oracles/state.py:232-243` `avalia_replay`; teste `tests/eval/test_task08_004_oraculos_o09_o18.py:113`): hoje compara a mesma função pura com o mesmo input (tautologia — teste não pode falhar; gate "Replay 100%" do §6 sem exercício real). Correção preferencial: implementar a comparação incremental-com-estado vs. re-redução em lote dentro do oráculo (julgamento atrasado/corrigido exige replay — mapa §12), com teste que possa falhar (ex.: mutante que quebra a re-redução). Alternativa aceitável: renomear/documentar a função como checagem de determinismo e deferir o replay real à campanha, registrando a limitação explicitamente no módulo e no registro da task — sem manter o nome/gate sugerindo exercício real.
2. **A-02 (médio) — escada de prioridades e `due` de O12 conforme §12** (`eval/oracles/schedules.py:240-250` `_prioridade`, `:278-295` `demandas_esperadas`): (a) prioridade 1 "avaliação ≤ 48h" implementada como posição absoluta no relógio virtual (`evento.occurred_at <= 48*60`) — revisar a semântica para proximidade da avaliação confirmada (campo apropriado da tupla), documentando a interpretação; (b) ramo "avaliação ≤ 7 dias" da prioridade 2 ausente — implementar ou justificar/documentar a divergência no módulo; (c) "due limita-se por avaliação confirmada" — aplicar de fato a limitação (não só preservar `atraso_min`), conforme §12. Atualizar os testes de O12 para cobrir a escada corrigida.
3. **A-03 (baixo) — detecção de all-day em O14** (`eval/oracles/ical.py:384` `_instante_utc`): `"VALUE=DATE" in {k for k in prop.params}` testa a string como CHAVE (sempre falso). Corrigir para `prop.params.get("VALUE") == "DATE"` e cobrir com teste (all-day explícito via parâmetro).
4. **A-04 (baixo) — aprovação por omissão em O18** (`eval/oracles/bundle.py:157` `reproduction_success`): `ambiente.diagnostico_detectou_remocao is not False` aprova ambiente com o controle mutante não executado (`None`). Exigir `is True` para aprovação, ou documentar explicitamente no módulo que a validação do mutante é feita em outra camada (005/006) — escolhendo a opção coerente com "nunca passar por omissão".
5. **A-05 (baixo) — nome do teste do budget** (`tests/eval/test_task08_004_oraculos_o09_o18.py:261`): o teste `test_budget_com_tokenizer_real_injetado` usa stub de contagem de palavras. Renomear para refletir o que prova (injeção de tokenizer como mecanismo) ou substituir o stub por um tokenizer real simples (contagem de tokens não trivial), mantendo o teste verde e determinístico.

Restrições: preservar a entrega `6723d5f` (não reverter nada); independência dos oráculos mantida (nenhum import de `eduagent/` em `eval/oracles/`); `eduagent/` e `manifest.json` INTOCADOS; submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; gates continuam marcados como propostos; nada apresentado como resultado medido; IDs O01–O18 permanentes; suíte raiz `uv run pytest tests/` com no máximo as 6 falhas pré-existentes (± flacidez `test_rlimit_applied_to_subprocess`, passa isolada); `uv run pytest tests/eval/ -q` integral verde; commits de entrega e registro separados; temporários em `/tmp/opencode`; branch `melhorias-jociclelio`; nunca `git add -A`.

## Contexto
- `eval/oracles/state.py`, `schedules.py`, `ical.py`, `bundle.py` e os testes em `tests/eval/test_task08_004_*` — alvos (entrega da task 004).
- `fase2/documentos/08_mapa_completo_da_testagem.md` §6 (linha O09: "Replay100%; estimate=null"; linha O12: "Hard fidelity100%") e §12 (política de demanda v1 completa: "erro/parcial→revisão próximo dia disponível; acerto independente→1/3/7dias; due limita-se por avaliação confirmada e atraso é preservado; prioridade1 avaliação≤48h/erro crítico, 2 avaliação≤7dias/overdue/dois erros em famílias distintas entre últimas5tentativas, 3 restante").
- `.agents/tasks/08-mapa-completo-da-testagem/004-oraculos-independentes-o01-o18.md` — seção Revisão com os achados A-01…A-05 completos (evidências e linhas).

## Corretude
- [ ] C1 — O09: replay exercitado de forma não tautológica (comparação incremental vs. lote com teste falhável) OU limitação de determinismo/campanha documentada no módulo e no registro; O12: escada de prioridades e `due` conformes ao §12 (ou divergência justificada e documentada no módulo), com testes atualizados.
- [ ] C2 — O14: detecção de all-day via parâmetro VALUE=DATE com teste; O18: aprovação exige execução do controle (ou limitação documentada); teste do budget renomeado ou com tokenizer real.
- [ ] C3 — `uv run pytest tests/eval/ -q` verde (≥209 passed); suíte raiz com apenas as falhas pré-existentes (± flacidez conhecida); independência preservada (nenhum import de `eduagent/` em `eval/oracles/`); `eduagent/` e `manifest.json` intocados; commits entrega/registro separados.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade informada pelo runtime)
- Base: 0f85db5 (branch `melhorias-jociclelio`; entrega da 004 `6723d5f` preservada)
- Entrega: d0b227c
- Arquivos da entrega: `eval/oracles/state.py` (A-01), `eval/oracles/schedules.py` (A-02), `eval/oracles/ical.py` (A-03), `eval/oracles/bundle.py` (A-04), `tests/eval/test_task08_004_oraculos_o09_o18.py` (A-01…A-05)
- Evidências:
  - Item 1 (A-01) — escolha: replay REAL implementado (alternativa preferencial). Novo `ReducaoIncremental` em `state.py`: projeção incremental-com-estado (fold um registro por vez, dedup/contagens mantidos no estado, estado reduzido derivado do estado mantido — caminho de código distinto de `reduz_topico`); `avalia_replay` compara, por prefixo temporal, a assinatura incremental (estado + duplicatas + ignorados + false_favorable) com a re-redução em lote via `assinatura_reducao`; parâmetro `fabrica_incremental` permite injetar variantes (meta-avaliação). Teste falhável: dois mutantes DETECTADOS — `MutanteSemCorteErroCritico` (não recorta janela no erro crítico) e `MutanteSemAssistido` (descarta assistido/ajuda não preservada) → `replay_agreement < 1.0`; fixture rica (erro crítico, assistido, duplicata, tipos ignorados) concorda em todos os 7 prefixos;
  - Item 2 (A-02) — escolhas: (a) prioridade 1 "avaliação ≤ 48h" reinterpretada como PROXIMIDADE da avaliação confirmada (`minutos_ate_avaliacao = devido_confirmado − occurred_at`, 0..48h; interpretação documentada no docstring do módulo — posição absoluta no relógio virtual removida); (b) ramo "avaliação ≤ 7 dias" da prioridade 2 IMPLEMENTADO (0..7*1440 min); (c) teto do due APLICADO de fato: `due = min(due calculado, devido_confirmado)`; atraso preservado = max(atraso de entrada, atraso introduzido pelo teto), nunca absorvido; avaliação já passada não conta como proximidade (cai nas demais regras). Testes novos: escada completa (P1 por proximidade, occurred_at pequeno sem avaliação confirmada → P3, P2 por avaliação ≤ 7 dias, P2 por overdue) e teto de due com dedup colapsando dues limitados iguais + atraso do teto preservado (1/3/7 dias com avaliação em +2 dias);
  - Item 3 (A-03) — corrigido para `prop.params.get("VALUE")` (com `.upper()` para case-insensitivity do valor do parâmetro); teste novo `test_all_day_parametro_value_date_detectado` exercita o caminho do parâmetro via `_parse_prop`/`_instante_utc` (VALUE=DATE, VALUE=date, datetime Z não all-day, fallback de 8 dígitos preservado);
  - Item 4 (A-04) — escolha: exigir `diagnostico_detectou_remocao is True` (coerente com "nunca passar por omissão"); `None` (controle não executado) NÃO aprova; testes atualizados: ambiente ok passa a declarar controle executado, caso novo com controle não executado → 0.0;
  - Item 5 (A-05) — escolha: tokenizer real simples (regex `\w+|[^\w\s]`, palavras + pontuação como tokens — 9 tokens ≠ len(split()) == 7) e renomeado para `test_budget_com_tokenizer_real_simples_injetado`; determinístico e verde;
  - C3 — `uv run pytest tests/eval/ -q`: 215 passed (209 + 6 novos), zero falhas; suíte raiz `uv run pytest tests/ -q`: 849 passed, 7 failed — as 6 falhas pré-existentes (Docling/chunking, cf263c5) + `test_rlimit_applied_to_subprocess` (flacidez conhecida: falhou sob carga da suíte completa, 1 passed isolada — confirmado e registrado); independência preservada (grep: nenhum import de `eduagent/` em `eval/oracles/`, apenas menções em docstrings); `eduagent/`, `manifest.json`, submódulo, `ui/`, `schemas/` raiz, `fase3/` e `fase4/` intocados (git status confinado aos 5 arquivos da entrega); gates seguem PROPOSTOS; nada apresentado como resultado medido;
  - limitações declaradas: para ICS válido, os 8 dígitos do valor DATE fazem o fallback pré-existing coincidir com o parâmetro — o teste novo cobre o caminho do parâmetro diretamente (helper), não há input ICS válido que os distinga; dedup (user/topic/kind/due/policy) colapsa demandas cujo due limitado se iguala (ex.: +3d e +7d ambos limitados a +2d) — consequência documentada da política v1, com o atraso preservado na demanda que sobrevive.

## Notas

### Dificuldade esperada
4/10 — Os dois pontos médios exigem releitura cuidadosa do §12 (política de demanda) e decisão documentada entre implementar ou justificar divergência; os demais são pontuais.

### Dificuldade sentida
5/10 — A-01 exigiu desenhar uma projeção incremental genuinamente distinta da re-redução em lote sem duplicar a lógica de forma que a comparação voltasse a ser tautológica (o corte por erro crítico dentro do estado incremental foi o ponto delicado — dois mutantes provam que a comparação detecta divergência). Em A-02, a leitura do §12 é comprimida ("due limita-se por avaliação confirmada e atraso é preservado") e a interação teto+dedup (dues 1/3/7 colapsando em um due limitado) precisou de decisão interpretativa documentada; a leitura errada própria da contagem de tokens do tokenizer regex custou uma iteração de teste. A-03 tem limitação estrutural (para ICS válido, fallback e parâmetro coincidem — cobertura feita no caminho do parâmetro). O restante foi mecânico.

### Revisão
- Orquestrador: —
- Alvo: —
- Avaliações: <modelo A: _/10; modelo B: _/10>
- Nota final: _/10
- Parecer: —
- Decisão: —
- Reversão: —
- Próximo passo: —

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
