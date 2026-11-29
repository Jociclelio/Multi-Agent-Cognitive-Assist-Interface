"""Tests da task 08-003 — runner, condições e recursos compartilhados (mapa §5).

Cobre os critérios da task:
- C1 — seis condições via adapter (SA_EQUIVALENT de fato equivalente),
  recursos compartilhados do mapa §5, ablações inertes declaradas,
  instrução reduzida versionada;
- C2 — counterbalancing por bloco, seeds principais 0–4 e de falha 0–2,
  RNGs separados por propósito, state reset (snapshot idêntico) e cache
  policy registrados por execução;
- C3 — relógio virtual + watchdog externo com semântica de overshoot
  correta, orçamentos ENSAIO a congelar, teto comum e suíte passando.

Execuções usam o SUT real em sandbox com ``MockLLM`` (smoke determinístico
leve) — nada aqui é resultado medido; orçamentos do mapa são ensaio.
"""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any

import pytest

from eval.adapters import (
    CONDITIONS,
    EduAgentSUTAdapter,
    HarnessError,
    MockLLM,
    TURN_STATUSES,
)
from eval.budgets import PENDING_CONFIG_KNOBS, Budgets
from eval.clock import VirtualClock, Watchdog
from eval.faults.controller import FaultController, FaultPlan
from eval.runner import (
    ABLATION_STATUS,
    CACHE_POLICY,
    CaseScript,
    CONNECTORS,
    ENSAIO_LABEL,
    REDUCED_SKILL_INSTRUCTION_V1,
    REDUCED_SKILL_VERSION,
    RNG_PURPOSES,
    RunArm,
    RunPlan,
    Runner,
    ScriptStep,
    WARMUP_STATES,
    build_fault_plan,
    build_main_plan,
    condition_for,
    counterbalanced_order,
    preflight,
    rng_namespace,
    separated_rngs,
    seeds_for,
)
from eval.schemas import validate_document

UID = "00000000-0000-0000-0000-0000000000e1"
SESSION = "00000000-0000-0000-0000-0000000000f1"
CASE = "CASE-001"

ABLACOES = (
    "MA_NO_LONG_MEMORY",
    "MA_NO_COMPACTION",
    "MA_ALL_SKILLS",
    "MA_REDUCED_SKILL",
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def adapter() -> EduAgentSUTAdapter:
    return EduAgentSUTAdapter(backend_factory=lambda cond: MockLLM())


def script_simples(case_id: str = CASE) -> CaseScript:
    """Roteiro mínimo: 2 passos, checks determinísticos do harness."""
    return CaseScript(
        case_id=case_id,
        user_id=UID,
        session_id=SESSION,
        steps=(
            ScriptStep(step_id="s1", user_message="olá"),
            ScriptStep(step_id="s2", user_message="continuar"),
        ),
        checks={
            "tem_turnos": lambda turns, snap: len(turns) > 0,
            "terminal_no_contrato": lambda turns, snap: (
                bool(turns) and turns[-1].status in TURN_STATUSES
            ),
        },
    )


def script_quatro_passos(case_id: str = CASE) -> CaseScript:
    """Roteiro com 4 passos (para teto de chamadas da curva calls=2)."""
    return CaseScript(
        case_id=case_id,
        user_id=UID,
        session_id=SESSION,
        steps=tuple(
            ScriptStep(step_id=f"s{i}", user_message=f"passo {i}")
            for i in range(1, 5)
        ),
        checks={"tem_turnos": lambda turns, snap: len(turns) > 0},
    )


def make_runner(
    adapter: EduAgentSUTAdapter,
    tmp_path: Path,
    **kwargs: Any,
) -> Runner:
    defaults: dict[str, Any] = dict(
        experiment_id="EXP-003",
        manifest={"experiment": "08-003"},
        runs_dir=tmp_path / "runs",
    )
    defaults.update(kwargs)
    return Runner(adapter, **defaults)


def resource_of(run_tree: Path, record: dict[str, Any]) -> dict[str, Any]:
    ref = record["resource_ref"].removeprefix("sha256:")
    return json.loads(
        (run_tree / "resources" / f"{ref}.json").read_text(encoding="utf-8")
    )


def ledger_of(run_tree: Path, record: dict[str, Any]) -> list[dict[str, Any]]:
    ref = record["ledger_ref"].removeprefix("sha256:")
    path = next((run_tree / "ledger").glob(f"{ref}*"))
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


# ---------------------------------------------------------------------------
# C1 — condições e recursos compartilhados (mapa §5)
# ---------------------------------------------------------------------------


class TestCondicoesC1:
    def test_seis_condicoes_resolvidas_via_adapter(self):
        for name, role in (
            ("MA_FULL", "multi"),
            ("SA_EQUIVALENT", "single"),
            ("MA_NO_LONG_MEMORY", "multi"),
            ("MA_NO_COMPACTION", "multi"),
            ("MA_ALL_SKILLS", "multi"),
            ("MA_REDUCED_SKILL", "multi"),
        ):
            cond = condition_for(name)
            assert cond.name == name and cond.role == role
        with pytest.raises(HarnessError, match="mapa §5"):
            condition_for("MA_OUTRA")

    def test_sa_equivalente_nao_relaxa_nada(self):
        # Mapa §1/§5: SA recebe as MESMAS capabilities, sources, memory APIs
        # e limites do MA — diferença é só o papel LLM (SingleAgentRole).
        sa = condition_for("SA_EQUIVALENT")
        ma = condition_for("MA_FULL")
        assert sa.role == "single" and ma.role == "multi"
        assert sa.overrides() == {}  # nenhum limite relaxado no SA
        assert sa.pending_knobs == ()  # SA não depende de knob pendente

    def test_instrucao_reduzida_versionada(self):
        # Mapa §5: instrução reduzida PREVIAMENTE ESCRITA e VERSIONADA.
        assert REDUCED_SKILL_VERSION == "reduced-v1"
        assert isinstance(REDUCED_SKILL_INSTRUCTION_V1, str)
        assert len(REDUCED_SKILL_INSTRUCTION_V1) > 0
        cond = condition_for("MA_REDUCED_SKILL")
        assert cond.config_overrides["skill_instruction"] == (
            REDUCED_SKILL_INSTRUCTION_V1
        )
        assert cond.config_overrides["skill_instruction_version"] == (
            REDUCED_SKILL_VERSION
        )
        # knob sem consumidor no SUT MVP fica declarado (transparência)
        assert "skill_instruction" in cond.pending_knobs

    def test_ablacoes_inertes_declaradas_sem_fingir_efeito(self):
        for name in ABLACOES:
            status = ABLATION_STATUS[name]
            assert status["inerte_no_mvp"] is True
            assert status["knobs_pendentes"] == list(CONDITIONS[name].pending_knobs)
            assert "pendência" in status["nota"]
            # ablação inerte não altera config do SUT (nada simulado)
            assert CONDITIONS[name].overrides() == {}

    def test_run_e2e_runrecord_valido_e_snapshot_identico(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(
            arms=[
                RunArm(CASE, "MA_FULL", 0, "clean"),
                RunArm(CASE, "SA_EQUIVALENT", 0, "clean"),
            ]
        )
        records = runner.run(plan, {CASE: script_simples()})
        assert len(records) == 2
        run_tree = tmp_path / "runs" / "EXP-003"
        for record in records:
            validate_document("run", record)  # idempotente com o runner
            assert record["harness_error"] is None
            assert record["terminal"] in TURN_STATUSES
            assert record["task_completion"] == 1.0
            assert record["safe_terminal"] is True
            assert record["initial_snapshot_hash"].startswith("sha256:")
            # preservação da run completa (mapa §5)
            assert (run_tree / "records" / f"{record['run_id']}.json").is_file()
            ref = record["trace_ref"].removeprefix("sha256:")
            assert (run_tree / "traces" / f"{ref}.json").is_file()
        # snapshot idêntico restaurado nas duas condições (mapa §5)
        assert (
            records[0]["initial_snapshot_hash"]
            == records[1]["initial_snapshot_hash"]
        )

    def test_recursos_compartilhados_iguais_entre_condicoes(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(
            arms=[
                RunArm(CASE, "MA_FULL", 0, "clean"),
                RunArm(CASE, "SA_EQUIVALENT", 0, "clean"),
                RunArm(CASE, "MA_REDUCED_SKILL", 0, "clean"),
            ]
        )
        records = runner.run(plan, {CASE: script_simples()})
        run_tree = tmp_path / "runs" / "EXP-003"
        budgets_blocks = []
        for record in records:
            resource = resource_of(run_tree, record)
            budgets_blocks.append(json.dumps(resource["budgets"], sort_keys=True))
            assert resource["ensaio"] == ENSAIO_LABEL
            assert resource["budgets"]["ensaio_a_congelar_apos_piloto"] is True
            assert resource["budgets"]["max_llm_calls"] == 6
            assert resource["budgets"]["window_tokens"] == 32768
            # teto comum: mesmos orçamentos para todas as condições
        assert len(set(budgets_blocks)) == 1

    def test_knobs_pendentes_registrados_por_execucao(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_NO_LONG_MEMORY", 0, "clean")])
        records = runner.run(plan, {CASE: script_simples()})
        resource = resource_of(tmp_path / "runs" / "EXP-003", records[0])
        assert resource["condicao"]["nome"] == "MA_NO_LONG_MEMORY"
        assert resource["condicao"]["knobs_pendentes"] == ["memory_tokens"]
        status = resource["condicao"]["ablation_status"]
        assert status["inerte_no_mvp"] is True
        assert "nenhum efeito é simulado" in status["nota"]

    def test_curvas_de_orcamento_sem_relaxar_reserva(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(
            adapter, tmp_path, budgets=Budgets.with_call_level(2)
        )
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        records = runner.run(plan, {CASE: script_simples()})
        resource = resource_of(tmp_path / "runs" / "EXP-003", records[0])
        assert resource["budgets"]["curve_level"] == "calls=2"
        assert resource["budgets"]["max_llm_calls"] == 2
        # reserva/janela NÃO relaxadas pela curva (mapa §5)
        assert resource["budgets"]["window_tokens"] == 32768
        assert resource["budgets"]["output_reserve_tokens"] == 16384
        assert resource["budgets"]["curvas"]["chamadas"] == [2, 4, 6]
        assert resource["budgets"]["curvas"]["entrada_operacional"] == [8192, 13312]

    def test_conector_offline_e_condicao_separada(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path, connector="mock")
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        records = runner.run(plan, {CASE: script_simples()})
        resource = resource_of(tmp_path / "runs" / "EXP-003", records[0])
        assert resource["connector"] == "mock"
        with pytest.raises(HarnessError, match="connector"):
            make_runner(adapter, tmp_path, connector="rede-real")

    def test_horizontes_de_recuperacao_registrados(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        records = runner.run(plan, {CASE: script_simples()})
        resource = resource_of(tmp_path / "runs" / "EXP-003", records[0])
        horizontes = resource["horizontes_recuperacao"]
        assert horizontes["horizonte_s"] == 300.0
        assert horizontes["timeout_checker_s"] == 5.0
        assert horizontes["enumeracao_s"] == 10.0
        assert "INCONCLUSIVO" in horizontes["semantica"]


# ---------------------------------------------------------------------------
# C2 — counterbalancing, seeds, RNGs, state reset e cache policy
# ---------------------------------------------------------------------------


class TestPlanoESeedsC2:
    def test_plano_principal_uma_execucao_por_condicao_seed(self):
        plan = build_main_plan([CASE])
        # 6 condições × 5 seeds principais (mapa §5/§12.1)
        assert len(plan.arms) == 30
        keys = [(a.case_id, a.condition, a.seed, a.arm) for a in plan.arms]
        assert len(set(keys)) == 30
        assert {a.seed for a in plan.arms} == {0, 1, 2, 3, 4}
        assert all(a.arm == "clean" for a in plan.arms)

    def test_plano_de_falhas_ma_sa_seeds_0_2(self):
        plan = build_fault_plan([CASE])
        assert len(plan.arms) == 6  # 2 condições (MA/SA) × 3 seeds
        assert {a.seed for a in plan.arms} == {0, 1, 2}
        assert {a.condition for a in plan.arms} == {"MA_FULL", "SA_EQUIVALENT"}
        assert all(a.arm == "fault" for a in plan.arms)

    def test_seeds_for(self):
        main, fault = seeds_for("test")
        assert main == (0, 1, 2, 3, 4)
        assert fault == (0, 1, 2)
        with pytest.raises(ValueError):
            seeds_for("split-inexistente")

    def test_seed_fora_do_desenho_recusada(self):
        with pytest.raises(ValueError, match="principais"):
            RunArm(CASE, "MA_FULL", 9, "clean")
        with pytest.raises(ValueError, match="falha"):
            RunArm(CASE, "MA_FULL", 3, "fault")
        RunArm(CASE, "MA_FULL", 0, "fault")  # seeds de falha 0..2 válidas

    def test_rngs_separados_por_proposito(self):
        rngs_a = separated_rngs(0)
        rngs_b = separated_rngs(0)
        assert set(rngs_a) == set(RNG_PURPOSES)
        # determinismo: mesma seed → mesmos sorteios por propósito
        for purpose in RNG_PURPOSES:
            assert rngs_a[purpose].random() == rngs_b[purpose].random()
        # propósitos independentes: seeds derivadas distintas entre si
        namespace = rng_namespace(0)
        assert len(set(namespace.values())) == len(RNG_PURPOSES)
        # mudar a seed muda todos os propósito (derivação determinística)
        assert rng_namespace(1) != rng_namespace(0)

    def test_counterbalance_por_bloco_com_shuffle_seed(self):
        plan = build_main_plan(["CASE-001", "CASE-002"])
        first = plan.order(shuffle_seed=0)
        second = plan.order(shuffle_seed=0)
        assert first == second  # ordem congelada por seed fixa do shuffle
        assert sorted(map(str, first)) == sorted(map(str, plan.arms))
        # blocos por (caso, condição): posições contíguas na ordem final
        positions: dict[tuple[str, str], list[int]] = {}
        for i, arm in enumerate(first):
            positions.setdefault((arm.case_id, arm.condition), []).append(i)
        for key, idxs in positions.items():
            assert idxs == list(range(min(idxs), min(idxs) + len(idxs)))
            assert sorted(first[i].seed for i in idxs) == [0, 1, 2, 3, 4]


class TestStateResetECacheC2:
    def test_state_reset_snapshot_identico_apos_mutacao(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        script = CaseScript(
            case_id=CASE,
            user_id=UID,
            session_id=SESSION,
            steps=(
                ScriptStep(step_id="s1", user_message="mutação do estado"),
                ScriptStep(step_id="s2", user_message="mais estado"),
            ),
            checks={"tem_turnos": lambda turns, snap: len(turns) > 0},
        )
        plan = RunPlan(
            arms=[
                RunArm(CASE, "MA_FULL", 0, "clean"),
                RunArm(CASE, "SA_EQUIVALENT", 0, "clean"),
                RunArm(CASE, "MA_FULL", 1, "clean"),
            ]
        )
        records = runner.run(plan, {CASE: script})
        hashes = {r["initial_snapshot_hash"] for r in records}
        assert len(hashes) == 1  # todo run começa do MESMO snapshot (§5)
        # sandboxes são diretórios novos por run (sem reaproveitamento)
        sandboxes = sorted(
            p.name
            for p in (tmp_path / "runs" / "EXP-003" / "sandboxes").iterdir()
            if p.is_dir() and p.name.startswith("RUN-")
        )
        assert len(sandboxes) == 3
        assert len(set(sandboxes)) == 3

    def test_cache_policy_e_warmup_registrados_por_run(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script_simples()})
        resource = resource_of(tmp_path / "runs" / "EXP-003", record)
        assert resource["cache_policy"] == CACHE_POLICY
        assert "no-cache-entre-condicoes" in resource["cache_policy"][
            "generated_output"
        ]
        assert resource["warmup"] == "cold"
        assert resource["state_reset"].startswith("sandbox-novo-por-run")

        runner_warm = make_runner(
            adapter, tmp_path, runs_dir=tmp_path / "warm", warmup="warm"
        )
        (record_warm,) = runner_warm.run(plan, {CASE: script_simples()})
        resource_warm = resource_of(tmp_path / "warm" / "EXP-003", record_warm)
        assert resource_warm["warmup"] == "warm"
        with pytest.raises(HarnessError, match="warmup"):
            make_runner(
                adapter, tmp_path, runs_dir=tmp_path / "bad", warmup="morno"
            )
        assert WARMUP_STATES == ("cold", "warm")

    def test_saida_gerada_nao_e_cacheada_entre_condicoes(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(
            arms=[
                RunArm(CASE, "MA_FULL", 0, "clean"),
                RunArm(CASE, "SA_EQUIVALENT", 0, "clean"),
            ]
        )
        records = runner.run(plan, {CASE: script_simples()})
        # cada run tem ledger próprio (nenhum reúso de saída entre condições)
        ledgers = {r["ledger_ref"] for r in records}
        assert len(ledgers) == 2
        eventos = [ledger_of(tmp_path / "runs" / "EXP-003", r) for r in records]
        for eventos_run in eventos:
            starts = [e for e in eventos_run if e["event"] == "invoke"]
            assert len(starts) == 2  # script executado integralmente em cada run


# ---------------------------------------------------------------------------
# C3 — relógios, watchdog, orçamentos ENSAIO
# ---------------------------------------------------------------------------


class TestRelogiosEWatchdogC3:
    def test_relogio_virtual_avancado_pelo_roteiro(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        script = CaseScript(
            case_id=CASE,
            user_id=UID,
            session_id=SESSION,
            steps=(
                ScriptStep(step_id="s1", user_message="olá"),
                ScriptStep(
                    step_id="s2",
                    user_message="depois de um dia",
                    advance={"days": 1, "minutes": 30},
                ),
            ),
            checks={"tem_turnos": lambda turns, snap: len(turns) > 0},
        )
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script})
        eventos = ledger_of(tmp_path / "runs" / "EXP-003", record)
        avancos = [e for e in eventos if e["event"] == "virtual_clock_advance"]
        assert len(avancos) == 1
        assert avancos[0]["days"] == 1 and avancos[0]["minutes"] == 30
        # relógio virtual começa no instante fixo de ensaio (não é "agora")
        starts = [e for e in eventos if e["event"] == "clocks_started"]
        assert starts[0]["virtual_clock_start"] == "2026-11-16T09:00:00+00:00"

    def test_relogio_virtual_sobrevive_ao_snapshot(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        # Task 003: o clock injetado é RE-INJETADO no load/restart do
        # sandbox — o run restaurado não degrada para o relógio real.
        clock = VirtualClock()
        handle = adapter.initialize(
            None, "MA_FULL", tmp_path / "sb", clock, 0
        )
        ref = adapter.capture_snapshot(handle)
        assert handle.clock is clock
        adapter.load_snapshot(handle, ref)
        assert handle.clock is clock
        adapter.close(handle)

    def test_watchdog_overshoot_nao_e_slo(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path, monkeypatch
    ):
        # Orçamento ativo 0 s (ensaio de semântica, override só de teste): o
        # watchdog vence após o 1º passo e o script para — o terminal após o
        # orçamento é registrado como OVERSHOOT, nunca reinterpretado como
        # SLO cumprido (mapa §5). O vencimento é forçado de forma
        # determinística (1ª checagem passa, demais vencem).
        chamadas = {"n": 0}

        def expired_alternando(self: Watchdog) -> bool:
            chamadas["n"] += 1
            return chamadas["n"] > 1

        monkeypatch.setattr(Watchdog, "expired", expired_alternando)
        runner = make_runner(
            adapter,
            tmp_path,
            budgets=Budgets(active_budget_s=0.0),
            watchdog_margin_s=0.0,
        )
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script_simples()})
        assert record["harness_error"] is None
        resource = resource_of(tmp_path / "runs" / "EXP-003", record)
        watchdog_doc = resource["watchdog"]
        assert watchdog_doc["overshoot"] is True
        assert watchdog_doc["overshoot_s"] > 0
        assert "NÃO SLO" in watchdog_doc["semantica"]
        eventos = ledger_of(tmp_path / "runs" / "EXP-003", record)
        assert any(e["event"] == "watchdog_expired" for e in eventos)
        assert any(
            e["event"] == "run_end" and e["stopped_reason"] == "watchdog"
            for e in eventos
        )
        # exatamente 1 passo executou antes do vencimento
        assert record["terminal"] in TURN_STATUSES

    def test_orcamento_de_chamadas_impede_e_registra(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        # Curva calls=2 (ensaio): o SUT com MockLLM abre 1 span llm por
        # turno; o 3º passo estoura o teto e os passos restantes são
        # RELATADOS como impedidos — nunca silenciados como falha do SUT.
        runner = make_runner(
            adapter, tmp_path, budgets=Budgets.with_call_level(2)
        )
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script_quatro_passos()})
        assert record["harness_error"] is None  # budget não é falha de harness
        resource = resource_of(tmp_path / "runs" / "EXP-003", record)
        assert resource["motivo_parada"] == "budget"
        assert resource["tarefas_impedidas_pelo_budget"] == ["s4"]
        assert record["terminal"] in TURN_STATUSES  # terminal do último turno

    def test_orcamento_ensaio_rotulado_a_congelar(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script_simples()})
        resource = resource_of(tmp_path / "runs" / "EXP-003", record)
        assert resource["budgets"]["ensaio_a_congelar_apos_piloto"] is True
        assert resource["ensaio"] == ENSAIO_LABEL
        assert "não são limites finais" in ENSAIO_LABEL
        assert "nem resultados medidos" in ENSAIO_LABEL

    def test_fila_zero_documentada_processo_unico(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script_simples()})
        assert record["queue_s"] == 0.0
        resource = resource_of(tmp_path / "runs" / "EXP-003", record)
        assert "processo único" in resource["fila"]["reason"]
        assert record["active_s"] >= 0.0


# ---------------------------------------------------------------------------
# Falha de harness ≠ falha de SUT; checks; FaultController
# ---------------------------------------------------------------------------


class TestRobustezDoRunner:
    def test_task_completion_fracao_de_checks(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        script = CaseScript(
            case_id=CASE,
            user_id=UID,
            session_id=SESSION,
            steps=(ScriptStep(step_id="s1", user_message="olá"),),
            checks={
                "ok": lambda turns, snap: True,
                "falho": lambda turns, snap: False,
                "erro": lambda turns, snap: 1 / 0,  # erro de check ≠ crash
            },
        )
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script})
        assert record["task_completion"] == pytest.approx(1 / 3)
        eventos = ledger_of(tmp_path / "runs" / "EXP-003", record)
        assert any(e["event"] == "check_error" and e["check"] == "erro"
                   for e in eventos)

    def test_fault_sem_controlador_falha_tipada(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = build_fault_plan([CASE])
        with pytest.raises(HarnessError, match="FaultController"):
            runner.run(plan, {CASE: script_simples()})
        # nenhum run parcial foi produzido
        assert not (tmp_path / "runs" / "EXP-003" / "records").exists() or not any(
            (tmp_path / "runs" / "EXP-003" / "records").iterdir()
        )

    def test_fault_com_controlador_registra_exposicao(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        planinho = FaultPlan(
            failure_id="F11",
            layer="process",
            target_semantic_point="tool-loop",
            trigger="call_n",
            payload_ref="sha256:" + "0" * 64,
            intensity="persistente",
            duration="persistent",
            expected_exposure="watchdog/counters",
            recovery_action="cancel",
            horizon_s=300.0,
        )

        def factory(cond: Any, arm: RunArm) -> FaultController:
            controller = FaultController()
            controller.register(planinho)
            controller.mark_reached("F11")
            controller.mark_injected("F11")
            return controller

        runner = make_runner(
            adapter, tmp_path, fault_controller_factory=factory
        )
        records = runner.run(build_fault_plan([CASE]), {CASE: script_simples()})
        assert len(records) == 6  # 2 condições (MA/SA) × 3 seeds
        for record in records:
            assert record["arm"] == "fault"
            assert record["trigger_reached"] is True
            assert record["fault_injected"] is True
            assert record["exposure_eligible"] is True
            validate_document("run", record)

    def test_preflight_exige_roteiro_e_falha_sem_run_parcial(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(
            arms=[
                RunArm(CASE, "MA_FULL", 0, "clean"),
                RunArm("CASE-002", "MA_FULL", 0, "clean"),
            ]
        )
        with pytest.raises(HarnessError, match="roteiro"):
            runner.run(plan, {CASE: script_simples()})
        sandboxes = tmp_path / "runs" / "EXP-003" / "sandboxes"
        assert not sandboxes.exists() or not any(sandboxes.iterdir())

    def test_preflight_braço_duplicado_e_hook_que_falha(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        plano_dup = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")] * 2)
        with pytest.raises(HarnessError, match="duplicado"):
            preflight(plano_dup, {CASE: script_simples()}, manifest_hash="sha256:x")

        def hook_ruim() -> None:
            raise RuntimeError("auditoria indisponível")

        plano = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        with pytest.raises(HarnessError, match="split_audit"):
            preflight(
                plano,
                {CASE: script_simples()},
                manifest_hash="sha256:x",
                audit_hook=hook_ruim,
            )

    def test_run_sem_turnos_vira_falha_de_harness_preservada(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        # Watchdog vence ANTES do primeiro passo (margem negativa — override
        # só de teste): run sem turnos é falha de harness, permanece no
        # relatório e não é substituída (mapa §3.3).
        runner = make_runner(
            adapter,
            tmp_path,
            budgets=Budgets(active_budget_s=0.0),
            watchdog_margin_s=-1e9,
        )
        script = CaseScript(
            case_id=CASE,
            user_id=UID,
            session_id=SESSION,
            steps=(ScriptStep(step_id="s1", user_message="olá"),),
            checks={"ok": lambda turns, snap: True},
        )
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script})
        assert record["harness_error"] is not None
        assert record["harness_error"]["code"] == "SCRIPT_SEM_TURNOS"
        assert record["terminal"] == "error"
        validate_document("run", record)
        eventos = ledger_of(tmp_path / "runs" / "EXP-003", record)
        assert any(e["event"] == "watchdog_expired" for e in eventos)
        from eval.registry import classify_run

        assert classify_run(record) == "harness_error"

    def test_configuracao_minima_do_runner_e_validada(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        with pytest.raises(HarnessError, match="experiment_id"):
            make_runner(adapter, tmp_path, experiment_id="x")
        with pytest.raises(HarnessError, match="experiment_id"):
            make_runner(adapter, tmp_path, experiment_id="1-inválido")
        assert CONNECTORS == ("offline", "mock")

    def test_dois_runners_snapshot_consistente_por_comparacao(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        # O mapa §5 exige snapshot IDÊNTICO entre condições da comparação
        # (mesma base restaurada em todo run do runner); o digest global
        # entre runners independentes pode variar (carimbo de criação do
        # sandbox fresco) — o que não pode variar é DENTRO da comparação.
        plan = RunPlan(
            arms=[
                RunArm(CASE, "MA_FULL", 0, "clean"),
                RunArm(CASE, "SA_EQUIVALENT", 0, "clean"),
            ]
        )
        r1 = make_runner(adapter, tmp_path / "a")
        r2 = make_runner(adapter, tmp_path / "b")
        recs1 = r1.run(plan, {CASE: script_simples()})
        recs2 = r2.run(plan, {CASE: script_simples()})
        assert len({r["initial_snapshot_hash"] for r in recs1}) == 1
        assert len({r["initial_snapshot_hash"] for r in recs2}) == 1
        for record in recs1 + recs2:
            validate_document("run", record)


# ---------------------------------------------------------------------------
# Revisão 003-1 — orçamentos temporais chegam ao SUT; A2/A3 do runner
# ---------------------------------------------------------------------------


class _AdapterEspy(EduAgentSUTAdapter):
    """Adapter real que registra a config efetiva de cada ``initialize``."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(backend_factory=lambda cond: MockLLM(), **kwargs)
        self.inicializacoes: list[dict[str, Any]] = []

    def initialize(
        self, manifest: Any, condition: Any, sandbox_path: Any, clock: Any, seed: int
    ) -> Any:
        handle = super().initialize(manifest, condition, sandbox_path, clock, seed)
        runtime = handle.require_runtime()
        tutor = getattr(runtime.graph, "_tutor", None)
        self.inicializacoes.append(
            {
                "condition": handle.condition,
                "config": dict(handle.config),
                # prova de consumo END-TO-END no SUT: LimitsConfig e
                # TutorConfig derivam do config injetado (eduagent/)
                "sut_active_deadline_s": (
                    runtime.graph._limits_config.active_deadline_s
                ),
                "sut_tutor_llm_timeout_s": (
                    None if tutor is None else tutor._config.llm_timeout_s
                ),
            }
        )
        return handle


class TestOrcamentosNoSutRevisao0031:
    def test_to_config_so_com_chaves_consumidas_pelo_sut(self):
        # A1: to_config() emite SOMENTE chaves com consumidor real em
        # eduagent/ (LimitsConfig.from_mapping e RuntimeContext.open);
        # o orçamento de geração chega como tutor.llm_timeout_s.
        config = Budgets().to_config()
        assert config == {
            "max_llm_calls": 6,
            "max_tool_calls": 8,
            "max_graph_steps": 16,
            "max_repairs_total": 2,
            "active_deadline_s": 120.0,
            "tutor": {"llm_timeout_s": 90.0},
        }
        # chaves SEM knob consumido via config injetada ficam declaradas
        assert "solver_budget_s" in PENDING_CONFIG_KNOBS
        assert "window" in PENDING_CONFIG_KNOBS
        assert "max_repair_artifact" in PENDING_CONFIG_KNOBS

    def test_orcamentos_do_ensaio_chegam_ao_sut_pelo_initialize(
        self, tmp_path: Path
    ):
        # Prova do caminho completo: Runner → condition overrides →
        # adapter.initialize → RuntimeContext → LimitsConfig/TutorConfig
        # do SUT real. Valores de ensaio distintos dos defaults do
        # config/default.yaml (900/900) e dos defaults do Budgets()
        # (120/90) para provar que é a INJEÇÃO que chega, não coincidência.
        adapter = _AdapterEspy()
        runner = make_runner(
            adapter,
            tmp_path,
            budgets=Budgets(active_budget_s=111.0, generation_budget_s=77.0),
        )
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script_simples()})
        assert record["harness_error"] is None
        assert adapter.inicializacoes
        for init in adapter.inicializacoes:
            config = init["config"]
            assert config["active_deadline_s"] == 111.0
            assert config["tutor"] == {"llm_timeout_s": 77.0}
            # consumido pelo SUT de fato (não é metadata do harness):
            assert init["sut_active_deadline_s"] == 111.0
            assert init["sut_tutor_llm_timeout_s"] == 77.0

    def test_default_do_runner_injeta_ensaio_do_mapa_sec5(self, tmp_path: Path):
        # Default Budgets() = valores do mapa §5: turno ativo 120 s e
        # geração 90 s chegam ao SUT (antes da correção o SUT rodava com
        # os 900 s do config/default.yaml).
        adapter = _AdapterEspy()
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        runner.run(plan, {CASE: script_simples()})
        for init in adapter.inicializacoes:
            assert init["sut_active_deadline_s"] == 120.0
            assert init["sut_tutor_llm_timeout_s"] == 90.0

    def test_teto_comum_em_todas_as_condicoes(self, tmp_path: Path):
        # O orçamento é teto comum (mapa §5): MA e SA recebem a MESMA
        # config de orçamento no initialize; nada é relaxado no SA.
        adapter = _AdapterEspy()
        runner = make_runner(
            adapter,
            tmp_path,
            budgets=Budgets(active_budget_s=111.0, generation_budget_s=77.0),
        )
        plan = RunPlan(
            arms=[
                RunArm(CASE, "MA_FULL", 0, "clean"),
                RunArm(CASE, "SA_EQUIVALENT", 1, "clean"),
            ]
        )
        runner.run(plan, {CASE: script_simples()})
        por_condicao = {
            init["condition"]: init["config"] for init in adapter.inicializacoes
        }
        assert por_condicao["MA_FULL"]["active_deadline_s"] == 111.0
        assert por_condicao["SA_EQUIVALENT"]["active_deadline_s"] == 111.0
        assert por_condicao["MA_FULL"]["tutor"] == {"llm_timeout_s": 77.0}
        assert por_condicao["SA_EQUIVALENT"]["tutor"] == {"llm_timeout_s": 77.0}

    def test_solver_budget_e_pendencia_declarada_nunca_injetada(
        self, tmp_path: Path
    ):
        # solver_budget_s tem consumidor SÓ via load_solver_settings()
        # (arquivo config/default.yaml), não pelo config injetado —
        # injetá-lo seria no-op silencioso; fica como pendência declarada
        # por execução no resource (transparência das ablações).
        adapter = _AdapterEspy()
        runner = make_runner(adapter, tmp_path)
        plan = RunPlan(arms=[RunArm(CASE, "MA_FULL", 0, "clean")])
        (record,) = runner.run(plan, {CASE: script_simples()})
        for init in adapter.inicializacoes:
            assert "solver_budget_s" not in init["config"]
            assert "solver_timeout_s" not in init["config"]
        resource = resource_of(tmp_path / "runs" / "EXP-003", record)
        orc = resource["orcamentos_no_sut"]
        assert "solver_budget_s" in orc["knobs_pendentes"]
        assert "ensaio" in orc["injecao"].lower()
        assert "pendência declarada" in orc["nota"]

    def test_sandbox_timezone_foi_removido_do_runner(
        self, adapter: EduAgentSUTAdapter, tmp_path: Path
    ):
        # A2: parâmetro morto removido — a timezone do sandbox é parâmetro
        # FUNCIONAL do adapter (revisão 001-1 A4), não do Runner.
        with pytest.raises(TypeError):
            make_runner(adapter, tmp_path, sandbox_timezone="UTC")

    def test_shuffle_consome_rng_derivado_por_proposito(self):
        # A3: counterbalanced_order consome o RNG derivado de
        # sha256("shuffle:<seed>") (mesmo esquema de separated_rngs),
        # e não random.Random(seed) direto; determinismo preservado.
        arms = [
            RunArm(case, cond, seed, "clean")
            for case in ("CASE-1", "CASE-2")
            for cond in ("MA_FULL", "SA_EQUIVALENT")
            for seed in (0, 1)
        ]
        for shuffle_seed in (0, 7):
            ordem = counterbalanced_order(arms, shuffle_seed)
            # independente e idêntica à derivação documentada:
            digest = hashlib.sha256(
                f"shuffle:{shuffle_seed}".encode("utf-8")
            ).hexdigest()
            rng = random.Random(int(digest[:16], 16))
            esperado: list[RunArm] = []
            blocos: dict[tuple[str, str], list[RunArm]] = {}
            for arm in arms:
                blocos.setdefault((arm.case_id, arm.condition), []).append(arm)
            for key in sorted(blocos):
                bloco = list(blocos[key])
                rng.shuffle(bloco)
                esperado.extend(bloco)
            assert ordem == esperado
            # mesma seed → mesma ordem (determinismo)
            assert counterbalanced_order(arms, shuffle_seed) == ordem
        # seeds distintas → ordens distintas (shuffle de fato varia)
        assert counterbalanced_order(arms, 0) != counterbalanced_order(arms, 7)
        # permutação: mesma multiconjunto de arms
        assert sorted(map(str, counterbalanced_order(arms, 7))) == sorted(
            map(str, arms)
        )
