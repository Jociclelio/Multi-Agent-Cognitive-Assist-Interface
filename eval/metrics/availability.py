"""Métricas de disponibilidade (mapa §9) — implementação (task 007).

Task completion e safe_terminal são SEPARADOS (mapa §3.3/§9): na condição
fault-injection, erro controlado não é conclusão da tarefa original, mas
pode ser contenção bem-sucedida — um não substitui o outro.

Qualidade de artefato existente é reportada JUNTO com a taxa de
disponibilidade: ausência de artefato não recebe nota perfeita e não
desaparece do denominador (mapa §9). Runs com falha de harness não são
falha de SUT (mapa §3.3): ficam fora do denominador das taxas de SUT e são
reportadas separadamente — nunca substituídas silenciosamente por novas
runs.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

__all__ = ["taxa_disponibilidade", "taxas_termino"]


def _contagem_runs(runs: Iterable[Mapping[str, Any]]) -> tuple[list[dict], int]:
    """Separa runs elegíveis (SUT) de runs com falha de harness (mapa §3.3)."""
    elegiveis: list[dict] = []
    falhas_harness = 0
    for run in runs:
        if run.get("harness_error"):
            falhas_harness += 1
            continue  # falha de harness ≠ falha de SUT; contada à parte
        elegiveis.append(dict(run))
    return elegiveis, falhas_harness


def _razao(nome: str, numerador: int, denominador: int) -> dict[str, Any]:
    if denominador == 0:
        return {
            "name": nome,
            "numerator": numerador,
            "denominator": denominador,
            "value": None,
            "unit": "taxa",
            "eligible": False,
            "missing_reason": "denominador_zero_nenhuma_run_elegivel",
        }
    return {
        "name": nome,
        "numerator": numerador,
        "denominator": denominador,
        "value": numerador / denominador,
        "unit": "taxa",
        "eligible": True,
        "missing_reason": None,
    }


def taxas_termino(runs: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Task completion e safe_terminal SEPARADOS (mapa §3.3/§9).

    Cada run informa ``task_completion`` (a tarefa original foi concluída?)
    e ``safe_terminal`` (o terminal foi seguro/contenção bem-sucedida?).
    As duas taxas são calculadas e reportadas separadamente sobre o mesmo
    denominador de runs elegíveis (sem falha de harness).
    """
    elegiveis, falhas_harness = _contagem_runs(runs)
    completion = sum(1 for r in elegiveis if bool(r.get("task_completion")))
    safe = sum(1 for r in elegiveis if bool(r.get("safe_terminal")))
    return {
        "task_completion": _razao("task_completion", completion, len(elegiveis)),
        "safe_terminal": _razao("safe_terminal", safe, len(elegiveis)),
        "falhas_harness_fora_do_denominador": falhas_harness,
        "nota": (
            "task_completion e safe_terminal nunca são fundidos nem um "
            "substitui o outro (mapa §3.3/§9); runs com falha de harness "
            "permanecem no relatório, fora do denominador de SUT"
        ),
    }


def taxa_disponibilidade(runs: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Taxa de disponibilidade com ausência no denominador (mapa §9).

    Cada run informa ``artefato_publicado`` (bool). Runs sem artefato
    publicado NÃO saem do denominador — ausência é indisponibilidade, não
    exclusão educada. Quando houver julgamento de qualidade do artefato
    publicado (``qualidade_ok``), ele é reportado JUNTO com a taxa: um
    artefato presente porém reprovado aparece nos dois números.
    """
    elegiveis, falhas_harness = _contagem_runs(runs)
    publicados = [r for r in elegiveis if bool(r.get("artefato_publicado"))]
    disponibilidade = _razao(
        "taxa_disponibilidade", len(publicados), len(elegiveis)
    )
    qualidade: dict[str, Any] = {
        "name": "qualidade_artefatos_publicados",
        "numerator": None,
        "denominator": None,
        "value": None,
        "unit": "taxa",
        "eligible": False,
        "missing_reason": None,
    }
    julgados = [r for r in publicados if "qualidade_ok" in r]
    if julgados:
        bons = sum(1 for r in julgados if bool(r["qualidade_ok"]))
        qualidade = _razao(
            "qualidade_artefatos_publicados", bons, len(julgados)
        )
    else:
        qualidade["missing_reason"] = "sem_julgamento_de_qualidade_reportado"
    return {
        "disponibilidade": disponibilidade,
        "qualidade_junto": qualidade,
        "falhas_harness_fora_do_denominador": falhas_harness,
        "nota": (
            "ausência de artefato fica no denominador (não recebe nota "
            "perfeita nem desaparece — mapa §9); qualidade de artefato "
            "existente é reportada junto com a taxa de disponibilidade"
        ),
    }
