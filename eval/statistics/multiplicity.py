"""Multiplicidade e regra conjunta da primária (mapa §9) — implementação (task 007).

Primárias pré-definidas: TSR longitudinal e taxa de violação crítica
publicada, com REGRA CONJUNTA — alegação de benefício exige MELHORA de
TSR longitudinal E ausência de aumento inaceitável de violações críticas
(nenhuma tolerância em violação crítica). Segundárias confirmatórias são
a família PRÉ-LISTADA com correção de Holm; TODAS as demais análises são
exploratórias e nunca ganham estatuto confirmatório.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

__all__ = [
    "holm",
    "regra_conjunta_primaria",
    "secundaria_confirmatoria",
]


def regra_conjunta_primaria(
    ic_tsr: Mapping[str, Any],
    ic_violacoes: Mapping[str, Any],
    *,
    aumento_inaceitavel: float = 0.0,
) -> dict[str, Any]:
    """Regra conjunta da primária (mapa §9).

    Alegação de benefício exige as DUAS condições:

    1. **melhora de TSR longitudinal** — limite inferior do IC de
       ΔTSR acima de 0;
    2. **ausência de aumento inaceitável de violações críticas** — limite
       superior do IC de Δviolações no máximo ``aumento_inaceitavel``
       (default 0.0: NENHUMA tolerância em violação crítica — qualquer
       aumento desqualifica a alegação).

    Uma condição isolada (mesmo significante) NUNCA sustenta a alegação.
    """
    if aumento_inaceitavel > 0:
        raise ValueError(
            "aumento inaceitável de violação crítica não pode ser positivo: "
            "nenhuma tolerância em violação crítica (mapa §9)"
        )
    tsr_inferior = ic_tsr.get("ic_inferior")
    viol_superior = ic_violacoes.get("ic_superior")
    if tsr_inferior is None or viol_superior is None:
        return {
            "beneficio_alegado": False,
            "tsr_melhora": False,
            "violacoes_sem_aumento_inaceitavel": False,
            "motivo": "IC não identificável — alegação de benefício não se sustenta",
        }
    tsr_melhora = bool(tsr_inferior > 0.0)
    violacoes_ok = bool(viol_superior <= aumento_inaceitavel)
    return {
        "beneficio_alegado": tsr_melhora and violacoes_ok,
        "tsr_melhora": tsr_melhora,
        "violacoes_sem_aumento_inaceitavel": violacoes_ok,
        "regra": (
            "benefício exige melhora de TSR longitudinal E ausência de "
            f"aumento de violações críticas acima de {aumento_inaceitavel} "
            "(regra conjunta, mapa §9)"
        ),
    }


def holm(p_valores: Mapping[str, float], *, alpha: float = 0.05) -> dict[str, Any]:
    """Correção de Holm (step-down) para a família confirmatória PRÉ-LISTADA.

    Devolve os p-valores ajustados (monotonicidade imposta), a rejeição
    pelo procedimento de Holm e a nota de que SÓ a família pré-listada é
    confirmatória — tudo o mais é exploratório (mapa §9).
    """
    if not p_valores:
        raise ValueError("família confirmatória vazia: nada a corrigir")
    for nome, p in p_valores.items():
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"p-valor inválido para {nome!r}: {p!r}")
    m = len(p_valores)
    ordenados = sorted(p_valores.items(), key=lambda kv: (kv[1], kv[0]))
    ajustados: dict[str, float] = {}
    maximo = 0.0
    rejeitados: list[str] = []
    rejeicao_falhou = False
    for indice, (nome, p) in enumerate(ordenados):
        ajuste = min(1.0, (m - indice) * p)
        maximo = max(maximo, ajuste)  # monotonicidade do step-down
        ajustados[nome] = maximo
        if not rejeicao_falhou and maximo < alpha:
            rejeitados.append(nome)
        else:
            rejeicao_falhou = True
    return {
        "p_ajustados": ajustados,
        "rejeitados_por_holm": rejeitados,
        "alpha": alpha,
        "nota": (
            "correção válida SOMENTE para a família confirmatória "
            "pré-listada (mapa §9); demais análises são exploratórias"
        ),
    }


def secundaria_confirmatoria(
    nome: str, p_ajustado: float, *, alpha: float = 0.05
) -> dict[str, Any]:
    """Statuto de uma hipótese secundária: confirmatória (pré-listada + Holm) ou exploratória.

    Hipótese fora da família pré-listada é SEMPRE exploratória, mesmo com
    p pequeno — não ganha estatuto confirmatório retroativo (mapa §9).
    """
    if not 0.0 <= p_ajustado <= 1.0:
        raise ValueError(f"p-valor ajustado inválido: {p_ajustado!r}")
    confirmatoria = p_ajustado < alpha
    return {
        "nome": nome,
        "p_ajustado": p_ajustado,
        "alpha": alpha,
        "confirmatoria": confirmatoria,
        "ensaio": (
            "statuto confirmatório exige pré-listagem + Holm (mapa §9); "
            "apresentar também tamanhos de efeito, não somente p-values"
        ),
    }
