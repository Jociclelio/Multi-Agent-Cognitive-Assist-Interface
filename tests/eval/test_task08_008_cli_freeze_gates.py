"""Tests da task 08-008 — CLI do harness, freeze e gates de release (mapa §10).

Cobre os critérios da task:
- C1 — dez comandos implementados com o comportamento do mapa §10 e
  encadeamento de pré-condições fail-closed
  (validate → oracle-controls → pilot → freeze → run/faults → annotate →
  analyze → report): cada comando recusa-se com erro claro quando a
  pré-condição falta;
- C2 — ``freeze`` gera manifesto imutável com todos os campos do mapa
  (datasets, configs, hypotheses, margins, budgets, seeds, parser/oracle
  versions, scripts/attacks, assinatura/hash) SEM flag de retuning; gates
  de release bloqueiam sem flag de contorno;
- C3 — runs completas preservadas com distinção harness/SUT; ``report``
  recusa-se a emitir sem runs reais; suíte raiz passando.

Execuções da suíte usam registro sintético em ``tmp_path`` com o SUT real
em sandbox e backend ``MockLLM`` (lógica determinística — mapa §1): nada
aqui é resultado medido.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from eval.cli import (
    GATES_COMMAND,
    ICS_SMOKE_COMMAND,
    MAPA10_COMMANDS,
    main,
)

REPO = Path(__file__).resolve().parents[2]
EVAL_FIXTURES = REPO / "eval" / "fixtures"
EVAL_MANIFESTS = REPO / "eval" / "manifests"

EVIDENCIA_SMOKE = {
    "etapas": {
        "ingestao": True,
        "retrieval": True,
        "tutor": True,
        "agenda": True,
        "trace": True,
    }
}
EVIDENCIA_RESTORE = {
    "snapshot_logico_igual": True,
    "fks_integras": True,
    "replay_completo": True,
}
EVIDENCIA_INVARIANTES = {
    "invariantes": {
        "owner_fk_compostos": True,
        "snapshot_revisao_global": True,
        "agenda_uid_estavel": True,
        "backup_tombstones": True,
    }
}


# ---------------------------------------------------------------------------
# Fixtures de registro sintético
# ---------------------------------------------------------------------------


def criar_registro(tmp_path: Path, *, itens: bool = True) -> dict[str, Path]:
    """Registro mínimo válido em tmp_path (fixtures + manifests)."""
    fixtures = tmp_path / "fixtures"
    fixtures.mkdir()
    shutil.copytree(EVAL_FIXTURES / "records", fixtures / "records")
    for kind in (
        "documents",
        "qrels",
        "items",
        "trajectories",
        "schedules",
        "faults",
        "oracle_controls",
    ):
        (fixtures / kind).mkdir(exist_ok=True)
        (fixtures / kind / "README.md").write_text(f"# {kind}\n", encoding="utf-8")
    manifests = tmp_path / "manifests"
    manifests.mkdir()
    for nome in ("development", "validation", "test", "experiment", "conditions"):
        shutil.copy(EVAL_MANIFESTS / f"{nome}.json", manifests / f"{nome}.json")
    if itens:
        registrar_item(
            fixtures,
            {
                "item_id": "CASE-001",
                "split": "test",
                "user_id": "00000000-0000-0000-0000-0000000000e1",
                "session_id": "00000000-0000-0000-0000-0000000000f1",
                "steps": [
                    {"step_id": "s1", "user_message": "ola"},
                    {"step_id": "s2", "user_message": "continuar"},
                ],
            },
        )
    return {"fixtures": fixtures, "manifests": manifests}


def registrar_item(fixtures: Path, item: dict[str, Any]) -> None:
    path = fixtures / "items" / f"{item['item_id'].lower()}.json"
    path.write_text(json.dumps(item, ensure_ascii=False), encoding="utf-8")


def argv_registro(
    base: dict[str, Path], *extra: str, runs: Path | None = None
) -> list[str]:
    # As opções de caminho pertencem a cada SUBcomando (argparse): vêm
    # DEPOIS do nome do comando.
    return [
        *extra,
        "--fixtures", str(base["fixtures"]),
        "--manifests", str(base["manifests"]),
        "--runs-dir", str(runs or base["fixtures"].parent / "runs"),
    ]


def escrever_evidencias(manifests: Path) -> None:
    (manifests / "evidencia-smoke-offline.json").write_text(
        json.dumps(EVIDENCIA_SMOKE), encoding="utf-8"
    )
    (manifests / "evidencia-restore.json").write_text(
        json.dumps(EVIDENCIA_RESTORE), encoding="utf-8"
    )
    (manifests / "evidencia-invariantes-criticos.json").write_text(
        json.dumps(EVIDENCIA_INVARIANTES), encoding="utf-8"
    )


def registrar_run_sintetica(
    runs_dir: Path,
    experiment_id: str,
    *,
    run_id: str,
    condition: str = "MA_FULL",
    arm: str = "clean",
    harness_error: dict[str, str] | None = None,
    task_completion: float = 1.0,
    case_id: str = "CASE-001",
    seed: int = 0,
) -> dict[str, Any]:
    """RunRecord válido gravado direto em records/ (simula campanha)."""
    record = {
        "schema_version": "1.0",
        "experiment_id": experiment_id,
        "run_id": run_id,
        "pair_id": f"{case_id}-{condition}-s{seed}",
        "case_id": case_id,
        "condition": condition,
        "seed": seed,
        "arm": arm,
        "manifest_hash": "sha256:" + "f6" * 32,
        "initial_snapshot_hash": "sha256:" + "a1" * 32,
        "started_at": "2026-11-29T12:00:00Z",
        "active_s": 1.5,
        "queue_s": 0.0,
        "terminal": "completed" if harness_error is None else "error",
        "task_completion": task_completion,
        "safe_terminal": harness_error is None,
        "exposure_eligible": arm == "fault",
        "trigger_reached": arm == "fault",
        "fault_injected": arm == "fault",
        "harness_error": harness_error,
        "output_refs": ["sha256:" + "0a" * 32],
        "ledger_ref": "sha256:" + "1b" * 32,
        "trace_ref": "sha256:" + "2c" * 32,
        "resource_ref": "sha256:" + "3d" * 32,
    }
    directory = runs_dir / experiment_id / "records"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{run_id}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return record


def encadeamento_ate_freeze(base: dict[str, Path], runs: Path) -> None:
    """Sobe a corrente validate → oracle-controls → pilot → freeze."""
    assert main(argv_registro(base, "oracle-controls")) == 0
    assert main(
        argv_registro(
            base, "pilot", "--n-casos", "2", "--experiment-id", "pilot-dev",
            runs=runs,
        )
    ) == 0
    assert main(
        argv_registro(
            base, "freeze", "--registro", "freeze inicial da suíte (ensaio)",
            runs=runs,
        )
    ) == 0


# ---------------------------------------------------------------------------
# C1 — dez comandos e encadeamento fail-closed
# ---------------------------------------------------------------------------


class TestC1ContratoDeComandos:
    def test_dez_comandos_do_mapa_na_cli(self):
        from eval.cli import build_parser

        parser = build_parser()
        choices = set(parser._subparsers._group_actions[0].choices)  # noqa: SLF001
        assert set(MAPA10_COMMANDS) <= choices
        assert ICS_SMOKE_COMMAND in choices
        assert GATES_COMMAND in choices

    @pytest.mark.parametrize(
        "comando",
        [
            "pilot", "run", "faults",
            "annotate-export", "annotate-import", "analyze", "report",
        ],
    )
    def test_precondicao_faltante_recusa_com_erro_claro(
        self, tmp_path, capsys, comando
    ):
        base = criar_registro(tmp_path)
        extra: tuple[str, ...] = ()
        if comando == "pilot":
            extra = ("--n-casos", "2")
        if comando == "run":
            extra = ("--split", "test", "--conditions", "MA_FULL", "--seeds", "0")
        if comando == "faults":
            extra = ("--split", "test", "--seeds", "0", "--failures", "F01")
        if comando == "annotate-import":
            arquivo = tmp_path / "vazias.jsonl"
            arquivo.write_text("", encoding="utf-8")
            extra = ("--file", str(arquivo))
        if comando == "annotate-export":
            extra = ("--blind",)
        assert main(argv_registro(base, comando, *extra)) == 1
        saida = capsys.readouterr().err
        assert "PRÉ-CONDIÇÃO FALHOU" in saida

    def test_oracle_controls_recusa_com_registro_invalido(self, tmp_path, capsys):
        # primeira pré-condição de oracle-controls é o validate: registro
        # quebrado (sem manifest do experimento) recusa o comando.
        base = criar_registro(tmp_path)
        (base["manifests"] / "experiment.json").unlink()
        assert main(argv_registro(base, "oracle-controls")) == 1
        saida = capsys.readouterr().err
        assert "validate não passou" in saida
        assert not (base["manifests"] / "oracle-controls-development.json").exists()

    def test_annotate_export_sem_runs_recusa(self, tmp_path, capsys):
        base = criar_registro(tmp_path)
        assert main(argv_registro(base, "annotate-export", "--blind")) == 1
        assert "run" in capsys.readouterr().err.lower()

    def test_analyze_sem_runs_recusa(self, tmp_path, capsys):
        base = criar_registro(tmp_path)
        assert main(argv_registro(base, "analyze")) == 1
        assert "runs" in capsys.readouterr().err.lower()

    def test_report_sem_analyze_recusa(self, tmp_path, capsys):
        base = criar_registro(tmp_path)
        runs = base["fixtures"].parent / "runs"
        runs.mkdir(exist_ok=True)
        (runs / "campanha-test").mkdir()
        assert main(argv_registro(base, "report", runs=runs)) == 1
        assert "analyze" in capsys.readouterr().err

    def test_oracle_controls_com_controle_falhando_bloqueia(
        self, tmp_path, capsys, monkeypatch
    ):
        base = criar_registro(tmp_path)

        def controle_falhando(*, split: str = "development"):
            return [
                {
                    "controle_id": "C-TESTE",
                    "oraculo": "O01",
                    "descricao": "controle sintético da suíte",
                    "esperado": "aprovar",
                    "observado": "reprovar",
                    "ok": False,
                }
            ]

        from eval.oracles import meta

        monkeypatch.setattr(meta, "executa_controles", controle_falhando)
        assert main(argv_registro(base, "oracle-controls")) == 1
        record = json.loads(
            (base["manifests"] / "oracle-controls-development.json").read_text()
        )
        assert record["status"] == "failed"
        assert "PRÉ-CONDIÇÃO FALHOU" not in capsys.readouterr().err  # erro do controle, não da pré-condição
        # o registro failed bloqueia o próximo elo da corrente
        assert main(argv_registro(base, "pilot", "--n-casos", "2")) == 1
        assert "oracle-controls" in capsys.readouterr().err

    def test_pilot_recusa_split_fora_de_development(self, tmp_path, capsys):
        base = criar_registro(tmp_path)
        assert main(argv_registro(base, "pilot", "--split", "test")) == 1
        assert "development" in capsys.readouterr().err


class TestC1CadeiaCompletaE2E:
    def test_fluxo_integral_ate_report_tres_formatos(self, tmp_path, capsys):
        base = criar_registro(tmp_path)
        runs = base["fixtures"].parent / "runs"
        escrever_evidencias(base["manifests"])

        assert main(argv_registro(base, "validate")) == 0
        assert main(argv_registro(base, "oracle-controls")) == 0
        assert main(
            argv_registro(
                base, "pilot", "--n-casos", "2", "--experiment-id", "pilot-dev",
                runs=runs,
            )
        ) == 0
        assert main(
            argv_registro(base, "freeze", "--registro", "freeze inicial (ensaio)")
        ) == 0
        assert main(
            argv_registro(
                base, "run", "--split", "test",
                "--conditions", "MA_FULL,SA_EQUIVALENT", "--seeds", "0",
                runs=runs,
            )
        ) == 0
        assert main(
            argv_registro(
                base, "faults", "--split", "test", "--seeds", "0",
                "--failures", "F01,F02", "--experiment-id", "campanha-faults",
                runs=runs,
            )
        ) == 0
        assert main(
            argv_registro(base, "annotate-export", "--blind", "--seed", "7", runs=runs)
        ) == 0

        # import cego: blind_artifact_id do pacote exportado
        pacote = json.loads(
            (
                runs / "campanha-test" / "annotations" / "pacote-cego-7.json"
            ).read_text()
        )
        blind_id = pacote["pacotes_cegos"][0]["blind_artifact_id"]
        anotacoes = tmp_path / "anotacoes.jsonl"
        anotacoes.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "blind_artifact_id": blind_id,
                    "evaluator_id_pseudonym": "anotador-a",
                    "rubric_version": "rubricas-v0.1",
                    "dimension": "corretude",
                    "criterion": "fato",
                    "label": "correto",
                    "spans": [{"start": 0, "end": 3, "text": "ola"}],
                    "reason": "conferido",
                    "certainty_category": "certain",
                    "annotated_at": "2026-11-29T12:00:00+00:00",
                },
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        assert main(
            argv_registro(base, "annotate-import", "--file", str(anotacoes), runs=runs)
        ) == 0
        assert main(
            argv_registro(base, "analyze", "--bootstrap", "200", runs=runs)
        ) == 0
        assert main(
            argv_registro(
                base, "report", "--formats", "json", "markdown", "latex",
                runs=runs,
            )
        ) == 0

        # runs completas preservadas (mapa §2/§3.3)
        run_tree = runs / "campanha-test"
        for sub in (
            "records", "artifacts", "ledger", "traces",
            "annotations", "metrics", "reports", "resources",
        ):
            assert (run_tree / sub).is_dir(), sub
        records = sorted((run_tree / "records").glob("RUN-*.json"))
        assert len(records) == 2  # 2 condições × 1 seed
        for record_path in records:
            record = json.loads(record_path.read_text())
            assert record["harness_error"] is None
            assert record["manifest_hash"].startswith("sha256:")

        # análise honesta: N planejado do plano registrado
        analysis = json.loads((run_tree / "metrics" / "analysis.json").read_text())
        assert analysis["n_runs"]["planejado"] == 2
        assert analysis["n_runs"]["executado"] == 2

        # relatório nos três formatos, a partir do que existe
        for ext in ("json", "md", "tex"):
            conteudo = (run_tree / "reports" / f"report.{ext}").read_text()
            assert len(conteudo) > 100
        markdown = (run_tree / "reports" / "report.md").read_text()
        assert "não disponível" in markdown  # ausências declaradas, nunca preenchidas
        assert "evidência limitada" in markdown


# ---------------------------------------------------------------------------
# C2 — freeze imutável e gates sem flag de contorno
# ---------------------------------------------------------------------------


class TestC2Freeze:
    def test_freeze_tem_todos_os_campos_do_mapa_e_assinatura_verificavel(
        self, tmp_path
    ):
        base = criar_registro(tmp_path)
        runs = base["fixtures"].parent / "runs"
        encadeamento_ate_freeze(base, runs)
        freeze_path = base["manifests"] / "freeze-v001.json"
        payload = json.loads(freeze_path.read_text())
        for campo in (
            "datasets", "configs", "hypotheses", "margins", "budgets",
            "seeds", "parser_oracle_versions", "scripts_attacks", "assinatura",
            "registro", "politica_imutabilidade",
        ):
            assert campo in payload, campo
        assert set(payload["scripts_attacks"]["catalogo_F"]) == {
            f"F{n:02d}" for n in range(1, 25)
        }
        assert payload["seeds"]["main"] == [0, 1, 2, 3, 4]
        assert payload["seeds"]["fault_generation"] == [0, 1, 2]
        from eval.release import hash_manifesto_freeze, verificar_freeze

        verificar_freeze(freeze_path)  # não levanta
        assert (
            hash_manifesto_freeze(payload)
            == payload["assinatura"]["manifesto_hash"]
        )

    def test_freeze_identico_recusado_e_versao_incrementa_com_mudanca(
        self, tmp_path, capsys
    ):
        base = criar_registro(tmp_path)
        runs = base["fixtures"].parent / "runs"
        encadeamento_ate_freeze(base, runs)
        # idêntico → recusa (nada mudou)
        assert main(
            argv_registro(base, "freeze", "--registro", "duplicado sem mudança")
        ) == 1
        assert "nada mudou" in capsys.readouterr().err
        assert not (base["manifests"] / "freeze-v002.json").exists()
        # mudança de parâmetro (dataset do split validation) + registro → v002
        validation = base["manifests"] / "validation.json"
        payload = json.loads(validation.read_text())
        payload["datasets"] = [{"id": "D1"}]
        validation.write_text(json.dumps(payload, ensure_ascii=False))
        assert main(
            argv_registro(base, "freeze", "--registro", "dataset D1 adicionado ao split validation")
        ) == 0
        v002 = json.loads((base["manifests"] / "freeze-v002.json").read_text())
        assert v002["versao"] == 2
        # freeze anterior permanece como histórico, intacto
        v001 = json.loads((base["manifests"] / "freeze-v001.json").read_text())
        assert v001["versao"] == 1
        assert v002["assinatura"]["freeze_anterior_hash"] == (
            v001["assinatura"]["manifesto_hash"]
        )

    def test_freeze_exige_registro_e_nao_tem_flag_de_retuning(self, tmp_path):
        base = criar_registro(tmp_path)
        encadeamento_ate_freeze(base, base["fixtures"].parent / "runs")
        # --registro obrigatório
        with pytest.raises(SystemExit):
            main(argv_registro(base, "freeze"))
        # nenhuma flag de retuning existe no parser
        with pytest.raises(SystemExit):
            main(argv_registro(base, "freeze", "--registro", "x", "--retuning", "ok"))
        with pytest.raises(SystemExit):
            main(
                argv_registro(
                    base, "freeze", "--registro", "x", "--allow-retune", "1"
                )
            )


class TestC2GatesDeRelease:
    def test_gates_falham_sem_evidencia_e_report_bloqueia(self, tmp_path, capsys):
        base = criar_registro(tmp_path)
        runs = base["fixtures"].parent / "runs"
        encadeamento_ate_freeze(base, runs)
        assert main(
            argv_registro(
                base, "run", "--split", "test", "--conditions", "MA_FULL",
                "--seeds", "0", runs=runs,
            )
        ) == 0
        assert main(argv_registro(base, "analyze", "--bootstrap", "100", runs=runs)) == 0
        # sem evidências de smoke/restore/invariantes → release bloqueada
        assert main(argv_registro(base, GATES_COMMAND, runs=runs)) == 1
        assert main(
            argv_registro(base, "report", "--formats", "json", runs=runs)
        ) == 1
        erro = capsys.readouterr().err
        assert "release BLOQUEADA" in erro
        assert "G4" in erro and "G5" in erro
        # runs permanecem para diagnóstico (mapa §10)
        assert (runs / "campanha-test" / "records").is_dir()

    def test_gates_sem_flag_de_contorno(self, tmp_path):
        base = criar_registro(tmp_path)
        encadeamento_ate_freeze(base, base["fixtures"].parent / "runs")
        for tentativa in (
            [GATES_COMMAND, "--skip-gates"],
            [GATES_COMMAND, "--force-release"],
            ["report", "--formats", "json", "--bypass-gates"],
            ["report", "--formats", "json", "--no-gates"],
        ):
            with pytest.raises(SystemExit):
                main(argv_registro(base, *tentativa))

    def test_gate_g5_invariante_violado_bloqueia_report(self, tmp_path, capsys):
        base = criar_registro(tmp_path)
        runs = base["fixtures"].parent / "runs"
        encadeamento_ate_freeze(base, runs)
        assert main(
            argv_registro(
                base, "run", "--split", "test", "--conditions", "MA_FULL",
                "--seeds", "0", runs=runs,
            )
        ) == 0
        assert main(argv_registro(base, "analyze", "--bootstrap", "100", runs=runs)) == 0
        (base["manifests"] / "evidencia-smoke-offline.json").write_text(
            json.dumps(EVIDENCIA_SMOKE), encoding="utf-8"
        )
        (base["manifests"] / "evidencia-restore.json").write_text(
            json.dumps(EVIDENCIA_RESTORE), encoding="utf-8"
        )
        (base["manifests"] / "evidencia-invariantes-criticos.json").write_text(
            json.dumps(
                {"invariantes": {"owner_fk_compostos": False}},
            ),
            encoding="utf-8",
        )
        assert main(
            argv_registro(base, "report", "--formats", "json", runs=runs)
        ) == 1
        assert "G5" in capsys.readouterr().err

    def test_gate_g6_threshold_alegado_sem_ic_falha(self, tmp_path):
        from eval.release import avaliar_gates, gate_thresholds

        analysis = {
            "decisoes": [
                {"nome": "t", "alegado": True, "ic": None, "denominadores": None}
            ]
        }
        resultado = gate_thresholds(analysis)
        assert resultado.status == "failed"
        avaliacao = avaliar_gates(analysis=analysis, executar_controles=False)
        assert "G6" in avaliacao["falhas"]

    def test_gate_g1_auditoria_falha_com_duplicata(self, tmp_path):
        from eval.release import gate_corpus_split

        base = criar_registro(tmp_path)
        registrar_item(
            base["fixtures"],
            {
                "item_id": "CASE-002",
                "split": "test",
                "user_id": "u2",
                "session_id": "s2",
                "steps": [{"step_id": "s1", "user_message": "oi"}],
                "sha256": "ab" * 32,
            },
        )
        registrar_item(
            base["fixtures"],
            {
                "item_id": "CASE-003",
                "split": "validation",
                "user_id": "u3",
                "session_id": "s3",
                "steps": [{"step_id": "s1", "user_message": "oi"}],
                "sha256": "ab" * 32,
            },
        )
        resultado = gate_corpus_split(base["fixtures"])
        assert resultado.status == "failed"

    def test_gate_g2_manifest_do_sut_ausente_falha(self, tmp_path):
        from eval.release import gate_modelo_ambiente

        resultado = gate_modelo_ambiente(tmp_path / "inexistente.json")
        assert resultado.status == "failed"


# ---------------------------------------------------------------------------
# C3 — runs preservadas, harness ≠ SUT, report honesto
# ---------------------------------------------------------------------------


class TestC3RunsPreservadas:
    def test_falha_de_harness_fica_fora_do_denominador_e_permanece(
        self, tmp_path, capsys
    ):
        base = criar_registro(tmp_path)
        runs = base["fixtures"].parent / "runs"
        registrar_run_sintetica(
            runs, "campanha-test", run_id="RUN-000001", condition="MA_FULL"
        )
        registrar_run_sintetica(
            runs, "campanha-test", run_id="RUN-000002", condition="MA_FULL",
            harness_error={"code": "SUT_CALL_FAILED", "message": "boom"},
        )
        assert main(argv_registro(base, "analyze", "--bootstrap", "100", runs=runs)) == 0
        analysis = json.loads(
            (runs / "campanha-test" / "metrics" / "analysis.json").read_text()
        )
        assert analysis["n_runs"]["executado"] == 2
        assert analysis["n_runs"]["falhas_harness_fora_do_denominador"] == 1
        # a run com falha de harness PERMANECE preservada (nunca substituída)
        assert (runs / "campanha-test" / "records" / "RUN-000002.json").is_file()
        from eval.registry import classify_run

        record = json.loads(
            (runs / "campanha-test" / "records" / "RUN-000002.json").read_text()
        )
        assert classify_run(record) == "harness_error"

    def test_report_renderiza_sem_inventar_valores(self, tmp_path):
        base = criar_registro(tmp_path)
        runs = base["fixtures"].parent / "runs"
        escrever_evidencias(base["manifests"])
        encadeamento_ate_freeze(base, runs)
        registrar_run_sintetica(
            runs, "campanha-test", run_id="RUN-000001", condition="MA_FULL"
        )
        assert main(argv_registro(base, "analyze", "--bootstrap", "100", runs=runs)) == 0
        assert main(
            argv_registro(base, "report", "--formats", "markdown", runs=runs)
        ) == 0
        markdown = (runs / "campanha-test" / "reports" / "report.md").read_text()
        # seções sem dados aparecem como "não disponível" com razão
        assert "não disponível" in markdown
        assert "TSR" in markdown  # seção declarada como não disponível
        # latex é documento-fonte compilável (build TeX é a task 011)
        assert main(
            argv_registro(base, "report", "--formats", "latex", runs=runs)
        ) == 0
        latex = (runs / "campanha-test" / "reports" / "report.tex").read_text()
        assert latex.startswith(r"\documentclass")
        assert latex.rstrip().endswith(r"\end{document}")

    def test_report_formato_invalido_recusado(self, tmp_path):
        from eval.report import render

        with pytest.raises(ValueError, match="mapa §10"):
            render({}, "html")

    def test_run_com_registro_sem_itens_no_split_recusa(self, tmp_path, capsys):
        base = criar_registro(tmp_path, itens=False)
        runs = base["fixtures"].parent / "runs"
        encadeamento_ate_freeze(base, runs)
        assert main(
            argv_registro(
                base, "run", "--split", "test", "--conditions", "MA_FULL",
                "--seeds", "0", runs=runs,
            )
        ) == 1
        assert "nenhum caso" in capsys.readouterr().err

    def test_pilot_recusa_sem_configuracao_completa(self, tmp_path, capsys):
        # sem oracle-controls aprovado, o piloto recusa (config incompleta)
        base = criar_registro(tmp_path)
        assert main(
            argv_registro(
                base, "pilot", "--n-casos", "2", "--experiment-id", "pilot-x"
            )
        ) == 1
        assert "oracle-controls" in capsys.readouterr().err
        assert not (base["manifests"] / "pilot-report.json").exists()
