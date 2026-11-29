"""Clusters de análise (mapa §4/§9) — implementação (task 007).

Clusters = componentes de parentesco do grafo documento↔item↔trajetória
(componentes conexos calculados por ``eval.audit.compute_components``,
task 002). Preferir trajetórias sem fontes compartilhadas entre clusters;
se a separação produz poucos componentes, o LIMITE é relatado e a análise
usa por componente — sem fingir 30 estudantes independentes. Disciplina é
estrato, não unidade amostral.

A unidade de reamostragem do bootstrap é o cluster (trajetória/família),
NUNCA o caso ou o turno: turnos de uma mesma trajetória não são amostras
independentes (mapa §9).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from eval.audit import AuditItem, compute_components

__all__ = [
    "atribuir_clusters",
    "verificar_separacao_clusters",
]


def atribuir_clusters(
    registros: Iterable[Mapping[str, Any]],
    itens: Mapping[str, AuditItem],
) -> list[dict[str, Any]]:
    """Atribui ``cluster_id`` (componente de parentesco) a cada registro.

    ``registros``: runs/trajetórias/casos com ``item_id`` (o nó do grafo ao
    qual pertencem). O componente vem de ``compute_components`` sobre os
    itens auditados. Registro com ``item_id`` fora do grafo é ERRO: cluster
    desconhecido não é silenciado nem improvisado.
    """
    componentes = compute_components(list(itens.values()))
    membro_para_cluster: dict[str, str] = {}
    for cluster_id, membros in componentes.items():
        for membro in membros:
            membro_para_cluster[membro] = cluster_id
    saida: list[dict[str, Any]] = []
    for registro in registros:
        item_id = registro.get("item_id")
        if item_id not in membro_para_cluster:
            raise ValueError(
                f"registro com item_id {item_id!r} fora do grafo de "
                "parentesco: cluster desconhecido não pode ser silenciado"
            )
        saida.append({**dict(registro), "cluster_id": membro_para_cluster[item_id]})
    return saida


def verificar_separacao_clusters(
    clusters_com_fontes: Mapping[str, Iterable[str]],
    *,
    minimo_confortavel: int = 2,
) -> dict[str, Any]:
    """Declara o limite quando a separação produz poucos componentes (mapa §4).

    ``clusters_com_fontes``: cluster_id → hashes de fontes compartilhadas
    do cluster. Sobposição de fontes entre clusters é reportada (preferir
    trajetórias sem fontes compartilhadas entre clusters). Com menos de
    ``minimo_confortavel`` clusters, o resultado marca ``limite_declarado``
    — o relatório deve usar análise por componente e NÃO fingir N
    estudantes independentes.
    """
    fonte_para_clusters: dict[str, set[str]] = {}
    for cluster, fontes in clusters_com_fontes.items():
        for fonte in fontes:
            fonte_para_clusters.setdefault(fonte, set()).add(cluster)
    compartilhadas = {
        fonte: sorted(c)
        for fonte, c in fonte_para_clusters.items()
        if len(c) > 1
    }
    g = len(clusters_com_fontes)
    return {
        "g_clusters": g,
        "fontes_compartilhadas_entre_clusters": compartilhadas,
        "limite_declarado": g < minimo_confortavel,
        "nota": (
            "poucos componentes: relatar o limite e usar análise por "
            "componente, sem fingir 30 estudantes independentes (mapa §4); "
            "turnos de uma mesma trajetória nunca são amostras independentes"
        )
        if g < minimo_confortavel
        else "clusters por componente de parentesco (mapa §4)",
    }
