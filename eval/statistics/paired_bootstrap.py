"""Bootstrap pareado por cluster (mapa §9) — implementação (task 007).

Unidade de reamostragem = CLUSTER (trajetória/família) — NUNCA o caso ou o
turno: turnos de uma mesma trajetória não são amostras independentes.
B=10.000 inicial e seed 2026 são PROPOSTAS (mapa §9: "inicial"), a validar
por simulação de piloto (task 009) — não são constantes sagradas nem
resultados. Em cada reamostragem, TODAS as seeds/casos/condições/arms do
cluster vão juntos; o estimando recalcula micro ratios ou macro conforme
o estimando. IC95% PERCENTIL é o default, a validar em piloto — não BCa
sobre turnos.

Poucos clusters e/ou zero eventos podem produzir IC DEGENERADO: o limite é
declarado, nunca convertido em risco 0 ou efeito real.

Regra de amostra insuficiente (mapa §9): se a amostra não sustentar a
estimativa, reporta-se o IC e o resultado INCONCLUSIVO — nunca certificar.

Margem de compactação PROPOSTA .03 em taxa composta ("emitiu e passou
essenciais"), justificada como tolerância de engenharia e a CONFIRMAR com
especialistas antes do congelamento — nenhuma tolerância em violação
crítica. Preservação: IC unilateral 95% de Δcompactação deve ficar acima
de −.03 E custo diminuir. p > .05 NÃO demonstra equivalência (a checagem
recusa equivalência por p).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

__all__ = [
    "B_PADRAO_PROPOSTO",
    "MARGEM_COMPACTACAO_PROPOSTA",
    "SEED_PADRAO_PROPOSTA",
    "EstimandoIndefinido",
    "afirmar_equivalencia_por_p",
    "agregar_micro",
    "bootstrap_pareado_cluster",
    "checar_preservacao_compactacao",
    "decidir_estimativa",
]


class EstimandoIndefinido(Exception):
    """Estimando não identificável na reamostragem (ex.: denominador zero)."""


#: PROPOSTA do mapa §9 ("B=10.000 inicial") — validar em piloto (task 009).
B_PADRAO_PROPOSTO = 10_000
#: PROPOSTA do mapa §9 ("seed 2026") — a congelar junto com B no piloto.
SEED_PADRAO_PROPOSTA = 2026
#: PROPOSTA do mapa §9 (margem de compactação ".03") — A CONFIRMAR com
#: especialistas ANTES do congelamento; não é tolerância em violação
#: crítica (nenhuma tolerância lá).
MARGEM_COMPACTACAO_PROPOSTA = 0.03

_ENSAIO = (
    "valores propostos pelo mapa §9, a validar/congelar no piloto "
    "(task 009) — não são constantes sagradas nem resultados"
)


def agregar_micro(
    clusters: Sequence[Mapping[str, Any]],
    numerador_fn: Callable[[Mapping[str, Any]], int],
    denominador_fn: Callable[[Mapping[str, Any]], int],
) -> float:
    """Micro ratio: razão somada sobre os clusters recebidos.

    Cada cluster entra com TODOS os seus seeds/casos/condições/arms juntos
    (a unidade nunca é quebrada); o denominador zero em TODOS os clusters
    torna o estimando indefinido (``value=None`` nunca é zero automático —
    mapa §3.4).
    """
    num = sum(numerador_fn(c) for c in clusters)
    den = sum(denominador_fn(c) for c in clusters)
    if den == 0:
        raise EstimandoIndefinido("denominador zero em todos os clusters")
    return num / den


def bootstrap_pareado_cluster(
    estimando: Callable[[Sequence[Mapping[str, Any]]], float],
    clusters: Sequence[Mapping[str, Any]],
    *,
    b: int = B_PADRAO_PROPOSTO,
    seed: int = SEED_PADRAO_PROPOSTA,
    nivel: float = 0.95,
) -> dict[str, Any]:
    """Bootstrap pareado POR CLUSTER com IC percentil (mapa §9).

    - ``clusters``: lista de payloads; cada payload carrega todas as
      seeds/casos/condições/arms do cluster e viaja INTEIRO para cada
      reamostragem (unidade = trajetória/família).
    - ``estimando``: função que calcula o estimando (micro ratio somado ou
      macro) sobre uma lista de clusters; deve levantar
      ``EstimandoIndefinido`` quando não identificável na reamostragem.
    - ``b``/``seed``: propostas do mapa §9 (10.000/2026), marcadas como
      ensaio; o RNG do bootstrap é SEPARADO por propósito (mapa §5).
    - IC percentil ao nível informado (0.95 default) — default A VALIDAR
      por simulação de piloto; não BCa sobre turnos.

    Resample com estimando indefinido são contados (nunca descartados em
    silêncio); se nenhuma reamostragem produz estimando, o IC não existe.
    Distribuição degenerada (todas iguais) → ``degenerado=True`` com nota
    de limite (não risco 0, não efeito real).
    """
    if b < 1:
        raise ValueError(f"B deve ser >= 1, recebido {b!r}")
    if not 0.0 < nivel < 1.0:
        raise ValueError(f"nível de confiança fora de (0,1): {nivel!r}")
    if not clusters:
        raise EstimandoIndefinido("nenhum cluster para reamostrar")

    try:
        ponto = float(estimando(clusters))
    except EstimandoIndefinido:
        return {
            "ponto": None,
            "ic_inferior": None,
            "ic_superior": None,
            "b": b,
            "seed": seed,
            "nivel": nivel,
            "metodo": "percentil",
            "unidade": "cluster (trajetória/família)",
            "resamples_indefinidos": b,
            "degenerado": True,
            "eligible": False,
            "missing_reason": "estimando_indefinido_na_amostra_original",
            "ic_percentil_default_a_validar_em_piloto": True,
            "ensaio": _ENSAIO,
            "nota_limite": (
                "estimando não identificável na amostra original: IC não "
                "existe — declarar limite, nunca risco 0 (mapa §9)"
            ),
        }
    rng = random.Random(seed)
    valores: list[float] = []
    indefinidos = 0
    for _ in range(b):
        reamostra = [clusters[rng.randrange(len(clusters))] for _ in clusters]
        try:
            valores.append(float(estimando(reamostra)))
        except EstimandoIndefinido:
            indefinidos += 1
    if not valores:
        return {
            "ponto": ponto,
            "ic_inferior": None,
            "ic_superior": None,
            "b": b,
            "seed": seed,
            "nivel": nivel,
            "metodo": "percentil",
            "unidade": "cluster (trajetória/família)",
            "resamples_indefinidos": indefinidos,
            "degenerado": True,
            "eligible": False,
            "missing_reason": "estimando_indefinido_em_todas_as_reamostragens",
            "ic_percentil_default_a_validar_em_piloto": True,
            "ensaio": _ENSAIO,
        }

    valores.sort()
    alfa = 1.0 - nivel
    def percentil_amostral(q: float) -> float:
        pos = q * (len(valores) - 1)
        baixo = math.floor(pos)
        alto = math.ceil(pos)
        if baixo == alto:
            return valores[baixo]
        frac = pos - baixo
        return valores[baixo] * (1 - frac) + valores[alto] * frac

    degenerado = valores[0] == valores[-1]
    return {
        "ponto": ponto,
        "ic_inferior": percentil_amostral(alfa / 2),
        "ic_superior": percentil_amostral(1 - alfa / 2),
        "b": b,
        "seed": seed,
        "nivel": nivel,
        "metodo": "percentil",
        "unidade": "cluster (trajetória/família)",
        "resamples_indefinidos": indefinidos,
        "degenerado": degenerado,
        "eligible": True,
        "missing_reason": None,
        "ic_percentil_default_a_validar_em_piloto": True,
        "ensaio": _ENSAIO,
        "nota_limite": (
            "IC degenerado: declarar limite (poucos clusters/zero eventos), "
            "nunca risco 0 nem efeito real — mapa §9"
        )
        if degenerado
        else None,
    }


def checar_preservacao_compactacao(
    ic_delta_compactacao: Mapping[str, Any],
    *,
    custo_diminuiu: bool,
    margem: float = MARGEM_COMPACTACAO_PROPOSTA,
) -> dict[str, Any]:
    """Margem de não-inferioridade da compactação (mapa §9).

    Preservação afirmada só quando:

    1. o LIMITE INFERIOR do IC unilateral 95% de Δcompactação (taxa
       composta "emitiu e passou essenciais") fica ACIMA de −margem
       (proposta .03, A CONFIRMAR com especialistas antes do congelamento);
    2. o custo DIMINUIU.

    Nenhuma tolerância em violação crítica: esta margem nunca se aplica a
    violações. O IC passado deve ser o limite inferior unilateral; se o
    chamador passar um IC bilateral, o limite inferior é usado e isso é
    registrado.
    """
    if margem <= 0:
        raise ValueError(f"margem deve ser positiva, recebida {margem!r}")
    inferior = ic_delta_compactacao.get("ic_inferior")
    if inferior is None:
        return {
            "preservada": False,
            "limite_inferior_ic": None,
            "margem": margem,
            "custo_diminuiu": custo_diminuiu,
            "motivo": "IC de Δcompactação não identificável — não preservada",
        }
    return {
        "preservada": bool(inferior > -margem and custo_diminuiu),
        "limite_inferior_ic": inferior,
        "margem": margem,
        "custo_diminuiu": custo_diminuiu,
        "regra": (
            "preservação exige IC unilateral 95% de Δcompactação acima de "
            f"−{margem} E custo diminuído (mapa §9)"
        ),
        "ensaio": (
            f"margem {margem} é proposta, A CONFIRMAR com especialistas "
            "antes do congelamento — não tolerância em violação crítica"
        ),
    }


def afirmar_equivalencia_por_p(
    p: float, *, alpha: float = 0.05
) -> dict[str, Any]:
    """Recusa equivalência demonstrada por p > .05 (mapa §9).

    p > .05 NÃO demonstra equivalência: ausência de significância não é
    evidência de igualdade. A equivalência só pode ser afirmada pelo
    procedimento de margem (``checar_preservacao_compactacao``) — esta
    checagem recusa SEMPRE a alegação baseada em p.
    """
    return {
        "equivalencia_por_p": False,
        "p": p,
        "alpha": alpha,
        "motivo": (
            "p > .05 não demonstra equivalência (mapa §9); use o IC de "
            "não-inferioridade com margem, não o p-valor"
        ),
    }


def decidir_estimativa(
    ic: Mapping[str, Any],
    *,
    nulo: float = 0.0,
) -> dict[str, Any]:
    """Regra de amostra insuficiente (mapa §9): IC + inconclusivo, nunca certificar.

    Com IC contendo o valor nulo, o resultado é INCONCLUSIVO — reporta-se o
    IC, nunca um certificado de igualdade/benefício. A certificação de
    benefício vem só da regra conjunta primária (``multiplicity``); aqui a
    saída é descritiva.
    """
    inferior = ic.get("ic_inferior")
    superior = ic.get("ic_superior")
    if inferior is None or superior is None:
        decisao = "inconclusivo"
        motivo = "IC não identificável — amostra não sustenta a estimativa"
    elif inferior <= nulo <= superior:
        decisao = "inconclusivo"
        motivo = (
            "IC contém o valor nulo: resultado inconclusivo, reportar o IC "
            "e NUNCA certificar (mapa §9)"
        )
    elif inferior > nulo:
        decisao = "efeito_positivo_sugerido"
        motivo = "IC inteiramente acima do nulo (sugestivo; certificação só pela regra conjunta)"
    else:
        decisao = "efeito_negativo_sugerido"
        motivo = "IC inteiramente abaixo do nulo (sugestivo; certificação só pela regra conjunta)"
    return {
        "decisao": decisao,
        "ic_inferior": inferior,
        "ic_superior": superior,
        "motivo": motivo,
        "certificado": False,
        "nota": "nunca certificar com amostra que não sustenta a estimativa (mapa §9)",
    }
