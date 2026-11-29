"""Orçamentos e recursos das condições (mapa §5).

Todos os valores são DEFAULTS DE ENSAIO propostos pelo mapa — serão
congelados após o piloto (task 009) e NÃO são resultados medidos. As
condições compartilham o mesmo modelo/runtime, corpus e permissão; janela
32768 com reserva 16384 + 2048 + 1024; até 6 chamadas de LLM, 8 de tools e
16 passos de grafo; 2 reparos totais (1 por artefato); turno ativo 120 s e
geração 90 s; solver 10 s no total. Curvas de orçamento usam níveis
predefinidos (2/4/6 chamadas; entrada operacional 8k/13.312 tokens) sem
relaxar reserva/janela.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: Envelope de contexto do mapa §5 (input + reserva ≤ janela).
WINDOW_TOKENS = 32768
OUTPUT_RESERVE_TOKENS = 16384
TOOL_RESERVE_TOKENS = 2048
MARGIN_TOKENS = 1024

#: Limites de execução do turno (mapa §5; ensaio).
MAX_LLM_CALLS = 6
MAX_TOOL_CALLS = 8
MAX_GRAPH_STEPS = 16
MAX_REPAIRS_TOTAL = 2
MAX_REPAIR_ARTIFACT = 1
ACTIVE_BUDGET_S = 120.0
GENERATION_BUDGET_S = 90.0
SOLVER_BUDGET_S = 10.0

#: Margem de encerramento do watchdog externo (mapa §5): NÃO é SLO extra.
WATCHDOG_MARGIN_S = 5.0

#: Horizontes de recuperação propostos (mapa §5): esgotamento é
#: inconclusivo, nunca certificado de impossibilidade.
RECOVERY_HORIZON_S = 300.0
CHECKER_TIMEOUT_S = 5.0
ENUMERATION_TIMEOUT_S = 10.0

#: Níveis de curva de orçamento (mapa §5), sem relaxar reserva/janela.
BUDGET_CALL_LEVELS: tuple[int, ...] = (2, 4, 6)
BUDGET_INPUT_LEVELS: tuple[int, ...] = (8192, 13312)

#: Seeds do desenho (mapa §5): principais 0..4; falhas com geração 0..2.
MAIN_SEEDS: tuple[int, ...] = (0, 1, 2, 3, 4)
FAULT_SEEDS: tuple[int, ...] = (0, 1, 2)

#: Chaves de orçamento SEM knob consumido no SUT MVP via config injetada
#: (revisão 003-1 A1; mapeamento por leitura de ``eduagent/`` — nunca no-op
#: silencioso, pendência declarada com a mesma transparência das ablações):
#: - ``solver_budget_s``: tem consumidor (``SolverSettings.from_mapping``),
#:   mas APENAS via ``load_solver_settings()``, que lê o ARQUIVO
#:   ``config/default.yaml`` — ``RuntimeContext.open`` não repassa o config
#:   injetado ao solver; injetá-lo no dict seria silenciosamente inerte.
#: - ``window``/``max_output_tokens``/``tool_reserve``/``margin``/
#:   ``max_repair_artifact``: nenhuma ocorrência como chave de config em
#:   ``eduagent/`` (envelope do §5 existe só como metadata do harness).
PENDING_CONFIG_KNOBS: tuple[str, ...] = (
    "solver_budget_s",
    "window",
    "max_output_tokens",
    "tool_reserve",
    "margin",
    "max_repair_artifact",
)


@dataclass(frozen=True)
class Budgets:
    """Orçamento efetivo de um turno (mapa §5). ``None`` = sem teto da
    curva (condição cheia); níveis da curva substituem os máximos sem
    tocar reserva/janela."""

    window_tokens: int = WINDOW_TOKENS
    output_reserve_tokens: int = OUTPUT_RESERVE_TOKENS
    tool_reserve_tokens: int = TOOL_RESERVE_TOKENS
    margin_tokens: int = MARGIN_TOKENS
    max_llm_calls: int = MAX_LLM_CALLS
    max_tool_calls: int = MAX_TOOL_CALLS
    max_graph_steps: int = MAX_GRAPH_STEPS
    max_repairs_total: int = MAX_REPAIRS_TOTAL
    max_repair_artifact: int = MAX_REPAIR_ARTIFACT
    active_budget_s: float = ACTIVE_BUDGET_S
    generation_budget_s: float = GENERATION_BUDGET_S
    solver_budget_s: float = SOLVER_BUDGET_S
    #: Rótulo do nível da curva (ex.: ``"calls=2"``) — ``None`` = cheio.
    curve_level: str | None = None
    #: Tarefas impedidas pelo budget são RELATADAS (mapa §5), nunca
    #: silenciadas como falha do SUT.
    impeded_tasks: tuple[str, ...] = field(default_factory=tuple)

    def to_config(self) -> dict[str, Any]:
        """Config do ENSAIO para o SUT — SOMENTE as chaves com consumidor
        real em ``eduagent/`` (revisão 003-1 A1; nunca no-op silencioso):

        - ``max_llm_calls``/``max_tool_calls``/``max_graph_steps``/
          ``max_repairs_total``/``active_deadline_s``: consumidos por
          ``LimitsConfig.from_mapping`` (``eduagent/graph.py``) a partir do
          config injetado em ``RuntimeContext.open``;
        - ``tutor.llm_timeout_s``: consumido por ``RuntimeContext.open``
          (``eduagent/runtime.py``) como timeout de geração do tutor — o
          orçamento de geração do ensaio (90 s) chega NESSA chave (a chave
          raiz ``llm_timeout_s`` de ``config/default.yaml`` não tem
          consumidor no MVP).

        Orçamentos sem knob consumido via config injetada ficam em
        ``PENDING_CONFIG_KNOBS`` (pendência declarada por execução no
        runner — ver lá a evidência por chave)."""
        return {
            "max_llm_calls": self.max_llm_calls,
            "max_tool_calls": self.max_tool_calls,
            "max_graph_steps": self.max_graph_steps,
            "max_repairs_total": self.max_repairs_total,
            "active_deadline_s": self.active_budget_s,
            "tutor": {"llm_timeout_s": self.generation_budget_s},
        }

    @classmethod
    def with_call_level(cls, calls: int) -> "Budgets":
        """Nível da curva de orçamento por chamadas (mapa §5)."""
        if calls not in BUDGET_CALL_LEVELS:
            raise ValueError(
                f"nível de chamadas {calls} fora da curva {BUDGET_CALL_LEVELS}"
            )
        return cls(max_llm_calls=calls, curve_level=f"calls={calls}")

    @classmethod
    def with_input_level(cls, tokens: int) -> "Budgets":
        """Nível de entrada operacional da curva (mapa §5)."""
        if tokens not in BUDGET_INPUT_LEVELS:
            raise ValueError(
                f"nível de entrada {tokens} fora da curva {BUDGET_INPUT_LEVELS}"
            )
        return cls(curve_level=f"input={tokens}")
