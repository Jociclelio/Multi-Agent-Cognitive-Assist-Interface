"""Runner pareado do harness (mapa §5) — esqueleto desta task (001).

O algoritmo integral do §5 (pré-flight → blocos counterbalanced → sandbox
novo + snapshot idêntico → ledger externo/relógio virtual/watchdog →
execução do script → captura de artefatos → oráculos) é implementado na
task 003 (``003-runner-condicoes-e-recursos-compartilhados.md``), que
consome o ``SUTAdapter`` (``eval.adapters``) e os orçamentos
(``eval.budgets``). Nada aqui executa runs nem produz resultados.

Invariantes já fixados pelo contrato (mapa §5) e respeitados pelo desenho:

- ordem counterbalanced por bloco de caso/condição com seed fixa do
  shuffle e registro de warmup/cache;
- seeds principais 0..4 e falhas com geração 0..2; RNGs do gerador, do
  modelo, do controlador e do bootstrap são SEPARADOS;
- sandbox novo por run; saída gerada NÃO é cacheada entre condições;
- relógio virtual controla o domínio, relógio real valida timeout;
  watchdog externo = orçamento ativo + 5 s (margem de encerramento —
  qualquer terminal após 120 s é overshoot, não SLO cumprido);
- esgotamento de horizonte de recuperação é INCONCLUSIVO, nunca
  certificado de impossibilidade.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from eval.adapters import SUTAdapter
from eval.budgets import MAIN_SEEDS, FAULT_SEEDS

__all__ = ["RunArm", "RunPlan", "Runner", "counterbalanced_order"]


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
        if self.condition not in (
            "MA_FULL",
            "SA_EQUIVALENT",
            "MA_NO_LONG_MEMORY",
            "MA_NO_COMPACTION",
            "MA_ALL_SKILLS",
            "MA_REDUCED_SKILL",
        ):
            raise ValueError(f"condição fora do mapa §5: {self.condition!r}")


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

    Determinística: shuffle por bloco com ``random.Random(shuffle_seed)``
    dedicado (RNG separado do gerador/modelo/controlador/bootstrap)."""
    import random
    from collections import defaultdict

    blocks: dict[tuple[str, str], list[RunArm]] = defaultdict(list)
    for arm in arms:
        blocks[(arm.case_id, arm.condition)].append(arm)
    rng = random.Random(shuffle_seed)
    ordered: list[RunArm] = []
    for key in sorted(blocks):
        block = list(blocks[key])
        rng.shuffle(block)
        ordered.extend(block)
    return ordered


class Runner:
    """Runner pareado (mapa §5) — implementação integral na task 003.

    Esta task (001) entrega apenas o esqueleto com o contrato de entrada;
    qualquer tentativa de execução falha de forma tipada, sem produzir
    resultados parciais silenciosos."""

    def __init__(self, adapter: SUTAdapter) -> None:
        self._adapter = adapter

    def run(self, plan: RunPlan, **kwargs: Any) -> dict[str, Any]:
        raise NotImplementedError(
            "runner integral do mapa §5 é a task 003 "
            "(003-runner-condicoes-e-recursos-compartilhados); a task 001 "
            "entrega apenas o esqueleto — nenhum run parcial é produzido"
        )


def seeds_for(split: str) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Seeds do desenho (mapa §5): principais 0..4; falhas com geração 0..2.

    Sem geração (split determinístico) usa teste determinístico — o chamador
    decide com base no tipo de caso."""
    if split not in ("development", "validation", "test"):
        raise ValueError(f"split fora do mapa §4: {split!r}")
    return MAIN_SEEDS, FAULT_SEEDS
