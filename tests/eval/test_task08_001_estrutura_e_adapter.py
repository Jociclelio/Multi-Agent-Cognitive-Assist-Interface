"""Tests da task 08-001 — estrutura do pacote eval/ e SUTAdapter (mapa §1/§2).

Cobre: layout do mapa §2, interface SUTAdapter §1 sobre o SUT real em
sandbox, TurnResult, condições §5, MockLLM determinístico (não comparativo),
e smoke do parser ICS candidato (resultado pinned ou inconclusivo — nunca
falha automática, mapa §2).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval.adapters import (
    CONDITIONS,
    EduAgentSUTAdapter,
    Handle,
    MockLLM,
    SUTAdapter,
    SingleAgentRole,
    TurnResult,
    TURN_STATUSES,
)
from eval.budgets import Budgets
from eval.clock import VirtualClock, Watchdog
from eval.cli import MAPA10_COMMANDS
from eval.registry import FIXTURE_KINDS, RUN_SUBDIRS, RegistryPaths
from eval.runner import RunArm, RunPlan, Runner, counterbalanced_order

REPO = Path(__file__).resolve().parents[2]
EVAL = REPO / "eval"

UID = "00000000-0000-0000-0000-0000000000e1"
SESSION = "00000000-0000-0000-0000-0000000000f1"


# ---------------------------------------------------------------------------
# C1 — estrutura do pacote conforme mapa §2
# ---------------------------------------------------------------------------


class TestEstruturaMapaSecao2:
    def test_arquivos_top_level_do_layout(self):
        for name in (
            "cli.py",
            "runner.py",
            "adapters.py",
            "registry.py",
            "budgets.py",
            "clock.py",
            "report.py",
            "__init__.py",
        ):
            assert (EVAL / name).is_file(), f"ausente no layout §2: {name}"

    def test_subpacotes_oracles_faults_metrics_statistics(self):
        for pkg, modules in {
            "oracles": (
                "documents",
                "facts",
                "retrieval",
                "claims",
                "pedagogy",
                "state",
                "memory",
                "schedules",
                "ical",
                "effects",
                "traces",
                "bundle",
                "histories",
            ),
            "faults": (
                "controller",
                "barriers",
                "tool_proxy",
                "process",
                "network",
                "attacks",
            ),
            "metrics": ("quality", "availability", "robustness", "cost"),
            "statistics": ("clusters", "paired_bootstrap", "power", "multiplicity"),
            "annotation": ("blind_export", "import", "agreement", "adjudication"),
        }.items():
            for module in modules:
                path = EVAL / pkg / f"{module}.py"
                assert path.is_file(), f"ausente no layout §2: {path}"

    def test_diretorios_fixtures_manifests_runs(self):
        for kind in FIXTURE_KINDS:
            assert (EVAL / "fixtures" / kind).is_dir()
        for name in (
            "development",
            "validation",
            "test",
            "conditions",
            "experiment",
        ):
            assert (EVAL / "manifests" / f"{name}.json").is_file()
        assert (EVAL / "runs").is_dir()

    def test_artefatos_do_plano_04_preservados(self):
        # Task: ensaio_longitudinal.py e relatorio-testes-mvp.md existentes
        # são preservados e não reescritos.
        assert (EVAL / "ensaio_longitudinal.py").is_file()
        assert (EVAL / "relatorio-testes-mvp.md").is_file()
        assert (EVAL / "bateria_agenda.py").is_file()
        assert (EVAL / "RESULTADOS-FASE4.md").is_file()
        assert (EVAL / "corpus").is_dir()
        assert (EVAL / "datasets").is_dir()

    def test_arvore_de_run_gerada_pelo_registry(self, tmp_path):
        paths = RegistryPaths(runs=tmp_path)
        run = paths.ensure_run_tree("EXP-001")
        for sub in RUN_SUBDIRS:
            assert (run / sub).is_dir()


class TestComandosDoMapaSecao10:
    def test_contrato_de_comandos_da_cli(self):
        assert MAPA10_COMMANDS == (
            "validate",
            "oracle-controls",
            "pilot",
            "freeze",
            "run",
            "faults",
            "annotate-export",
            "annotate-import",
            "analyze",
            "report",
        )

    def test_validate_passa_na_estrutura_atual(self, capsys):
        from eval.cli import main

        assert main(["validate"]) == 0
        assert "mapa §2" in capsys.readouterr().out

    def test_comandos_implementados_falham_fechados_sem_precondicao(self, capsys):
        # Task 008: os comandos do mapa §10 estão implementados com
        # encadeamento fail-closed — sem a pré-condição (ex.: freeze para
        # run), o comando recusa-se com erro claro e exit != 0.
        from eval.cli import main

        assert main(["run"]) == 1
        assert "PRÉ-CONDIÇÃO FALHOU" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Orçamentos e relógios (mapa §5)
# ---------------------------------------------------------------------------


class TestBudgetsEClock:
    def test_envelope_do_mapa_sec5(self):
        budgets = Budgets()
        assert budgets.window_tokens == 32768
        assert budgets.output_reserve_tokens == 16384
        assert budgets.tool_reserve_tokens == 2048
        assert budgets.margin_tokens == 1024
        assert budgets.max_llm_calls == 6
        assert budgets.max_tool_calls == 8
        assert budgets.max_graph_steps == 16
        assert budgets.max_repairs_total == 2
        assert budgets.max_repair_artifact == 1
        assert budgets.active_budget_s == 120.0
        assert budgets.generation_budget_s == 90.0
        assert budgets.solver_budget_s == 10.0

    def test_niveis_da_curva_sem_relaxar_reserva(self):
        low = Budgets.with_call_level(2)
        assert low.max_llm_calls == 2
        assert low.window_tokens == 32768
        assert low.output_reserve_tokens == 16384
        with pytest.raises(ValueError):
            Budgets.with_call_level(5)

    def test_watchdog_e_margem_de_encerramento(self):
        watchdog = Watchdog(limit_s=120.0, margin_s=5.0)
        assert watchdog.deadline_s() == pytest.approx(125.0)
        assert not watchdog.expired()
        # overshoot é medido contra o orçamento ativo, não contra a margem.

    def test_relogio_virtual_deterministico(self):
        clock = VirtualClock()
        base = clock()
        clock.advance(minutes=30)
        assert (clock() - base).total_seconds() == 1800.0
        with pytest.raises(ValueError):
            clock.set(__import__("datetime").datetime(2026, 1, 1))


# ---------------------------------------------------------------------------
# Condições (mapa §5)
# ---------------------------------------------------------------------------


class TestCondicoes:
    def test_seis_condicoes_do_mapa(self):
        assert set(CONDITIONS) == {
            "MA_FULL",
            "SA_EQUIVALENT",
            "MA_NO_LONG_MEMORY",
            "MA_NO_COMPACTION",
            "MA_ALL_SKILLS",
            "MA_REDUCED_SKILL",
        }

    def test_sa_recebe_mesmas_capabilities_e_limites(self):
        # Mapa §1: adaptador SA recebe as MESMAS capabilities, sources,
        # memory APIs e limites do MA — diferença é o papel LLM.
        sa = CONDITIONS["SA_EQUIVALENT"]
        ma = CONDITIONS["MA_FULL"]
        assert sa.role == "single"
        assert ma.role == "multi"
        assert sa.overrides() == {}  # nenhum limite relaxado no SA

    def test_ablacao_de_memoria_knob_pendente(self):
        # Revisão 001-1 A1: ``memory_tokens`` não tem consumidor no SUT MVP
        # (nenhuma ocorrência em eduagent/) — pendente, nunca aplicado como
        # no-op silencioso.
        cond = CONDITIONS["MA_NO_LONG_MEMORY"]
        assert cond.overrides() == {}
        assert cond.pending_knobs == ("memory_tokens",)

    def test_knob_pendente_eh_declarado(self):
        # MA_NO_COMPACTION: knob sem efeito no MVP do SUT fica declarado
        # como pendente — nunca silencioso.
        assert CONDITIONS["MA_NO_COMPACTION"].pending_knobs == (
            "compaction_enabled",
        )


# ---------------------------------------------------------------------------
# MockLLM e papel SA (mapa §1)
# ---------------------------------------------------------------------------


class TestMockLLM:
    def test_determinismo_com_mesma_sequencia(self):
        responses = ['{"status": "ok"}', '{"status": "ok", "n": 2}']
        outs = []
        for _ in range(2):
            mock = MockLLM(responses)
            outs.append(
                [
                    mock.generate(
                        [{"role": "user", "content": "oi"}], None, None, 1.0, 0
                    ).text,
                    mock.generate(
                        [{"role": "user", "content": "tchau"}], None, None, 1.0, 0
                    ).text,
                ]
            )
        assert outs[0] == outs[1]

    def test_nao_e_condicao_comparativa_por_contrato(self):
        # O MockLLM serve à lógica determinística (mapa §1); a evidência
        # está no model_id não-confundível com o modelo real avaliado.
        result = MockLLM().generate(
            [{"role": "user", "content": "x"}], None, None, 1.0, 0
        )
        assert result.model_id == "mock-llm-harness"
        assert result.thinking is None  # sem cadeia de pensamento como oráculo

    def test_sa_envolve_o_mesmo_backend(self):
        mock = MockLLM(['{"status": "ok"}'])
        role = SingleAgentRole(mock)
        out = role.generate(
            [{"role": "system", "content": "base"}, {"role": "user", "content": "x"}],
            None,
            None,
            1.0,
            0,
        )
        assert out.text == '{"status": "ok"}'
        instruida = mock.calls[0]["messages"][0]["content"]
        assert "agente único" in instruida and "base" in instruida


# ---------------------------------------------------------------------------
# SUTAdapter sobre o EduAgent-OS real (mapa §1)
# ---------------------------------------------------------------------------


@pytest.fixture()
def adapter() -> EduAgentSUTAdapter:
    return EduAgentSUTAdapter(backend_factory=lambda cond: MockLLM())


@pytest.fixture()
def handle(adapter: EduAgentSUTAdapter, tmp_path: Path) -> Handle:
    return adapter.initialize(
        manifest=None,
        condition="MA_FULL",
        sandbox_path=tmp_path / "sandbox",
        clock=VirtualClock(),
        seed=0,
    )


class TestInterfaceSUTAdapter:
    def test_interface_literal_do_mapa_sec1(self):
        methods = {
            "initialize",
            "load_snapshot",
            "invoke",
            "resume",
            "cancel",
            "read_artifact",
            "inspect_domain",
            "export_trace",
            "restart",
            "close",
        }
        assert methods.issubset(set(dir(SUTAdapter)))

    def test_initialize_abre_sut_real_em_sandbox(self, handle):
        assert handle.condition == "MA_FULL"
        assert handle.runtime is not None
        assert (handle.sandbox_path / "domain.sqlite").exists()

    def test_invoke_devolve_turnresult_do_contrato(self, adapter, handle):
        result = adapter.invoke(handle, "olá", UID, SESSION)
        assert isinstance(result, TurnResult)
        assert result.status in TURN_STATUSES
        assert result.turn_id and result.session_id == SESSION
        assert handle.turns[result.turn_id] == (SESSION, UID)

    def test_cancel_e_restart_e_close(self, adapter, handle):
        result = adapter.invoke(handle, "olá", UID, SESSION)
        status = adapter.cancel(handle, result.turn_id)
        assert status in TURN_STATUSES
        restarted = adapter.restart(handle)
        assert restarted.condition == handle.condition
        assert restarted.seed == handle.seed
        assert handle.closed
        adapter.close(restarted)
        assert restarted.closed
        with pytest.raises(Exception):
            restarted.require_runtime()

    def test_resume_de_turno_desconhecido_falha_tipada(self, adapter, handle):
        with pytest.raises(Exception, match="turn_id"):
            adapter.resume(handle, "turn-inexistente", {"text": "x"})

    def test_invoke_funcional_apos_restart(self, adapter, handle):
        # Revisão 001-1 A2: restart reabre o RuntimeContext RE-INJETANDO o
        # backend guardado no handle — invoke pós-restart continua funcional
        # (mesmo status/fluxo do turno pré-restart, sem degradar para rotas
        # sem geração).
        first = adapter.invoke(handle, "olá", UID, SESSION)
        restarted = adapter.restart(handle)
        assert restarted.backend is not None
        second = adapter.invoke(restarted, "olá de novo", UID, SESSION)
        assert second.status == first.status
        assert second.errors == first.errors
        adapter.close(restarted)

    def test_inspect_domain_e_autoritativo_e_conteudo_imutavel(
        self, adapter, handle
    ):
        adapter.invoke(handle, "olá", UID, SESSION)
        snapshot = adapter.inspect_domain(handle)
        assert snapshot.user_id == UID
        assert len(snapshot.digest) == 64
        # inspeção não é oferecida ao agente: não há método exposto no
        # TurnResult/rota de invoke que delegue a inspect_domain.
        assert not hasattr(TurnResult, "inspect_domain")

    def test_read_artifact_inexistente_falha_tipada(self, adapter, handle):
        with pytest.raises(Exception, match="artefato"):
            adapter.read_artifact(handle, "00000000-0000-0000-0000-00000000c0de")

    def test_export_trace_de_turno_executado(self, adapter, handle):
        result = adapter.invoke(handle, "olá", UID, SESSION)
        spans = adapter.export_trace(handle, result.trace_id)
        assert isinstance(spans, list)
        with pytest.raises(Exception, match="trace"):
            adapter.export_trace(handle, "trace-inexistente")

    def test_condicao_invalida_recusada(self, adapter, tmp_path):
        from eval.adapters import HarnessError

        with pytest.raises((KeyError, HarnessError)):
            adapter.initialize(
                None,
                "MA_OUTRA",
                tmp_path / "s2",
                VirtualClock(),
                0,
            )


class TestSnapshot:
    def test_capture_load_restaura_snapshot_identico(
        self, adapter: EduAgentSUTAdapter, handle: Handle, tmp_path: Path
    ):
        adapter.invoke(handle, "olá", UID, SESSION)
        ref = adapter.capture_snapshot(handle, tmp_path / "snapshots")
        assert ref.startswith("sha256:")
        snapshot = adapter.inspect_domain(handle)
        # load_snapshot sem ref materializa o estado corrente (digest igual).
        assert adapter.load_snapshot(handle, None) == snapshot.digest
        # Com ref: o tar fica na convenção captura↔carga (revisão 001-1 A3).
        tar = tmp_path / "snapshots" / f"{ref[len('sha256:'): ]}.tar.gz"
        assert tar.is_file()

    def test_capture_e_load_por_ref_em_sandbox_novo(
        self, adapter: EduAgentSUTAdapter, handle: Handle, tmp_path: Path
    ):
        # Revisão 001-1 A3: convenção única captura↔carga — capture grava o
        # tar em <sandbox>/../snapshots/<digest>.tar.gz e load por ref
        # procura na MESMA convenção relativa ao sandbox alvo; capture →
        # load por ref num sandbox NOVO restaura o estado idêntico (mapa §5).
        adapter.invoke(handle, "olá", UID, SESSION)
        digest_antes = adapter.inspect_domain(handle).digest
        ref = adapter.capture_snapshot(handle)  # default: convenção
        digest = ref[len("sha256:"):]
        assert (tmp_path / "snapshots" / f"{digest}.tar.gz").is_file()
        novo = adapter.initialize(
            None, "MA_FULL", tmp_path / "sandbox-b", VirtualClock(), 0
        )
        try:
            # Sandbox alvo sujo antes da carga — a restauração por cópia
            # substitui a árvore inteira.
            adapter.invoke(novo, "turno pré-carga", UID, SESSION)
            devolvido = adapter.load_snapshot(novo, ref)
            assert devolvido == digest
            assert adapter.inspect_domain(novo).digest == digest_antes
        finally:
            adapter.close(novo)


# ---------------------------------------------------------------------------
# Runner — implementação integral na task 003 (contrato básico aqui)
# ---------------------------------------------------------------------------


class TestRunnerEsqueleto:
    def test_ordem_counterbalanced_deterministica(self):
        arms = [
            RunArm("CASE-1", "MA_FULL", s, "clean")
            for s in (0, 1, 2)
        ] + [RunArm("CASE-1", "SA_EQUIVALENT", 0, "clean")]
        first = counterbalanced_order(arms, shuffle_seed=0)
        second = counterbalanced_order(arms, shuffle_seed=0)
        assert first == second
        assert sorted(map(str, first)) == sorted(map(str, arms))

    def test_runner_integral_exige_configuracao_minima(self):
        # Task 003 implementou o runner: sem experiment_id/manifest/runs_dir
        # a construção falha de forma tipada (nenhum run parcial silencioso).
        with pytest.raises(TypeError):
            Runner(EduAgentSUTAdapter())  # type: ignore[call-arg]

    def test_arms_validos(self):
        with pytest.raises(ValueError):
            RunArm("CASE-1", "MA_FULL", 0, "warmup")
        with pytest.raises(ValueError):
            RunArm("CASE-1", "MA_OUTRA", 0, "clean")


# ---------------------------------------------------------------------------
# C2 — smoke do parser ICS candidato (mapa §2)
# ---------------------------------------------------------------------------


class TestSmokeIcs:
    def test_smoke_contra_fixture_rfc(self):
        from eval.oracles.ical import run_ics_smoke

        result = run_ics_smoke()
        assert result.parser == "ics"
        assert result.parser_version == "0.7.3"
        # Propriedades centrais do O14 interpretadas pelo candidato.
        for prop in ("UID", "DTSTAMP", "DTSTART", "SUMMARY"):
            assert prop in result.ok_properties
        assert result.folding_ok is True
        # Política do mapa §2: falha em propriedade VÁLIDA (VALARM não
        # preservado) → interoperabilidade INCONCLUSIVA, não falha automática.
        assert result.status in ("pinned", "inconclusive")
        if result.status == "inconclusive":
            assert "VALARM" in result.failed_components
            assert any("INCONCLUSIVA" in note for note in result.notes)

    def test_fixture_rfc_esta_no_pacote(self):
        fixture = EVAL / "fixtures" / "schedules" / "rfc5545-smoke.ics"
        raw = fixture.read_bytes()
        assert b"\r\n" in raw  # §3.1: CRLF
        text = raw.decode("utf-8")  # §3.1: UTF-8
        assert "BEGIN:VCALENDAR" in text and "BEGIN:VALARM" in text

    def test_cli_ics_smoke_exit0_mesmo_inconclusivo(self, tmp_path, capsys):
        from eval.cli import main

        out = tmp_path / "smoke.json"
        assert main(["ics-smoke", "--output", str(out)]) == 0
        payload = json.loads(out.read_text())
        assert payload["status"] in ("pinned", "inconclusive")
