"""Adjudicação de discordâncias (mapa §9) — formato (task 002).

Terceiro/adjudicador em discordâncias; decisão registrada com pseudônimo
próprio, ``rubric_version`` e razão — o julgamento do adjudicador é ele mesmo
um ``AnnotationRecord`` (mapa §3.4), referenciado pelo ouro via
``GoldRecord.adjudication_ref`` (mapa §3.2). Rótulos de adjudicação nunca são
retroativos ao ouro de teste (mapa §8: oráculo corrigido em dev, não ajustado
com gold de teste). Implementação completa do pipeline (export cego,
amostragem, juiz LLM) permanece na task 007.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any

from eval.annotation.agreement import annotation_key, compare_evaluators, index_records
from eval.schemas import RecordValidationError, validate_document

__all__ = ["adjudication_ref", "aplicar_adjudicacao", "pendencias_de_adjudicacao"]


def pendencias_de_adjudicacao(comparison: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """Chaves que precisam de terceiro: discordâncias + ausências (mapa §9)."""
    return [
        tuple(key)  # type: ignore[return-value]
        for key in (*comparison["discordantes"], *comparison["ausentes"])
    ]


def adjudication_ref(adjudicator_records: Iterable[Mapping[str, Any]]) -> str:
    """Ref content-addressed do pacote de adjudicação (``sha256:...``).

    O hash cobre os julgamentos do adjudicador em ordem canônica; é a referência
    que ``GoldRecord.adjudication_ref`` carrega (mapa §3.2).
    """
    canonical = json.dumps(
        sorted(
            (json.dumps(record, ensure_ascii=False, sort_keys=True) for record in adjudicator_records)
        ),
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")
    return f"sha256:{hashlib.sha256(canonical).hexdigest()}"


def aplicar_adjudicacao(
    records_a: Iterable[Mapping[str, Any]],
    records_b: Iterable[Mapping[str, Any]],
    records_adj: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """Aplica a adjudicação às discordâncias e devolve os rótulos finais.

    Regras (protocolo da etapa 6, seção 2; mapa §4/§9):

    - acordo dos dois especialistas vale sem adjudicador;
    - toda discordância/ausência exige EXATAMENTE um julgamento do adjudicador
      — faltou, a chave fica ``nao_resolvidas`` (nunca silenciada);
    - o adjudicador não re-julga acordos (registra como excesso).
    """
    index_a = index_records(records_a)
    index_b = index_records(records_b)
    index_adj = index_records(records_adj)
    for record in (*index_a.values(), *index_b.values(), *index_adj.values()):
        validate_document("annotation", record)

    comparison = compare_evaluators(index_a.values(), index_b.values(), validate=False)
    pendencias = set(pendencias_de_adjudicacao(comparison))

    finais: dict[tuple[str, str, str], Mapping[str, Any]] = {}
    nao_resolvidas: list[tuple[str, str, str]] = []
    for key in sorted(set(index_a) | set(index_b)):
        if key not in pendencias:
            finais[key] = index_a[key]
        elif key in index_adj:
            finais[key] = index_adj[key]
        else:
            nao_resolvidas.append(key)

    excesso = sorted(set(index_adj) - pendencias)
    if excesso:
        raise RecordValidationError(
            f"adjudicador re-julgou {len(excesso)} chave(s) em acordo "
            f"(adjudicação é só para discordâncias/ausências): {excesso}"
        )

    return {
        "finais": {annotation_key(rec): rec for rec in finais.values()},
        "resolvidas_por_adjudicacao": sorted(set(index_adj) & pendencias),
        "nao_resolvidas": sorted(nao_resolvidas),
        "adjudicacao_ref": adjudication_ref(index_adj.values()),
        "nota": "rótulos de adjudicação nunca retroativos ao ouro de teste (mapa §8)",
    }
