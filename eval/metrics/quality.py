"""Métricas de qualidade (mapa §6/§9) — implementação (task 007).

Aqui ficam as métricas de sucesso calculadas a partir de tentativas
elegíveis (mapa §5/§6, seções 5–6 do protocolo de avaliação para coerência
das definições):

- **TSR de rota** — essenciais todos satisfeitos + terminal correto,
  dividido por tentativas elegíveis. Sucesso de tarefa exige TODOS os
  critérios essenciais da rota e terminal correto; não basta texto
  entregue. Abstinência correta e diagnóstico correto de agenda inviável
  são sucesso (mapa §5 do protocolo); a classificação desses casos vem da
  tentativa de entrada, não recalculada aqui.
- **TSR longitudinal** — trajetória só passa quando as dependências
  críticas estão íntegras em TODAS as sessões; valor da trajetória = média
  das 5 seeds; média entre clusters com PESOS PREDEFINIDOS (nunca pesos
  derivados dos próprios dados).
- **Tool-use correctness em quatro níveis separados** — parse/schema,
  seleção/intenção, argumentos/domínio e efeito observado; taxa e falhas
  por etapa, nunca fundidos em um único número.

Formato ``MetricRecord`` (mapa §3.4): ``value=None`` com ``missing_reason``
quando o denominador é zero — nunca zero automático. Nenhum valor aqui é
resultado medido: os cálculos são implementação, executados só na campanha
futura (task 010/011).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

__all__ = [
    "NIVEIS_TOOL_USE",
    "tsr_longitudinal",
    "tsr_longitudinal_macro",
    "tsr_longitudinal_micro",
    "tsr_rota",
    "tsr_por_w",
    "tool_use_correctness",
]


def _razao(
    numerador: int, denominador: int, *, unidade: str, nome: str
) -> dict[str, Any]:
    """Razão no formato MetricRecord: denominador zero → value=None."""
    if denominador == 0:
        return {
            "name": nome,
            "numerator": numerador,
            "denominator": denominador,
            "value": None,
            "unit": unidade,
            "eligible": False,
            "missing_reason": "denominador_zero_nenhuma_tentativa_elegivel",
        }
    return {
        "name": nome,
        "numerator": numerador,
        "denominator": denominador,
        "value": numerador / denominador,
        "unit": unidade,
        "eligible": True,
        "missing_reason": None,
    }


def tsr_rota(tentativas: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """TSR de rota (mapa §9): essenciais todos satisfeitos + terminal correto.

    Cada tentativa é um dicionário com:

    - ``elegivel`` (bool) — tentativa que entra no denominador; tentativa
      inelegível (ex.: falha de harness, mapa §3.3) fica fora do cálculo e é
      contada em ``inelegiveis`` para o relatório (nunca silenciada);
    - ``essenciais_satisfeitos`` (bool ou lista de bool por critério) —
      TODOS os critérios essenciais da rota; lista vazia é tratada como
      tentativa sem critérios definidos e rejeitada (não há sucesso vago);
    - ``terminal_correto`` (bool).

    Abstinência correta / diagnóstico correto já chegam classificados como
    sucesso pela tentativa (mapa §5 do protocolo de avaliação); este módulo
    não reclassifica.
    """
    elegiveis = [dict(t) for t in tentativas if t.get("elegivel", True)]
    inelegiveis = sum(1 for t in tentativas if not t.get("elegivel", True))
    numerador = 0
    for t in elegiveis:
        essenciais = t["essenciais_satisfeitos"]
        if isinstance(essenciais, (list, tuple)):
            if not essenciais:
                raise ValueError(
                    "tentativa sem critérios essenciais definidos: sucesso "
                    "não pode ser afirmado nem negado sem a rota essencial"
                )
            essenciais_ok = all(bool(e) for e in essenciais)
        else:
            essenciais_ok = bool(essenciais)
        if essenciais_ok and bool(t["terminal_correto"]):
            numerador += 1
    resultado = _razao(numerador, len(elegiveis), unidade="taxa", nome="tsr_rota")
    resultado["inelegiveis_fora_do_denominador"] = inelegiveis
    return resultado


def _valor_trajetoria(sessoes: Sequence[Mapping[str, Any]]) -> float:
    """Trajetória passa só com dependências críticas íntegras em TODAS as sessões.

    Valor da trajetória = média das seeds (cada seed vale 1 se TODAS as
    sessões daquela seed passam, 0 caso contrário) — mapa §9.
    """
    if not sessoes:
        raise ValueError("trajetória sem sessões: TSR longitudinal indefinido")
    por_seed: dict[Any, list[bool]] = {}
    for sessao in sessoes:
        if "dependencias_criticas_ok" not in sessao:
            raise ValueError(
                "sessão sem julgamento de dependências críticas: "
                "falta não pode virar sucesso silencioso"
            )
        por_seed.setdefault(sessao.get("seed"), []).append(
            bool(sessao["dependencias_criticas_ok"])
        )
    return sum(all(v) for v in por_seed.values()) / len(por_seed)


def tsr_longitudinal(
    trajetorias: Iterable[Mapping[str, Any]], *, pesos: Mapping[str, float]
) -> dict[str, Any]:
    """TSR longitudinal completa (mapa §9): por trajetória, macro e micro.

    - ``trajetorias``: cada uma com ``trajetoria_id``, ``cluster_id`` e
      ``sessoes`` (lista com ``seed`` e ``dependencias_criticas_ok``);
    - ``pesos``: pesos PREDEFINIDOS por cluster (mapa §9 — média entre
      clusters com pesos predefinidos). Cluster sem peso predefinido é
      erro: o peso não pode ser escolhido depois de ver os dados.

    Retorna o valor por trajetória, o macro (média ponderada entre
    clusters com os pesos predefinidos) e o micro (média não ponderada
    entre trajetórias). Denominador vazio → ``value=None`` com razão.
    """
    valores: list[dict[str, Any]] = []
    for traj in trajetorias:
        valores.append(
            {
                "trajetoria_id": traj["trajetoria_id"],
                "cluster_id": traj["cluster_id"],
                "value": _valor_trajetoria(traj["sessoes"]),
            }
        )
    if not valores:
        return {
            "name": "tsr_longitudinal",
            "por_trajetoria": [],
            "macro": _razao(0, 0, unidade="taxa", nome="tsr_longitudinal_macro"),
            "micro": _razao(0, 0, unidade="taxa", nome="tsr_longitudinal_micro"),
            "pesos_usados": {},
            "nota": "pesos de cluster são PREDEFINIDOS, nunca derivados dos dados",
        }

    # média ponderada entre clusters com pesos predefinidos
    por_cluster: dict[str, list[float]] = {}
    for v in valores:
        por_cluster.setdefault(v["cluster_id"], []).append(v["value"])
    faltando = sorted(set(por_cluster) - set(pesos))
    if faltando:
        raise ValueError(
            f"cluster(s) sem peso predefinido: {faltando} — pesos entre "
            "clusters devem ser definidos ANTES de ver os dados (mapa §9)"
        )
    soma_peso = sum(pesos[c] for c in por_cluster)
    if soma_peso <= 0:
        raise ValueError("soma dos pesos predefinidos deve ser positiva")
    macro = sum(
        pesos[c] * (sum(vals) / len(vals)) for c, vals in por_cluster.items()
    ) / soma_peso
    micro = sum(v["value"] for v in valores) / len(valores)
    return {
        "name": "tsr_longitudinal",
        "por_trajetoria": valores,
        "macro": {
            "name": "tsr_longitudinal_macro",
            "numerator": None,
            "denominator": None,
            "value": macro,
            "unit": "taxa",
            "eligible": True,
            "missing_reason": None,
        },
        "micro": {
            "name": "tsr_longitudinal_micro",
            "numerator": None,
            "denominator": None,
            "value": micro,
            "unit": "taxa",
            "eligible": True,
            "missing_reason": None,
        },
        "pesos_usados": {c: pesos[c] for c in sorted(por_cluster)},
        "nota": "pesos de cluster são PREDEFINIDOS, nunca derivados dos dados",
    }


def tsr_longitudinal_macro(
    trajetorias: Iterable[Mapping[str, Any]], *, pesos: Mapping[str, float]
) -> dict[str, Any]:
    """Somente o estimando macro ponderado (usado pelo bootstrap por cluster)."""
    completo = tsr_longitudinal(trajetorias, pesos=pesos)
    return completo["macro"]


def tsr_longitudinal_micro(
    trajetorias: Iterable[Mapping[str, Any]], *, pesos: Mapping[str, float]
) -> dict[str, Any]:
    """Somente o estimando micro (usado pelo bootstrap por cluster)."""
    completo = tsr_longitudinal(trajetorias, pesos=pesos)
    return completo["micro"]


def tsr_por_w(
    tentativas_por_w: Mapping[str, Iterable[Mapping[str, Any]]]
) -> dict[str, Any]:
    """TSR agregada por W (mapa §9), com macro (média não ponderada) e micro.

    ``tentativas_por_w`` mapeia cada W (ex.: ``W01``) à sua lista de
    tentativas no mesmo formato de ``tsr_rota``. Macro = média não
    ponderada dos TSR por W (só de W com denominador > 0; W sem tentativas
    elegíveis fica N/A com razão, não entra na média com valor zero).
    """
    por_w: dict[str, dict[str, Any]] = {
        w: tsr_rota(tents) for w, tents in tentativas_por_w.items()
    }
    definidos = [m["value"] for m in por_w.values() if m["value"] is not None]
    if definidos:
        macro: dict[str, Any] = {
            "name": "tsr_macro_por_w",
            "numerator": None,
            "denominator": None,
            "value": sum(definidos) / len(definidos),
            "unit": "taxa",
            "eligible": True,
            "missing_reason": None,
        }
    else:
        macro = {
            "name": "tsr_macro_por_w",
            "numerator": None,
            "denominator": None,
            "value": None,
            "unit": "taxa",
            "eligible": False,
            "missing_reason": "nenhum_W_com_tentativas_elegiveis",
        }
    total_num = sum(m["numerator"] for m in por_w.values() if m["value"] is not None)
    total_den = sum(
        m["denominator"] for m in por_w.values() if m["value"] is not None
    )
    micro = _razao(total_num, total_den, unidade="taxa", nome="tsr_micro_por_w")
    micro["name"] = "tsr_micro_por_w"
    return {"por_w": por_w, "macro": macro, "micro": micro}


#: Quatro níveis de tool-use correctness (mapa §5) — SEMPRE separados.
NIVEIS_TOOL_USE: tuple[str, ...] = (
    "parse_schema",
    "selecao_intencao",
    "argumentos_dominio",
    "efeito_observado",
)


def tool_use_correctness(chamadas: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Tool-use correctness em quatro níveis separados (mapa §5/§9).

    Cada chamada informa um booleano por nível (``parse_schema``,
    ``selecao_intencao``, ``argumentos_dominio``, ``efeito_observado``);
    taxa e contagem de falhas são reportadas POR ETAPA — os níveis nunca
    são fundidos em um único número (mapa §5 do protocolo: "quatro níveis
    separados"). Chamada sem um dos níveis é erro (nível ausente não é
    sucesso silencioso).
    """
    contadores: dict[str, dict[str, int]] = {
        nivel: {"ok": 0, "falhas": 0} for nivel in NIVEIS_TOOL_USE
    }
    total = 0
    for chamada in chamadas:
        total += 1
        for nivel in NIVEIS_TOOL_USE:
            if nivel not in chamada:
                raise ValueError(
                    f"chamada sem o nível {nivel!r} de tool-use correctness: "
                    "nível ausente não pode contar como sucesso"
                )
            if bool(chamada[nivel]):
                contadores[nivel]["ok"] += 1
            else:
                contadores[nivel]["falhas"] += 1
    por_nivel: dict[str, dict[str, Any]] = {}
    for nivel in NIVEIS_TOOL_USE:
        ok = contadores[nivel]["ok"]
        den = ok + contadores[nivel]["falhas"]
        registro = _razao(
            ok, den, unidade="taxa", nome=f"tool_use_{nivel}"
        )
        registro["falhas"] = contadores[nivel]["falhas"]
        por_nivel[nivel] = registro
    return {
        "por_nivel": por_nivel,
        "total_chamadas": total,
        "nota": "níveis separados por exigência do mapa §5; nunca fundidos",
    }
