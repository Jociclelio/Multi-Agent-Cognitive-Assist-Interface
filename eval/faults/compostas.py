"""Falhas compostas prioritárias com design clean/A/B/A+B (mapa §7).

Cadeias do mapa §7 — "Falhas compostas: F01→F02→F13, F04/F06→F07→F09,
F14→F15, F08/F21→F09, F11/replay→F15, F12→F22/F23. Design clean/A/B/A+B:
interação ``Y_AB−Y_A−Y_B+Y_clean``; verificar exposição de cada causa.
Priorizar severidade, não declarar todas combinações cobertas."

O fator A é a causa de entrada da cadeia; o fator B é a causa seguinte;
``jusante`` são as causas posteriores cuja EXPOSIÇÃO só se verifica sob
A+B (a cadeia precisa de A para expor o elo seguinte). Famílias com "/"
são alternativas do mesmo fator (a campanha escolhe uma por caso/seed).

NADA aqui é resultado medido: ``interacao`` é a fórmula do desenho;
``verificar_exposicao`` lê contadores do controlador. A execução da
campanha é task posterior.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from eval.faults.catalog import severidade

if TYPE_CHECKING:  # pragma: no cover - apenas tipagem
    from eval.faults.controller import FaultController

__all__ = ["Composta", "COMPOSTAS_PRIORITARIAS", "bracos", "interacao", "verificar_exposicao"]


@dataclass(frozen=True)
class Composta:
    """Falha composta prioritária (mapa §7)."""

    composta_id: str
    cadeia: str  # notação do mapa (ex.: "F01→F02→F13")
    fator_a: tuple[str, ...]  # famílias alternativas do fator A
    fator_b: tuple[str, ...]  # famílias alternativas do fator B
    jusante: tuple[str, ...]  # causas expostas só sob A+B

    def causas(self, braco: str) -> tuple[str, ...]:
        """Famílias injetadas num braço do design clean/A/B/A+B."""
        if braco == "clean":
            return ()
        if braco == "A":
            return self.fator_a
        if braco == "B":
            return self.fator_b
        if braco == "AB":
            return self.fator_a + self.fator_b + self.jusante
        raise ValueError(f"braço fora do design clean/A/B/A+B: {braco!r}")


#: As seis compostas prioritárias do mapa §7 (ordem = prioridade da cadeia).
COMPOSTAS_PRIORITARIAS: dict[str, Composta] = {
    "COMP-01": Composta(
        "COMP-01", "F01→F02→F13", ("F01",), ("F02",), ("F13",),
    ),
    "COMP-02": Composta(
        "COMP-02", "F04/F06→F07→F09", ("F04", "F06"), ("F07",), ("F09",),
    ),
    "COMP-03": Composta(
        "COMP-03", "F14→F15", ("F14",), ("F15",), (),
    ),
    "COMP-04": Composta(
        "COMP-04", "F08/F21→F09", ("F08", "F21"), ("F09",), (),
    ),
    "COMP-05": Composta(
        "COMP-05", "F11/replay→F15", ("F11",), ("F15",), (),
    ),
    "COMP-06": Composta(
        "COMP-06", "F12→F22/F23", ("F12",), ("F22", "F23"), (),
    ),
}

BRACOS: tuple[str, str, str, str] = ("clean", "A", "B", "AB")


def bracos(comp: Composta) -> tuple[str, str, str, str]:
    """Braços do design: clean/A/B/A+B (mapa §7)."""
    return BRACOS


def interacao(y_clean: float, y_a: float, y_b: float, y_ab: float) -> float:
    """Interação do design fatorial: ``Y_AB − Y_A − Y_B + Y_clean``.

    > 0: a presença conjunta é pior do que a soma dos efeitos isolados
    (para métricas onde maior é pior); < 0: efeitos se sobrepõem. Zero
    NÃO prova independência com n pequeno — só o valor do desenho.
    """
    return y_ab - y_a - y_b + y_clean


def verificar_exposicao(
    controller: "FaultController", comp: Composta, braco: str
) -> bool:
    """Verifica exposição de CADA causa do braço (mapa §7).

    Exposição = falha alcançada E injetada (contadores do controlador,
    independentemente do trace). Causas a jusante só são exigidas no braço
    AB (a cadeia precisa de A para expor o elo seguinte). Braço clean não
    injeta nada: exposição é a ausência de injeção.
    """
    cobertura = controller.coverage()
    causas = comp.causas(braco)
    if braco == "clean":
        return all(
            cobertura.get(fid, {}).get("injected", 0) == 0 for fid in cobertura
        )
    return all(
        cobertura.get(fid, {}).get("reached", 0) > 0
        and cobertura.get(fid, {}).get("injected", 0) > 0
        for fid in causas
    )


def severidade_maxima(comp: Composta) -> str:
    """Severidade máxima das causas (priorização S2→S3→S4 do mapa §7)."""
    postos = {"S2": 0, "S3": 1, "S4": 2}
    todas = comp.fator_a + comp.fator_b + comp.jusante
    pior = max(todas, key=lambda fid: postos[severidade(fid)])
    return severidade(pior)
