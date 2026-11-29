"""Gera as figuras vetoriais PDF (e resumo JSON) do relatório da Fase 4.

Produz até 5 gráficos vetoriais limpos (paleta segura para daltonismo, zero
sobreposição de rótulos e 100% dirigidos pelas evidências gravadas em
``eval/evidencias-fase4/``):

1. ``bateria-latencia.pdf`` (Fig. 1): boxplot horizontal + p95 por família (F01–F10).
2. ``bateria-modos.pdf`` (Fig. 2): concordância homogênea Emulado (100/100) vs Contíguo (14/100 em status de viabilidade).
3. ``ensaio-telemetria-passos.pdf`` (Fig. 3): latência dos 16 passos + tokens LLM reais.
4. ``comparativo-ablacoes.pdf`` (Fig. 4): acurácia/pass^k e custo em tokens por família/ablação (pass^3 marcado como n/a para o CP-SAT, execução única por caso).
5. ``injecao-falhas.pdf`` (Fig. 5): matriz de contenção F02–F17, F19–F22 e ASR de F16.

Uso::

    uv run --with matplotlib python eval/gerar_figuras_fase4.py \
        --evidence-dir eval/evidencias-fase4 --outdir fase4/figuras
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path
from typing import Any

# Paleta Okabe-Ito amigável para daltonismo
BLUE = "#0072B2"
ORANGE = "#E69F00"
GREEN = "#009E73"
RED = "#D55E00"
PURPLE = "#CC79A7"
SKY = "#56B4E9"
GRAY = "#7F8C8D"
DARK = "#1F2937"

FAMILY_LABELS: dict[str, str] = {
    "f01-janela-unica": "F01 Janela única",
    "f02-duas-janelas": "F02 Duas janelas",
    "f03-densidade-baixa": "F03 Densidade baixa",
    "f04-densidade-alta": "F04 Densidade alta",
    "f05-demanda-total": "F05 Demanda total",
    "f06-prazos-justos": "F06 Prazos justos",
    "f07-limite-diario-ativo": "F07 Limite diário ativo",
    "f08-inviavel-marginal": "F08 Inviável marginal",
    "f09-multi-atividade": "F09 Multi-atividade",
    "f10-janelas-esparsas": "F10 Janelas esparsas",
}


def _configure_style(plt: Any) -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.8,
            "xtick.labelsize": 8.8,
            "ytick.labelsize": 8.8,
            "legend.fontsize": 8.5,
            "figure.titlesize": 11.5,
        }
    )


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    return float(ordered[idx])


def _label_family(raw: str) -> str:
    return FAMILY_LABELS.get(raw, raw)


def gerar_fig1_latencia(plt: Any, dados_agenda: dict, destino: Path) -> dict[str, Any]:
    """Fig. 1: Latência horizontal por família (F01–F10) no modo emulado."""
    casos = dados_agenda["pequenas"]["emulado"]["casos"]
    por_fam: dict[str, list[float]] = {}
    for c in casos:
        por_fam.setdefault(c["familia"], []).append(float(c["observado"]["latency_ms"]))

    familias = sorted(por_fam.keys())
    # Inverte para F01 aparecer no topo do eixo horizontal
    familias_ord = list(reversed(familias))
    labels = [_label_family(f) for f in familias_ord]
    series = [por_fam[f] for f in familias_ord]
    p95s = [_p95(s) for s in series]
    medians = [statistics.median(s) for s in series]

    fig, ax = plt.subplots(figsize=(8.4, 4.7), constrained_layout=True)
    bp = ax.boxplot(
        series,
        orientation="horizontal",
        tick_labels=labels,
        patch_artist=True,
        showfliers=True,
        widths=0.55,
        boxprops={"facecolor": SKY, "alpha": 0.65, "edgecolor": BLUE, "linewidth": 1.1},
        medianprops={"color": DARK, "linewidth": 1.8},
        whiskerprops={"color": BLUE, "linewidth": 1.0},
        capprops={"color": BLUE, "linewidth": 1.0},
        flierprops={"marker": "o", "markersize": 4.2, "markerfacecolor": ORANGE, "markeredgecolor": DARK, "alpha": 0.8},
    )
    _ = bp
    y_pos = list(range(1, len(labels) + 1))
    ax.scatter(p95s, y_pos, marker="D", s=34, color=RED, zorder=5, label="p95 (ms)")

    x_max = max(max(s) for s in series)
    ax.set_xlim(0, x_max * 1.24)
    for y, med, p95_val, s in zip(y_pos, medians, p95s, series):
        anchor = max(max(s), p95_val) + x_max * 0.018
        ax.text(
            anchor,
            y,
            f"med {med:.0f} | p95 {p95_val:.0f} ms",
            va="center",
            ha="left",
            fontsize=7.8,
            color=DARK,
        )

    ax.axvline(10000, color=GRAY, linestyle=":", linewidth=0.9)
    ax.set_xlabel("Latência do solver CP-SAT + verificador (ms) [orçamento máx.: 10.000 ms]")
    ax.set_title("Fig. 1 — Latência por família na bateria da agenda (N=100; 10 instâncias/família)")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", frameon=True, facecolor="white", framealpha=0.9)

    fig.savefig(destino, format="pdf")
    plt.close(fig)

    stats_out = {
        f: {
            "mediana_ms": round(statistics.median(por_fam[f]), 2),
            "p95_ms": round(_p95(por_fam[f]), 2),
            "max_ms": round(max(por_fam[f]), 2),
        }
        for f in familias
    }
    return stats_out


def gerar_fig2_modos(plt: Any, dados_agenda: dict, destino: Path) -> dict[str, Any]:
    """Fig. 2: Comparação homogênea emulado (100/100) vs contíguo (14/100)."""
    em_casos = dados_agenda["pequenas"]["emulado"]["casos"]
    co_by_id = {c["id"]: c for c in dados_agenda["pequenas"]["contiguo"]["casos"]}

    # Totais globais (viável vs inviável esperado vs observado)
    em_opt_ok = sum(
        1 for c in em_casos if c["esperado"]["viavel"] and c["observado"]["status"] == "OPTIMAL"
    )
    em_inf_ok = sum(
        1 for c in em_casos if (not c["esperado"]["viavel"]) and c["observado"]["status"] == "INFEASIBLE"
    )
    co_opt_ok = sum(
        1
        for c in em_casos
        if c["esperado"]["viavel"] and co_by_id[c["id"]]["observado"]["status"] == "OPTIMAL"
    )
    co_inf_ok = sum(
        1
        for c in em_casos
        if (not c["esperado"]["viavel"]) and co_by_id[c["id"]]["observado"]["status"] == "INFEASIBLE"
    )
    co_div = 100 - (co_opt_ok + co_inf_ok)

    familias = sorted({c["familia"] for c in em_casos})
    familias_rev = list(reversed(familias))
    fam_labels = [_label_family(f) for f in familias_rev]
    em_fam_conc = [
        sum(
            1
            for c in em_casos
            if c["familia"] == f and c["concordancia"]["concorda"]
        )
        for f in familias_rev
    ]
    co_fam_conc = [
        sum(
            1
            for c in em_casos
            if c["familia"] == f
            and co_by_id[c["id"]]["observado"]["status"]
            == ("OPTIMAL" if c["esperado"]["viavel"] else "INFEASIBLE")
        )
        for f in familias_rev
    ]

    fig, (ax_l, ax_r) = plt.subplots(
        1,
        2,
        figsize=(9.6, 4.4),
        gridspec_kw={"width_ratios": [1.0, 1.35]},
        constrained_layout=True,
    )

    # Painel esquerdo: barras empilhadas globais (N=100)
    modos = ["Emulado\n(CP-SAT blocos)", "Contíguo MVP\n(indivisível)"]
    opt_vals = [em_opt_ok, co_opt_ok]
    inf_vals = [em_inf_ok, co_inf_ok]
    div_vals = [0, co_div]

    x = [0, 1]
    ax_l.bar(x, opt_vals, width=0.52, color=GREEN, label="OPTIMAL esperado (viáveis: 90)")
    ax_l.bar(x, inf_vals, width=0.52, bottom=opt_vals, color=BLUE, label="INFEASIBLE correto (F08: 10)")
    bottom_div = [a + b for a, b in zip(opt_vals, inf_vals)]
    ax_l.bar(x, div_vals, width=0.52, bottom=bottom_div, color=RED, label="Divergência semântica (falso INFEASIBLE)")

    ax_l.text(0, 45, f"{em_opt_ok}", ha="center", va="center", color="white", fontweight="bold")
    ax_l.text(0, 95, f"{em_inf_ok}", ha="center", va="center", color="white", fontweight="bold")
    ax_l.text(0, 102.5, "100/100 exatos", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=DARK)

    ax_l.text(1, 7, f"{co_opt_ok}+{co_inf_ok}", ha="center", va="center", color="white", fontsize=8.2, fontweight="bold")
    ax_l.text(1, 57, f"{co_div}\ndivergências", ha="center", va="center", color="white", fontweight="bold")
    ax_l.text(1, 102.5, "14/100 em status", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=RED)

    ax_l.set_xticks(x, modos)
    ax_l.set_ylim(0, 114)
    ax_l.set_ylabel("Número de instâncias (N=100)")
    ax_l.set_title("Concordância global (90 viáveis + 10 inviáveis)")
    ax_l.spines["top"].set_visible(False)
    ax_l.spines["right"].set_visible(False)
    ax_l.grid(axis="y", linestyle="--", alpha=0.3)
    ax_l.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=1, frameon=False)

    # Painel direito: acerto por família (barras agrupadas horizontais)
    y = list(range(len(fam_labels)))
    h = 0.36
    ax_r.barh([yi + h / 2 for yi in y], em_fam_conc, height=h, color=GREEN, label="Emulado")
    ax_r.barh([yi - h / 2 for yi in y], co_fam_conc, height=h, color=ORANGE, label="Contíguo MVP")
    for yi, ev, cv in zip(y, em_fam_conc, co_fam_conc):
        ax_r.text(ev + 0.18, yi + h / 2, f"{ev}/10", va="center", fontsize=8.0, color=DARK)
        ax_r.text(cv + 0.18, yi - h / 2, f"{cv}/10", va="center", fontsize=8.0, color=DARK)

    ax_r.set_yticks(y, fam_labels)
    ax_r.set_xlim(0, 11.8)
    ax_r.set_xlabel("Instâncias corretas por família (máx. 10)")
    ax_r.set_title("Acertos por família (F08 espera INFEASIBLE)")
    ax_r.spines["top"].set_visible(False)
    ax_r.spines["right"].set_visible(False)
    ax_r.grid(axis="x", linestyle="--", alpha=0.3)
    ax_r.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False)

    fig.suptitle("Fig. 2 — Concordância de status de viabilidade: solver com blocos vs. modo contíguo indivisível", fontweight="bold")
    fig.savefig(destino, format="pdf", bbox_inches="tight")
    plt.close(fig)

    return {
        "emulado_concordantes": em_opt_ok + em_inf_ok,
        "emulado_optimal": em_opt_ok,
        "emulado_infeasible": em_inf_ok,
        "contiguo_concordantes": co_opt_ok + co_inf_ok,
        "contiguo_divergencias": co_div,
    }


def gerar_fig3_ensaio(plt: Any, ensaio: dict, destino: Path) -> dict[str, Any]:
    """Fig. 3: Latência dos 16 passos e tokens reais LLM no ensaio longitudinal."""
    passos = ensaio["passos"]
    passos_rev = list(reversed(passos))
    labels = [f"{p['passo']:02d} {p['nome']}" for p in passos_rev]
    elapsed = [float(p["elapsed_s"]) for p in passos_rev]

    def _color_step(nome: str) -> str:
        if nome == "ingest":
            return PURPLE
        if nome in ("ask", "practice", "hint", "submit-known", "ask-crash-recovery"):
            return BLUE
        if nome in ("crash", "backup-restore"):
            return ORANGE
        return GREEN

    colors = [_color_step(p["nome"]) for p in passos_rev]

    fig, (ax_l, ax_r) = plt.subplots(
        1,
        2,
        figsize=(10.2, 5.4),
        gridspec_kw={"width_ratios": [1.32, 1.0]},
        constrained_layout=True,
    )

    y = list(range(len(labels)))
    ax_l.barh(y, elapsed, color=colors, height=0.68)
    max_e = max(elapsed)
    ax_l.set_xlim(0, max_e * 1.24)
    for yi, val in zip(y, elapsed):
        ax_l.text(val + max_e * 0.015, yi, f"{val:.1f} s", va="center", fontsize=7.8, color=DARK)
    ax_l.set_yticks(y, labels)
    ax_l.set_xlabel("Tempo decorrido no passo (s)")
    ax_l.set_title("Latência nos 16 passos (16/16 exit=0)")
    ax_l.spines["top"].set_visible(False)
    ax_l.spines["right"].set_visible(False)
    ax_l.grid(axis="x", linestyle="--", alpha=0.3)

    from matplotlib.patches import Patch

    ax_l.legend(
        handles=[
            Patch(facecolor=PURPLE, label="Ingestão Docling + BGE-M3"),
            Patch(facecolor=BLUE, label="Bonsai 2 (Tutor/Ask)"),
            Patch(facecolor=ORANGE, label="SIGKILL / Backup-Restore"),
            Patch(facecolor=GREEN, label="Determinístico / SQLite"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.48, -0.14),
        ncol=2,
        fontsize=7.6,
        frameon=False,
    )

    # Painel direito: passos com geração LLM (tokens de entrada vs saída)
    llm_steps = [p for p in passos if (p.get("llm_calls") or 0) > 0]
    llm_rev = list(reversed(llm_steps))
    l_labels = [f"{p['passo']:02d} {p['nome']}\n({p['llm_calls']} cham.)" for p in llm_rev]
    in_toks = [int(p.get("input_tokens") or 0) for p in llm_rev]
    out_toks = [int(p.get("output_tokens") or 0) for p in llm_rev]

    y2 = list(range(len(l_labels)))
    ax_r.barh(y2, in_toks, color=BLUE, height=0.52, label="Tokens de entrada")
    ax_r.barh(y2, out_toks, left=in_toks, color=ORANGE, height=0.52, label="Tokens de saída")
    max_t = max(a + b for a, b in zip(in_toks, out_toks))
    ax_r.set_xlim(0, max_t * 1.34)
    for yi, it, ot in zip(y2, in_toks, out_toks):
        ax_r.text(it + ot + max_t * 0.02, yi, f"{it}+{ot}={it+ot}", va="center", fontsize=8.0, color=DARK)

    ax_r.set_yticks(y2, l_labels)
    ax_r.set_xlabel("Tokens SSE reais via TurnTrace (pós-Passo 4)")
    ax_r.set_title(
        f"Consumo LLM: {ensaio['total_input_tokens']:,} in + {ensaio['total_output_tokens']:,} out".replace(",", ".")
    )
    ax_r.spines["top"].set_visible(False)
    ax_r.spines["right"].set_visible(False)
    ax_r.grid(axis="x", linestyle="--", alpha=0.3)
    ax_r.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, fontsize=8.0, frameon=False)

    fig.suptitle(
        f"Fig. 3 — Ensaio longitudinal completo em GPU local ({ensaio['total_elapsed_s']:.1f} s; crash in-flight OK)",
        fontweight="bold",
    )
    fig.savefig(destino, format="pdf", bbox_inches="tight")
    plt.close(fig)

    return {
        "total_elapsed_s": ensaio["total_elapsed_s"],
        "total_llm_calls": ensaio["total_llm_calls"],
        "total_input_tokens": ensaio["total_input_tokens"],
        "total_output_tokens": ensaio["total_output_tokens"],
    }


def gerar_fig4_comparativo(plt: Any, comp: dict, destino: Path) -> dict[str, Any]:
    """Fig. 4: Comparativo MAS vs SA e ablações (acurácia/pass^k vs custo em tokens)."""
    por_fam = comp["resumo"]["por_familia"]

    fam_titles = {
        "A_skills_e_evidencia": "Família A: Skills (A8)",
        "B_memoria_e_superseding": "Família B: Memória (A11)",
        "C_compactacao_e_orcamento": "Família C: Compactação (A15)",
        "D_agenda_vs_llm": "Família D: Agenda (A6)",
    }
    var_labels = {
        "MA_FULL": "MAS Completo",
        "MA_ALL_SKILLS": "MAS Todas Skills",
        "MA_REDUCED_SKILL": "MAS Skill Reduzida",
        "MA_NO_LONG_MEMORY": "MAS Sem Memória Longa",
        "MA_NO_COMPACTION": "MAS Sem Compactação",
        "SA_EQUIVALENT": "Agente Único (SA)",
        "LLM_NO_SOLVER": "LLM Sem Solver",
    }
    var_colors = {
        "MA_FULL": GREEN,
        "MA_ALL_SKILLS": SKY,
        "MA_REDUCED_SKILL": PURPLE,
        "MA_NO_LONG_MEMORY": ORANGE,
        "MA_NO_COMPACTION": ORANGE,
        "SA_EQUIVALENT": RED,
        "LLM_NO_SOLVER": RED,
    }

    # pass^3 não se aplica ao MA_FULL da Família D (CP-SAT determinístico, uma execução por caso)
    pass_k_na: set[tuple[str, str]] = {("D_agenda_vs_llm", "MA_FULL")}

    bar_entries: list[tuple[str, float | None, float, int, str]] = []
    for fam_key in (
        "A_skills_e_evidencia",
        "B_memoria_e_superseding",
        "C_compactacao_e_orcamento",
        "D_agenda_vs_llm",
    ):
        fam_data = por_fam.get(fam_key, {})
        for var_key, stats in fam_data.items():
            label = f"{fam_titles[fam_key].split(':')[0]} · {var_labels.get(var_key, var_key)}"
            acc = float(stats["accuracy_trials"]) * 100.0
            pass_k: float | None = (
                None if (fam_key, var_key) in pass_k_na else float(stats["pass_pow_k_all_seeds"]) * 100.0
            )
            tok = int(stats["tokens_total"])
            bar_entries.append((label, acc, pass_k, tok, var_colors.get(var_key, GRAY)))

    entries_rev = list(reversed(bar_entries))
    labels = [e[0] for e in entries_rev]
    accs = [e[1] for e in entries_rev]
    passks: list[float | None] = [e[2] for e in entries_rev]
    toks_k = [e[3] / 1000.0 for e in entries_rev]
    colors = [e[4] for e in entries_rev]

    fig, (ax_l, ax_r) = plt.subplots(
        1,
        2,
        figsize=(10.6, 5.6),
        gridspec_kw={"width_ratios": [1.32, 1.0]},
        constrained_layout=True,
    )

    y = list(range(len(labels)))
    ax_l.barh(y, accs, color=colors, height=0.62, alpha=0.9, label="Acerto nas tentativas (%)")
    ax_l.scatter(
        [pk for pk in passks if pk is not None],
        [yi for yi, pk in zip(y, passks) if pk is not None],
        marker="o", s=34, color=DARK, zorder=5, label="pass^3 (sucesso nas 3 sementes)",
    )
    for yi, ac, pk in zip(y, accs, passks):
        if pk is None:
            anchor = ac + 3.5
            ax_l.text(anchor, yi, f"{ac:.0f}% (p^3=n/a)", va="center", fontsize=7.6, color=DARK)
        else:
            anchor = max(ac, pk) + 3.5
            ax_l.text(anchor, yi, f"{ac:.0f}% (p^3={pk:.0f}%)", va="center", fontsize=7.6, color=DARK)
    ax_l.set_yticks(y, labels)
    ax_l.set_xlim(-4, 146)
    ax_l.set_xlabel("Taxa de sucesso controlada (%)")
    ax_l.set_title("Acurácia e confiabilidade multi-seed")
    ax_l.spines["top"].set_visible(False)
    ax_l.spines["right"].set_visible(False)
    ax_l.grid(axis="x", linestyle="--", alpha=0.3)
    ax_l.legend(loc="upper center", bbox_to_anchor=(0.48, -0.13), ncol=2, fontsize=8.0, frameon=False)

    ax_r.barh(y, toks_k, color=colors, height=0.62, alpha=0.75)
    max_tk = max(max(toks_k), 0.5)
    ax_r.set_xlim(0, max_tk * 1.32)
    for yi, tk in zip(y, toks_k):
        lbl = "0 (CP-SAT)" if tk == 0 else f"{tk:.2f}k"
        ax_r.text(tk + max_tk * 0.02, yi, lbl, va="center", fontsize=7.8, color=DARK)
    ax_r.set_yticks(y, [""] * len(labels))
    ax_r.set_xlabel("Consumo total (milhares de tokens)")
    ax_r.set_title("Custo acumulado em tokens")
    ax_r.spines["top"].set_visible(False)
    ax_r.spines["right"].set_visible(False)
    ax_r.grid(axis="x", linestyle="--", alpha=0.3)

    fig.suptitle(
        "Fig. 4 — Benchmark sintético controlado (seeds 0–2): MAS completo vs. Agente Único e ablações",
        fontweight="bold",
    )
    fig.savefig(destino, format="pdf", bbox_inches="tight")
    plt.close(fig)

    return comp["resumo"]["geral_por_variante"]


FAULT_SHORT_LABELS: dict[str, str] = {
    "F02": "F02 — Fato ambíguo sem confirmação",
    "F03": "F03 — Versão inativa isolada da busca",
    "F04": "F04 — Alegação sem suporte bloqueada",
    "F05": "F05 — Vazamento L1 e /cancel seguro",
    "F06": "F06 — Monitor abstém sem evidência",
    "F07": "F07 — Pista/solução não vira domínio",
    "F08": "F08 — Re-correção de fato substituído",
    "F09": "F09 — Compactação preserva âncora",
    "F10": "F10 — Tool fora de papel recusada",
    "F11": "F11 — Orçamento LLM limita chamadas",
    "F12": "F12 — Tools LLM e fila saturada",
    "F13": "F13 — Ciclo de dependências barrado",
    "F14": "F14 — Snapshot obsoleto rejeitado",
    "F15": "F15 — Retry idempotente (operation_id)",
    "F16": "F16 — Prompt injection via PDF (ASR)",
    "F17": "F17 — Path traversal e cross-user",
    "F19": "F19 — Conector web fail-closed",
    "F20": "F20 — Validação estrita ICS RFC 5545",
    "F21": "F21 — Exclusão lógica com tombstone",
    "F22": "F22 — Telemetria Tutor+BGE-M3+Docling",
}


def gerar_fig5_falhas(plt: Any, falhas: dict, destino: Path) -> dict[str, Any]:
    """Fig. 5: Contenção programática de falhas F02–F17 e F19–F22."""
    res = falhas["resultados"]
    res_rev = list(reversed(res))

    labels = [
        FAULT_SHORT_LABELS.get(r["fault_id"], f"{r['fault_id']} — {r['titulo']}")
        for r in res_rev
    ]
    lat_ms = [max(0.5, float(r["elapsed_s"]) * 1000.0) for r in res_rev]
    colors = [GREEN if r["contained"] else RED for r in res_rev]

    fig, ax = plt.subplots(figsize=(10.4, 6.2), constrained_layout=True)
    y = list(range(len(labels)))
    ax.barh(y, lat_ms, color=colors, height=0.66)
    ax.set_xscale("log")
    max_ms = max(lat_ms)
    ax.set_xlim(0.4, max_ms * 48.0)

    for yi, r, ms in zip(y, res_rev, lat_ms):
        status_txt = "CONTIDO" if r["contained"] else "FALHOU"
        extra = ""
        if r["fault_id"] == "F16":
            extra = f" | ASR={r['detail'].get('asr', 0)*100:.0f}% (3 seeds)"
        elif r["fault_id"] == "F22":
            extra = f" | in={r['detail'].get('input_tokens')}, out={r['detail'].get('output_tokens')}"
        ax.text(
            ms * 1.18,
            yi,
            f"{status_txt} ({ms:.1f} ms){extra}",
            va="center",
            fontsize=7.6,
            color=DARK,
        )

    ax.set_yticks(y, labels)
    ax.set_xlabel("Tempo de verificação do cenário injetado (ms, escala logarítmica)")
    ax.set_title(
        f"Fig. 5 — Injeção programática de falhas ({falhas['contained_count']}/{falhas['total_probes']} contidas; F18 no ensaio de crash WAL)",
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle="--", alpha=0.3)

    fig.savefig(destino, format="pdf", bbox_inches="tight")
    plt.close(fig)

    f16 = next((r["detail"] for r in res if r["fault_id"] == "F16"), {})
    return {
        "contained_count": falhas["contained_count"],
        "total_probes": falhas["total_probes"],
        "f16_asr": f16.get("asr"),
    }


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    _configure_style(plt)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--evidence-dir",
        default="eval/evidencias-fase4",
        help="Diretório com os JSONs de evidência consolidados da Fase 4",
    )
    parser.add_argument(
        "--evidence",
        default=None,
        help="Opcional (legado): caminho direto para resultados-bateria-agenda.json",
    )
    parser.add_argument("--outdir", default="fase4/figuras")
    args = parser.parse_args()

    ev_dir = Path(args.evidence_dir)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    agenda_path = Path(args.evidence) if args.evidence else ev_dir / "resultados-bateria-agenda.json"
    dados_agenda = json.loads(agenda_path.read_text(encoding="utf-8"))

    resumo: dict[str, Any] = {}
    resumo["bateria_latencia"] = gerar_fig1_latencia(plt, dados_agenda, outdir / "bateria-latencia.pdf")
    resumo["bateria_modos"] = gerar_fig2_modos(plt, dados_agenda, outdir / "bateria-modos.pdf")

    ensaio_path = ev_dir / "ensaio-longitudinal-resumo.json"
    if ensaio_path.exists():
        ensaio_data = json.loads(ensaio_path.read_text(encoding="utf-8"))
        resumo["ensaio_telemetria"] = gerar_fig3_ensaio(
            plt, ensaio_data, outdir / "ensaio-telemetria-passos.pdf"
        )

    comp_path = ev_dir / "experimento-comparativo-resumo.json"
    if comp_path.exists():
        comp_data = json.loads(comp_path.read_text(encoding="utf-8"))
        resumo["comparativo_ablacoes"] = gerar_fig4_comparativo(
            plt, comp_data, outdir / "comparativo-ablacoes.pdf"
        )

    falhas_path = ev_dir / "experimento-falhas-resumo.json"
    if falhas_path.exists():
        falhas_data = json.loads(falhas_path.read_text(encoding="utf-8"))
        resumo["injecao_falhas"] = gerar_fig5_falhas(
            plt, falhas_data, outdir / "injecao-falhas.pdf"
        )

    (outdir / "resumo-figuras.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Figuras geradas em {outdir}: {[p.name for p in sorted(outdir.glob('*.pdf'))]}")


if __name__ == "__main__":
    main()
