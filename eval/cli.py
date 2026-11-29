"""CLI do harness (mapa §10) — esqueleto da task 001.

Comandos a implementar (não ferramentas já existentes no SUT):

    python -m eval.cli validate --registry fixtures --manifest manifests/experiment.json
    python -m eval.cli oracle-controls --split development
    python -m eval.cli pilot --split development
    python -m eval.cli freeze --validation manifests/validation.json
    python -m eval.cli run --split test --conditions all --seeds 0 1 2 3 4
    python -m eval.cli faults --split test --seeds 0 1 2
    python -m eval.cli annotate-export --blind
    python -m eval.cli annotate-import --file annotations.jsonl
    python -m eval.cli analyze --cluster paired --bootstrap 10000
    python -m eval.cli report --formats json markdown latex

Subcomandos completos na task 008 (``008-cli-do-harness-freeze-e-gates``).
O que já funciona nesta task: ``--help``, ``validate`` (estrutura de
diretórios/manifests e schemas de registro do mapa §3, task 002) e
``ics-smoke`` (smoke de conformidade RFC do parser candidato, mapa §2). ``freeze`` produz manifesto IMUTÁVEL sem flag que
permita retuning de teste (mapa §10) — ainda sem implementação aqui.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from eval.registry import (
    DEFAULT_MANIFESTS_DIR,
    FIXTURE_KINDS,
    RegistryPaths,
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m eval.cli",
        description=(
            "Harness de testagem do EduAgent-OS (mapa etapa 8 §10). "
            "Comandos completos na task 008; thresholds do mapa são "
            "propostos, não resultados."
        ),
    )
    sub = parser.add_subparsers(dest="command")

    p_validate = sub.add_parser(
        "validate",
        help="valida registro (fixtures) e manifesto do experimento",
    )
    p_validate.add_argument("--registry", type=Path, default=None)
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

    for name in MAPA10_COMMANDS:
        if name == "validate":
            continue
        sub.add_parser(name, help=f"(task 008) comando '{name}' do mapa §10")
    return parser


def _cmd_validate(args: argparse.Namespace) -> int:
    paths = RegistryPaths(
        fixtures=args.registry or RegistryPaths().fixtures,
        manifests=RegistryPaths().manifests,
    )
    problems: list[str] = []
    for kind in FIXTURE_KINDS:
        directory = paths.fixture_dir(kind)
        if not directory.is_dir():
            problems.append(f"fixture ausente: {directory}")
    # Schemas de registro do mapa §3 (task 002): positivas passam, negativas
    # são rejeitadas com erro claro.
    records_dir = paths.records_fixture_dir()
    if records_dir.is_dir():
        from eval.schemas import validate_record_fixtures

        problems.extend(validate_record_fixtures(records_dir))
    manifest_path = Path(args.manifest)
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


def _cmd_pending(command: str) -> int:
    print(
        f"[{command}] implementação completa na task 008 "
        "(008-cli-do-harness-freeze-e-gates); nada é executado nesta task",
        file=sys.stderr,
    )
    return 2


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    if args.command == "validate":
        return _cmd_validate(args)
    if args.command == ICS_SMOKE_COMMAND:
        return _cmd_ics_smoke(args)
    return _cmd_pending(args.command)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
