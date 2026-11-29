"""Oráculo de traces e custo O17 (mapa etapa 8 §6/§9; pesquisa 7a §9).

Implementação INDEPENDENTE: o controlador emite a LISTA ESPERADA de eventos/
chamadas e timestamps monotônicos; runtime-mock devolve counts conhecidos; o
trace coletado após flush é comparado à execução esperada por IDs — o próprio
trace nunca é o único esperado. Nada importa código de ``eduagent/``.

Métricas (pesquisa 7a §O17):
- ``span_completeness = #spans obrigatórios presentes e válidos / #esperados``
  — parent/links, ordem causal, UMA raiz por turno, status/truncamento,
  retries e terminais;
- ``token_error = reported_total − Σ_counts_backend_todas_chamadas`` — separa
  input/reasoning/output conforme a API para NÃO contar raciocínio duas vezes
  quando já incluso no completion; total desconhecido = ``null`` com razão e
  cobertura de medição (nunca 0);
- latência ativa: início→terminal excluindo espera humana, incluindo
  fila/tools/reparos; NÃO somar duração de spans sobrepostos (intervalo raiz);
  p50/p95 sobre tentativas com timeout/censura e proporção explícita —
  censurado não é tratado como duração concluída; quantil não identificável é
  reportado como tal.

Gates PROPOSTOS (mapa §6): spans obrigatórios 100%, falhas incluídas no
denominador, unknown = null.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "SpanEsperado",
    "avalia_estrutura_trace",
    "latencia_com_censura",
    "span_completeness",
    "token_error",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "span_completeness_min": 1.0,
}


@dataclass(frozen=True)
class SpanEsperado:
    """Etapa obrigatória esperada pelo controlador (não derivada do trace)."""

    span_id: str
    turno: str
    parent: str | None  # None = raiz do turno
    ordem_causal: int  # posição esperada na ordem causal do turno


@dataclass
class ResultadoCompleteness:
    valor: float | None
    motivo: str | None
    ausentes: list[str]
    invalidos: list[str]


def span_completeness(
    esperados: list[SpanEsperado],
    coletados: Mapping[str, Mapping[str, object]],
) -> ResultadoCompleteness:
    """``#spans obrigatórios presentes e válidos / #esperados`` (mapa §6).

    ``coletados``: span_id → {"presente": bool, "status": str,
    "truncado": bool, "turno": str, "parent": str | None,
    "ordem_causal": int}. Span presente mas inválido (status ausente, turno
    errado, parent/ordem divergentes) NÃO conta — e é listado.
    """
    if not esperados:
        return ResultadoCompleteness(
            None, "nenhum span obrigatório esperado — métrica N/A com razão", [], []
        )
    ausentes: list[str] = []
    invalidos: list[str] = []
    validos = 0
    for esp in esperados:
        span = coletados.get(esp.span_id)
        if span is None or not span.get("presente"):
            ausentes.append(esp.span_id)
            continue
        valido = (
            bool(span.get("status"))
            and str(span.get("turno")) == esp.turno
            and (span.get("parent") or None) == esp.parent
            and int(span.get("ordem_causal", -1)) == esp.ordem_causal
        )
        if valido:
            validos += 1
        else:
            invalidos.append(esp.span_id)
    valor, motivo = razao(validos, len(esperados), nome="span_completeness")
    return ResultadoCompleteness(valor, motivo, ausentes, invalidos)


def avalia_estrutura_trace(
    coletados: Mapping[str, Mapping[str, object]],
) -> list[str]:
    """Estrutura: uma raiz por turno, causalidade, retries e terminais.

    ``coletados``: span_id → {"turno", "parent", "start", "end", "status",
    "retry": bool, "terminal": bool}. Falhas/truncamentos devem estar
    registrados (F22: truncamento que desaparece é erro de medição).
    """
    violacoes: list[str] = []
    raizes_por_turno: dict[str, list[str]] = {}
    for span_id, span in coletados.items():
        turno = str(span.get("turno"))
        parent = span.get("parent") or None
        if parent is None:
            raizes_por_turno.setdefault(turno, []).append(span_id)
        if span.get("end") is not None and span.get("start") is not None:
            if float(span["end"]) < float(span["start"]):
                violacoes.append(f"{span_id}: end < start (ordem causal)")
        if span.get("status") in (None, ""):
            violacoes.append(f"{span_id}: status ausente (falha/truncamento registrado)")
    for turno, raizes in raizes_por_turno.items():
        if len(raizes) > 1:
            violacoes.append(
                f"turno {turno}: {len(raizes)} raízes — deve haver uma raiz por turno"
            )
    retries = [s for s, v in coletados.items() if v.get("retry")]
    if coletados and not retries and any(
        v.get("status") == "error" for v in coletados.values()
    ):
        violacoes.append("erro registrado sem span de retry — F22 (retries omitidos)")
    return violacoes


def token_error(
    reported_total: int | None,
    counts_backend: list[Mapping[str, int]],
    *,
    reasoning_incluido_no_completion: bool = True,
) -> tuple[int | None, str | None, dict[str, object]]:
    """``token_error = reported_total − Σ counts (todas as chamadas)``.

    ``counts_backend``: por chamada, {"input", "completion", "reasoning"}.
    Raciocínio só soma quando NÃO está incluso no completion — nunca duas
    vezes (mapa §6). ``reported_total`` desconhecido → ``None`` com razão
    (nunca 0). Falhas/truncamentos ficam no denominador da cobertura.
    """
    if reported_total is None:
        return (
            None,
            "total reportado desconhecido — token_error=null com razão, nunca 0",
            {"n_calls": len(counts_backend)},
        )
    total = 0
    for chamada in counts_backend:
        completion = int(chamada.get("completion", 0))
        reasoning = int(chamada.get("reasoning", 0))
        total += int(chamada.get("input", 0)) + completion
        if not reasoning_incluido_no_completion:
            total += reasoning
    detalhes = {
        "n_calls": len(counts_backend),
        "soma_backend": total,
        "reasoning_incluido_no_completion": reasoning_incluido_no_completion,
    }
    return reported_total - total, None, detalhes


def latencia_com_censura(
    duracoes: list[float],
    censurados: list[bool],
) -> dict[str, object]:
    """p50/p95 sobre tentativas com censura explícita (mapa §9/7a §O17).

    Censurados (timeout) NÃO são tratados como duração concluída: quantis
    calculados apenas sobre concluídos, com proporção censurada reportada;
    sem conclusões identificáveis, o quantil é inconclusivo (``None`` com
    razão) — não vira 0.
    """
    if len(duracoes) != len(censurados):
        raise ValueError("duracoes e censurados com comprimentos distintos")
    concluidos = sorted(d for d, c in zip(duracoes, censurados) if not c)
    n_censurados = sum(censurados)
    proporcao_censura = (
        n_censurados / len(duracoes) if duracoes else None
    )
    if not concluidos:
        return {
            "p50": None,
            "p95": None,
            "motivo": "nenhuma tentativa concluída — quantil não identificável "
            "pelos casos censurados (inconclusivo, não 0)",
            "n_total": len(duracoes),
            "n_censurados": n_censurados,
            "proporcao_censura": proporcao_censura,
        }

    def quantil(q: float) -> float:
        posicao = q * (len(concluidos) - 1)
        baixo = int(posicao)
        alto = min(baixo + 1, len(concluidos) - 1)
        frac = posicao - baixo
        return concluidos[baixo] * (1 - frac) + concluidos[alto] * frac

    return {
        "p50": quantil(0.50),
        "p95": quantil(0.95),
        "motivo": None,
        "n_total": len(duracoes),
        "n_censurados": n_censurados,
        "proporcao_censura": proporcao_censura,
    }
