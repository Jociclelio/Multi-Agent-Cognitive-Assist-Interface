"""Potência e precisão do desenho (mapa §9) — interface (task 007).

Piloto APENAS em dev: simular diferenças pareadas/cluster em grids de
variância/correlação e G; estimar precisão/potência para efeito relevante
definido com os autores. Se 30 trajetórias forem insuficientes, ampliar
antes de congelar ou declarar exploratório por recursos.

NÃO calcular potência pós-hoc (mapa §9) — a checagem abaixo recusa
explicitamente. A simulação de potência do piloto é da task 009; aqui fica
só a interface declarada (trivial, sem implementação).
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "PowerError",
    "interface_piloto_potencia",
    "negar_potencia_pos_hoc",
]


class PowerError(RuntimeError):
    """Erro de política de potência (mapa §9)."""


def negar_potencia_pos_hoc(*args: object, **kwargs: object) -> None:
    """Recusa cálculo de potência pós-hoc (mapa §9).

    Potência calculada DEPOIS de ver os resultados não informa o desenho e
    não legitima N amostrado: qualquer chamada é um erro de política.
    """
    raise PowerError(
        "potência pós-hoc é proibida (mapa §9): estimar precisão/potência "
        "só na simulação do piloto (task 009), antes do congelamento"
    )


def interface_piloto_potencia(
    *,
    grids_variancia: list[float] | None = None,
    grids_correlacao: list[float] | None = None,
    grids_g: list[int] | None = None,
    efeito_relevante: float | None = None,
) -> dict[str, Any]:
    """Interface da simulação de potência do piloto (implementada na task 009).

    Somente declara a interface: grids de variância/correlação e G, e o
    efeito relevante DEFINIDO COM OS AUTORES antes da simulação. Nenhuma
    simulação roda aqui; potência nunca é calculada pós-hoc.
    """
    if efeito_relevante is None:
        raise ValueError(
            "efeito relevante deve ser definido com os autores antes da "
            "simulação do piloto (mapa §9)"
        )
    return {
        "implementado": False,
        "tarefa": "009 (piloto apenas dev)",
        "grids_variancia": grids_variancia or [],
        "grids_correlacao": grids_correlacao or [],
        "grids_g": grids_g or [],
        "efeito_relevante": efeito_relevante,
        "nota": (
            "se 30 trajetórias forem insuficientes, ampliar antes de "
            "congelar ou declarar exploratório por recursos (mapa §9); "
            "não calcular potência pós-hoc"
        ),
    }
