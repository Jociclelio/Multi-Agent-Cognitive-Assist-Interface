"""Infraestrutura comum de métricas dos oráculos O01–O18 (mapa etapa 8 §3.4).

Nenhuma lógica de julgamento vive aqui: este módulo apenas fabrica
``MetricRecord`` conforme o schema estrito de ``eval/schemas/`` com as regras
semânticas do mapa §3.4/§6:

- ``value = numerator/denominator`` quando o denominador é > 0;
- denominador 0 → ``value=null`` com ``missing_reason`` (N/A com motivo),
  NUNCA zero automático;
- métricas definidas mas infinitas (ex.: log loss) → ``value=null`` com
  ``infinite=true`` — a infinidade é serializada como flag, nunca JSON
  Infinity;
- domínios preservados: taxas em [0,1]; CER/WER sem teto; kappa em [-1,1];
  log loss sem teto.

Independência: módulos de oráculo não importam nada de ``eduagent/`` — a
reimplementação parte da especificação (mapa §6/§12 e pesquisa 7a), não do
código avaliado.
"""

from __future__ import annotations

import math
from typing import Mapping

from eval.schemas import RecordValidationError, validate_document

#: Versão comum dos oráculos implementados na task 004 (mapa §3.4).
ORACLE_VERSION = "0.4.0-oracles-o01-o18"


class MetricBuildError(ValueError):
    """Métrica impossível de registrar (denominador inválido, etc.)."""


def build_metric(
    *,
    run_id: str,
    output_id: str,
    name: str,
    numerator: float | int | None,
    denominator: float | int | None,
    unit: str,
    missing_reason: str | None = None,
    critical_error_ids: list[str] | tuple[str, ...] | None = None,
    stratum: str | None = None,
    cluster_id: str | None = None,
    infinite: bool = False,
) -> dict[str, object]:
    """Constrói e valida um ``MetricRecord`` (mapa §3.4).

    ``numerator``/``denominator`` nulos só são aceitos quando a métrica é
    inelegível (``eligible=false``) ou infinita — nesse caso um motivo é
    obrigatório. O registro é validado contra o schema estrito antes de
    retornar; erro de schema levanta :class:`MetricBuildError`.
    """
    if denominator is not None and denominator < 0:
        raise MetricBuildError(
            f"denominador negativo em {name}: {denominator} — contagens e "
            "medidas de métrica nunca são negativas"
        )
    if numerator is not None and denominator not in (None, 0) and numerator < 0:
        raise MetricBuildError(
            f"numerador negativo em {name}: {numerator} — verifique a fórmula"
        )

    record: dict[str, object] = {
        "schema_version": "1.0",
        "run_id": run_id,
        "output_id": output_id,
        "name": name,
        "oracle_version": ORACLE_VERSION,
        "unit": unit,
        "eligible": True,
    }
    value: float | None = None
    reason = missing_reason

    if infinite:
        # Definida mas infinita: flag, nunca JSON Infinity (mapa §3.4).
        value = None
        record["infinite"] = True
        if not reason:
            reason = "métrica definida mas infinita (flag infinite=true)"
    elif denominator in (None, 0):
        # Denominador zero (ou ausente): value=null com razão, nunca 0.
        value = None
        record["eligible"] = False
        if not reason:
            reason = (
                f"denominador zero em {name} — taxa indefinida, não vira "
                "zero automático (mapa §3.4/§6)"
            )
    elif numerator is None:
        value = None
        record["eligible"] = False
        if not reason:
            reason = f"numerador ausente em {name} — medição indisponível"
    else:
        value = float(numerator) / float(denominator)
    record["numerator"] = numerator
    record["denominator"] = denominator
    record["value"] = value
    if reason:
        record["missing_reason"] = reason
    if critical_error_ids:
        record["critical_error_ids"] = list(critical_error_ids)
    if stratum:
        record["stratum"] = stratum
    if cluster_id:
        record["cluster_id"] = cluster_id

    try:
        validate_document("metric", record)
    except RecordValidationError as exc:  # pragma: no cover - guard
        raise MetricBuildError(f"Métrica {name} rejeitada pelo schema: {exc}") from exc
    return record


def razao(
    numerador: float, denominador: float, *, nome: str
) -> tuple[float | None, str | None]:
    """Razão com domínio preservado: ``None`` + motivo em denominador zero.

    Retorna ``(valor, motivo)`` — exatamente um dos dois é não-nulo. Taxas
    ficam em [0,1]; métricas sem teto (CER/WER, log loss) não são truncadas
    pela chamadora.
    """
    if denominador == 0:
        return None, f"denominador zero em {nome} — indefinido, não zero automático"
    return numerador / denominador, None


def logloss_brier(
    probabilidades: list[float], resultados: list[int]
) -> dict[str, object]:
    """Brier binário ``mean((p−y)^2)`` e log loss ``−mean[y ln p + (1−y) ln(1−p)]``.

    Só faz sentido com probabilidades reais (O09: ``estimate=null`` até haver
    modelo probabilístico). Log loss sem teto: quando ``p`` errado extremo
    torna a perda teórica infinita, devolve ``infinite=True`` com
    ``value=None`` — nunca JSON Infinity (mapa §3.4). Sem clipping que
    disfarce o teto: p ∈ {0,1} com resultado divergente é infinito; p ∈
    (0,1) é computado diretamente.
    """
    if not probabilidades or len(probabilidades) != len(resultados):
        return {
            "brier": None,
            "logloss": None,
            "infinite": False,
            "missing_reason": "sem pares (p, y) — nada a medir",
        }
    brier = sum((p - float(y)) ** 2 for p, y in zip(probabilidades, resultados)) / len(
        probabilidades
    )
    infinite = False
    logloss = 0.0
    for p, y in zip(probabilidades, resultados):
        y_f = float(y)
        if p <= 0.0 or p >= 1.0:
            # p extremo: perda teórica é 0 (p=y) ou INFINITA (p≠y) — sem
            # clipping que transforme infinito em número grande registrável.
            if (p <= 0.0 and y_f == 1.0) or (p >= 1.0 and y_f == 0.0):
                infinite = True
                logloss = None
                break
            continue  # p == y extremo: contribuição nula
        termo = -(y_f * math.log(p) + (1.0 - y_f) * math.log(1.0 - p))
        logloss += termo
    if not infinite:
        logloss = logloss / len(probabilidades)
    return {
        "brier": brier,
        "logloss": logloss,
        "infinite": infinite,
        "missing_reason": (
            "log loss infinita: p extremo errado implica perda teórica "
            "infinita — serializada como flag infinite=true, não JSON Infinity"
            if infinite
            else None
        ),
    }

def valida_registro_metrica(record: Mapping[str, object]) -> None:
    """Valida um ``MetricRecord`` externo contra o schema estrito (§3)."""
    validate_document("metric", dict(record))
