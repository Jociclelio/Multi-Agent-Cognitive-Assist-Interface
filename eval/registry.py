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
