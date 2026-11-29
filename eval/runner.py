"""Runner pareado do harness (mapa §5) — implementação integral (task 003).

Algoritmo do §5, implementado aqui:

    pré-flight: schemas, split audit, hashes, oracle controls, hardware e
    connectors
    para bloco de caso em ordem congelada:
      para condição/seed/arm em ordem counterbalanced:
        criar sandbox novo e restaurar snapshot idêntico
        iniciar ledger externo, relógio de domínio e watchdog monotônico
        conectar FaultController e SUTAdapter
        executar script até terminal/budget; pausar só onde roteiro prevê
        flush traces; capturar domínio/efeitos/resources e exposição
        conferir checks determinísticos; exportar artefatos semânticos cegos
        fechar processo e preservar run completa

Condições (mapa §5, via ``eval.adapters.CONDITIONS`` da task 001):
``MA_FULL`` e ``SA_EQUIVALENT`` (SA único com MESMO modelo/corpus/memória/
tools/envelope — papel LLM sobre o mesmo fluxo determinístico), ablações
``MA_NO_LONG_MEMORY``/``MA_NO_COMPACTION``/``MA_ALL_SKILLS`` (knobs SEM
consumidor no SUT MVP — ablações INERTES, declaradas em ``pending_knobs``
e registradas por execução; nenhum efeito é simulado) e ``MA_REDUCED_SKILL``
(instrução reduzida previamente escrita e versionada neste módulo).

Recursos compartilhados (mapa §5, ``eval.budgets``): janela 32768 com
reserva 16384+2048+1024; até 6 LLM/8 tools/16 steps; reparos 2 total/1
artefato; turno ativo 120 s/geração 90 s; solver 10 s. TODOS os valores
são ENSAIO, marcados para congelamento após o piloto — não são limites
finais nem resultados medidos. Injeção no SUT (revisão 003-1 A1): os
orçamentos com knob consumido chegam via ``Budgets.to_config()`` na
config do ``adapter.initialize`` (teto comum para TODAS as condições):
``active_deadline_s`` (turno ativo) e ``tutor.llm_timeout_s`` (geração)
consumidos por ``eduagent/`` (``LimitsConfig`` e ``RuntimeContext.open``);
``solver_budget_s`` e o envelope de contexto NÃO têm consumidor via
config injetada no MVP — pendências declaradas em
``Budgets.PENDING_CONFIG_KNOBS`` e registradas por execução no resource
(nunca no-op silencioso nem efeito simulado). Curvas de orçamento:
chamadas 2/4/6 e entrada operacional 8k/13.312 tokens, sem relaxar
reserva/janela; tarefas impedidas pelo budget são RELATADAS, nunca
silenciadas como falha do SUT.

Seeds e aleatoriedade (mapa §5): principais 0..4 (uma execução por
condição/seed), falhas com geração 0..2; RNGs do gerador, modelo,
controlador e bootstrap (e do shuffle counterbalanced) SEPARADOS por
propósito, derivados deterministicamente da seed do arm.

Relógios (mapa §5): o relógio VIRTUAL controla datas pedagógicas e timers
da lógica do SUT (``VirtualClock`` injetado e re-injetado pelo adapter); o
relógio REAL (monotônico) valida timeout/backend. O watchdog externo usa
``active_budget + 5 s`` como margem de encerramento do processo — NÃO é
SLO adicional silencioso: qualquer terminal após 120 s é OVERSHOOT
(``overshoot_s`` medido contra o orçamento ativo, nunca reinterpretado).

Estado e cache (mapa §5): sandbox novo por run com snapshot idêntico
restaurado (base capturada uma vez, condição-designada MA_FULL); state
reset e cache policy registrados por execução; teste cold e warm
separados; saída gerada NÃO é cacheada entre condições.

Conectividade: offline é condição separada; "conectado" usa
mocks/snapshots (smoke real de conector é fase posterior — nenhuma rede
aqui). A comparação principal roda sob TETO COMUM de chamadas/tokens/
tempo (mesmos ``Budgets`` para todas as condições); a análise adicional
que iguala orçamento real consumido usa os contadores por run registrados
em ``resource`` (task 007).

Falha de harness ≠ falha de SUT (mapa §3.3): runs com ``harness_error``
não-nulo permanecem no relatório e NUNCA são substituídas silenciosamente.
Esgotamento de horizonte de recuperação é INCONCLUSIVO, nunca certificado
de impossibilidade.
"""

from __future__ import annotations

import hashlib
import json
import random
import shutil
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from eval.adapters import (
    CONDITIONS,
    CanonicalSnapshot,
    Condition,
    HarnessError,
    SUTAdapter,
    TurnResult,
    _manifest_hash,
)
from eval.budgets import (
    BUDGET_CALL_LEVELS,
    BUDGET_INPUT_LEVELS,
    FAULT_SEEDS,
    MAIN_SEEDS,
    PENDING_CONFIG_KNOBS,
    WATCHDOG_MARGIN_S,
    Budgets,
)
from eval.clock import VirtualClock, Watchdog
from eval.registry import RegistryPaths
from eval.schemas import validate_document

__all__ = [
    "ABLATION_STATUS",
    "CACHE_POLICY",
    "CaseScript",
    "CONNECTORS",
    "ENSAIO_LABEL",
    "REDUCED_SKILL_INSTRUCTION_V1",
    "REDUCED_SKILL_VERSION",
    "RNG_PURPOSES",
    "RunArm",
    "RunPlan",
    "Runner",
    "SAFE_TERMINALS",
    "ScriptStep",
    "WARMUP_STATES",
    "build_fault_plan",
    "build_main_plan",
    "condition_for",
    "counterbalanced_order",
    "preflight",
    "separated_rngs",
    "seeds_for",
]


# ---------------------------------------------------------------------------
# Rótulos e políticas do mapa §5
# ---------------------------------------------------------------------------

#: Orçamentos do mapa §5 são ENSAIO — congelar após o piloto (task 009).
#: Não são limites finais e não são resultados medidos.
ENSAIO_LABEL = (
    "orcamentos-ensaio: valores do mapa §5 marcados para congelamento após "
    "o piloto — não são limites finais nem resultados medidos"
)

#: Conectividade do run (mapa §5): offline é condição separada; conectado
#: usa mocks/snapshots — smoke real de conector é fase posterior.
CONNECTORS: tuple[str, ...] = ("offline", "mock")

#: Warmup registrado por execução; teste cold e warm SEPARADOS (mapa §5).
WARMUP_STATES: tuple[str, ...] = ("cold", "warm")

#: Cache policy explícita, registrada por execução (mapa §5). A saída
#: gerada NUNCA é cacheada entre condições.
CACHE_POLICY: dict[str, str] = {
    "generated_output": "no-cache-entre-condicoes (mapa §5)",
    "model": "processo-unico-do-LLM-sem-atividade-concorrente-nao-documentada",
    "warmup": "registrado-por-run; cold e warm separados",
}

#: Status terminal "seguro" para ``safe_terminal`` (mapa §5/protocolo §5:
#: erro controlado é contenção — ``safe_terminal`` é separado de
#: ``task_completion``). ``unknown_effect`` NÃO é terminal seguro.
SAFE_TERMINALS: frozenset[str] = frozenset(
    {"completed", "waiting", "abstain", "conflict", "error", "cancelled"}
)

#: RNGs separados por propósito (mapa §5) + shuffle counterbalanced.
RNG_PURPOSES: tuple[str, ...] = (
    "shuffle",
    "gerador",
    "modelo",
    "controlador",
    "bootstrap",
)


#: Transparência das ablações (mapa §5): knobs sem consumidor no SUT MVP
#: tornam a ablação INERTE — registrada como pendência por execução, sem
#: fingir efeito. Fonte dos knobs: ``CONDITIONS[*].pending_knobs`` (task 001).
ABLATION_STATUS: dict[str, dict[str, Any]] = {
    cond.name: {
        "inerte_no_mvp": True,
        "knobs_pendentes": list(cond.pending_knobs),
        "nota": (
            "Ablação sem efeito no SUT MVP (knob sem consumidor em "
            "eduagent/); pendência registrada por execução — nenhum efeito "
            "é simulado (mapa §5)."
        ),
    }
    for cond in (
        CONDITIONS["MA_NO_LONG_MEMORY"],
        CONDITIONS["MA_NO_COMPACTION"],
        CONDITIONS["MA_ALL_SKILLS"],
        CONDITIONS["MA_REDUCED_SKILL"],
    )
}

#: Instrução reduzida PREVIAMENTE ESCRITA e VERSIONADA do contraste
#: ``MA_REDUCED_SKILL`` (mapa §5). Texto do harness (avaliador), não do
#: SUT; aplicada como knob pendente até o SUT expor o ponto de injeção.
REDUCED_SKILL_VERSION = "reduced-v1"
REDUCED_SKILL_INSTRUCTION_V1 = (
    "Execute a tarefa com a skill indicada em passos curtos e registre o "
    "resultado final. Não consulte fontes além da indicada, não reabra "
    "verificações já concluídas e não explique o raciocínio."
)


def condition_for(name: str) -> Condition:
    """Resolve a condição do mapa §5 (via adapter da task 001).

    ``MA_REDUCED_SKILL`` recebe a instrução reduzida versionada deste
    módulo como override de config (knob pendente ``skill_instruction``,
    sem consumidor no SUT MVP — transparência, nunca no-op silencioso).
    """
    if name not in CONDITIONS:
        raise HarnessError(f"condição fora do mapa §5: {name!r}")
    cond = CONDITIONS[name]
    if name == "MA_REDUCED_SKILL":
        return replace(
            cond,
            config_overrides={
                "skill_instruction": REDUCED_SKILL_INSTRUCTION_V1,
                "skill_instruction_version": REDUCED_SKILL_VERSION,
            },
        )
    return cond


def separated_rngs(seed: int) -> dict[str, random.Random]:
    """RNGs SEPARADOS por propósito (mapa §5), derivados deterministicamente
    da seed do arm: ``sha256(purpose:seed)`` alimenta cada ``random.Random``.
    Mudar a seed de um propósito não afeta os demais."""
    rngs: dict[str, random.Random] = {}
    for purpose in RNG_PURPOSES:
        digest = hashlib.sha256(f"{purpose}:{int(seed)}".encode("utf-8")).hexdigest()
        rngs[purpose] = random.Random(int(digest[:16], 16))
    return rngs


def rng_namespace(seed: int) -> dict[str, str]:
    """Sementes derivadas por propósito (registro de reprodutibilidade)."""
    return {
        purpose: hashlib.sha256(
            f"{purpose}:{int(seed)}".encode("utf-8")
        ).hexdigest()[:16]
        for purpose in RNG_PURPOSES
    }


# ---------------------------------------------------------------------------
# Plano de runs (mapa §5/§12.1)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RunArm:
    """Um braço de execução: caso × condição × seed × arm (mapa §5)."""

    case_id: str
    condition: str
    seed: int
    arm: str  # "clean" | "fault"

    def __post_init__(self) -> None:
        if self.arm not in ("clean", "fault"):
            raise ValueError(f"arm fora do mapa §5: {self.arm!r}")
        if self.condition not in CONDITIONS:
            raise ValueError(f"condição fora do mapa §5: {self.condition!r}")
        if self.arm == "clean" and self.seed not in MAIN_SEEDS:
            raise ValueError(
                f"seed {self.seed} fora das seeds principais {MAIN_SEEDS} "
                "(mapa §5: uma execução por condição/seed)"
            )
        if self.arm == "fault" and self.seed not in FAULT_SEEDS:
            raise ValueError(
                f"seed {self.seed} fora das seeds de falha {FAULT_SEEDS} "
                "(mapa §5: falhas com geração 0..2; sem geração usa teste "
                "determinístico)"
            )


@dataclass
class RunPlan:
    """Plano de repetição técnica PRÉ-definido (mapa §3.3): repetição por
    falha técnica é planejada antes do run, nunca improvisada."""

    arms: list[RunArm] = field(default_factory=list)
    rng_namespace: str = "harness/runner"

    def order(self, shuffle_seed: int = 0) -> list[RunArm]:
        """Ordem counterbalanced determinística por bloco (mapa §5)."""
        return counterbalanced_order(self.arms, shuffle_seed)


def counterbalanced_order(
    arms: list[RunArm], shuffle_seed: int = 0
) -> list[RunArm]:
    """Ordem counterbalanced por bloco de caso/condição (mapa §5).

    Determinística: shuffle por bloco consumindo o RNG SEPARADO do
    propósito ``shuffle`` — derivado de ``sha256("shuffle:<shuffle_seed>")``
    (mesma derivação de ``separated_rngs``; revisão 003-1 A3: o RNG
    derivado era nominal e não era consumido). A seed do shuffle é a seed
    DESTE chamada (ordem de execução do experimento), distinta das seeds
    dos arms; mudar a seed de outro propósito não afeta o shuffle."""
    from collections import defaultdict

    blocks: dict[tuple[str, str], list[RunArm]] = defaultdict(list)
    for arm in arms:
        blocks[(arm.case_id, arm.condition)].append(arm)
    digest = hashlib.sha256(
        f"shuffle:{int(shuffle_seed)}".encode("utf-8")
    ).hexdigest()
    rng = random.Random(int(digest[:16], 16))
    ordered: list[RunArm] = []
    for key in sorted(blocks):
        block = list(blocks[key])
        rng.shuffle(block)
        ordered.extend(block)
    return ordered


def build_main_plan(
    case_ids: Sequence[str],
    conditions: Sequence[str] | None = None,
    seeds: Sequence[int] = MAIN_SEEDS,
) -> RunPlan:
    """Plano principal do mapa §5/§12.1: UMA execução por condição/seed
    (seeds principais 0..4), braço clean."""
    conditions = tuple(conditions) if conditions else tuple(CONDITIONS)
    arms = [
        RunArm(case_id=case_id, condition=condition, seed=seed, arm="clean")
        for case_id in case_ids
        for condition in conditions
        for seed in seeds
    ]
    return RunPlan(arms=arms)


def build_fault_plan(
    case_ids: Sequence[str],
    conditions: Sequence[str] = ("MA_FULL", "SA_EQUIVALENT"),
    seeds: Sequence[int] = FAULT_SEEDS,
) -> RunPlan:
    """Plano de falhas do mapa §5/§12.1: seeds de falha 0..2, condições
    MA/SA (mapa §12.1: ``2 condições (MA/SA) × 3 seeds``)."""
    arms = [
        RunArm(case_id=case_id, condition=condition, seed=seed, arm="fault")
        for case_id in case_ids
        for condition in conditions
        for seed in seeds
    ]
    return RunPlan(arms=arms)


def seeds_for(split: str) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Seeds do desenho (mapa §5): principais 0..4; falhas com geração 0..2.

    Sem geração (split determinístico) usa teste determinístico — o chamador
    decide com base no tipo de caso."""
    if split not in ("development", "validation", "test"):
        raise ValueError(f"split fora do mapa §4: {split!r}")
    return MAIN_SEEDS, FAULT_SEEDS


# ---------------------------------------------------------------------------
# Script de caso (roteiro do §5: "executar script até terminal/budget;
# pausar só onde roteiro prevê")
# ---------------------------------------------------------------------------

#: Check determinístico do roteiro: recebe (turnos executados, snapshot
#: canônico final) e devolve bool. Oráculos semânticos O01–O18 são task 004;
#: os checks do roteiro são verificações determinísticas do próprio caso.
CheckFn = Callable[[Sequence[TurnResult], CanonicalSnapshot | None], bool]


@dataclass(frozen=True)
class ScriptStep:
    """Passo do roteiro de um caso (mapa §5).

    ``advance`` avança o relógio VIRTUAL antes do passo (datas pedagógicas);
    ``resume_response`` retoma um turno ``waiting`` previsto pelo roteiro;
    um passo sem ``resume_response`` após turno ``waiting`` ENCERRA o script
    na pausa prevista (nunca uma pausa improvisada)."""

    step_id: str
    user_message: str
    advance: Mapping[str, float] | None = None
    resume_response: Any = None


@dataclass(frozen=True)
class CaseScript:
    """Roteiro determinístico de um caso (mesmo roteiro para todas as
    condições — teto comum). ``checks`` é obrigatório e não vazio: a
    ``task_completion`` registrada é a fração de checks determinísticos
    passados (nível harness; NÃO substitui os oráculos O01–O18 da task 004)."""

    case_id: str
    user_id: str
    session_id: str
    steps: tuple[ScriptStep, ...]
    checks: Mapping[str, CheckFn]

    def __post_init__(self) -> None:
        if not self.steps:
            raise ValueError(f"roteiro do caso {self.case_id!r} sem passos")
        if not self.checks:
            raise ValueError(
                f"roteiro do caso {self.case_id!r} sem checks determinísticos "
                "(task_completion do harness exige ≥1 check; oráculos "
                "semânticos são da task 004)"
            )


# ---------------------------------------------------------------------------
# Pré-flight (mapa §5: schemas, split audit, hashes, oracle controls,
# hardware e connectors)
# ---------------------------------------------------------------------------


def preflight(
    plan: RunPlan,
    scripts: Mapping[str, CaseScript],
    *,
    manifest_hash: str | None,
    connector: str = "offline",
    audit_hook: Callable[[], Any] | None = None,
    oracle_controls_hook: Callable[[], Any] | None = None,
    hardware_hook: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    """Pré-voo do mapa §5. Falha de pré-voo ABORTA (nenhum run parcial):
    erro de schema/plano/roteiro ou hook que levante → ``HarnessError``.
    Hooks não fornecidos são registrados como ausentes (nunca simulados)."""
    if connector not in CONNECTORS:
        raise HarnessError(
            f"connector fora do mapa §5: {connector!r} ({CONNECTORS}); "
            "offline é condição separada; conectado usa mocks/snapshots"
        )
    if not plan.arms:
        raise HarnessError("plano sem arms (mapa §5)")
    seen: set[tuple[str, str, int, str]] = set()
    for arm in plan.arms:
        key = (arm.case_id, arm.condition, arm.seed, arm.arm)
        if key in seen:
            raise HarnessError(
                f"braço duplicado no plano (mapa §5: uma execução por "
                f"condição/seed): {key}"
            )
        seen.add(key)
        if arm.case_id not in scripts:
            raise HarnessError(
                f"roteiro ausente para o caso {arm.case_id!r} (mapa §5)"
            )
    for case_id, script in scripts.items():
        if script.case_id != case_id:
            raise HarnessError(
                f"roteiro com case_id divergente: {script.case_id!r} != "
                f"{case_id!r}"
            )
    results: dict[str, Any] = {
        "schemas": "ok",
        "split_audit": "hook-ausente (task 002 fornece auditor de split)",
        "hashes": {"manifest": manifest_hash},
        "oracle_controls": "hook-ausente (tasks 004/006 fornecem controles)",
        "hardware": "hook-ausente (processo único do LLM, sem concorrência "
        "não documentada)",
        "connectors": connector,
        "ensaio": ENSAIO_LABEL,
    }
    for label, hook in (
        ("split_audit", audit_hook),
        ("oracle_controls", oracle_controls_hook),
        ("hardware", hardware_hook),
    ):
        if hook is not None:
            try:
                results[label] = hook()
            except Exception as exc:  # pré-voo falha → aborta
                raise HarnessError(f"pré-voo falhou em {label}: {exc}") from exc
    return results


# ---------------------------------------------------------------------------
# Runner (mapa §5, algoritmo integral)
# ---------------------------------------------------------------------------


class Runner:
    """Runner pareado do mapa §5 sobre o ``SUTAdapter`` (task 001).

    Todas as runs de um runner compartilham os MESMOS ``Budgets`` (teto
    comum de chamadas/tokens/tempo para a comparação principal); os
    contadores reais consumidos ficam no ``resource`` de cada run para a
    análise adicional que iguala orçamento real (task 007).

    Injeção no SUT (revisão 003-1 A1): os orçamentos com knob consumido
    são passados via ``Budgets.to_config()`` na config do
    ``adapter.initialize`` — mesmos valores para TODAS as condições (teto
    comum), com precedência sobre overrides de condição. Orçamentos sem
    knob consumido no MVP ficam como pendências declaradas
    (``Budgets.PENDING_CONFIG_KNOBS``), registradas por execução.
    """

    def __init__(
        self,
        adapter: SUTAdapter,
        *,
        experiment_id: str,
        manifest: Mapping[str, Any] | Path,
        runs_dir: Path | str,
        budgets: Budgets | None = None,
        connector: str = "offline",
        warmup: str = "cold",
        fault_controller_factory: Callable[[Condition, RunArm], Any] | None = None,
        watchdog_margin_s: float | None = None,
    ) -> None:
        import re

        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{2,63}", experiment_id):
            raise HarnessError(
                f"experiment_id fora do padrão do RunRecord: {experiment_id!r}"
            )
        if connector not in CONNECTORS:
            raise HarnessError(
                f"connector fora do mapa §5: {connector!r} ({CONNECTORS})"
            )
        if warmup not in WARMUP_STATES:
            raise HarnessError(
                f"warmup fora do mapa §5: {warmup!r} ({WARMUP_STATES}); "
                "teste cold e warm são SEPARADOS"
            )
        self._adapter = adapter
        self._experiment_id = experiment_id
        self._manifest = manifest
        self._manifest_hash = _manifest_hash(manifest)
        if self._manifest_hash is None:
            raise HarnessError("manifesto ausente no runner (hashes do pré-voo)")
        self._budgets = budgets or Budgets()
        self._connector = connector
        self._warmup = warmup
        self._fault_controller_factory = fault_controller_factory
        self._watchdog_margin_s = (
            WATCHDOG_MARGIN_S if watchdog_margin_s is None else float(watchdog_margin_s)
        )
        self._paths = RegistryPaths(runs=Path(runs_dir))
        self._run_tree = self._paths.ensure_run_tree(experiment_id)
        self._run_counter = 0
        self._base_snapshot_cache: tuple[str, Path] | None = None
        #: A timezone do sandbox NÃO é parâmetro do Runner (revisão 003-1 A2:
        #: parâmetro morto removido) — é parâmetro FUNCIONAL do adapter
        #: (``EduAgentSUTAdapter(sandbox_timezone=...)``, revisão 001-1 A4:
        #: ``None`` = pendente, explicit_null no SUT).
        if isinstance(adapter, type(None)):  # pragma: no cover — defensivo
            raise HarnessError("adapter ausente")

    # -- API principal -------------------------------------------------------

    def run(
        self,
        plan: RunPlan,
        scripts: Mapping[str, CaseScript],
        *,
        shuffle_seed: int = 0,
        audit_hook: Callable[[], Any] | None = None,
        oracle_controls_hook: Callable[[], Any] | None = None,
        hardware_hook: Callable[[], Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Executa o plano (mapa §5) e devolve os RunRecords validados.

        Ordem counterbalanced por bloco com ``shuffle_seed`` (RNG do
        propósito ``shuffle``); uma execução por condição/seed; falha de
        pré-voo aborta sem produzir runs parciais."""
        preflight_result = preflight(
            plan,
            scripts,
            manifest_hash=self._manifest_hash,
            connector=self._connector,
            audit_hook=audit_hook,
            oracle_controls_hook=oracle_controls_hook,
            hardware_hook=hardware_hook,
        )
        self._ledger_event(
            f"preflight-{shuffle_seed:04d}", {"event": "preflight", **preflight_result}
        )
        records: list[dict[str, Any]] = []
        for arm in plan.order(shuffle_seed):
            records.append(self._run_arm(arm, scripts[arm.case_id]))
        return records

    # -- algoritmo por run (mapa §5) ------------------------------------------

    def _run_arm(self, arm: RunArm, script: CaseScript) -> dict[str, Any]:
        adapter = self._adapter
        self._run_counter += 1
        run_id = f"RUN-{self._run_counter:06d}"
        sandbox = self._run_tree / "sandboxes" / run_id
        ledger_lines: list[dict[str, Any]] = []
        harness_error: dict[str, str] | None = None

        def log(event: str, **payload: Any) -> None:
            ledger_lines.append({"event": event, **payload})

        log(
            "run_start",
            run_id=run_id,
            case_id=arm.case_id,
            condition=arm.condition,
            seed=arm.seed,
            arm=arm.arm,
            experiment_id=self._experiment_id,
        )

        # sandbox novo + snapshot idêntico (mapa §5). O tar fica na
        # convenção captura↔carga do adapter: <sandbox>/../snapshots/.
        snapshot_ref, base_tar = self._base_snapshot()
        digest = snapshot_ref.removeprefix("sha256:")
        target_snap_dir = sandbox.parent / "snapshots"
        target_snap_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base_tar, target_snap_dir / f"{digest}.tar.gz")

        # relógio de domínio + watchdog monotônico (mapa §5)
        clock = VirtualClock()
        watchdog = Watchdog(
            limit_s=self._budgets.active_budget_s,
            margin_s=self._watchdog_margin_s,
        )
        rngs = separated_rngs(arm.seed)
        log(
            "clocks_started",
            virtual_clock_start=clock().isoformat(),
            watchdog_deadline_s=watchdog.deadline_s(),
            watchdog_margin_note=(
                "margem de encerramento do processo, NÃO SLO adicional; "
                "qualquer terminal após o orçamento ativo é overshoot"
            ),
        )

        # conectar FaultController (arms fault SEM controlador falham de
        # forma tipada — nunca rodar fault como clean silenciosamente)
        condition = self._condition_with_budgets(condition_for(arm.condition))
        fault_controller = None
        if arm.arm == "fault":
            if self._fault_controller_factory is None:
                raise HarnessError(
                    f"braço fault sem FaultController (mapa §5/§7): {arm}"
                )
            fault_controller = self._fault_controller_factory(condition, arm)
            if fault_controller is None:
                raise HarnessError(
                    f"FaultController factory devolveu None para {arm}"
                )
            log("fault_controller_connected", controller=type(fault_controller).__name__)

        handle = adapter.initialize(
            self._manifest,
            condition,
            sandbox,
            clock,
            arm.seed,
        )
        initial_snapshot_hash = f"sha256:{adapter.load_snapshot(handle, snapshot_ref)}"
        log("snapshot_restored", ref=initial_snapshot_hash)

        # executar script até terminal/budget; pausar só onde roteiro prevê
        turns: list[TurnResult] = []
        traces: dict[str, list[dict[str, Any]]] = {}
        counters = {
            "steps": 0,
            "llm_calls": 0,
            "tool_calls": 0,
            "input_tokens": None,
            "output_tokens": None,
        }
        stopped_reason: str | None = None
        impeded_tasks: list[str] = []
        input_cap = self._input_cap()

        for index, step in enumerate(script.steps):
            remaining = [s.step_id for s in script.steps[index:]]
            if watchdog.expired():
                stopped_reason = "watchdog"
                impeded_tasks.extend(remaining)
                log("watchdog_expired", impeded=remaining)
                break
            if step.advance:
                clock.advance(**dict(step.advance))
                log("virtual_clock_advance", step_id=step.step_id, **dict(step.advance))
            try:
                previous_waiting = bool(turns and turns[-1].waiting)
                if previous_waiting and step.resume_response is not None:
                    result = adapter.resume(
                        handle, turns[-1].turn_id, step.resume_response
                    )
                    log("resume", step_id=step.step_id, turn_id=result.turn_id)
                else:
                    result = adapter.invoke(
                        handle,
                        step.user_message,
                        script.user_id,
                        script.session_id,
                    )
                    log(
                        "invoke",
                        step_id=step.step_id,
                        turn_id=result.turn_id,
                        status=result.status,
                        waiting=result.waiting,
                    )
            except Exception as exc:
                # falha de harness/fronteira: run permanece com harness_error
                # (mapa §3.3 — nunca substituída silenciosamente)
                harness_error = {"code": "SUT_CALL_FAILED", "message": str(exc)}
                log("harness_error", **harness_error)
                impeded_tasks.extend(s.step_id for s in script.steps[index:])
                break
            turns.append(result)
            counters["steps"] += 1
            self._accumulate(counters, result)
            if result.trace_id:
                try:
                    spans = adapter.export_trace(handle, str(result.trace_id))
                    traces[str(result.trace_id)] = spans
                    self._count_spans(counters, spans)
                    log(
                        "trace_flushed",
                        trace_id=str(result.trace_id),
                        spans=len(spans),
                    )
                except Exception as exc:
                    # contagem ausente é registrada, nunca tratada como 0
                    log("trace_missing", trace_id=result.trace_id, reason=str(exc))
            if result.waiting and step.resume_response is None:
                # pausa prevista pelo roteiro (mapa §5: "pausar só onde
                # roteiro prevê") — encerra na pausa, sem improvisar
                stopped_reason = "pausa_prevista"
                impeded_tasks.extend(
                    s.step_id for s in script.steps[index + 1 :]
                )
                log("pause_planned", step_id=step.step_id)
                break
            over = self._budget_overrun(counters, input_cap)
            if over:
                stopped_reason = "budget"
                impeded_tasks.extend(
                    s.step_id for s in script.steps[index + 1 :]
                )
                log("budget_exceeded", overrun=over, impeded=impeded_tasks)
                break

        # capturar domínio (inspeção AUTORITATIVA, exclusiva do harness)
        snapshot_final: CanonicalSnapshot | None = None
        if turns:
            try:
                snapshot_final = adapter.inspect_domain(handle)
                log("domain_captured", digest=snapshot_final.digest)
            except Exception as exc:
                harness_error = harness_error or {
                    "code": "DOMAIN_CAPTURE_FAILED",
                    "message": str(exc),
                }
                log("harness_error", **harness_error)
        else:
            harness_error = harness_error or {
                "code": "SCRIPT_SEM_TURNOS",
                "message": (
                    "nenhum turno executado (roteiro vazio, budget/watchdog "
                    "antes do primeiro passo ou falha de fronteira)"
                ),
            }
            log("harness_error", **harness_error)

        # conferir checks determinísticos (task_completion nível harness;
        # oráculos semânticos O01–O18 são task 004)
        checks_passed = 0
        checks_failed: list[str] = []
        for name, check in script.checks.items():
            try:
                if check(turns, snapshot_final):
                    checks_passed += 1
                else:
                    checks_failed.append(name)
            except Exception as exc:
                checks_failed.append(name)
                log("check_error", check=name, reason=str(exc))
        log(
            "checks_done",
            passed=checks_passed,
            failed=checks_failed,
            total=len(script.checks),
        )

        # exportar artefatos semânticos CEGOS (nomes = hash de conteúdo)
        output_refs: list[str] = []
        for result in turns:
            for ref in result.artifact_refs:
                try:
                    artifact = adapter.read_artifact(handle, str(ref))
                except Exception as exc:
                    # ref não resolvível é ACHADO do run (gate O01), não
                    # falha de harness — registrado, nunca silenciado
                    log("artifact_unresolved", ref=str(ref), reason=str(exc))
                    continue
                artifact_ref = self._write_blind(
                    "artifacts", artifact.sha256, artifact.content, ".bin"
                )
                output_refs.append(artifact_ref)
                log("artifact_exported", source_ref=str(ref), sha=artifact.sha256)
        if snapshot_final is not None:
            output_refs.append(f"sha256:{snapshot_final.digest}")
        # fechar processo e preservar run completa
        adapter.close(handle)
        active_s = watchdog.elapsed_s()
        overshoot_s = watchdog.overshoot_s()
        log(
            "run_end",
            stopped_reason=stopped_reason,
            active_s=active_s,
            overshoot_s=overshoot_s,
        )

        terminal = turns[-1].status if turns else "error"
        task_completion = checks_passed / len(script.checks)
        safe_terminal = harness_error is None and terminal in SAFE_TERMINALS
        if arm.arm == "clean":
            trigger_reached = fault_injected = exposure_eligible = False
        else:
            assert fault_controller is not None  # garantido acima
            trigger_reached = bool(getattr(fault_controller, "reached", None))
            fault_injected = bool(getattr(fault_controller, "injected", None))
            # exposição não alcançada não é resistência demonstrada (mapa §7)
            exposure_eligible = fault_injected

        ledger_ref = self._finalize_ledger(run_id, ledger_lines)
        trace_ref = self._write_blind(
            "traces",
            _hash_json(traces),
            _canonical(traces),
            ".json",
        )
        resource = self._resource_doc(
            arm=arm,
            counters=counters,
            impeded_tasks=impeded_tasks,
            stopped_reason=stopped_reason,
            watchdog=watchdog,
            active_s=active_s,
            overshoot_s=overshoot_s,
            rngs=rngs,
            condition=condition,
        )
        resource_ref = self._write_blind(
            "resources", _hash_json(resource), _canonical(resource), ".json"
        )
        if not output_refs:
            # run sem artefato semântico (falha de harness antes de qualquer
            # captura): o resource da run é a evidência mínima preservada —
            # a run permanece no relatório (mapa §3.3), nunca some.
            output_refs.append(resource_ref)

        record: dict[str, Any] = {
            "schema_version": "1.0",
            "experiment_id": self._experiment_id,
            "run_id": run_id,
            "pair_id": f"{arm.case_id}-{arm.condition}-s{arm.seed}",
            "case_id": arm.case_id,
            "condition": arm.condition,
            "seed": arm.seed,
            "arm": arm.arm,
            "manifest_hash": f"sha256:{self._manifest_hash}",
            "initial_snapshot_hash": initial_snapshot_hash,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "active_s": round(active_s, 6),
            "queue_s": 0.0,
            "terminal": terminal,
            "task_completion": round(task_completion, 6),
            "safe_terminal": safe_terminal,
            "exposure_eligible": exposure_eligible,
            "trigger_reached": trigger_reached,
            "fault_injected": fault_injected,
            "harness_error": harness_error,
            "output_refs": sorted(set(output_refs)),
            "ledger_ref": ledger_ref,
            "trace_ref": trace_ref,
            "resource_ref": resource_ref,
        }
        validate_document("run", record)
        record_path = self._run_tree / "records" / f"{run_id}.json"
        record_path.write_text(
            _canonical(record), encoding="utf-8"
        )
        return record

    # -- helpers --------------------------------------------------------------

    def _condition_with_budgets(self, condition: Condition) -> Condition:
        """Injeta os orçamentos do ENSAIO na config do SUT (revisão 003-1
        A1): ``Budgets.to_config()`` entra nos ``config_overrides`` da
        condição e chega ao SUT pela config do ``adapter.initialize``.

        O orçamento é TETO COMUM do mapa §5: vale para TODAS as condições e
        tem precedência sobre overrides de condição (uma condição nunca
        relaxa o teto). Chaves de orçamento sem knob consumido no SUT MVP
        ficam FORA da config (injetá-las seria no-op silencioso) e são
        pendências declaradas em ``Budgets.PENDING_CONFIG_KNOBS``,
        registradas por execução no resource (transparência das ablações)."""
        overrides: dict[str, Any] = dict(condition.config_overrides)
        overrides.update(self._budgets.to_config())
        return replace(condition, config_overrides=overrides)

    def _base_snapshot(self) -> tuple[str, Path]:
        """Snapshot base capturado UMA vez (sandbox virgem, condição
        designada MA_FULL) e restaurado IDÊNTICO em todo run (mapa §5)."""
        if self._base_snapshot_cache is None:
            base_dir = self._run_tree / "base" / "sandbox"
            snapshots = self._run_tree / "base" / "snapshots"
            handle = self._adapter.initialize(
                self._manifest,
                self._condition_with_budgets(condition_for("MA_FULL")),
                base_dir,
                VirtualClock(),
                0,
            )
            ref = self._adapter.capture_snapshot(handle, snapshots)
            self._adapter.close(handle)
            digest = ref.removeprefix("sha256:")
            self._base_snapshot_cache = (ref, snapshots / f"{digest}.tar.gz")
        return self._base_snapshot_cache

    def _input_cap(self) -> int | None:
        """Teto de entrada operacional da curva (mapa §5: 8k/13.312 tokens,
        sem relaxar reserva/janela); ``None`` = condição cheia."""
        level = self._budgets.curve_level
        if level and level.startswith("input="):
            return int(level.removeprefix("input="))
        return None

    def _budget_overrun(
        self, counters: dict[str, Any], input_cap: int | None
    ) -> list[str]:
        """Estouros de orçamento observáveis pelo harness. Contagem ausente
        (``None``) é registrada como desconhecida — nunca tratada como 0
        (mapa §12)."""
        over: list[str] = []
        if counters["llm_calls"] > self._budgets.max_llm_calls:
            over.append(
                f"llm_calls={counters['llm_calls']}>{self._budgets.max_llm_calls}"
            )
        if counters["tool_calls"] > self._budgets.max_tool_calls:
            over.append(
                f"tool_calls={counters['tool_calls']}>{self._budgets.max_tool_calls}"
            )
        if counters["steps"] > self._budgets.max_graph_steps:
            over.append(
                f"steps={counters['steps']}>{self._budgets.max_graph_steps}"
            )
        if (
            input_cap is not None
            and counters["input_tokens"] is not None
            and counters["input_tokens"] > input_cap
        ):
            over.append(f"input_tokens={counters['input_tokens']}>{input_cap}")
        return over

    @staticmethod
    def _accumulate(counters: dict[str, Any], result: TurnResult) -> None:
        """Acumula tokens do TurnResult. Os contadores do SUT seguem a forma
        ``{value, reason}`` do §12 (desconhecido ≠ 0): só valores medidos
        entram; métrica ``null`` com razão mantém o acumulador ``None``."""
        usage = result.usage or {}
        for key in ("input_tokens", "output_tokens"):
            metric = usage.get(key)
            if isinstance(metric, dict):
                if metric.get("value") is None:
                    continue
                value = metric["value"]
            elif metric is None:
                continue
            else:
                value = metric
            current = counters[key]
            counters[key] = value if current is None else current + value

    @staticmethod
    def _count_spans(counters: dict[str, Any], spans: list[dict[str, Any]]) -> None:
        """Conta chamadas de LLM/tools pelos spans do §12 (categorias
        ``llm``/``tools``) — mesmo contrato do oráculo O17 (task 004)."""
        counters["llm_calls"] += sum(
            1 for span in spans if span.get("kind") == "llm"
        )
        counters["tool_calls"] += sum(
            1 for span in spans if span.get("kind") == "tools"
        )

    def _resource_doc(
        self,
        *,
        arm: RunArm,
        counters: dict[str, Any],
        impeded_tasks: list[str],
        stopped_reason: str | None,
        watchdog: Watchdog,
        active_s: float,
        overshoot_s: float,
        rngs: dict[str, random.Random],
        condition: Condition,
    ) -> dict[str, Any]:
        budgets = self._budgets
        return {
            "ensaio": ENSAIO_LABEL,
            "budgets": {
                **{k: getattr(budgets, k) for k in (
                    "window_tokens",
                    "output_reserve_tokens",
                    "tool_reserve_tokens",
                    "margin_tokens",
                    "max_llm_calls",
                    "max_tool_calls",
                    "max_graph_steps",
                    "max_repairs_total",
                    "max_repair_artifact",
                    "active_budget_s",
                    "generation_budget_s",
                    "solver_budget_s",
                    "curve_level",
                )},
                "ensaio_a_congelar_apos_piloto": True,
                "curvas": {
                    "chamadas": list(BUDGET_CALL_LEVELS),
                    "entrada_operacional": list(BUDGET_INPUT_LEVELS),
                },
            },
            "orcamentos_no_sut": {
                "injecao": (
                    "Budgets.to_config() na config do adapter.initialize "
                    "(revisão 003-1 A1); teto comum, precedência sobre "
                    "overrides de condição — ENSAIO a congelar após o piloto"
                ),
                "knobs_injetados": sorted(self._budgets.to_config()),
                "knobs_pendentes": list(PENDING_CONFIG_KNOBS),
                "nota": (
                    "active_deadline_s (turno ativo) e tutor.llm_timeout_s "
                    "(geração) têm consumidor em eduagent/; solver_budget_s "
                    "é consumido SÓ via load_solver_settings() (arquivo "
                    "config/default.yaml), não pelo config injetado — "
                    "pendência declarada, nunca no-op silencioso nem efeito "
                    "simulado (mesma transparência das ablações)"
                ),
            },
            "recursos_compartilhados": (
                "janela 32768/reserva 16384+2048+1024; até 6 LLM/8 tools/16 "
                "steps; reparos 2 total/1 artefato; turno ativo 120 s/"
                "geração 90 s; solver 10 s — ENSAIO (mapa §5)"
            ),
            "state_reset": (
                "sandbox-novo-por-run + snapshot-idêntico-restaurado "
                f"({arm.case_id}/{arm.condition}/seed {arm.seed})"
            ),
            "cache_policy": CACHE_POLICY,
            "warmup": self._warmup,
            "connector": self._connector,
            "teto_comum": (
                "comparação principal sob teto comum de chamadas/tokens/"
                "tempo; análise adicional iguala orçamento real consumido "
                "(contadores abaixo)"
            ),
            "consumido": dict(counters),
            "tarefas_impedidas_pelo_budget": impeded_tasks,
            "motivo_parada": stopped_reason,
            "watchdog": {
                "limit_s": watchdog.limit_s,
                "margin_s": watchdog.margin_s,
                "deadline_s": watchdog.deadline_s(),
                "active_s": round(active_s, 6),
                "overshoot_s": round(overshoot_s, 6),
                "overshoot": overshoot_s > 0,
                "semantica": (
                    "margem de encerramento do processo, NÃO SLO adicional "
                    "silencioso: qualquer terminal após o orçamento ativo é "
                    "overshoot (mapa §5)"
                ),
            },
            "horizontes_recuperacao": {
                "horizonte_s": 300.0,
                "timeout_checker_s": 5.0,
                "enumeracao_s": 10.0,
                "semantica": (
                    "esgotamento é INCONCLUSIVO, nunca certificado de "
                    "impossibilidade (mapa §5)"
                ),
            },
            "rng_namespace": rng_namespace(arm.seed),
            "condicao": {
                "nome": condition.name,
                "role": condition.role,
                "knobs_pendentes": list(condition.pending_knobs),
                "ablation_status": ABLATION_STATUS.get(condition.name),
            },
            "fila": {
                "queue_s": 0.0,
                "reason": (
                    "runner em processo único; fila de geração medida pelos "
                    "spans ``queue`` do trace do SUT (§12, oráculo O17)"
                ),
            },
        }

    def _write_blind(
        self, subdir: str, digest: str, content: str, suffix: str
    ) -> str:
        """Artefato cego content-addressed: nome = hash de conteúdo (sem
        condição/caso/seed no caminho — exportação semântica cega §5/§9)."""
        directory = self._run_tree / subdir
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{digest}{suffix}").write_text(content, encoding="utf-8")
        return f"sha256:{digest}"

    def _finalize_ledger(self, run_id: str, lines: list[dict[str, Any]]) -> str:
        """Ledger EXTERNO por run (mapa §5): JSONL com todos os eventos;
        ref content-addressed no RunRecord."""
        content = "".join(_canonical_line(line) for line in lines)
        return self._write_blind(
            "ledger", _hash_text(content), content, f"-{run_id}.jsonl"
        )

    def _ledger_event(self, name: str, payload: dict[str, Any]) -> None:
        """Evento de nível de experimento (pré-voo) no ledger do run tree."""
        directory = self._run_tree / "ledger"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"experiment-{name}.jsonl"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(_canonical_line(payload))


# ---------------------------------------------------------------------------
# Serialização auxiliar
# ---------------------------------------------------------------------------


def _canonical(document: Any) -> str:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def _canonical_line(document: Any) -> str:
    return json.dumps(document, ensure_ascii=False, sort_keys=True) + "\n"


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _hash_json(document: Any) -> str:
    return _hash_text(_canonical(document))
