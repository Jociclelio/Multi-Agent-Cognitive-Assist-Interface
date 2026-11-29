# Task 003-1: Orçamentos temporais no SUT e ajustes do runner

Estado: pendente
Depende de: 003 (entrega `a51da05` preservada)
Origem: `.agents/tasks/08-mapa-completo-da-testagem/003-runner-condicoes-e-recursos-compartilhados.md` — correção (revisão: glm 7,5/10 + luna 9/10, decisão corrigir, registro `e45e817`)

## Prompt
Corrigir a entrega da task 003 preservando-a, em três pontos delimitados dos achados de revisão:

1. **A1 (médio) — orçamentos temporais devem chegar ao SUT** (`eval/budgets.py:75` `Budgets.to_config()` nunca chamado; `eval/runner.py:514,629-635`; `eval/adapters.py:545-560`): hoje `turno_ativo` (120s), `geracao` (90s) e `solver` (10s) existem só como metadata/bloco `budgets` do resource doc; o SUT roda com defaults de `config/default.yaml` (`active_deadline_s: 900`, `tutor.llm_timeout_s: 900`). Correção preferencial: passar `self._budgets.to_config()` no config do `adapter.initialize` (via parâmetro do runner), mapeando para as chaves reais consumidas pelo SUT (verificar em `eduagent/` — leitura apenas — quais chaves controlam prazo ativo/timeout de geração/solver; se alguma não tiver knob consumido no MVP, registrá-la em `pending_knobs` com a mesma transparência das ablações). Alternativa aceitável SOMENTE se a injeção for inviável sem tocar `eduagent/`: declarar `turno_ativo/geracao/solver` como knobs pendentes explícitos do runner e corrigir a docstring/afirmação de "implementado" (`runner.py:27`). Em ambos os casos, adicionar teste que prove o caminho (config efetiva do initialize contém os valores do ensaio, ou pendência declarada por execução).
2. **A2 (baixo) — `sandbox_timezone` parâmetro morto** (`eval/runner.py:489,517`): o Runner armazena `self._sandbox_timezone` que nunca é usado (o adapter tem parâmetro homônimo funcional). Remover o parâmetro do Runner ou repassá-lo ao adapter na construção/config do initialize (com teste).
3. **A3 (baixo) — RNG "shuffle" nominal** (`eval/runner.py:154-160` vs `282-301`): `RNG_PURPOSES` inclui `"shuffle"` e `separated_rngs(seed)` deriva um RNG de shuffle da seed do arm, mas `counterbalanced_order` usa `random.Random(shuffle_seed)` direto — o RNG derivado nunca é consumido. Consumir o RNG derivado (`f"shuffle:{shuffle_seed}"`) em `counterbalanced_order` preservando determinismo (ajustar teste se necessário), ou remover `"shuffle"` de `RNG_PURPOSES` e documentar a fonte real da seed do shuffle na docstring.

Restrições: preservar a entrega `a51da05` (não reverter nada); `eduagent/` e `manifest.json` INTOCADOS (a injeção é via config do adapter, nunca edição do SUT); submódulo, `ui/`, `schemas/` (raiz), `fase3/`, `fase4/` intocados; orçamentos continuam rotulados ENSAIO a congelar após piloto; nada apresentado como resultado medido; suíte raiz `uv run pytest tests/` com no máximo as 6 falhas pré-existentes (± flacidez `test_rlimit_applied_to_subprocess`, que passa isolada); `uv run pytest tests/eval/ -q` integral verde; commits de entrega e registro separados; temporários em `/tmp/opencode`; branch `melhorias-jociclelio`; nunca `git add -A`.

## Contexto
- `eval/budgets.py`, `eval/runner.py`, `eval/adapters.py` — alvos (entrega da task 003); `eduagent/` — leitura apenas para mapear as chaves reais de config.
- `.agents/tasks/08-mapa-completo-da-testagem/003-runner-condicoes-e-recursos-compartilhados.md` — seção Revisão com os achados A1–A3 completos (evidências e linhas).

## Corretude
- [ ] C1 — Orçamentos temporais do ensaio chegam à config efetiva do SUT via adapter (com teste provando o caminho) OU estão declarados como knobs pendentes explícitos por execução com a transparência das ablações; nenhuma afirmação de "implementado" sem lastro; `eduagent/` intocado.
- [ ] C2 — `sandbox_timezone` do runner removido ou repassado com teste; RNG de shuffle consumido ou removido/documentado; determinismo dos testes preservado.
- [ ] C3 — `uv run pytest tests/eval/ -q` verde; suíte raiz com apenas as falhas pré-existentes (± flacidez conhecida); commits entrega/registro separados; nada apresentado como resultado medido.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
4/10 — Mapear as chaves reais de config do SUT (leitura de `eduagent/`) exige cuidado para não inventar knob inexistente; o padrão `pending_knobs` já existe e é o fallback seguro.

### Dificuldade sentida
_/10 — <Justificativa do executor, na mesma escala.>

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
