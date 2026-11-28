# Task 001-1: Correção da 001 — superfície de invocação e veracidade do registro

Estado: pendente
Depende de: 001
Origem: 001 (correção)

## Prompt
Sanar o achado convergente dos três revisores da task 001 (Luna 7/10, GLM sd2 8/10, Terra 7/10 — todos `corrigir`), preservando a entrega `a82fb41` (sem reversão). Um único objetivo, com dois caminhos aceitáveis — **prefira (a); adote (b) apenas se (a) for tecnicamente inviável**:

1. **(a) Caminho preferido — execução pela superfície pública:** estender `eval/bateria_agenda.py` com um modo de execução que invoque o SUT pela superfície de operação pública — CLI (`eduagent.cli`, via `subprocess`) ou API loopback (`eduagent.api`) — para os casos da bateria, registrando o resultado **dessa superfície** por caso. Se a superfície pública não exprimir entrada sintética de agendamento (ex.: aceitar apenas pedidos em linguagem natural), documente a tentativa (comando, erro/saída) e caia para (b) com essa evidência. Verifique antes em `eduagent/cli.py` e `eduagent/api.py` o que é realmente exposto; não modifique `eduagent/`.
2. **(b) Caminho alternativo — declaração formal do desvio:** se (a) for inviável, registrar **explicitamente como desvio do protocolo** (não como recurso silencioso): no registro desta task e em `eval/RESULTADOS-FASE4.md` (§1.1), declarar que a bateria mede `solve_schedule` por **import direto da camada de serviço** (a mesma função que o grafo do Planejador invoca), com CP-SAT real, e **não** o fluxo ponta a ponta CLI/API do SUT; justificar (determinismo; solver não consome LLM; input sintético não exprimível na superfície pública) e citar a tentativa de (a) como evidência da inviabilidade.

Adicionalmente, em ambos os caminhos:
- Corrigir o checkbox C2 no registro da task 001 para refletir a verdade: condição "suíte raiz integral passando" **não satisfeita** (635 passed, 6 failed pré-existentes de `cf263c5`) — marcar como parcial, preservando a ressalva de pré-existência e o isolamento confirmado; não atribua as falhas ao executor.
- Se o driver mudar, reexecutar a bateria (`uv run python eval/bateria_agenda.py --evidence-dir /tmp/opencode/fase4-correcao-001/`) e atualizar os números de `eval/RESULTADOS-FASE4.md` com comando reprodutível; se nada mudar nos números, registrar que a reexecução confirmou os valores.

Restrições INVIOÁVEIS: `eduagent/`, `ui/`, `schemas/`, `manifest.json`, `uv.lock`, `fase3/`, `fase4/`, `data/` intocados; `git add` com paths explícitos; commits de entrega e registro separados; temporários em `/tmp/opencode`; nenhum número apresentado como medido sem execução real.

## Contexto
- `eval/bateria_agenda.py` — driver atual; chamadas diretas a `eduagent.services.scheduling.solve_schedule` nas linhas ~89-97, 225-232, 249-276, 475-488 (import direto — objeto da correção).
- `eduagent/cli.py`, `eduagent/api.py` — superfícies públicas a investigar (somente leitura).
- `eval/RESULTADOS-FASE4.md` — §1.1 (modo de execução), §4 (comandos de reprodução) a atualizar.
- `.agents/tasks/13-fase4-relatorio-experimental/001-...md` — seção Revisão consolidada (achados A1/R1, A2, A3) e critérios originais.
- Revisores reproduziram a bateria de forma independente (resultados agregados idênticos; latências variam por máquina — são medidas observadas).

## Corretude
- [ ] C1 — A bateria executa pela superfície pública (CLI/API loopback) com resultado por caso registrado **ou** o desvio está formalmente declarado como desvio no registro e em `eval/RESULTADOS-FASE4.md` §1.1, com evidência da inviabilidade do caminho público (comando + saída da tentativa). Nenhum texto sugere cobertura CLI/API que não exista.
- [ ] C2 — Registro da task 001 com C2 reclassificado como parcial (suíte não integralmente verde, 6 falhas pré-existentes documentadas com fonte `cf263c5`), ressalvas preservadas; entrega isolada (só `eval/` + task records, staging por paths explícitos).
- [ ] C3 — `eval/RESULTADOS-FASE4.md` consistente com o modo de execução final (números atualizados ou confirmados por reexecução documentada); seção de ausências intacta; comandos de reprodução corretos.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
3/10 — Correção delimitada e bem evidenciada pelos revisores; incerteza única é a expressividade da superfície CLI/API para input sintético (mitigada pelo caminho (b)).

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
