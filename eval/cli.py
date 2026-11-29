"""CLI do harness (mapa §10) — implementação completa (task 008).

Comandos do mapa §10, com encadeamento de pré-condições fail-closed:

    validate → oracle-controls → pilot → freeze → run/faults
             → annotate-export/import → analyze → report

    python -m eval.cli validate --registry fixtures --manifest manifests/experiment.json
    python -m eval.cli oracle-controls --split development
    python -m eval.cli pilot --split development
    python -m eval.cli freeze --validation manifests/validation.json --registro "..."
    python -m eval.cli run --split test --conditions all --seeds 0 1 2 3 4
    python -m eval.cli faults --split test --seeds 0 1 2
    python -m eval.cli annotate-export --blind
    python -m eval.cli annotate-import --file annotations.jsonl
    python -m eval.cli analyze --cluster paired --bootstrap 10000
    python -m eval.cli report --formats json markdown latex

Regras do mapa §10 implementadas:

- ``freeze`` produz manifesto IMUTÁVEL em ``eval/manifests/`` (datasets,
  configs, hypotheses, margins, budgets, seeds, parser/oracle versions,
  scripts/attacks e assinatura/hash) SEM flag de retuning — alterar
  parâmetros exige novo freeze explícito com registro (o anterior
  permanece como histórico; versão incrementada) — ver ``eval/release.py``;
- gates de release bloqueiam sem flag de contorno: corpus/split
  autorizado (audit passed), modelo/ambiente admitidos, oráculos/
  controles passam, smoke offline e restore, nenhum invariante crítico
  publicado violado, thresholds com IC/denominadores. Falha crítica
  aborta a release (``report`` recusa-se a emitir), mas TODAS as runs
  permanecem para diagnóstico;
- ``run``/``faults`` preservam runs completas em
  ``runs/<experiment_id>/{records,artifacts,ledger,traces,annotations,
  metrics,reports}`` (falha de harness ≠ falha SUT; sem substituição
  silenciosa; plano de repetição técnica pré-definido no RunPlan);
- ``report`` só emite relatório a partir de runs + análise EXISTENTES —
  nunca preenche resultados antes da execução;
- ``pilot`` roda end-to-end com MockLLM/dados sintéticos e recusa-se a
  rodar sem configuração completa; a task 009 executou o piloto com
  MockLLM (modelo real indisponível no ambiente — impedimento registrado)
  e wall time/calls ficam NÃO representativos para orçamento até a
  reexecução com o backend de campanha real.

Backend de execução nesta task: ``MockLLM`` (lógica determinística do
harness — NÃO é condição comparativa de qualidade real, mapa §1). O
acoplamento do backend de campanha (modelo real) é das tasks 009/010.
Thresholds do mapa são propostos, não resultados.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from eval.registry import (
    DEFAULT_FIXTURES_DIR,
    DEFAULT_MANIFESTS_DIR,
    DEFAULT_RUNS_DIR,
    FIXTURE_KINDS,
    RegistryPaths,
)
from eval.release import (
    avaliar_gates,
    carregar_analysis,
    controles_aprovados,
    gerar_freeze,
    latest_freeze,
    pilot_aprovado,
    registro_controles_path,
    registro_pilot_path,
    salvar_json,
    verificar_freeze,
)

#: Comandos do mapa §10 (contrato de superfície da CLI).
MAPA10_COMMANDS: tuple[str, ...] = (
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

#: Comando adicional do harness para o smoke do §2 (parser ICS candidato).
ICS_SMOKE_COMMAND = "ics-smoke"

#: Comando de apoio (avalia e imprime os gates de release; a aplicação
#: bloqueante vive nos comandos run/faults/report — sem flag de contorno).
GATES_COMMAND = "release-gates"

SPLITS: tuple[str, ...] = ("development", "validation", "test")


class PreconditionError(RuntimeError):
    """Pré-condição do encadeamento fail-closed não satisfeita (mapa §10)."""


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m eval.cli",
        description=(
            "Harness de testagem do EduAgent-OS (mapa etapa 8 §10). "
            "Encadeamento fail-closed: validate → oracle-controls → pilot → "
            "freeze → run/faults → annotate → analyze → report. Thresholds "
            "do mapa são propostos, não resultados."
        ),
    )
    sub = parser.add_subparsers(dest="command")

    def _paths(p: argparse.ArgumentParser) -> None:
        p.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES_DIR)
        p.add_argument("--manifests", type=Path, default=DEFAULT_MANIFESTS_DIR)
        p.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS_DIR)
        p.add_argument(
            "--sut-manifest",
            type=Path,
            default=None,
            help="caminho do manifest.json do SUT (gate G2; leitura apenas)",
        )

    p_validate = sub.add_parser(
        "validate",
        help="valida registro (fixtures), manifests e schemas estritos",
    )
    _paths(p_validate)
    p_validate.add_argument(
        "--manifest", type=Path, default=DEFAULT_MANIFESTS_DIR / "experiment.json"
    )

    p_smoke = sub.add_parser(
        ICS_SMOKE_COMMAND,
        help=(
            "smoke de conformidade RFC 5545 do parser ICS candidato "
            "(mapa §2; resultado inconclusivo é registrado, não falha)"
        ),
    )
    p_smoke.add_argument("--fixture", type=Path, default=None)
    p_smoke.add_argument(
        "--output", type=Path, default=None,
        help="grava o resultado JSON do smoke neste caminho",
    )

    p_controles = sub.add_parser(
        "oracle-controls",
        help="executa os controles do avaliador (mapa §8; split development)",
    )
    _paths(p_controles)
    p_controles.add_argument(
        "--split", choices=("development",), default="development",
        help="controles rodam SOMENTE em development (mapa §8)",
    )

    p_pilot = sub.add_parser(
        "pilot",
        help="piloto de 20 casos sintéticos em development (mapa §10/§12.1)",
    )
    _paths(p_pilot)
    p_pilot.add_argument(
        "--split", default="development",
        help="piloto roda SOMENTE em development (recusa caso contrário)",
    )
    p_pilot.add_argument("--n-casos", type=int, default=20)
    p_pilot.add_argument("--experiment-id", default="pilot-development")

    p_freeze = sub.add_parser(
        "freeze",
        help="gera manifesto IMUTÁVEL do harness (sem flag de retuning)",
    )
    _paths(p_freeze)
    p_freeze.add_argument(
        "--validation", type=Path,
        default=DEFAULT_MANIFESTS_DIR / "validation.json",
        help="manifesto do split validation referenciado pelo freeze",
    )
    p_freeze.add_argument(
        "--registro",
        required=True,
        help="registro obrigatório do freeze (o que mudou e por quê)",
    )

    p_run = sub.add_parser(
        "run",
        help="executa o plano principal preservando runs completas",
    )
    _paths(p_run)
    p_run.add_argument("--split", choices=SPLITS, default="test")
    p_run.add_argument(
        "--conditions", default="all",
        help="'all' ou nomes separados por vírgula (mapa §5)",
    )
    p_run.add_argument(
        "--seeds", type=int, nargs="+", default=(0, 1, 2, 3, 4)
    )
    p_run.add_argument("--experiment-id", default="campanha-test")

    p_faults = sub.add_parser(
        "faults",
        help="executa o plano de falhas F01–F24 preservando runs completas",
    )
    _paths(p_faults)
    p_faults.add_argument("--split", choices=SPLITS, default="test")
    p_faults.add_argument("--seeds", type=int, nargs="+", default=(0, 1, 2))
    p_faults.add_argument(
        "--failures", default="all",
        help="'all' (F01–F24) ou IDs separados por vírgula (mapa §7)",
    )
    p_faults.add_argument("--experiment-id", default="campanha-faults")

    p_export = sub.add_parser(
        "annotate-export",
        help="exporta pacotes cegos para anotação humana (mapa §9)",
    )
    _paths(p_export)
    p_export.add_argument("--blind", action="store_true", required=True)
    p_export.add_argument("--split", choices=SPLITS, default="test")
    p_export.add_argument("--seed", type=int, default=2026)
    p_export.add_argument(
        "--fracao", type=float, default=0.2,
        help="fração de aparentemente bons por estrato (proposta do mapa §9)",
    )
    p_export.add_argument("--experiment-id", default="campanha-test")

    p_import = sub.add_parser(
        "annotate-import",
        help="importa AnnotationRecords validados (mapa §9)",
    )
    _paths(p_import)
    p_import.add_argument("--file", type=Path, required=True)
    p_import.add_argument("--experiment-id", default="campanha-test")

    p_analyze = sub.add_parser(
        "analyze",
        help="agrega métricas das runs preservadas (mapa §9/§10)",
    )
    _paths(p_analyze)
    p_analyze.add_argument("--cluster", choices=("paired",), default="paired")
    p_analyze.add_argument("--bootstrap", type=int, default=10_000)
    p_analyze.add_argument(
        "--planejado", type=int, default=None,
        help="N planejado do registro do plano (sem ele, permanece null)",
    )
    p_analyze.add_argument("--experiment-id", default="campanha-test")

    p_report = sub.add_parser(
        "report",
        help="emite relatório a partir de runs + análise existentes (mapa §10)",
    )
    _paths(p_report)
    p_report.add_argument(
        "--formats", nargs="+", choices=("json", "markdown", "latex"),
        default=("json",),
    )
    p_report.add_argument("--experiment-id", default="campanha-test")

    p_gates = sub.add_parser(
        GATES_COMMAND,
        help="avalia os gates de release e imprime o resultado (mapa §10)",
    )
    _paths(p_gates)
    p_gates.add_argument("--experiment-id", default="campanha-test")

    return parser


# ---------------------------------------------------------------------------
# Pré-condições fail-closed do encadeamento (mapa §10)
# ---------------------------------------------------------------------------


def _falhar(comando: str, mensagem: str) -> int:
    print(f"[{comando}] PRÉ-CONDIÇÃO FALHOU: {mensagem}", file=sys.stderr)
    return 1


def _validar_estrutura(args: argparse.Namespace, comando: str) -> int | None:
    """Re-executa a validação estrutural (primeiro elo da corrente)."""
    manifest = getattr(args, "manifest", None) or (
        args.manifests / "experiment.json"
    )
    resultado = validar_estrutura_registro(
        args.fixtures, manifest, manifests_dir=args.manifests
    )
    if resultado:
        for problema in resultado:
            print(f"[{comando}] [validate] {problema}", file=sys.stderr)
        return _falhar(
            comando,
            "validate não passou — corrigir o registro antes de prosseguir "
            "(encadeamento fail-closed do mapa §10)",
        )
    return None


def _exigir_controles(args: argparse.Namespace, comando: str) -> int | None:
    if not controles_aprovados(args.manifests):
        return _falhar(
            comando,
            "oracle-controls não aprovado no split development "
            f"(registro esperado em {registro_controles_path(args.manifests)} "
            "com status 'passed' e versão de oráculo atual) — mapa §10",
        )
    return None


def _exigir_pilot(args: argparse.Namespace, comando: str) -> int | None:
    if not pilot_aprovado(args.manifests):
        return _falhar(
            comando,
            "pilot não aprovado (registro esperado em "
            f"{registro_pilot_path(args.manifests)} com status 'passed') "
            "— mapa §10: freeze exige piloto",
        )
    return None


def _exigir_freeze(args: argparse.Namespace, comando: str) -> tuple[Path | None, str | None]:
    """Localiza e verifica o freeze vigente; ``(None, motivo)`` quando falta
    ou está corrompido (falha fechada — freeze adulterado não aprova run)."""
    path = latest_freeze(args.manifests)
    if path is None:
        return None, (
            "sem freeze em eval/manifests/ (freeze-vNNN.json) — run/faults "
            "exigem manifesto imutável do harness (mapa §10)"
        )
    try:
        verificar_freeze(path)
    except ValueError as exc:
        return None, str(exc)
    return path, None


# ---------------------------------------------------------------------------
# validate (mapa §10: registry/fixtures/manifests contra schemas estritos)
# ---------------------------------------------------------------------------


def validar_estrutura_registro(
    fixtures: Path | None,
    manifest: Path,
    manifests_dir: Path | None = None,
) -> list[str]:
    """Validação estrutural compartilhada (usada por todos os comandos)."""
    manifests_dir = Path(manifests_dir) if manifests_dir else DEFAULT_MANIFESTS_DIR
    paths = RegistryPaths(
        fixtures=fixtures or DEFAULT_FIXTURES_DIR,
        manifests=manifests_dir,
    )
    problems: list[str] = []
    for kind in FIXTURE_KINDS:
        directory = paths.fixture_dir(kind)
        if not directory.is_dir():
            problems.append(f"fixture ausente: {directory}")
    # Schemas de registro do mapa §3: positivas passam, negativas são
    # rejeitadas com erro claro.
    records_dir = paths.records_fixture_dir()
    if records_dir.is_dir():
        from eval.schemas import validate_record_fixtures

        problems.extend(validate_record_fixtures(records_dir))
    manifest_path = Path(manifest)
    if manifest_path.exists():
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"manifesto ilegível: {manifest_path}: {exc}")
        else:
            if not isinstance(payload, dict):
                problems.append(f"manifesto não é objeto: {manifest_path}")
    else:
        problems.append(
            f"manifesto ausente: {manifest_path} (captura do dataset na task 002)"
        )
    # Manifestos de split parseáveis (estrutura mínima do mapa §4).
    for split in SPLITS:
        split_path = manifests_dir / f"{split}.json"
        if not split_path.is_file():
            continue
        try:
            payload = json.loads(split_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"manifesto de split ilegível: {split_path}: {exc}")
            continue
        if not isinstance(payload, dict) or payload.get("split") not in (None, split):
            problems.append(
                f"manifesto de split inconsistente: {split_path} (campo split)"
            )
    # Freezes existentes mantêm assinatura íntegra (imutabilidade, mapa §10).
    freeze_path = latest_freeze(manifests_dir)
    if freeze_path is not None:
        try:
            verificar_freeze(freeze_path)
        except ValueError as exc:
            problems.append(str(exc))
    return problems


def _cmd_validate(args: argparse.Namespace) -> int:
    problems = validar_estrutura_registro(
        args.fixtures, args.manifest, manifests_dir=args.manifests
    )
    if problems:
        for problem in problems:
            print(f"[validate] {problem}", file=sys.stderr)
        return 1
    print("[validate] estrutura do registro conforme mapa §2")
    return 0


def _cmd_ics_smoke(args: argparse.Namespace) -> int:
    from eval.oracles.ical import run_ics_smoke

    result = run_ics_smoke(args.fixture)
    rendered = json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
    if args.output is not None:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    # Smoke inconclusivo NÃO é falha automática (mapa §2): exit 0 nos dois
    # estados; o resultado estruturado registra 'pinned' ou 'inconclusive'.
    return 0


# ---------------------------------------------------------------------------
# oracle-controls (mapa §8/§10)
# ---------------------------------------------------------------------------


def _cmd_oracle_controls(args: argparse.Namespace) -> int:
    from eval.oracles import ORACLE_VERSION
    from eval.oracles.meta import executa_controles

    if falha := _validar_estrutura(args, "oracle-controls"):
        return falha
    resultados = executa_controles(split=args.split)
    falhas = [r for r in resultados if not r["ok"]]
    record = {
        "schema_version": "1.0",
        "tipo": "oracle-controls",
        "split": args.split,
        "status": "passed" if not falhas else "failed",
        "oracle_version": ORACLE_VERSION,
        "n_controles": len(resultados),
        "n_falhas": len(falhas),
        "resultados": resultados,
    }
    salvar_json(registro_controles_path(args.manifests, args.split), record)
    if falhas:
        ids = ", ".join(str(r["controle_id"]) for r in falhas)
        print(
            f"[oracle-controls] {len(falhas)}/{len(resultados)} controles "
            f"falhando ({ids}) — oráculo é corrigido em development ANTES de "
            "qualquer uso em teste (mapa §8)",
            file=sys.stderr,
        )
        return 1
    print(
        f"[oracle-controls] {len(resultados)} controles aprovados "
        f"(split {args.split}, oráculo {ORACLE_VERSION})"
    )
    return 0


# ---------------------------------------------------------------------------
# pilot (mapa §10/§12.1)
# ---------------------------------------------------------------------------


def _cmd_pilot(args: argparse.Namespace) -> int:
    from eval.pilot import executar_piloto

    if args.split != "development":
        return _falhar("pilot", f"piloto roda no split development (recebido: {args.split!r})")
    if falha := _validar_estrutura(args, "pilot"):
        return falha
    if falha := _exigir_controles(args, "pilot"):
        return falha
    relatorio = executar_piloto(
        manifests_dir=args.manifests,
        runs_dir=args.runs_dir,
        n_casos=args.n_casos,
        experiment_id=args.experiment_id,
    )
    salvar_json(registro_pilot_path(args.manifests), relatorio)
    if relatorio["status"] != "passed":
        print(
            f"[pilot] status {relatorio['status']} — orçamento NÃO pode ser "
            "aprovado a partir de piloto incompleto (mapa §12.1)",
            file=sys.stderr,
        )
        return 1
    print(
        f"[pilot] {relatorio['n_runs_executadas']} runs em "
        f"{relatorio['wall_time_s']}s (MockLLM: wall time/calls NÃO são "
        "representativos para orçamento sem LLM real; aprovação humana dos "
        "autores pendente — mapa §12.1)"
    )
    return 0


# ---------------------------------------------------------------------------
# freeze (mapa §10)
# ---------------------------------------------------------------------------


def _cmd_freeze(args: argparse.Namespace) -> int:
    if falha := _validar_estrutura(args, "freeze"):
        return falha
    if falha := _exigir_controles(args, "freeze"):
        return falha
    if falha := _exigir_pilot(args, "freeze"):
        return falha
    if not Path(args.validation).is_file():
        return _falhar(
            "freeze", f"manifesto do split validation ausente: {args.validation}"
        )
    try:
        path, payload = gerar_freeze(args.manifests, registro=args.registro)
    except ValueError as exc:
        return _falhar("freeze", str(exc))
    assinatura = payload["assinatura"]["manifesto_hash"]
    print(
        f"[freeze] {payload['freeze_id']} gerado: {path}\n"
        f"[freeze] assinatura: {assinatura}\n"
        f"[freeze] imutável — sem flag de retuning: alterar parâmetros "
        "exige novo freeze com registro (mapa §10)"
    )
    return 0


# ---------------------------------------------------------------------------
# Casos do registro → roteiros (run/faults)
# ---------------------------------------------------------------------------


def _casos_do_split(fixtures: Path, split: str) -> list[dict[str, Any]]:
    """Itens do split no registro (fixtures/items)."""
    directory = Path(fixtures) / "items"
    itens: list[dict[str, Any]] = []
    if not directory.is_dir():
        return itens
    for path in sorted(directory.glob("*")):
        if path.name == "README.md":
            continue
        if path.suffix == ".jsonl":
            for numero, linha in enumerate(
                path.read_text(encoding="utf-8").splitlines(), start=1
            ):
                if linha.strip():
                    itens.append(
                        {"_origem": f"{path.name}:{numero}", **json.loads(linha)}
                    )
        elif path.suffix == ".json":
            itens.append({"_origem": path.name, **json.loads(path.read_text(encoding="utf-8"))})
    return [i for i in itens if i.get("split") == split]


def _roteiros_dos_casos(itens: list[dict[str, Any]]) -> dict[str, "CaseScript"]:
    """Constrói CaseScripts dos itens; item sem campo obrigatório falha de
    forma fechada (nada é improvisado — mapa §5)."""
    from eval.adapters import TURN_STATUSES
    from eval.runner import CaseScript, ScriptStep

    roteiros: dict[str, CaseScript] = {}
    for item in itens:
        case_id = item.get("item_id")
        obrigatorios = ("user_id", "session_id", "steps")
        faltando = [c for c in obrigatorios if not item.get(c)]
        if not case_id or faltando:
            raise ValueError(
                f"item sem campos obrigatórios "
                f"(item_id, {', '.join(obigatorios)}): {item.get('_origem')} "
                "— roteiro não é improvisado (mapa §5)"
            )
        passos = tuple(
            ScriptStep(step_id=str(passo["step_id"]), user_message=str(passo["user_message"]))
            for passo in item["steps"]
        )
        if not passos:
            raise ValueError(
                f"item sem passos: {item.get('_origem')} (mapa §5)"
            )
        roteiros[str(case_id)] = CaseScript(
            case_id=str(case_id),
            user_id=str(item["user_id"]),
            session_id=str(item["session_id"]),
            steps=passos,
            checks={
                "tem_turnos": lambda turns, snap: len(turns) > 0,
                "terminal_no_contrato": lambda turns, snap: (
                    bool(turns) and turns[-1].status in TURN_STATUSES
                ),
            },
        )
    return roteiros


def _resolver_condicoes(valor: str, comando: str) -> tuple[str, ...]:
    from eval.adapters import CONDITIONS

    if valor == "all":
        return tuple(CONDITIONS)
    nomes = tuple(n.strip() for n in valor.split(",") if n.strip())
    desconhecidas = [n for n in nomes if n not in CONDITIONS]
    if desconhecidas:
        raise ValueError(
            f"condições fora do mapa §5: {desconhecidas} "
            f"(conhecidas: {tuple(CONDITIONS)})"
        )
    return nomes


def _precondicoes_run(args: argparse.Namespace, comando: str) -> tuple[Any, ...] | int:
    """validate → oracle-controls → freeze (mapa §10)."""
    if falha := _validar_estrutura(args, comando):
        return falha
    if falha := _exigir_controles(args, comando):
        return falha
    path, motivo = _exigir_freeze(args, comando)
    if path is None:
        assert motivo is not None
        return _falhar(comando, motivo)
    return (path,)


# ---------------------------------------------------------------------------
# run / faults (mapa §5/§7/§10)
# ---------------------------------------------------------------------------


def _cmd_run(args: argparse.Namespace) -> int:
    from eval.adapters import CONDITIONS, EduAgentSUTAdapter, MockLLM
    from eval.runner import Runner, build_main_plan

    pre = _precondicoes_run(args, "run")
    if isinstance(pre, int):
        return pre
    (freeze_path,) = pre

    try:
        condicoes = _resolver_condicoes(args.conditions, "run")
    except ValueError as exc:
        return _falhar("run", str(exc))
    itens = _casos_do_split(args.fixtures, args.split)
    if not itens:
        return _falhar(
            "run",
            f"nenhum caso registrado no split {args.split!r} "
            f"(fixtures/items) — captura do dataset é a task 002; nada é "
            "improvisado (mapa §4/§10)",
        )
    try:
        roteiros = _roteiros_dos_casos(itens)
    except ValueError as exc:
        return _falhar("run", str(exc))
    plano = build_main_plan(
        list(roteiros), conditions=condicoes, seeds=tuple(args.seeds)
    )
    # Backend determinístico do harness (MockLLM): NÃO é condição
    # comparativa de qualidade real (mapa §1); o acoplamento do backend de
    # campanha (modelo real admitido) é da task 010.
    adapter = EduAgentSUTAdapter(backend_factory=lambda cond: MockLLM())
    runner = Runner(
        adapter,
        experiment_id=args.experiment_id,
        manifest=freeze_path,
        runs_dir=args.runs_dir,
    )
    records = runner.run(plano, roteiros)
    # Registro do plano para o analyze (N planejado — mapa §10).
    salvar_json(
        Path(args.runs_dir) / args.experiment_id / "plano.json",
        {
            "schema_version": "1.0",
            "tipo": "plano",
            "n_planejado": len(plano.arms),
            "conditions": list(condicoes),
            "seeds": list(args.seeds),
            "split": args.split,
            "freeze": str(freeze_path),
            "backend": "mockllm-harness (ensaio determinístico; backend real "
            "é acoplado na task 010)",
        },
    )
    falhas_harness = sum(1 for r in records if r.get("harness_error") is not None)
    print(
        f"[run] {len(records)} runs preservadas em "
        f"{Path(args.runs_dir) / args.experiment_id} "
        f"(falhas de harness: {falhas_harness} — falha de harness ≠ falha "
        "SUT; runs nunca são substituídas silenciosamente, mapa §3.3)"
    )
    return 0


def _cmd_faults(args: argparse.Namespace) -> int:
    from eval.faults.catalog import CATALOGO_F, ordem_prioridade
    from eval.faults.controller import FaultController
    from eval.adapters import EduAgentSUTAdapter, MockLLM
    from eval.runner import Runner, build_fault_plan

    pre = _precondicoes_run(args, "faults")
    if isinstance(pre, int):
        return pre
    (freeze_path,) = pre

    if args.failures == "all":
        falhas = tuple(ordem_prioridade())
    else:
        falhas = tuple(f.strip() for f in args.failures.split(",") if f.strip())
        desconhecidas = [f for f in falhas if f not in CATALOGO_F]
        if desconhecidas:
            return _falhar(
                "faults",
                f"falhas fora do catálogo F01–F24: {desconhecidas} (mapa §7)",
            )
        if not falhas:
            return _falhar("faults", "lista de falhas vazia")
    itens = _casos_do_split(args.fixtures, args.split)
    if not itens:
        return _falhar(
            "faults",
            f"nenhum caso registrado no split {args.split!r} — captura do "
            "dataset é a task 002 (mapa §4/§10)",
        )
    try:
        roteiros = _roteiros_dos_casos(itens)
    except ValueError as exc:
        return _falhar("faults", str(exc))
    plano = build_fault_plan(
        list(roteiros), seeds=tuple(args.seeds)
    )
    # Atribuição determinística de failure_id por braço (ordem de
    # prioridade do catálogo); a couplação das injeções reais ao SUT é da
    # task 010 — aqui o controlador é armado e o braço fault é registrado
    # (nunca executado como clean silenciosamente).
    falhas_ciclo = falhas
    atribuicao: dict[tuple[str, str, int], str] = {}
    for indice, arm in enumerate(plano.arms):
        atribuicao[(arm.case_id, arm.condition, arm.seed)] = falhas_ciclo[
            indice % len(falhas_ciclo)
        ]

    def factory(condition, arm):  # type: ignore[no-untyped-def]
        controller = FaultController()
        controller.armar(
            atribuicao[(arm.case_id, arm.condition, arm.seed)],
            arm.case_id,
            arm.seed,
        )
        return controller

    adapter = EduAgentSUTAdapter(backend_factory=lambda cond: MockLLM())
    runner = Runner(
        adapter,
        experiment_id=args.experiment_id,
        manifest=freeze_path,
        runs_dir=args.runs_dir,
        fault_controller_factory=factory,
    )
    records = runner.run(plano, roteiros)
    salvar_json(
        Path(args.runs_dir) / args.experiment_id / "plano.json",
        {
            "schema_version": "1.0",
            "tipo": "plano-faults",
            "n_planejado": len(plano.arms),
            "failures": list(falhas),
            "seeds": list(args.seeds),
            "split": args.split,
            "freeze": str(freeze_path),
            "nota": (
                "braços fault com controlador armado; acoplamento das "
                "injeções reais (crashpoints/mutators) ao SUT é da task 010 "
                "— braço fault nunca é executado como clean silenciosamente"
            ),
        },
    )
    expostos = sum(1 for r in records if r.get("exposure_eligible"))
    print(
        f"[faults] {len(records)} runs fault preservadas em "
        f"{Path(args.runs_dir) / args.experiment_id} (expostas: {expostos}; "
        "exposição não alcançada não é resistência demonstrada, mapa §7)"
    )
    return 0


# ---------------------------------------------------------------------------
# annotate-export / annotate-import (mapa §9)
# ---------------------------------------------------------------------------


def _annotations_dir(args: argparse.Namespace) -> Path:
    return Path(args.runs_dir) / args.experiment_id / "annotations"


def _cmd_annotate_export(args: argparse.Namespace) -> int:
    from eval.annotation.blind_export import export_blind_pacotes
    from eval.analysis import ler_records
    from eval.registry import classify_run

    itens_run: list[dict[str, Any]] = []
    try:
        records = ler_records(args.runs_dir, args.experiment_id)
    except FileNotFoundError as exc:
        return _falhar("annotate-export", str(exc))
    records_sut = [r for r in records if classify_run(r) == "sut"]
    # Itens de run para o pacote cego: conteúdo derivado dos casos do
    # registro; identidade (run_id) fica SÓ no mapa oculto (mapa §9).
    casos = {
        str(item["item_id"]): item
        for item in _casos_do_split(args.fixtures, args.split)
    }
    # Estratos opacos: o nome da condição NUNCA entra no pacote cego
    # (verificar_cego reprova); a correspondência condição→estrato fica SÓ
    # no mapa oculto (mapa §9).
    condicoes_presentes = sorted(
        {str(record.get("condition")) for record in records_sut}
    )
    rotulo_estrato = {
        cond: f"estrato-{indice:02d}"
        for indice, cond in enumerate(condicoes_presentes, start=1)
    }
    mapa_estrato = {v: k for k, v in rotulo_estrato.items()}
    for record in records_sut:
        caso = casos.get(str(record.get("case_id")), {})
        pergunta = "; ".join(
            str(passo.get("user_message", ""))
            for passo in (caso.get("steps") or [])
        ) or "sem pergunta registrada para o caso"
        itens_run.append(
            {
                "run_id": record["run_id"],
                "critico": bool(caso.get("critico", False)),
                "estrato": rotulo_estrato[str(record.get("condition"))],
                "conteudo": {
                    "pergunta": pergunta,
                    "artefato": sorted(record.get("output_refs", [])),
                    "fontes": [],
                    "rubrica": "rubricas-v0.1",
                },
            }
        )
    if not itens_run:
        return _falhar(
            "annotate-export",
            "nenhuma run SUT elegível para export cego — export exige runs "
            "reais existentes (mapa §9/§10)",
        )
    try:
        payload = export_blind_pacotes(
            itens_run, seed=args.seed, fracao_aparentemente_bons=args.fracao
        )
    except ValueError as exc:
        return _falhar("annotate-export", str(exc))
    annotations = _annotations_dir(args)
    annotations.mkdir(parents=True, exist_ok=True)
    mapa = payload.pop("mapa_blind_run")
    pacote_path = annotations / f"pacote-cego-{args.seed}.json"
    salvar_json(pacote_path, payload)
    mapa_path = annotations / f"mapa-blind-run-{args.seed}.json"
    salvar_json(
        mapa_path,
        {
            "mapa_blind_run": mapa,
            "mapa_estrato_condicao": mapa_estrato,
            "OCULTO_AOS_ANOTADORES": True,
            "aviso": (
                "mapa blind→run SEPARADO e oculto aos anotadores (mapa §9) — "
                "não distribuir com o pacote cego"
            ),
        },
    )
    print(
        f"[annotate-export] {len(payload['pacotes_cegos'])} pacotes cegos em "
        f"{pacote_path}; mapa oculto em {mapa_path}"
    )
    return 0


def _cmd_annotate_import(args: argparse.Namespace) -> int:
    import importlib

    importar_anotacoes = importlib.import_module(
        "eval.annotation.import"
    ).importar_anotacoes

    annotations = _annotations_dir(args)
    mapas = sorted(annotations.glob("mapa-blind-run-*.json"))
    if not mapas:
        return _falhar(
            "annotate-import",
            f"nenhum export cego em {annotations} — annotate-import exige "
            "annotate-export prévio (encadeamento do mapa §10)",
        )
    mapa = json.loads(mapas[-1].read_text(encoding="utf-8"))["mapa_blind_run"]
    try:
        registros = importar_anotacoes(args.file)
    except Exception as exc:  # AnnotationPipelineError/ValidationError
        return _falhar("annotate-import", str(exc))
    desconhecidos = sorted(
        {
            r["blind_artifact_id"]
            for r in registros
            if r["blind_artifact_id"] not in mapa
        }
    )
    if desconhecidos:
        return _falhar(
            "annotate-import",
            f"blind_artifact_id fora do pacote exportado: {desconhecidos} — "
            "import fail-closed (mapa §9)",
        )
    conteudo = "".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in registros
    )
    import hashlib

    digest = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()
    destino = annotations / f"importados-{digest[:16]}.jsonl"
    destino.write_text(conteudo, encoding="utf-8")
    anotadores = sorted({str(r["evaluator_id_pseudonym"]) for r in registros})
    print(
        f"[annotate-import] {len(registros)} anotações importadas para "
        f"{destino} (anotadores: {anotadores})"
    )
    return 0


# ---------------------------------------------------------------------------
# analyze (mapa §9/§10)
# ---------------------------------------------------------------------------


def _cmd_analyze(args: argparse.Namespace) -> int:
    from eval.analysis import executar_analise, ler_records

    try:
        ler_records(args.runs_dir, args.experiment_id)
    except FileNotFoundError as exc:
        return _falhar("analyze", str(exc))
    # N planejado vem do registro do plano gravado por run/faults.
    plano_path = Path(args.runs_dir) / args.experiment_id / "plano.json"
    n_planejado = args.planejado
    if n_planejado is None and plano_path.is_file():
        n_planejado = ler_json_seguro(plano_path).get("n_planejado")
    analise = executar_analise(
        args.runs_dir,
        args.experiment_id,
        cluster=args.cluster,
        bootstrap=args.bootstrap,
        n_planejado=n_planejado,
    )
    n_runs = analise["n_runs"]
    print(
        f"[analyze] analysis.json gravado "
        f"({n_runs['executado']} runs, {n_runs['falhas_harness_fora_do_denominador']} "
        f"falhas de harness fora do denominador SUT; decisões: "
        f"{len(analise['decisoes'])})"
    )
    return 0


def ler_json_seguro(path: Path) -> dict[str, Any]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


# ---------------------------------------------------------------------------
# report (mapa §10) — só emite a partir de runs + análise existentes
# ---------------------------------------------------------------------------


def _cmd_report(args: argparse.Namespace) -> int:
    from eval.report import render

    analysis = carregar_analysis(args.runs_dir, args.experiment_id)
    if analysis is None:
        return _falhar(
            "report",
            f"sem analysis.json para {args.experiment_id!r} — report exige "
            "analyze prévio (encadeamento do mapa §10; nada é preenchido "
            "antes da execução)",
        )
    gates = avaliar_gates(
        fixtures_dir=args.fixtures,
        manifests_dir=args.manifests,
        sut_manifest_path=args.sut_manifest,
        analysis=analysis,
    )
    if gates["release_bloqueada"]:
        for gate in gates["gates"]:
            if gate["status"] != "passed":
                print(
                    f"[report] GATE {gate['gate_id']} ({gate['nome']}): "
                    f"{gate['status']} — {gate['detalhe']}",
                    file=sys.stderr,
                )
        return _falhar(
            "report",
            "release BLOQUEADA por gates do mapa §10 (sem flag de contorno); "
            "TODAS as runs permanecem em eval/runs/ para diagnóstico",
        )
    payload = {
        "schema_version": "1.0",
        "tipo": "report",
        "experiment_id": args.experiment_id,
        "gerado_em": analysis.get("gerado_em"),
        "analysis": analysis,
        "gates": gates,
        "nota": (
            "relatório gerado SOMENTE a partir de runs + análise existentes; "
            "threshold pontual com IC amplo é evidência limitada, não "
            "eficácia demonstrada (mapa §10)"
        ),
    }
    extensoes = {"json": "json", "markdown": "md", "latex": "tex"}
    reports_dir = Path(args.runs_dir) / args.experiment_id / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    escritos: list[Path] = []
    for formato in args.formats:
        caminho = reports_dir / f"report.{extensoes[formato]}"
        caminho.write_text(render(payload, formato) + "\n", encoding="utf-8")
        escritos.append(caminho)
    print(
        f"[report] relatório emitido em {len(escritos)} formato(s): "
        + ", ".join(str(p) for p in escritos)
        + " (a partir de runs + análise existentes — nada preenchido antes "
        "da execução)"
    )
    return 0


# ---------------------------------------------------------------------------
# release-gates (comando de apoio; bloqueio real vive em run/faults/report)
# ---------------------------------------------------------------------------


def _cmd_gates(args: argparse.Namespace) -> int:
    analysis = carregar_analysis(args.runs_dir, args.experiment_id)
    resultado = avaliar_gates(
        fixtures_dir=args.fixtures,
        manifests_dir=args.manifests,
        sut_manifest_path=args.sut_manifest,
        analysis=analysis,
    )
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0 if resultado["status"] == "passed" else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

_HANDLERS = {
    "validate": _cmd_validate,
    ICS_SMOKE_COMMAND: _cmd_ics_smoke,
    "oracle-controls": _cmd_oracle_controls,
    "pilot": _cmd_pilot,
    "freeze": _cmd_freeze,
    "run": _cmd_run,
    "faults": _cmd_faults,
    "annotate-export": _cmd_annotate_export,
    "annotate-import": _cmd_annotate_import,
    "analyze": _cmd_analyze,
    "report": _cmd_report,
    GATES_COMMAND: _cmd_gates,
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    handler = _HANDLERS.get(args.command)
    if handler is None:
        print(f"[{args.command}] comando desconhecido", file=sys.stderr)
        return 2
    try:
        return handler(args)
    except PreconditionError as exc:
        return _falhar(args.command, str(exc))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
