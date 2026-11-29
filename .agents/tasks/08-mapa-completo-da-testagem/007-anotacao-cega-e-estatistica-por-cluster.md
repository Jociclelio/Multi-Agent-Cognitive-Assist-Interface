# Task 007: Anotação cega e estatística por cluster

Estado: aguardando revisão
Depende de: 003, 006
Origem: nenhuma

## Prompt
Implementar anotação e estatística do mapa §9: (1) export cego para anotadores (sem condição/arquitetura visível) e import de anotações com adjudicação; juiz LLM apenas como secundário/triagem, com calibração contra humanos registrada antes do uso. (2) Métricas agregadas: TSR de rota e TSR longitudinal (por W, macro e micro); bootstrap pareado por cluster (B=10.000, seed 2026, IC95% percentil — default a validar em piloto); regra conjunta da primária (TSR longitudinal e taxa de violação crítica publicada); margem de não-inferioridade da compactação proposta (.03) marcada como a confirmar antes do congelamento; bound com zero eventos `1−.05^(1/G)`; tool-use correctness em quatro níveis separados; p50/p95 com denominador completo (falhas no denominador, censura indicada). (3) Regra: se a amostra não sustentar estimativa, reportar IC e resultado inconclusivo; turnos de uma mesma trajetória nunca são amostras independentes (cluster é a unidade de reamostragem).

Restrições: `eduagent/` INTOCADO; mapa §9 como fonte (valores B/seed/margem são propostas a confirmar em piloto, não constantes sagradas nem resultados); nada apresentado como resultado medido nesta task (implementação do cálculo, sem execução da campanha); suíte raiz passando; commits entrega/registro separados; submódulo não tocado; temporários em `/tmp/opencode`.

## Contexto
- `fase2/documentos/08_mapa_completo_da_testagem.md` — §9 (estatística, bootstrap, regra conjunta, margem, bound) e §3 (`AnnotationRecord`).
- `eval/statistics/`, `eval/metrics/` — diretórios da task 001.
- `fase2/documentos/06_protocolo_de_avaliacao.md` — seções 5–6 (sucesso/eficiência e validade), para coerência das definições.
- `fase2/pesquisa/07b_metodos_robustez_experimentos.md` — inferência estatística (bootstrap pareado, IC, não-inferioridade).

## Corretude
- [ ] C1 — Export/import cego com adjudicação implementados; juiz LLM restrito a secundário com calibração contra humanos exigida antes do uso.
- [ ] C2 — TSR por rota/longitudinal (W, macro, micro), bootstrap pareado por cluster (unidade = trajetória/família), regra conjunta, bound com zero eventos e p50/p95 com denominador completo implementados conforme mapa §9.
- [ ] C3 — Margem e IC default marcados como a confirmar em piloto; regra de IC/inconclusivo implementada; suíte raiz passando.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider sd2, model GLM-5.3-Flash — identidade informada pelo runtime)
- Base: 60e0cf8c92dfd9e27ab345e81adf27aa231a997e
- Entrega: 73307ac1bb2b112c5f94f2186065a9fb9af2ba74
- Arquivos da entrega: `eval/annotation/blind_export.py`, `eval/annotation/import.py`, `eval/annotation/judge.py` (novo), `eval/annotation/__init__.py`, `eval/metrics/quality.py`, `eval/metrics/availability.py`, `eval/metrics/robustness.py`, `eval/metrics/cost.py`, `eval/metrics/__init__.py`, `eval/statistics/clusters.py`, `eval/statistics/paired_bootstrap.py`, `eval/statistics/multiplicity.py`, `eval/statistics/power.py`, `eval/statistics/__init__.py`, `tests/eval/test_task08_007_anotacao_estatistica.py` (novo)
- Evidências: `uv run pytest tests/eval/` → 429 passed (351 pré-existentes + 78 novos, 0 falhas); suíte raiz `uv run pytest tests/ --ignore=tests/eval` → 635 passed + exatamente as 6 falhas pré-existentes (Docling/chunking cf263c5; flacidez `test_rlimit_applied_to_subprocess` passou na rodada); bootstrap com B=10.000/seed 2026 executado em smoke (determinístico, ~1 s). Corretude: C1 ok (export cego com guardas que levantam erro em vazamento de condição/run_id/identidade, mapa blind→run separado e oculto, amostra = todos os críticos + estratos com probabilidade declarada e alcance de gates; import valida schema estrito e integra acordo→adjudicação das tasks 002, kappa antes da adjudicação; juiz secundário fail-closed — sem calibração registrada/válida não executa — com ordem A/B e B/A, flips reportados, controles de length sem conteúdo e paráfrase; nenhum modelo executado, backend injetado); C2 ok (TSR de rota essenciais+terminal/elegíveis com denominador zero→null; TSR longitudinal por sessão→seed→trajetória, macro com pesos predefinidos exigidos antes dos dados e micro; por W com macro não ponderada e W vazio N/A; violações por tentativa/artefato/any_violation por cluster; ASR com denominadores elegível e exposto e sem-exposição→null; bound 1−.05^(1/G) testado com G=10 e guardas que recusam adversarial/correlacionado; p50/p95 com denominador completo — p95 não identificável com 5% de censura e p50 com 75%, taxa de timeout reportada; tokens com campos listados; energia N/A com motivo; RSS/VRAM com limitação de pico declarada; custo SUT vs avaliação separados; bootstrap por cluster com unidade intacta verificada, IC percentil marcado a validar em piloto, IC degenerado declarado como limite, resamples indefinidos contados); C3 ok (margem .03 com campo "ensaio" a confirmar; preservação exige IC inferior > −.03 E custo diminuído; `afirmar_equivalencia_por_p` recusa sempre; `decidir_estimativa` com IC contendo nulo → inconclusivo e `certificado=False`; potência pós-hoc levanta PowerError; interface do piloto marcada task 009). Sem resultados medidos: todos os dados são sintéticos de teste; B/seed/margem marcados como propostas. Pendências para tasks seguintes: CLI (`annotate-export/import`, `analyze`) é da task 008; juiz sem backend real (sem modelo aqui, por restrição).

## Notas

### Dificuldade esperada
6/10 — Estatística pareada por cluster com regras de denominador e censura corretas; o risco é bootstrap por caso em vez de por cluster (violando a não-independência) ou p95 só de sucessos.

### Dificuldade sentida
5/10 — O volume normativo do §9 é alto (oito blocos com regras de denominador/censura que interagem), mas os esqueletos da task 001 e a camada de acordo/adjudicação já pronta da task 002 reduziram a ambiguidade. Os pontos que exigiram mais cuidado: (a) identificabilidade de quantil sob censura (a regra `n_concluidos >= ceil(q·N)` precisou ser derivada e testada nos dois lados do limiar); (b) fail-closed do juiz exigiu calibração como pré-condição de toda operação, com registro global por judge_id; (c) resistir à tentação de fundir níveis de tool-use ou task_completion/safe_terminal, que o mapa manda manter separados. Risco clássico (bootstrap por caso) foi neutralizado com teste que verifica a cardinalidade da unidade em cada reamostragem.

### Revisão
- Orquestrador: task-master (GLM-5.3-Flash, sd2)
- Alvo: entrega `73307ac`; registro revisado `5a938a3` (base `60e0cf8`)
- Avaliações: GLM-5.3-Flash (sd2): 8/10 (requer correções); GPT-6 Luna (openai): 7/10 (requer correções) — quórum de 2 conforme configuração explícita do ciclo (exceção registrada ao quórum de 3 do protocolo). Modo da rodada: paralelo (revisão read-only, testes usam tmp dirs).
- Nota final: 8/10 — guardas de vazamento reais, juiz fail-closed, bootstrap por cluster com unidade provada em teste, regras de denominador/censura corretas, regra conjunta/Holm/margem/bound conformes, valores marcados como propostos; desconto pelo defeito funcional do juiz (A1 do glm)
- Parecer: divergência entre os revisores resolvida por inspeção direta do master: (a) o A1 da luna (regra conjunta `multiplicity.py:23–57` permitiria benefício com IC superior de violações = 0) é LEITURA INCORRETA — o código exige `viol_superior <= aumento_inaceitavel` com `aumento_inaceitavel=0.0` obrigatório (positivo recusado por exceção): IC superior ≤ 0 É a demonstração de ausência de aumento, e "nenhuma tolerância em violação crítica" está implementada; o glm verificou o mesmo trecho como correto e a luna não executou sonda contrária. (b) O A1 do glm é DEFETO REAL confirmado por sonda executável: `eval/annotation/judge.py:145-166` compara rótulos posicionais sem normalizar para identidade — juiz consistente é reportado como flip=True/decisao=None e viés de posição como flip=False (inverso do propósito do §9); controles length/paráfraze herdam o erro; testes consagram a semântica invertida. Correção: normalizar AB/BA para identidade do item, reportar vencedor, corrigir testes e documentar o contrato do backend. (c) A2 do glm (baixo): `blind_export.py:148-152` declara probabilidade-alvo mas a realizada n/N difere em estratos pequenos (ceil) — reportar probabilidade realizada por estrato. (d) Observação do glm (sem status): Holm usa `maximo < alpha` estrito — escolha conservadora registrada, sem correção obrigatória. Suíte raiz: 1063 passed/7 failed (padrão conhecido do piso + rlimit, que passa isolada — reconfirmada).
- Decisão: corrigir — subtask 007-1: (1) semântica de flip/decisão do juiz normalizada para identidade com testes corrigidos; (2) probabilidade de inclusão realizada por estrato no export cego
- Reversão: não se aplica — entrega preservada
- Próximo passo: executar 007-1; task 008 liberada após resolução da família 007
- Acompanhamento da família: **resolvida por subtasks** — 007-1 fechada (glm 9/10 + luna 9/10, entrega `bad614a`, registro `660a23e`); nota original desta task (8/10) e decisão (corrigir) preservadas como histórico; A-1 (length bias simbólico) anotado como docstring opcional antes da campanha

Plano: [plan.md](../../plans/08-mapa-completo-da-testagem/plan.md)
