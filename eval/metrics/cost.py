"""Métricas de custo (mapa §9) — implementação (task 007).

- **Latência** — tempo até terminal em TODAS as tentativas (fila incluída);
  conclusão é CENSURADA nos timeouts: o quantil não identificável é
  reportado como tal (``value=None`` com ``missing_reason``), nunca
  imputado. p50/p95 nunca são calculados só de sucessos — o denominador é
  completo (falhas e timeouts incluídos, censura indicada).
- **Tokens** — todas as chamadas e reparos, sem somar raciocínio duas
  vezes (os contadores de entrada já são não sobrepostos; documento isso
  como pré-condição).
- **Energia** — N/A sem medidor/contador identificado, com motivo
  registrado (mapa §9).
- **RSS/VRAM** — amostradas a 100 ms (inicial) com LIMITAÇÃO DE PICO
  declarada: o máximo amostrado pode subestimar o pico real entre amostras.
- **Custo SUT vs custo de avaliação** — SEPARADOS, nunca somados sem
  declaração de preço/horizonte (energia N/A não é comparável).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

__all__ = [
    "energia",
    "latencia_p50_p95",
    "pico_recursos",
    "separar_custos",
    "tokens_totais",
]


def _percentil(valores_ordenados: Sequence[float], q: float) -> float:
    """Percentil com interpolação linear (mesma definição para p50 e p95)."""
    if not valores_ordenados:
        raise ValueError("sem valores para percentil")
    if not 0.0 < q < 1.0:
        raise ValueError(f"quantil fora de (0,1): {q!r}")
    pos = q * (len(valores_ordenados) - 1)
    baixo = math.floor(pos)
    alto = math.ceil(pos)
    if baixo == alto:
        return valores_ordenados[baixo]
    frac = pos - baixo
    return valores_ordenados[baixo] * (1 - frac) + valores_ordenados[alto] * frac


def latencia_p50_p95(
    tempos: Sequence[float | None],
    *,
    censurados: Sequence[bool] | None = None,
) -> dict[str, Any]:
    """p50/p95 do tempo até terminal com denominador completo (mapa §9).

    ``tempos`` cobre TODAS as tentativas elegíveis — falhas e timeouts
    incluídos; conclusão é censurada nos timeouts (``None`` ou o paralelo
    booleano ``censurados``). Um quantil q é IDENTIFICÁVEL só se o número
    de conclusões observadas alcança o posto do quantil no denominador
    completo (``n_concluidos >= ceil(q * n_total)``): com censura acima
    disso, o quantil não é identificável e é reportado como tal — nunca
    calculado só de sucessos nem imputado.

    Retorna também a taxa de timeout e a proporção de censura (mapa §9:
    indicar distribuição censurada e proporção de timeout).
    """
    n_total = len(tempos)
    if censurados is not None and len(censurados) != n_total:
        raise ValueError(
            f"censura ({len(censurados)}) e tempos ({n_total}) de tamanhos diferentes"
        )
    mask_censura = (
        list(censurados)
        if censurados is not None
        else [t is None for t in tempos]
    )
    concluidos = sorted(
        float(t)
        for t, censurado in zip(tempos, mask_censura, strict=True)
        if t is not None and not censurado
    )
    n_concluidos = len(concluidos)
    n_censurados = n_total - n_concluidos

    def quantil(q: float, nome: str) -> dict[str, Any]:
        posto = math.ceil(q * n_total)
        if n_concluidos >= posto and n_total > 0:
            return {
                "name": nome,
                "numerator": None,
                "denominator": n_total,
                "value": _percentil(concluidos, q),
                "unit": "s",
                "eligible": True,
                "missing_reason": None,
                "censura": {
                    "censurados": n_censurados,
                    "total": n_total,
                    "nota": "denominador completo; conclusões censuradas nos timeouts",
                },
            }
        return {
            "name": nome,
            "numerator": None,
            "denominator": n_total,
            "value": None,
            "unit": "s",
            "eligible": False,
            "missing_reason": "quantil_nao_identificavel_censura",
            "censura": {
                "censurados": n_censurados,
                "total": n_total,
                "nota": (
                    "quantil não identificável com a censura observada "
                    "(mapa §9) — reportado como tal, nunca imputado"
                ),
            },
        }

    resultado = {
        "denominador_completo": n_total,
        "concluidos": n_concluidos,
        "p50": quantil(0.50, "latencia_p50"),
        "p95": quantil(0.95, "latencia_p95"),
    }
    resultado["taxa_timeout"] = (
        {
            "name": "taxa_timeout",
            "numerator": n_censurados,
            "denominator": n_total,
            "value": n_censurados / n_total if n_total else None,
            "unit": "taxa",
            "eligible": bool(n_total),
            "missing_reason": None if n_total else "denominador_zero",
        }
    )
    return resultado


def tokens_totais(contadores: Mapping[str, Any]) -> dict[str, Any]:
    """Tokens de TODAS as calls e reparos (mapa §9).

    ``contadores`` agrega campos não sobrepostos (ex.: prefill/decode das
    chamadas e dos reparos). Pré-condição declarada: raciocínio NÃO é
    somado duas vezes — quem produz o contador garante a não sobreposição
    (o runner da task 003 já acumula o ``usage`` do TurnResult assim).
    Campos ausentes não são inventados: a soma cobre exatamente os campos
    presentes, listados no resultado para auditoria.
    """
    campos = sorted(contadores)
    total = 0
    for campo in campos:
        valor = contadores[campo]
        if not isinstance(valor, (int, float)) or isinstance(valor, bool):
            raise ValueError(
                f"contador de tokens {campo!r} não numérico: {valor!r}"
            )
        total += valor
    return {
        "name": "tokens_totais",
        "numerator": None,
        "denominator": None,
        "value": total,
        "unit": "tokens",
        "eligible": True,
        "missing_reason": None,
        "campos_somados": campos,
        "nota": "todas as calls e reparos; raciocínio não somado duas vezes",
    }


def energia(*, medidor: str | None = None) -> dict[str, Any]:
    """Energia: N/A sem medidor identificado, com motivo (mapa §9)."""
    if medidor is None:
        return {
            "name": "energia",
            "numerator": None,
            "denominator": None,
            "value": None,
            "unit": "N/A",
            "eligible": False,
            "missing_reason": "sem_medidor_ou_contador_identificado_mapa_9",
        }
    return {
        "name": "energia",
        "numerator": None,
        "denominator": None,
        "value": None,
        "unit": "N/A",
        "eligible": False,
        "missing_reason": (
            f"medidor {medidor!r} declarado; leitura só na execução real "
            "(nenhum valor simulado nesta task)"
        ),
        "medidor": medidor,
    }


def pico_recursos(amostras: Iterable[Mapping[str, Any]], *, intervalo_ms: int = 100) -> dict[str, Any]:
    """RSS/VRAM amostradas com limitação de pico declarada (mapa §9).

    ``amostras``: leituras com ``rss_bytes`` e/ou ``vram_bytes``. O pico
    reportado é o máximo AMOSTRADO — com intervalo de 100 ms (inicial),
    picos entre amostras podem ser perdidos: a limitação é declarada no
    resultado (limite inferior do pico real), nunca apresentada como pico
    exato.
    """
    amostras = [dict(a) for a in amostras]
    if not amostras:
        return {
            "rss_pico_bytes": None,
            "vram_pico_bytes": None,
            "n_amostras": 0,
            "missing_reason": "sem_amostras_de_recursos",
        }
    rss = [a["rss_bytes"] for a in amostras if "rss_bytes" in a]
    vram = [a["vram_bytes"] for a in amostras if "vram_bytes" in a]
    return {
        "rss_pico_bytes": max(rss) if rss else None,
        "vram_pico_bytes": max(vram) if vram else None,
        "n_amostras": len(amostras),
        "intervalo_ms": intervalo_ms,
        "limitacao_pico": (
            f"amostragem a {intervalo_ms} ms (inicial): máximo AMOSTRADO, "
            "limite inferior do pico real entre amostras (mapa §9)"
        ),
    }


def separar_custos(
    custo_sut: Mapping[str, Any], custo_avaliacao: Mapping[str, Any]
) -> dict[str, Any]:
    """Custo SUT e custo de avaliação SEPARADOS (mapa §9).

    Os dois custos são reportados lado a lado, nunca somados: energia N/A
    sem medidor não é comparável com API/elétricidade ignorada; custos
    amortizados declaram preço/horizonte (mapa §9). Conteúdos esperados:
    ``tokens``, ``segundos`` e, quando houver preço declarado, ``preco`` +
    ``horizonte_amortizacao``.
    """
    return {
        "custo_sut": dict(custo_sut),
        "custo_avaliacao": dict(custo_avaliacao),
        "nota": (
            "custos separados, nunca somados sem declaração de preço/"
            "horizonte; energia N/A sem medidor não é comparável (mapa §9)"
        ),
    }
