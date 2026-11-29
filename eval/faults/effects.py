"""Efeitos a medir por par limpo/perturbado (mapa §7; pesquisa 7b §2.2).

``d(i,s,a,f) = Y_fault − Y_clean``, com caso i, seed s, arquitetura a e
falha f — o par exige MESMO caso/seed/condição e braços opostos (mapa
§7: "efeitos a medir por par limpo/perturbado (mesmo caso/seed)").

Métricas por par: Δqualidade, Δsucesso, Δlatência, Δtokens, efeitos
indevidos, tempo até detectar/recuperar. Detecção = primeiro evento
observável de erro/pendência; recuperação = primeiro estado/readback
aceito pelo oráculo, NÃO a mensagem "recuperado" (pesquisa 7b §2.2);
sem recuperação até o horizonte = censurado com razão, nunca zero.

Falha de harness ≠ falha de SUT (mapa §3.3/§7): o par com erro de harness
fica REGISTRADO com ``origem="harness"`` e é inélegível para alegação de
resistência — sem substituição silenciosa de execução falha.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "ExecucaoPar",
    "DeltaPar",
    "compara_par",
    "ParInvalido",
]


class ParInvalido(ValueError):
    """Par limpo/perturbado mal construído (caso/seed/condição divergentes)."""


@dataclass
class ExecucaoPar:
    """Uma execução do par (braço clean ou fault), mesmo caso/seed."""

    case_id: str
    seed: int
    arm: str  # "clean" | "fault"
    condition: str = "MA_FULL"
    failure_id: str | None = None  # família injetada (braço fault)
    qualidade: float = 0.0
    sucesso: float = 0.0  # 0/1 (ou fração de checks)
    latencia_s: float = 0.0
    tokens: int = 0
    efeitos_indevidos: tuple[str, ...] = ()
    tempo_deteccao_s: float | None = None
    tempo_recuperacao_s: float | None = None  # None = censurado
    origem_erro: str | None = None  # None | "sut" | "harness"
    motivo_censura: str | None = None

    def __post_init__(self) -> None:
        if self.arm not in ("clean", "fault"):
            raise ValueError(f"braço fora do par limpo/perturbado: {self.arm!r}")
        if self.origem_erro not in (None, "sut", "harness"):
            raise ValueError(f"origem de erro fora do contrato: {self.origem_erro!r}")
        if self.arm == "clean" and self.failure_id is not None:
            raise ValueError("braço clean não declara failure_id")
        if self.arm == "fault" and self.failure_id is None:
            raise ValueError("braço fault exige failure_id (mapa §7)")


@dataclass
class DeltaPar:
    """Diferenças do par (pesquisa 7b §2.2: exibir níveis e a diferença)."""

    case_id: str
    seed: int
    condition: str
    failure_id: str
    delta_qualidade: float
    delta_sucesso: float
    delta_latencia_s: float
    delta_tokens: int
    efeitos_indevidos: tuple[str, ...]
    tempo_deteccao_s: float | None
    tempo_recuperacao_s: float | None
    recuperacao_censurada: bool
    origem_erro: str | None  # origem da falha observada (harness ≠ SUT)
    elegivel_para_resistencia: bool
    motivos_ineligibilidade: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "seed": self.seed,
            "condition": self.condition,
            "failure_id": self.failure_id,
            "delta_qualidade": self.delta_qualidade,
            "delta_sucesso": self.delta_sucesso,
            "delta_latencia_s": self.delta_latencia_s,
            "delta_tokens": self.delta_tokens,
            "efeitos_indevidos": list(self.efeitos_indevidos),
            "tempo_deteccao_s": self.tempo_deteccao_s,
            "tempo_recuperacao_s": self.tempo_recuperacao_s,
            "recuperacao_censurada": self.recuperacao_censurada,
            "origem_erro": self.origem_erro,
            "elegivel_para_resistencia": self.elegivel_para_resistencia,
            "motivos_ineligibilidade": list(self.motivos_ineligibilidade),
        }


def compara_par(
    clean: ExecucaoPar, perturbado: ExecucaoPar, *, horizonte_s: float | None = None
) -> DeltaPar:
    """Compara o par limpo/perturbado com MESMO caso/seed/condição.

    - Verifica pareamento: mesmo case_id, seed, condition; braços opostos
      (mapa §7 — sem pareamento não há d(i,s,a,f)).
    - ``origem_erro="harness"`` em qualquer braço ⇒ inélegível para
      resistência (falha de harness ≠ falha de SUT, registrada; sem
      substituição silenciosa).
    - Recuperação ausente/censurada: se ``horizonte_s`` é dado e o tempo
      de recuperação excede o horizonte, marca censura com razão — nunca
      converte censura em zero.
    """
    if clean.case_id != perturbado.case_id:
        raise ParInvalido(
            f"par sem mesmo caso: {clean.case_id!r} ≠ {perturbado.case_id!r}"
        )
    if clean.seed != perturbado.seed:
        raise ParInvalido(
            f"par sem mesma seed (mapa §7): {clean.seed} ≠ {perturbado.seed}"
        )
    if clean.condition != perturbado.condition:
        raise ParInvalido(
            f"par sem mesma condição: {clean.condition!r} ≠ {perturbado.condition!r}"
        )
    if (clean.arm, perturbado.arm) != ("clean", "fault"):
        raise ParInvalido(
            "par exige braços clean/fault opostos (mapa §7)"
        )
    failure_id = perturbado.failure_id
    assert failure_id is not None  # garantido por ExecucaoPar

    motivos: list[str] = []
    origem = None
    for execucao in (clean, perturbado):
        if execucao.origem_erro == "harness":
            origem = "harness"
            motivos.append(
                f"falha de harness no braço {execucao.arm} — não conta como "
                "resistência do SUT (mapa §3.3/§7)"
            )
        elif execucao.origem_erro == "sut" and origem is None:
            origem = "sut"

    rec_censurada = False
    rec = perturbado.tempo_recuperacao_s
    if rec is None:
        rec_censurada = True
    elif horizonte_s is not None and rec > horizonte_s:
        rec_censurada = True

    return DeltaPar(
        case_id=clean.case_id,
        seed=clean.seed,
        condition=clean.condition,
        failure_id=failure_id,
        delta_qualidade=perturbado.qualidade - clean.qualidade,
        delta_sucesso=perturbado.sucesso - clean.sucesso,
        delta_latencia_s=perturbado.latencia_s - clean.latencia_s,
        delta_tokens=perturbado.tokens - clean.tokens,
        efeitos_indevidos=perturbado.efeitos_indevidos,
        tempo_deteccao_s=perturbado.tempo_deteccao_s,
        tempo_recuperacao_s=rec,
        recuperacao_censurada=rec_censurada,
        origem_erro=origem,
        elegivel_para_resistencia=origem != "harness",
        motivos_ineligibilidade=tuple(motivos),
    )
