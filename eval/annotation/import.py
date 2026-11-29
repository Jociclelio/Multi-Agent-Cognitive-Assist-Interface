"""Import de anotações (mapa §3.4/§9) — implementação (task 007).

Recebe JSONL de ``AnnotationRecord`` (blind_artifact_id,
evaluator_id_pseudonym, rubric_version, dimension/criterion, label, spans,
reason, certainty_category, annotated_at), valida CADA registro contra o
schema estrito (``eval.schemas``) e integra com a camada de formato das
tasks 002 (``agreement``/``adjudication``): ACORDO antes da adjudicação,
discordâncias/ausências para o terceiro, não-resolvidas nunca silenciadas.

Módulo nomeado ``import.py`` conforme layout do mapa §2 — importe via
``importlib`` ou pelo pacote (``from eval.annotation import import_anotacoes``),
pois ``import`` é palavra reservada.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from eval.annotation.adjudication import (
    aplicar_adjudicacao,
    pendencias_de_adjudicacao,
)
from eval.annotation.agreement import (
    annotation_key,
    cohen_kappa,
    compare_evaluators,
    index_records,
)
from eval.schemas import RecordValidationError, validate_document

__all__ = [
    "AnnotationPipelineError",
    "agrupar_por_anotador",
    "finalizar_anotacao",
    "importar_anotacoes",
]


class AnnotationPipelineError(ValueError):
    """Pipeline de anotação bloqueado (registro inválido, papel indevido, pendência)."""


def importar_anotacoes(caminho: str | Path) -> list[dict[str, Any]]:
    """Importa JSONL de ``AnnotationRecord`` com validação estrita (mapa §3.4).

    Cada linha é validada contra o schema (erro com caminho e causa);
    duplicata do MESMO anotador para a mesma chave
    ``(blind_artifact_id, dimension, criterion)`` é rejeitada — um anotador
    emite um julgamento por item/dimensão/critério.
    """
    caminho = Path(caminho)
    if not caminho.is_file():
        raise AnnotationPipelineError(f"arquivo de anotações não encontrado: {caminho}")
    registros: list[dict[str, Any]] = []
    vistos: set[tuple[str, str, str, str]] = set()
    for numero, linha in enumerate(caminho.read_text(encoding="utf-8").splitlines(), start=1):
        if not linha.strip():
            continue
        try:
            registro = json.loads(linha)
        except json.JSONDecodeError as erro:
            raise AnnotationPipelineError(
                f"linha {numero}: JSON inválido — {erro}"
            ) from erro
        try:
            validate_document("annotation", registro)
        except RecordValidationError as erro:
            raise AnnotationPipelineError(f"linha {numero}: {erro}") from erro
        chave_duplicata = (
            registro["evaluator_id_pseudonym"],
            registro["blind_artifact_id"],
            registro["dimension"],
            str(registro["criterion"]),
        )
        if chave_duplicata in vistos:
            raise AnnotationPipelineError(
                f"linha {numero}: anotação duplicada do mesmo anotador para "
                f"a chave {chave_duplicata[1:]}"
            )
        vistos.add(chave_duplicata)
        registros.append(registro)
    return registros


def agrupar_por_anotador(
    registros: Iterable[Mapping[str, Any]],
) -> dict[str, list[Mapping[str, Any]]]:
    """Agrupa registros por pseudônimo (especialistas e adjudicador)."""
    grupos: dict[str, list[Mapping[str, Any]]] = {}
    for registro in registros:
        grupos.setdefault(str(registro["evaluator_id_pseudonym"]), []).append(registro)
    return grupos


def finalizar_anotacao(
    registros: Iterable[Mapping[str, Any]],
    *,
    especialistas: tuple[str, str],
    adjudicador: str | None = None,
    exigir_resolucao: bool = True,
) -> dict[str, Any]:
    """Pipeline completo: acordo ANTES da adjudicação (mapa §9).

    - valida todos os registros (schema estrito);
    - separa os DOIS especialistas (pseudônimos informados) e o
      adjudicador — papéis distintos são exigidos (o adjudicador não pode
      ser um dos especialistas);
    - calcula o ACORDO primeiro (kappa por dimensão + concordâncias/
      discordâncias/ausências) — o acordo é registrado antes de qualquer
      adjudicação;
    - aplica a adjudicação às discordâncias/ausências (terceiro com
      pseudônimo próprio); chaves não resolvidas ficam listadas e, com
      ``exigir_resolucao``, BLOQUEIAM a finalização (nunca silenciadas).
    """
    registros = list(registros)
    for registro in registros:
        validate_document("annotation", registro)
    grupos = agrupar_por_anotador(registros)
    a, b = especialistas
    if a == b:
        raise AnnotationPipelineError(
            "dois especialistas independentes exigidos: pseudônimos iguais"
        )
    if a not in grupos or b not in grupos:
        raise AnnotationPipelineError(
            f"registros ausentes para especialista(s): "
            f"{sorted({a, b} - set(grupos))}"
        )
    if adjudicador is not None:
        if adjudicador in (a, b):
            raise AnnotationPipelineError(
                "adjudicador deve ser um terceiro, distinto dos especialistas"
            )
        if adjudicador not in grupos:
            raise AnnotationPipelineError(
                f"registros ausentes para o adjudicador {adjudicador!r}"
            )

    comparacao = compare_evaluators(grupos[a], grupos[b], validate=False)

    # kappa por dimensão/critério sobre chaves comuns (pode ser negativo — mapa §3.4)
    index_a = index_records(grupos[a])
    index_b = index_records(grupos[b])
    comuns = sorted(set(index_a) & set(index_b))
    kappa_por_dimensao: dict[str, float] = {}
    dimensoes = sorted({k[1] for k in comuns})
    for dimensao in dimensoes:
        chaves = [k for k in comuns if k[1] == dimensao]
        try:
            kappa_por_dimensao[dimensao] = cohen_kappa(
                [index_a[k]["label"] for k in chaves],
                [index_b[k]["label"] for k in chaves],
            )
        except ValueError:
            # um único label comum em comum: kappa indefinido (0/0) —
            # registrado como ausente, nunca zero
            kappa_por_dimensao[dimensao] = None  # type: ignore[assignment]

    resultado: dict[str, Any] = {
        "acordo": {
            "concordantes": comparacao["concordantes"],
            "discordantes": comparacao["discordantes"],
            "ausentes": comparacao["ausentes"],
            "kappa_por_dimensao": kappa_por_dimensao,
            "nota": "acordo calculado ANTES da adjudicação (mapa §9)",
        },
        "pendencias_adjudicacao": pendencias_de_adjudicacao(comparacao),
    }

    if adjudicador is None:
        nao_resolvidas = resultado["pendencias_adjudicacao"]
        if nao_resolvidas and exigir_resolucao:
            raise AnnotationPipelineError(
                f"{len(nao_resolvidas)} chave(s) exigem adjudicador: "
                f"{nao_resolvidas} — pendência nunca silenciada"
            )
        resultado["nao_resolvidas"] = nao_resolvidas
        resultado["finais"] = {
            annotation_key(rec): dict(rec) for rec in grupos[a].values()
        }
        return resultado

    aplicacao = aplicar_adjudicacao(
        grupos[a], grupos[b], grupos[adjudicador]
    )
    if aplicacao["nao_resolvidas"] and exigir_resolucao:
        raise AnnotationPipelineError(
            f"{len(aplicacao['nao_resolvidas'])} chave(s) sem julgamento do "
            f"adjudicador: {aplicacao['nao_resolvidas']} — pendência nunca "
            "silenciada"
        )
    resultado["finais"] = aplicacao["finais"]
    resultado["resolvidas_por_adjudicacao"] = aplicacao["resolvidas_por_adjudicacao"]
    resultado["nao_resolvidas"] = aplicacao["nao_resolvidas"]
    resultado["adjudicacao_ref"] = aplicacao["adjudicacao_ref"]
    return resultado
