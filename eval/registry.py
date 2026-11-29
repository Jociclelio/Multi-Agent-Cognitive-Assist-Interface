"""Registro do harness: casos, splits, ouro e manifestos (mapa §2/§3).

Conforme o fluxo do mapa §2 (``REG → AUD → RUN``), este módulo guarda os
índices de ``CaseRecord``/``GoldRecord``/splits e resolve refs
content-addressed. Os schemas JSON estritos (campos extras proibidos) são
implementados na task 002 (``002-schemas-de-registro-e-captura-de-dataset``);
aqui vive a infraestrutura mínima de caminhos e IDs já usável pelo CLI.

Regras herdadas do mapa §3/§4 que já valem aqui:
- refs são content-addressed (``sha256:...``); arquivos binários/corpus
  restrito ficam FORA de JSONL;
- splits não repartem parentes; clusters de análise são componentes de
  parentesco (auditoria na task 002);
- ouro/rubricas privadas do avaliador não entram no índice do SUT.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: Raiz padrão dos diretórios de registro (mapa §2), relativa ao pacote.
DEFAULT_FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
DEFAULT_MANIFESTS_DIR = Path(__file__).resolve().parent / "manifests"
DEFAULT_RUNS_DIR = Path(__file__).resolve().parent / "runs"

#: Subdiretórios de fixtures do mapa §2.
FIXTURE_KINDS: tuple[str, ...] = (
    "documents",
    "qrels",
    "items",
    "trajectories",
    "schedules",
    "faults",
    "oracle_controls",
)

#: Subdiretórios de um run (mapa §2: runs/<experiment_id>/...).
RUN_SUBDIRS: tuple[str, ...] = (
    "records",
    "artifacts",
    "ledger",
    "traces",
    "annotations",
    "metrics",
    "reports",
)


@dataclass(frozen=True)
class RegistryPaths:
    """Layout de diretórios de um experimento (mapa §2)."""

    fixtures: Path = DEFAULT_FIXTURES_DIR
    manifests: Path = DEFAULT_MANIFESTS_DIR
    runs: Path = DEFAULT_RUNS_DIR

    def run_dir(self, experiment_id: str) -> Path:
        if not experiment_id or "/" in experiment_id:
            raise ValueError(f"experiment_id inválido: {experiment_id!r}")
        return self.runs / experiment_id

    def ensure_run_tree(self, experiment_id: str) -> Path:
        """Cria a árvore ``runs/<experiment_id>/{records,...}`` (mapa §2)."""
        run = self.run_dir(experiment_id)
        for sub in RUN_SUBDIRS:
            (run / sub).mkdir(parents=True, exist_ok=True)
        return run

    def fixture_dir(self, kind: str) -> Path:
        if kind not in FIXTURE_KINDS:
            raise ValueError(
                f"tipo de fixture fora do mapa §2: {kind!r} ({FIXTURE_KINDS})"
            )
        return self.fixtures / kind

    def records_fixture_dir(self) -> Path:
        """Fixtures de validação dos schemas de registro (mapa §3, task 002)."""
        return self.fixtures / "records"


#: Tipos de registro do mapa §3 (implementados em ``eval/schemas``).
RECORD_TYPES: tuple[str, ...] = ("case", "gold", "run", "metric", "annotation")


def validate_record(record_type: str, document: Any) -> None:
    """Valida um registro contra o schema estrito do mapa §3.

    Levanta ``eval.schemas.RecordValidationError`` com erro claro (caminho
    JSON + causa) quando o documento é inválido; None quando válido.
    """
    from eval.schemas import validate_document

    validate_document(record_type, document)


def classify_run(run_record: Any) -> str:
    """Classifica o desfecho de uma run (mapa §3.3).

    Regra "falha de harness ≠ falha SUT, sem substituição silenciosa":

    - ``"harness_error"`` — ``harness_error`` não-nulo: a run representa falha
      do próprio harness, permanece no relatório como tal e NUNCA conta como
      falha do SUT nem é descartada/substituída por nova run;
    - ``"sut"`` — run válida do ponto de vista do harness; o desfecho
      (``terminal``) é do SUT.

    A substituição de runs técnicas segue plano pré-definido (mapa §3.3) e é
    registrada no par ``pair_id`` — nunca feita silenciosamente aqui.
    """
    if not isinstance(run_record, dict) or "harness_error" not in run_record:
        raise ValueError(
            "RunRecord inválido: campo 'harness_error' ausente (mapa §3.3)"
        )
    if run_record["harness_error"] is not None:
        return "harness_error"
    return "sut"
