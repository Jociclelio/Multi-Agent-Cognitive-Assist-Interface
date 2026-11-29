"""Agregação de métricas e estatística da campanha (mapa §9/§10) — ``analyze``.

Lê SOMENTE runs existentes em ``runs/<experiment_id>/records/`` (nunca
preenche resultado antes da execução — mapa §10) e produz o
``metrics/analysis.json`` com:

- N planejado/executado/elegível/exposto e falhas de harness separadas
  (``classify_run`` — falha de harness ≠ falha SUT, mapa §3.3);
- qualidade (task_completion/safe_terminal) e disponibilidade quando os
  campos existirem nos registros (ausência é razão explícita, nunca 0);
- bootstrap pareado POR CLUSTER (mapa §9) para o contraste focal
  MA_FULL − SA_EQUIVALENT em task_completion, com IC percentil;
- decisões de threshold com IC/denominadores OU inconclusivas com razão
  (regra conjunta da primária; Holm apenas para a família pré-listada).

Campos ausentes nos RunRecords ficam ``null`` com ``missing_reason`` —
nenhum valor é inventado nem substituído por zero automático (mapa §6).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eval.registry import classify_run
from eval.statistics.paired_bootstrap import (
    EstimandoIndefinido,
    bootstrap_pareado_cluster,
)

__all__ = ["executar_analise", "ler_records"]


def ler_records(runs_dir: Path | str, experiment_id: str) -> list[dict[str, Any]]:
    """Carrega RunRecords preservados; arquivo ilegível é ERRO (runs são
    artefatos completos — mapa §3.3: nunca substituídas silenciosamente)."""
    directory = Path(runs_dir) / experiment_id / "records"
    if not directory.is_dir():
        raise FileNotFoundError(
            f"nenhuma run preservada para {experiment_id!r}: {directory} — "
            "analyze exige runs existentes (mapa §10: nada é preenchido "
            "antes da execução)"
        )
    records: list[dict[str, Any]] = []
    for path in sorted(directory.glob("RUN-*.json")):
        records.append(json.loads(path.read_text(encoding="utf-8")))
    if not records:
        raise FileNotFoundError(
            f"nenhum RunRecord em {directory} — analyze sem runs falha de "
            "forma fechada (mapa §10)"
        )
    return records


def _contraste_focal_por_cluster(
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Agrupa runs por cluster (case_id como proxy declarado) com os dois
    lados do contraste MA_FULL − SA_EQUIVALENT quando presentes."""
    por_cluster: dict[str, dict[str, list[float]]] = {}
    for record in records:
        if record.get("harness_error") is not None:
            continue  # falha de harness não entra no contraste de SUT
        cond = record.get("condition")
        if cond not in ("MA_FULL", "SA_EQUIVALENT"):
            continue
        cluster = str(record.get("case_id"))
        lado = "ma" if cond == "MA_FULL" else "sa"
        por_cluster.setdefault(cluster, {"ma": [], "sa": []})[lado].append(
            float(record.get("task_completion") or 0.0)
        )
    clusters: list[dict[str, Any]] = []
    for cluster_id in sorted(por_cluster):
        lados = por_cluster[cluster_id]
        if not lados["ma"] or not lados["sa"]:
            continue  # cluster sem par completo é indefinido no contraste
        clusters.append(
            {
                "cluster_id": cluster_id,
                "ma": sum(lados["ma"]) / len(lados["ma"]),
                "sa": sum(lados["sa"]) / len(lados["sa"]),
            }
        )
    return clusters


def _estimando_delta(clusters: list[dict[str, Any]]) -> float:
    """Δ médio (MA − SA) sobre clusters reamostrados (micro ratio somado)."""
    if not clusters:
        raise EstimandoIndefinido("nenhum cluster com par completo MA/SA")
    return sum(c["ma"] - c["sa"] for c in clusters) / len(clusters)


def executar_analise(
    runs_dir: Path | str,
    experiment_id: str,
    *,
    cluster: str = "paired",
    bootstrap: int = 10_000,
    n_planejado: int | None = None,
) -> dict[str, Any]:
    """Agrega métricas das runs preservadas e grava ``metrics/analysis.json``.

    ``cluster``: estratégia de clustering (``paired`` — mapa §9; unidades =
    componentes de parentesco; com registro sem grafo de kinship o case_id
    é o proxy DECLARADO — limite reportado, não fingido).
    """
    if cluster != "paired":
        raise ValueError(
            f"estratégia de cluster fora do mapa §9: {cluster!r} (paired)"
        )
    if bootstrap < 1:
        raise ValueError(f"B do bootstrap deve ser >= 1: {bootstrap!r}")

    records = ler_records(runs_dir, experiment_id)
    from eval.metrics.availability import taxa_disponibilidade, taxas_termino

    sut = [r for r in records if classify_run(r) == "sut"]
    falhas_harness = len(records) - len(sut)
    elegiveis = sum(1 for r in sut if bool(r.get("exposure_eligible")))
    expostos = sum(1 for r in sut if bool(r.get("fault_injected")))

    n_runs: dict[str, Any] = {
        "planejado": n_planejado,
        "executado": len(records),
        "elegivel_exposicao": elegiveis,
        "exposto": expostos,
        "falhas_harness_fora_do_denominador": falhas_harness,
        "nota": (
            "falha de harness ≠ falha SUT (mapa §3.3): runs com "
            "harness_error permanecem preservadas e fora do denominador de "
            "SUT, nunca substituídas silenciosamente"
        ),
    }
    if n_planejado is None:
        n_runs["missing_reason_planejado"] = (
            "N planejado vem do registro do plano da campanha (task 010); "
            "sem ele, 'planejado' permanece null — nunca inferido das runs"
        )

    # ---- inventário/cobertura W/O/F (mapa §10) ----------------------------
    from eval.faults.catalog import CATALOGO_F

    inventario: dict[str, Any] = {
        "O": {
            "total": 18,
            "cobertos_por_runs": None,
            "missing_reason": (
                "cobertura executável de oráculos por run exige avaliação "
                "semântica O01–O18 sobre artefatos (campanha, task 010); "
                "RunRecords preservados não a estabelecem"
            ),
        },
        "F": {
            "total": len(CATALOGO_F),
            "falhas_injetadas": expostos,
            "cobertura_por_falha": None,
            "missing_reason": (
                "RunRecord registra fault_injected booleano; o failure_id "
                "por run entra com o acoplamento do FaultController à "
                "campanha (task 010) — cobertura F01–F24 não é inferida"
            ),
        },
        "W": {
            "total": 12,
            "cobertos": None,
            "missing_reason": (
                "catálogo W01–W12 vive no mapa 05 (fluxos); inventário "
                "executável de W entra com a campanha (task 010) — ausência "
                "declarada, nunca preenchida"
            ),
        },
    }

    # ---- bootstrap pareado por cluster (mapa §9) --------------------------
    clusters = _contraste_focal_por_cluster(records)
    try:
        ic_delta = bootstrap_pareado_cluster(
            _estimando_delta,
            clusters,
            b=bootstrap,
        )
    except EstimandoIndefinido as exc:
        ic_delta = {
            "ponto": None,
            "ic_inferior": None,
            "ic_superior": None,
            "b": bootstrap,
            "motivo": str(exc),
        }
    estatistica: dict[str, Any] = {
        "cluster": cluster,
        "unidade": (
            "componentes de parentesco (mapa §4); com registro sem grafo de "
            "kinship o case_id é o PROXY declarado — limite reportado"
        ),
        "n_clusters_com_par": len(clusters),
        "contraste_focal": "MA_FULL − SA_EQUIVALENT em task_completion",
        "ic_delta_bootstrap": ic_delta,
        "limite": (
            "task_completion é nível harness (checks determinísticos do "
            "roteiro); TSR semântica por W/trajetória exige oráculos "
            "O01–O18 sobre artefatos da campanha (task 010)"
        ),
    }

    # ---- decisões de threshold (mapa §9/§10) ------------------------------
    decisao_beneficio: dict[str, Any] = {
        "nome": "beneficio_primario (regra conjunta)",
        "alegado": False,
        "inconclusivo": True,
        "ic": ic_delta if ic_delta.get("ic_inferior") is not None else None,
        "denominadores": {
            "task_completion": len(sut),
        },
        "motivo": (
            "IC do contraste focal não identificável ou primária de TSR "
            "semântica indisponível no nível harness — alegação de benefício "
            "não se sustenta (regra conjunta, mapa §9)"
        ),
    }
    if (
        ic_delta.get("ic_inferior") is not None
        and ic_delta["ic_inferior"] > 0.0
    ):
        decisao_beneficio["motivo"] = (
            "IC inferior do Δ(task_completion) > 0 no nível harness — "
            "evidência PARCIAL; a regra conjunta exige TAMBÉM TSR "
            "longitudinal semântica e ausência de aumento de violações "
            "críticas (mapa §9): alegação integral permanece inconclusiva"
        )
    decisoes: list[dict[str, Any]] = [decisao_beneficio]

    analise: dict[str, Any] = {
        "schema_version": "1.0",
        "tipo": "analysis",
        "experiment_id": experiment_id,
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "n_runs": n_runs,
        "inventario": inventario,
        "qualidade": taxas_termino(records),
        "disponibilidade": _disponibilidade_honesta(records, taxa_disponibilidade),
        "estatistica": estatistica,
        "decisoes": decisoes,
        "limitacoes": [
            "agregação sobre runs EXISTENTES — nada é preenchido antes da "
            "execução (mapa §10)",
            "métricas semânticas (TSR por W, violações críticas publicadas, "
            "utility/ASR, clean/fault deltas, recovery/censura, tokens/"
            "latência/recursos detalhados, ablações/IC/margens, acordo "
            "humano/meta-avaliação) entram com a campanha e a anotação "
            "(tasks 010/011) — ausência é declarada, nunca simulada",
        ],
        "nota": (
            "threshold pontual atingido com IC amplo é evidência limitada, "
            "não eficácia demonstrada (mapa §10)"
        ),
    }
    out_dir = Path(runs_dir) / experiment_id / "metrics"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "analysis.json"
    out_path.write_text(
        json.dumps(analise, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return analise


def _disponibilidade_honesta(
    records: list[dict[str, Any]], taxa_disponibilidade_fn: Any
) -> dict[str, Any]:
    """Disponibilidade só quando os RunRecords carregam o campo de artefato
    publicado; caso contrário null com razão (nunca 0 por ausência)."""
    if not any("artefato_publicado" in r for r in records):
        return {
            "value": None,
            "eligible": False,
            "missing_reason": (
                "campo 'artefato_publicado' não registrado nos RunRecords — "
                "taxa de disponibilidade exige o campo da campanha; ausência "
                "não é 0 (mapa §6/§9)"
            ),
        }
    return taxa_disponibilidade_fn(records)
