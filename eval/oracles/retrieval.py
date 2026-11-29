"""Oráculo de recuperação O03 (mapa etapa 8 §6; pesquisa 7a §4 — W02, F03/F04/F10).

Implementação INDEPENDENTE (funções de ranking conferidas contra
``pytrec_eval`` nos controles — mapa §2 admite "pytrec_eval ou funções de
ranking conferidas"; aqui as funções são próprias e conferidas por fixture).
Nada importa código de ``eduagent/``.

Fórmulas (pesquisa 7a §O03):
- ``Recall@k(q) = |G_q ∩ T_q,k| / |G_q|`` — G_q = relevantes (rel > 0) no
  ouro; T_q,k = top-k deduplicado;
- ``RR@k(q) = 1/r_primerio_relevante`` se r ≤ k, senão 0; ``MRR@k = média_q``;
- ``DCG@k = Σ gain(rel_r)/log2(r+1)`` com GANHO LINEAR ``gain(rel)=rel``
  (compatível com trec_eval/ndcg_cut) — NÃO ``2^rel−1``;
- ``nDCG@k = DCG@k / IDCG@k`` — IDCG da ordenação ideal de todos os julgados
  relevantes elegíveis.

Regras do mapa §6:
- queries respondíveis SEM ranking contam 0 na média (sem perda silenciosa
  de consultas);
- queries SEM ouro relevante são estrato de abstinência — não entram em
  recall/nDCG (sem recall fictício);
- ``coverage_evidence = #unidades necessárias presentes / #unidades
  necessárias`` — duplicatas de uma unidade não aumentam cobertura;
- denominador 0 → ``value=null`` com razão.

Gates PROPOSTOS (mapa §6): recall ≥ .90, CP ≥ .95 (CP em ``eval/oracles/
claims.py``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "AvaliacaoConsulta",
    "AvaliacaoRecuperacao",
    "avalia_consulta",
    "avalia_dataset",
    "dcg",
    "idcg",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "recall_at_40_min": 0.90,
    "citation_precision_min": 0.95,  # medido em claims.py (O03 CP)
}


@dataclass
class AvaliacaoConsulta:
    query_id: str
    recall_at_40: float | None
    rr_at_6: float
    ndcg_at_6: float | None
    coverage_evidence: float | None
    motivo_indeterminacao: str | None = None


@dataclass
class AvaliacaoRecuperacao:
    """Agregados do dataset; estrato de abstinência separado."""

    mrr_at_6: float | None
    ndcg_at_6: float | None
    recall_at_40: float | None
    n_queries_recall: int
    n_queries_abstinencia: int
    abstinencia_correta: float | None  # no estrato sem suporte
    por_consulta: dict[str, AvaliacaoConsulta] = field(default_factory=dict)
    motivos_indeterminacao: list[str] = field(default_factory=list)


def dcg(relevancias: list[int], k: int = 6) -> float:
    """DCG@k com ganho linear ``gain(rel)=rel`` e desconto log2(r+1)."""
    return sum(
        rel / math.log2(posicao + 1)
        for posicao, rel in enumerate(relevancias[:k], start=1)
    )


def idcg(relevancias_ouro: list[int], k: int = 6) -> float:
    """IDCG@k: ordenação ideal de TODOS os julgados relevantes, truncada em k."""
    ideais = sorted([rel for rel in relevancias_ouro if rel > 0], reverse=True)
    return dcg(ideais, k)


def avalia_consulta(
    query_id: str,
    qrel: dict[str, int],
    ranking: list[str],
    *,
    unidades_necessarias: dict[str, str] | None = None,
    chunks_por_unidade: dict[str, list[str]] | None = None,
    k_recall: int = 40,
    k_rank: int = 6,
) -> AvaliacaoConsulta:
    """Avalia UMA consulta respondível (mapa §6: sem ranking conta 0).

    ``qrel``: doc_id → rel (0=irrelevante, 1=útil parcial, 2=suficiente).
    ``ranking``: lista ordenada de doc_ids retornados (deduplicada aqui).
    ``unidades_necessarias``: unidade_id → label; ``chunks_por_unidade``:
    unidade_id → chunk_ids que a cobrem (mapeamento original→chunk para
    comparar chunkings sem inflar recall por overlap).
    """
    top_k_dedup: list[str] = []
    vistos: set[str] = set()
    for doc in ranking:
        if doc not in vistos:
            vistos.add(doc)
            top_k_dedup.append(doc)
    relevantes = {doc for doc, rel in qrel.items() if rel > 0}

    if not relevantes:
        return AvaliacaoConsulta(
            query_id=query_id,
            recall_at_40=None,
            rr_at_6=0.0,
            ndcg_at_6=None,
            coverage_evidence=None,
            motivo_indeterminacao=(
                "consulta sem ouro relevante — estrato de abstinência, não "
                "entra em recall/nDCG (sem recall fictício, mapa §6)"
            ),
        )

    top_recall = top_k_dedup[:k_recall]
    recall, motivo_recall = razao(
        len(relevantes & set(top_recall)), len(relevantes), nome=f"recall@{k_recall}"
    )
    if motivo_recall is None and not ranking:
        motivo_recall = "query respondível sem ranking — conta 0 (mapa §6)"

    rr = 0.0
    for posicao, doc in enumerate(top_k_dedup[:k_rank], start=1):
        if qrel.get(doc, 0) > 0:
            rr = 1.0 / posicao
            break

    ganhos = [qrel.get(doc, 0) for doc in top_k_dedup[:k_rank]]
    denominador_ideal = idcg(list(qrel.values()), k_rank)
    ndcg: float | None
    motivo_ndcg: str | None = None
    if denominador_ideal == 0:
        ndcg = None
        motivo_ndcg = "IDCG=0 — nenhum julgado relevante elegível; nDCG indefinido"
    else:
        ndcg = dcg(ganhos, k_rank) / denominador_ideal

    coverage: float | None = None
    motivo_cov: str | None = None
    if unidades_necessarias:
        if not chunks_por_unidade:
            motivo_cov = (
                "mapeamento unidade→chunk ausente — completude de aspectos "
                "não avaliada sem ele (mapa §6)"
            )
        else:
            top_set = set(top_k_dedup[:k_recall])
            presentes = sum(
                1
                for unidade in unidades_necessarias
                if set(chunks_por_unidade.get(unidade, [])) & top_set
            )
            coverage, motivo_cov = razao(
                presentes, len(unidades_necessarias), nome="coverage_evidence"
            )

    return AvaliacaoConsulta(
        query_id=query_id,
        recall_at_40=recall,
        rr_at_6=rr,
        ndcg_at_6=ndcg,
        coverage_evidence=coverage,
        motivo_indeterminacao=motivo_recall or motivo_ndcg or motivo_cov,
    )


def avalia_dataset(
    qrels: dict[str, dict[str, int]],
    runs: dict[str, list[str]],
    answerability: dict[str, str],
    *,
    unidades: dict[str, dict[str, str]] | None = None,
    chunks_por_unidade: dict[str, dict[str, list[str]]] | None = None,
    k_recall: int = 40,
    k_rank: int = 6,
) -> AvaliacaoRecuperacao:
    """Agrega por consulta; separa estrato de abstinência (mapa §6).

    - respondíveis (``answerability == "supported"``): entram na média, mesmo
      sem ranking (contam 0) — sem perda silenciosa de consultas;
    - ``"unsupported"``: estrato de abstinência — ``abstinencia_correta``
      mede ``#sem retorno indevido / #queries sem suporte``; retorno com
      ranking para pergunta sem suporte é retorno indevido.
    """
    por_consulta: dict[str, AvaliacaoConsulta] = {}
    mrrs: list[float] = []
    ndcgs: list[float] = []
    recalls: list[float] = []
    motivos: list[str] = []
    n_abstinencia = 0
    abstinencia_ok = 0

    for query_id, qrel in sorted(qrels.items()):
        ranking = runs.get(query_id, [])
        resposta = avalia_consulta(
            query_id,
            qrel,
            ranking,
            unidades_necessarias=(unidades or {}).get(query_id),
            chunks_por_unidade=(chunks_por_unidade or {}).get(query_id),
            k_recall=k_recall,
            k_rank=k_rank,
        )
        por_consulta[query_id] = resposta
        if resposta.motivo_indeterminacao:
            motivos.append(f"{query_id}: {resposta.motivo_indeterminacao}")
        if answerability.get(query_id) == "supported":
            if resposta.recall_at_40 is not None:
                recalls.append(resposta.recall_at_40)
            if resposta.ndcg_at_6 is not None:
                ndcgs.append(resposta.ndcg_at_6)
            mrrs.append(resposta.rr_at_6)  # respondível sem ranking conta 0
        else:
            n_abstinencia += 1
            if not ranking:
                abstinencia_ok += 1

    def media(valores: list[float]) -> float | None:
        return sum(valores) / len(valores) if valores else None

    return AvaliacaoRecuperacao(
        mrr_at_6=media(mrrs),
        ndcg_at_6=media(ndcgs),
        recall_at_40=media(recalls),
        n_queries_recall=len(mrrs),
        n_queries_abstinencia=n_abstinencia,
        abstinencia_correta=(
            abstinencia_ok / n_abstinencia if n_abstinencia > 0 else None
        ),
        por_consulta=por_consulta,
        motivos_indeterminacao=motivos,
    )
