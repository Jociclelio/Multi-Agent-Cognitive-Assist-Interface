"""Auditor de parentesco/duplicatas e clusters (mapa etapa 8, §4).

Auditoria exigida antes do congelamento de qualquer split (mapa §4):

- **hashes duplicados** — mesmo SHA-256 em itens distintos é duplicata
  determinística, rejeitada pela auditoria (candidatos por *similaridade*
  exigem revisão humana e não recebem limiar universal inventado aqui);
- **parentesco** — arestas de derivação (``derived_from``) e de fonte
  compartilhada (mesmo hash de fonte) formam o grafo documento↔item↔trajetória;
- **clusters de análise = componentes de parentesco** — componentes conexos do
  grafo, calculados por union-find;
- **splits que nunca repartem parentes** — violação quando um componente
  aparece em mais de um split atribuído;
- **aresta com pai ausente** — qualquer aresta residual ``derived_from`` cujo
  pai não está no grafo é violação registrada (resultado ``failed``): o
  registro de parentesco está quebrado e não pode ser silenciado como
  informativo;
- **refs de ouro presentes no corpus** — vazamento: hash de fonte citada pelo
  ouro que coincide com hash de material do corpus.

Resultado ``failed`` quando há duplicata exata, violação de split, aresta com
pai ausente ou vazamento de ouro; itens sem split atribuído são reportados
como pendência, não como violação. Nada aqui é resultado medido: contagens
são insumo de preparação.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

__all__ = ["AuditItem", "audit_items", "compute_components"]


@dataclass(frozen=True)
class AuditItem:
    """Nó do grafo documento↔item↔trajetória (mapa §4).

    ``split`` usa a nomenclatura canônica do harness (``development``/
    ``validation``/``test``) ou ``None`` quando o item ainda não tem split
    atribuído. ``sha256`` identifica o material/item para detecção de
    duplicatas; ``source_hashes`` lista os hashes das fontes das quais o item
    deriva (parentesco por fonte compartilhada).
    """

    item_id: str
    split: str | None = None
    sha256: str | None = None
    derived_from: tuple[str, ...] = ()
    source_hashes: tuple[str, ...] = ()
    kind: str = "item"  # documento | familia | consulta | tentativa | ...

    def with_split(self, split: str | None) -> "AuditItem":
        return AuditItem(
            item_id=self.item_id,
            split=split,
            sha256=self.sha256,
            derived_from=self.derived_from,
            source_hashes=self.source_hashes,
            kind=self.kind,
        )


class _UnionFind:
    def __init__(self) -> None:
        self._parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self._parent.setdefault(x, x)
        root = x
        while self._parent[root] != root:
            root = self._parent[root]
        while self._parent[x] != root:  # compressão de caminho
            self._parent[x], x = root, self._parent[x]
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            # raiz determinística: o menor ID vence
            if rb < ra:
                ra, rb = rb, ra
            self._parent[rb] = ra


def _kinship_edges(items: Mapping[str, AuditItem]) -> tuple[list[dict[str, str]], _UnionFind]:
    """Arestas de parentesco (derivação, hash duplicado, fonte compartilhada)."""
    edges: list[dict[str, str]] = []
    uf = _UnionFind()
    for item_id, item in items.items():
        for parent in item.derived_from:
            if parent in items:
                uf.union(item_id, parent)
                edges.append(
                    {"kind": "derived_from", "de": item_id, "para": parent}
                )
            else:
                edges.append(
                    {
                        "kind": "derived_from_sem_no",
                        "de": item_id,
                        "para": parent,
                        "nota": "pai ausente do grafo; violação registrada "
                        "pela auditoria",
                    }
                )
    by_hash: dict[str, list[str]] = {}
    for item_id, item in items.items():
        if item.sha256:
            by_hash.setdefault(item.sha256, []).append(item_id)
    for sha, members in sorted(by_hash.items()):
        for other in members[1:]:
            uf.union(members[0], other)
            edges.append(
                {"kind": "hash_duplicado", "de": members[0], "para": other, "hash": sha}
            )
    by_source: dict[str, list[str]] = {}
    for item_id, item in items.items():
        for source in item.source_hashes:
            by_source.setdefault(source, []).append(item_id)
    for source, members in sorted(by_source.items()):
        for other in members[1:]:
            if uf.find(members[0]) != uf.find(other):
                uf.union(members[0], other)
                edges.append(
                    {
                        "kind": "fonte_compartilhada",
                        "de": members[0],
                        "para": other,
                        "hash_fonte": source,
                    }
                )
    return edges, uf


def compute_components(items: Iterable[AuditItem]) -> dict[str, tuple[str, ...]]:
    """Componentes conexos do grafo de parentesco = clusters (mapa §4).

    IDs de cluster determinísticos: ``CLUS-001``... atribuídos pela ordem do
    menor ``item_id`` de cada componente.
    """
    mapping = {item.item_id: item for item in items}
    _, uf = _kinship_edges(mapping)
    groups: dict[str, list[str]] = {}
    for item_id in sorted(mapping):
        groups.setdefault(uf.find(item_id), []).append(item_id)
    ordered = sorted(groups.values(), key=lambda members: members[0])
    return {
        f"CLUS-{index:03d}": tuple(members)
        for index, members in enumerate(ordered, start=1)
    }


def audit_items(
    items: Iterable[AuditItem],
    *,
    gold_source_hashes: Iterable[str] = (),
    corpus_hashes: Mapping[str, str] | None = None,
) -> dict:
    """Executa a auditoria de duplicatas/parentesco do mapa §4.

    ``gold_source_hashes``: hashes das fontes citadas pelo ouro (vazio quando
    não há ouro produzido). ``corpus_hashes``: hash -> material_id do corpus
    depositado, para detectar vazamento de fonte de ouro no corpus.
    """
    mapping = {item.item_id: item for item in items}
    edges, uf = _kinship_edges(mapping)

    duplicates: dict[str, list[str]] = {}
    for item_id, item in mapping.items():
        if item.sha256:
            duplicates.setdefault(item.sha256, []).append(item_id)
    duplicates = {
        sha: members for sha, members in sorted(duplicates.items()) if len(members) > 1
    }

    clusters = compute_components(mapping.values())

    edges_sem_no = [e for e in edges if e["kind"] == "derived_from_sem_no"]

    violations: list[dict] = []
    unassigned: list[str] = []
    for cluster_id, members in clusters.items():
        splits = sorted(
            {mapping[m].split for m in members if mapping[m].split is not None}
        )
        if len(splits) > 1:
            violations.append(
                {
                    "cluster": cluster_id,
                    "membros": sorted(members),
                    "splits": splits,
                    "regra": "parentes nunca são repartidos entre splits (mapa §4)",
                }
            )
        unassigned.extend(
            sorted(m for m in members if mapping[m].split is None)
        )

    gold_leakage: list[dict[str, str]] = []
    gold_hashes = set(gold_source_hashes)
    if corpus_hashes:
        for sha in sorted(gold_hashes & set(corpus_hashes)):
            gold_leakage.append(
                {
                    "hash": sha,
                    "material": corpus_hashes[sha],
                    "regra": "fonte citada pelo ouro não pode estar exposta no "
                    "corpus indexável pelo SUT (mapa §4)",
                }
            )

    failed = bool(duplicates or violations or gold_leakage or edges_sem_no)
    report = {
        "referencia": "fase2/documentos/08_mapa_completo_da_testagem.md, seção 4",
        "resultado": "failed" if failed else "passed",
        "itens": len(mapping),
        "arestas": edges,
        "hashes_duplicados": duplicates,
        "clusters": {
            cluster_id: {
                "membros": sorted(members),
                "splits": sorted(
                    {mapping[m].split for m in members if mapping[m].split is not None}
                ),
                "kinds": sorted({mapping[m].kind for m in members}),
            }
            for cluster_id, members in clusters.items()
        },
        "violacoes_de_split": violations,
        "arestas_com_pai_ausente": [
            {
                "de": edge["de"],
                "pai_ausente": edge["para"],
                "regra": f"aresta derived_from do item '{edge['de']}' aponta "
                f"para o pai ausente '{edge['para']}': o registro de "
                "parentesco está quebrado (mapa §4); corrigir o registro ou "
                "remover a aresta",
            }
            for edge in edges_sem_no
        ],
        "itens_sem_split": sorted(unassigned),
        "gold_no_corpus": gold_leakage,
        "revisao_humana": (
            "candidatos a duplicata por SIMILARIDADE exigem revisão humana sem "
            "limiar universal suposto (mapa §4); esta auditoria calcula apenas "
            "duplicatas exatas por hash e parentesco explícito do registro"
        ),
        "nota": "auditoria de preparação de dados; nada aqui é resultado medido",
    }
    return report
