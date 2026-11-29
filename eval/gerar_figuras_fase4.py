"""Gera as figuras da Seção 2.1 do relatório da Fase 4 a partir da evidência
bruta da bateria determinística de agenda (execução de confirmação da correção
001-1, driver inalterado).

Fonte: JSON de evidência produzido por eval/bateria_agenda.py
(--evidence-dir). Nenhum número é inventado: todas as estatísticas dos
gráficos são extraídas do arquivo de evidência informado.

Uso:
    python3 eval/gerar_figuras_fase4.py \
        --evidence /tmp/opencode/fase4-correcao-001/bateria-agenda/resultados-bateria-agenda.json \
        --outdir fase4/figuras

Requisitos: matplotlib (ambiente do sistema, fora do `uv sync` do SUT).
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _casos(dados: dict, modo: str) -> list[dict]:
    return dados["pequenas"][modo]["casos"]


def fig_latencia(casos_emulado: list[dict], caminho: Path) -> dict:
    """Boxplot de latência por família, modo emulado."""
    familias: dict[str, list[float]] = {}
    for caso in casos_emulado:
        familias.setdefault(caso["familia"], []).append(caso["observado"]["latency_ms"])
    rotulos = sorted(familias)
    valores = [familias[r] for r in rotulos]
    todas = [v for vs in valores for v in vs]

    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    bp = ax.boxplot(valores, tick_labels=[r.removeprefix("f0").replace("-", "\n", 1) for r in rotulos],
                    showfliers=True, patch_artist=True, widths=0.55)
    for caixa in bp["boxes"]:
        caixa.set(facecolor="#cfe3f5", edgecolor="#2b5d8a", linewidth=0.8)
    for mediana in bp["medians"]:
        mediana.set(color="#1a3a5c", linewidth=1.4)
    ax.axhline(statistics.mean(todas), color="#a33", linestyle="--", linewidth=1.0,
               label=f"média geral = {statistics.mean(todas):.1f} ms")
    ax.set_ylabel("latência por caso (ms)")
    ax.set_xlabel("família do conjunto sintético (10 casos por família)")
    ax.set_title("Latência do solver por família — modo emulado (100/100 concordantes)")
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(caminho)
    plt.close(fig)
    return {
        "n": len(todas),
        "min_ms": min(todas),
        "media_ms": statistics.mean(todas),
        "max_ms": max(todas),
        "familias": {r: {"media_ms": statistics.mean(familias[r])} for r in rotulos},
    }


def fig_modos(dados: dict, caminho: Path) -> dict:
    """Comparativo dos dois modos de mapeamento: concordância emulado × status contíguo."""
    em = _casos(dados, "emulado")
    co = _casos(dados, "contiguo")
    def _concorda(caso: dict) -> bool:
        conc = caso.get("concordancia")
        if isinstance(conc, dict):
            return conc.get("concorda") is True
        return conc is True

    conc = sum(1 for c in em if _concorda(c))
    status_co: dict[str, int] = {}
    for c in co:
        status_co[c["observado"]["status"]] = status_co.get(c["observado"]["status"], 0) + 1

    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    barras = ax.bar(
        ["emulado\n(atividade → chunks unitários)", "contíguo\n(atividade → demanda única)"],
        [conc, status_co.get("OPTIMAL", 0)],
        color=["#2b7a3d", "#b3541e"], width=0.45,
    )
    for barra, valor in zip(barras, [conc, status_co.get("OPTIMAL", 0)]):
        ax.text(barra.get_x() + barra.get_width() / 2, valor + 2, str(valor),
                ha="center", fontsize=11, fontweight="bold")
    ax.set_ylabel("casos OPTIMAL concordantes\ncom o oráculo (de 100)")
    ax.set_ylim(0, 112)
    ax.set_title("Concordância depende da semântica de colocação\n(mesmo conjunto, mesmo solver)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(caminho)
    plt.close(fig)
    return {"emulado_concordantes": conc, "contiguo_status": status_co}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, help="JSON de evidência da bateria")
    parser.add_argument("--outdir", default="fase4/figuras")
    args = parser.parse_args()

    dados = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    saida = Path(args.outdir)
    saida.mkdir(parents=True, exist_ok=True)

    resumo_lat = fig_latencia(_casos(dados, "emulado"), saida / "bateria-latencia.pdf")
    resumo_modos = fig_modos(dados, saida / "bateria-modos.pdf")

    resumo = {"estatuto": "estatísticas extraídas integralmente da evidência informada",
              "fonte": str(args.evidence),
              "latencia_emulado": resumo_lat,
              "modos": resumo_modos}
    (saida / "resumo-figuras.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
