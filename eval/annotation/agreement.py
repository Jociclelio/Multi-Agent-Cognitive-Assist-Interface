"""Acordo entre anotadores (mapa §9) — formato e comparação (task 002).

Dois especialistas independentes; acordo ANTES da adjudicação (protocolo da
etapa 6, seção 2; mapa §4/§9). Este módulo implementa a camada de **formato**:
emparelha ``AnnotationRecord`` (mapa §3.4) dos dois anotadores por
``(blind_artifact_id, dimension, criterion)``, lista concordâncias,
discordâncias e ausências, e calcula kappa de Cohen por dimensão/critério.

O pipeline completo (export cego com amostragem estratificada, juiz LLM
secundário, controles de paráfrase/length) permanece na task 007. Nenhum
número de acordo aqui é dado real: os testes usam registros sintéticos.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from eval.schemas import RecordValidationError, validate_document

__all__ = [
    "annotation_key",
    "compare_evaluators",
    "cohen_kappa",
    "index_records",
]


def annotation_key(record: Mapping[str, Any]) -> tuple[str, str, str]:
    """Chave de emparelhamento de julgamentos (mapa blind→run fica oculto)."""
    return (record["blind_artifact_id"], record["dimension"], record["criterion"])


def index_records(records: Iterable[Mapping[str, Any]]) -> dict[tuple[str, str, str], Mapping[str, Any]]:
    """Indexa registros por chave de emparelhamento; duplicata exata rejeitada."""
    index: dict[tuple[str, str, str], Mapping[str, Any]] = {}
    for record in records:
        key = annotation_key(record)
        if key in index:
            raise RecordValidationError(
                "AnnotationRecord duplicado para a chave "
                f"{key}: um anotador emite um julgamento por item/dimensão/critério"
            )
        index[key] = record
    return index


def compare_evaluators(
    records_a: Iterable[Mapping[str, Any]],
    records_b: Iterable[Mapping[str, Any]],
    *,
    validate: bool = True,
) -> dict[str, list]:
    """Compara os julgamentos dos dois especialistas (acordo antes da adjudicação).

    Retorna ``concordantes`` (mesmo label), ``discordantes`` (labels divergentes)
    e ``ausentes`` (chave julgada por apenas um dos anotadores) — as duas
    últimas viram pendências de adjudicação (mapa §4/§9).
    """
    index_a = index_records(records_a)
    index_b = index_records(records_b)
    if validate:
        for record in (*index_a.values(), *index_b.values()):
            validate_document("annotation", record)
    keys_a, keys_b = set(index_a), set(index_b)
    concordantes: list[tuple[str, str, str]] = []
    discordantes: list[tuple[str, str, str]] = []
    for key in sorted(keys_a & keys_b):
        if index_a[key]["label"] == index_b[key]["label"]:
            concordantes.append(key)
        else:
            discordantes.append(key)
    return {
        "concordantes": concordantes,
        "discordantes": discordantes,
        "ausentes": sorted(keys_a ^ keys_b),
    }


def cohen_kappa(labels_a: Sequence[Any], labels_b: Sequence[Any]) -> float:
    """Kappa de Cohen por dimensão/critério (mapa §6/O08; §9).

    Kappa pode ser negativo (mapa §3.4) — o valor não é clamped. Sequências
    vazias são erro (não há acordo a medir); quando ambos os anotadores
    emitem exatamente a mesma sequência, kappa = 1.0 (convenção explícita,
    evitando 0/0 na fórmula).
    """
    if len(labels_a) != len(labels_b):
        raise ValueError(
            f"sequências de labels de tamanhos diferentes: {len(labels_a)} != {len(labels_b)}"
        )
    if not labels_a:
        raise ValueError("sem labels para medir acordo")
    if list(labels_a) == list(labels_b):
        return 1.0
    from sklearn.metrics import cohen_kappa_score  # grupo dev (plano 08, item 1)

    return float(cohen_kappa_score(labels_a, labels_b))
