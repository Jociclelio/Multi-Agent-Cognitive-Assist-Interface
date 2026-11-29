"""FaultController (mapa §7) — contrato ``FaultPlan`` (task 001) + execução
das injeções na task 005.

O controlador guarda ``reached``/``injected``/``count`` INDEPENDENTEMENTE
do trace. Crashpoints CP0–CP6, concorrência (VERSION_CONFLICT/lease) e
falhas compostas (clean/A/B/A+B) pertencem à task 005; nada aqui injeta no
repositório/banco real (mapa §7: busy por conexão controlada, ENOSPC por
volume isolado).
"""

from __future__ import annotations

from dataclasses import dataclass, field

LAYERS: tuple[str, ...] = ("input", "boundary", "process", "environment")
DURATIONS: tuple[str, ...] = ("once", "persistent")


@dataclass(frozen=True)
class FaultPlan:
    """Contrato do plano de falha (mapa §7, literal)."""

    failure_id: str
    layer: str
    target_semantic_point: str
    trigger: str  # call_n | barrier | event
    payload_ref: str
    intensity: str
    duration: str
    expected_exposure: str
    recovery_action: str
    horizon_s: float

    def __post_init__(self) -> None:
        if self.layer not in LAYERS:
            raise ValueError(f"camada fora do mapa §7: {self.layer!r}")
        if self.duration not in DURATIONS:
            raise ValueError(f"duração fora do mapa §7: {self.duration!r}")


@dataclass
class FaultController:
    """Estado de injeção guardado independentemente do trace (mapa §7)."""

    plans: list[FaultPlan] = field(default_factory=list)
    reached: dict[str, int] = field(default_factory=dict)
    injected: dict[str, int] = field(default_factory=dict)

    def armar(self, failure_id: str, case_id: str, seed: int) -> FaultPlan:
        """Registra e devolve o plano concreto da família para (caso, seed).

        Import preguiçoso do catálogo para não criar ciclo (catálogo importa
        ``FaultPlan`` daqui). IDs F01–F24 permanentes — ID inválido falha
        tipada, nunca silenciosamente.
        """
        from eval.faults.catalog import plan_padrao

        plan = plan_padrao(failure_id, case_id, seed)
        self.register(plan)
        return plan

    def register(self, plan: FaultPlan) -> None:
        self.plans.append(plan)

    def mark_reached(self, failure_id: str) -> None:
        self._check(failure_id)
        self.reached[failure_id] = self.reached.get(failure_id, 0) + 1

    def mark_injected(self, failure_id: str) -> None:
        self._check(failure_id)
        self.injected[failure_id] = self.injected.get(failure_id, 0) + 1

    def _check(self, failure_id: str) -> None:
        if not any(p.failure_id == failure_id for p in self.plans):
            raise ValueError(
                f"falha {failure_id!r} não registrada no plano (mapa §7)"
            )

    def coverage(self) -> dict[str, dict[str, int]]:
        """Cobertura reached/injected por falha (task 005 completa a
        matriz F01–F24)."""
        return {
            p.failure_id: {
                "reached": self.reached.get(p.failure_id, 0),
                "injected": self.injected.get(p.failure_id, 0),
            }
            for p in self.plans
        }


#: Crashpoints do mapa §7 (nomes; injeção real na task 005).
CRASHPOINTS: tuple[str, ...] = (
    "CP0_antes_transacao",
    "CP1_durante_transacao",
    "CP2_apos_commit_antes_checkpoint_ack",
    "CP3_apos_lease_antes_envio",
    "CP4_apos_efeito_antes_ack",
    "CP5_apos_recibo",
    "CP6_durante_publicacao_indice_migracao_backup",
)

# ---------------------------------------------------------------------------
# Falha de harness ≠ falha de SUT (mapa §7; task 005)
# ---------------------------------------------------------------------------

ORIGENS = ("sut", "harness")


class FalhaHarness(RuntimeError):
    """Erro do PRÓPRIO harness/controlador (mapa §3.3/§7).

    Falha de harness NUNCA substitui silenciosamente uma execução: fica
    registrada com ``origem="harness"`` e o par não conta como resistência
    do SUT nem como exposição da falha.
    """


class FalhaSUT(RuntimeError):
    """Erro atribuível ao SUT sob injeção (registrado com ``origem="sut"``)."""


@dataclass
class RegistroOrigem:
    """Registro da origem de uma falha observada (harness ≠ SUT)."""

    origem: str  # "sut" | "harness"
    descricao: str
    failure_id: str | None = None

    def __post_init__(self) -> None:
        if self.origem not in ORIGENS:
            raise ValueError(f"origem fora do contrato: {self.origem!r}")

    def to_dict(self) -> dict[str, str | None]:
        return {
            "origem": self.origem,
            "descricao": self.descricao,
            "failure_id": self.failure_id,
        }


def classificar_origem(erro: BaseException, failure_id: str | None = None) -> RegistroOrigem:
    """Classifica a origem de um erro observado durante injeção.

    ``FalhaHarness`` e ``KeyboardInterrupt``/``SystemExit`` (o harness
    interrompeu a si mesmo) são do harness; ``FalhaSUT`` e demais exceções
    observadas no comportamento sob injeção são do SUT. Dúvida resolvida
    como harness (falha de harness é registrada, nunca aproveitada como
    evidência de resistência — mapa §3.3: sem substituição silenciosa).
    """
    if isinstance(erro, (FalhaHarness, KeyboardInterrupt, SystemExit)):
        return RegistroOrigem("harness", str(erro), failure_id)
    if isinstance(erro, FalhaSUT):
        return RegistroOrigem("sut", str(erro), failure_id)
    return RegistroOrigem(
        "harness", f"erro não tipado tratado como harness: {erro!r}", failure_id
    )

