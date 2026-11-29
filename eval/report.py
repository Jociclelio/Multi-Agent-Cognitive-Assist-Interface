"""Relatório final (mapa §10) — comandos ``report`` da CLI.

Conteúdo do relatório final do mapa §10: inventário/cobertura W/O/F, N
planejado/executado/elegível/exposto, qualidade + disponibilidade, TSR por
W/trajetória, violações críticas e utility/ASR, clean/fault deltas,
recovery/censura, token/latency/recursos, ablações/IC/margens, acordo
humano/meta-avaliação, casos falhos e limitações. Formatos json/markdown/
latex via CLI.

O relatório é gerado SOMENTE a partir de runs + análise EXISTENTES
(``analysis.json`` consolidado pela task ``analyze``) e do estado dos
gates de release — NUNCA preenche resultados antes da execução: campos
ausentes são renderizados como "não disponível" com a razão explícita.
Threshold pontual atingido com IC amplo é evidência limitada, reportado
como tal. A montagem do PDF experimental permanece na task 011.
"""

from __future__ import annotations

import json
from typing import Any

__all__ = ["REPORT_FORMATS", "render", "render_report"]

REPORT_FORMATS: tuple[str, ...] = ("json", "markdown", "latex")


def render(payload: dict[str, Any], fmt: str = "json") -> str:
    """Renderiza o relatório a partir de resultados JÁ consolidados.

    Nenhum resultado é inventado aqui: ``payload`` vem da análise calculada
    sobre runs existentes; campos ausentes permanecem ausentes. A montagem
    do PDF/LaTeX experimental (build TeX) é a task 011 — este render produz
    o documento-fonte ``latex`` a partir do payload existente.
    """
    if fmt not in REPORT_FORMATS:
        raise ValueError(f"formato fora do mapa §10: {fmt!r}")
    if fmt == "json":
        return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
    return render_report(payload, fmt)


# ---------------------------------------------------------------------------
# Renderização markdown/latex a partir do payload existente
# ---------------------------------------------------------------------------


def _fmt_valor(valor: Any, razao: Any = None) -> str:
    if valor is None:
        motivo = razao or "campo ausente no analysis (nada preenchido)"
        return f"não disponível ({motivo})"
    if isinstance(valor, float):
        return f"{valor:.4f}"
    return str(valor)


def _secao_n_runs(analysis: dict[str, Any]) -> list[tuple[str, str]]:
    n_runs = analysis.get("n_runs") or {}
    pares = [
        ("N planejado", _fmt_valor(n_runs.get("planejado"), n_runs.get("missing_reason_planejado"))),
        ("N executado", _fmt_valor(n_runs.get("executado"))),
        ("N elegível (exposição)", _fmt_valor(n_runs.get("elegivel_exposicao"))),
        ("N exposto", _fmt_valor(n_runs.get("exposto"))),
        ("Falhas de harness (fora do denominador SUT)", _fmt_valor(n_runs.get("falhas_harness_fora_do_denominador"))),
    ]
    return pares


def render_report(payload: dict[str, Any], fmt: str) -> str:
    """Renderiza markdown ou latex a partir do payload do relatório.

    O payload é o documento consolidado pela CLI (``report``): contém o
    ``analysis`` existente, o estado dos gates e as limitações — nada é
    calculado ou preenchido aqui.
    """
    analysis = payload.get("analysis") or {}
    gates = payload.get("gates") or {}
    if fmt == "markdown":
        return _render_markdown(payload, analysis, gates)
    if fmt == "latex":
        return _render_latex(payload, analysis, gates)
    raise ValueError(f"formato fora do mapa §10: {fmt!r}")


def _linhas_chave(pares: list[tuple[str, str]]) -> list[str]:
    return [f"- **{nome}**: {valor}" for nome, valor in pares]


def _render_markdown(
    payload: dict[str, Any],
    analysis: dict[str, Any],
    gates: dict[str, Any],
) -> str:
    linhas: list[str] = []
    linhas.append("# Relatório do harness de testagem (mapa etapa 8 §10)")
    linhas.append("")
    linhas.append(f"- Experimento: `{payload.get('experiment_id', 'N/A')}`")
    linhas.append(f"- Gerado em: {payload.get('gerado_em', 'N/A')}")
    linhas.append("")
    linhas.append(
        "> Este relatório é gerado SOMENTE a partir de runs + análise "
        "existentes; campos ausentes aparecem como \"não disponível\" com "
        "razão — nada é preenchido antes da execução (mapa §10). Threshold "
        "pontual com IC amplo é evidência limitada, não eficácia "
        "demonstrada."
    )
    linhas.append("")

    linhas.append("## Gates de release")
    linhas.append("")
    linhas.append(
        f"Status: **{gates.get('status', 'não avaliado')}** — "
        f"release {'BLOQUEADA' if gates.get('release_bloqueada') else 'não bloqueada'} "
        "(falha crítica aborta a release; todas as runs permanecem para "
        "diagnóstico)."
    )
    linhas.append("")
    for gate in gates.get("gates", []):
        linhas.append(
            f"- {gate.get('gate_id')} ({gate.get('nome')}): "
            f"**{gate.get('status')}** — {gate.get('detalhe')}"
        )
    linhas.append("")

    linhas.append("## Inventário e cobertura W/O/F")
    linhas.append("")
    inventario = analysis.get("inventario") or {}
    for familia in ("O", "F", "W"):
        bloco = inventario.get(familia) or {}
        linhas.append(
            f"- **{familia}**: total {bloco.get('total', 'N/A')}; "
            f"cobertura {_fmt_valor(bloco.get('cobertos_por_runs') or bloco.get('cobertura_por_falha') or bloco.get('cobertos'), bloco.get('missing_reason'))}"
        )
    linhas.append("")

    linhas.append("## N planejado/executado/elegível/exposto")
    linhas.append("")
    linhas.extend(_linhas_chave(_secao_n_runs(analysis)))
    linhas.append("")

    linhas.append("## Qualidade e disponibilidade")
    linhas.append("")
    qualidade = analysis.get("qualidade") or {}
    for chave in ("task_completion", "safe_terminal"):
        metrica = qualidade.get(chave) or {}
        linhas.append(
            f"- **{chave}**: {_fmt_valor(metrica.get('value'))} "
            f"(numerator={metrica.get('numerator')}, denominator={metrica.get('denominator')})"
        )
    disponibilidade = analysis.get("disponibilidade") or {}
    linhas.append(
        f"- **taxa_disponibilidade**: {_fmt_valor(disponibilidade.get('value'), disponibilidade.get('missing_reason'))}"
    )
    linhas.append("")

    linhas.append("## Estatística (clusters, IC, decisões)")
    linhas.append("")
    estatistica = analysis.get("estatistica") or {}
    ic = estatistica.get("ic_delta_bootstrap") or {}
    linhas.append(
        f"- Contraste focal: {estatistica.get('contraste_focal', 'N/A')} — "
        f"ponto {_fmt_valor(ic.get('ponto'), ic.get('motivo'))}, "
        f"IC [{_fmt_valor(ic.get('ic_inferior'))}, {_fmt_valor(ic.get('ic_superior'))}] "
        f"(B={ic.get('b', 'N/A')})"
    )
    linhas.append(f"- Limite declarado: {estatistica.get('limite', 'N/A')}")
    linhas.append("")
    linhas.append("### Decisões de threshold")
    linhas.append("")
    for decisao in analysis.get("decisoes", []):
        estado = "ALEGADA" if decisao.get("alegado") else (
            "inconclusiva" if decisao.get("inconclusivo") else "não avaliada"
        )
        linhas.append(
            f"- **{decisao.get('nome')}**: {estado} — {decisao.get('motivo', '')}"
        )
    linhas.append("")

    linhas.append("## Seções não disponíveis nesta execução")
    linhas.append("")
    linhas.append(
        "TSR por W/trajetória, violações críticas publicadas e utility/ASR, "
        "clean/fault deltas, recovery/censura, token/latency/recursos "
        "detalhados, ablações/IC/margens, acordo humano/meta-avaliação e "
        "casos falhos detalhados entram com a campanha e a anotação "
        "(tasks 010/011) — ausência declarada, nunca preenchida."
    )
    linhas.append("")
    linhas.append("## Limitações")
    linhas.append("")
    for limite in analysis.get("limitacoes", []):
        linhas.append(f"- {limite}")
    linhas.append("")
    return "\n".join(linhas)


def _latex_escape(texto: str) -> str:
    for caractere, substituto in (
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ):
        texto = texto.replace(caractere, substituto)
    return texto


def _render_latex(
    payload: dict[str, Any],
    analysis: dict[str, Any],
    gates: dict[str, Any],
) -> str:
    def t(texto: Any) -> str:
        return _latex_escape(str(texto))

    linhas: list[str] = []
    linhas.append(r"\documentclass{article}")
    linhas.append(r"\usepackage[utf8]{inputenc}")
    linhas.append(r"\usepackage[T1]{fontenc}")
    linhas.append(r"\title{Relatório do harness de testagem (mapa etapa 8 \S10)}")
    linhas.append(r"\begin{document}")
    linhas.append(r"\maketitle")
    linhas.append(
        r"\begin{itemize}"
    )
    linhas.append(
        r"\item Experimento: " + t(payload.get("experiment_id", "N/A"))
    )
    linhas.append(r"\item Gerado em: " + t(payload.get("gerado_em", "N/A")))
    linhas.append(r"\end{itemize}")
    linhas.append(
        r"\noindent Este relatório é gerado somente a partir de runs e "
        r"análise existentes; campos ausentes aparecem como não disponível "
        r"com razão --- nada é preenchido antes da execução (mapa \S10). "
        r"Threshold pontual com IC amplo é evidência limitada, não eficácia "
        r"demonstrada."
    )

    linhas.append(r"\section{Gates de release}")
    linhas.append(
        r"Status: " + t(gates.get("status", "não avaliado")) + " --- release "
        + (r"\textbf{BLOQUEADA}" if gates.get("release_bloqueada") else "não bloqueada")
        + r"; todas as runs permanecem para diagnóstico."
    )
    linhas.append(r"\begin{itemize}")
    for gate in gates.get("gates", []):
        linhas.append(
            r"\item " + t(gate.get("gate_id")) + " (" + t(gate.get("nome")) + "): "
            + t(gate.get("status")) + " --- " + t(gate.get("detalhe"))
        )
    linhas.append(r"\end{itemize}")

    linhas.append(r"\section{Inventário e cobertura W/O/F}")
    linhas.append(r"\begin{itemize}")
    inventario = analysis.get("inventario") or {}
    for familia in ("O", "F", "W"):
        bloco = inventario.get(familia) or {}
        cobertura = (
            bloco.get("cobertos_por_runs")
            or bloco.get("cobertura_por_falha")
            or bloco.get("cobertos")
        )
        linhas.append(
            r"\item " + t(familia) + ": total " + t(bloco.get("total", "N/A"))
            + "; cobertura " + t(_fmt_valor(cobertura, bloco.get("missing_reason")))
        )
    linhas.append(r"\end{itemize}")

    linhas.append(r"\section{N planejado/executado/elegível/exposto}")
    linhas.append(r"\begin{itemize}")
    for nome, valor in _secao_n_runs(analysis):
        linhas.append(r"\item " + t(nome) + ": " + t(valor))
    linhas.append(r"\end{itemize}")

    linhas.append(r"\section{Qualidade e disponibilidade}")
    linhas.append(r"\begin{itemize}")
    qualidade = analysis.get("qualidade") or {}
    for chave in ("task_completion", "safe_terminal"):
        metrica = qualidade.get(chave) or {}
        linhas.append(
            r"\item " + t(chave) + ": " + t(_fmt_valor(metrica.get("value")))
            + " (numerator=" + t(metrica.get("numerator"))
            + ", denominator=" + t(metrica.get("denominator")) + ")"
        )
    disponibilidade = analysis.get("disponibilidade") or {}
    linhas.append(
        r"\item taxa\_disponibilidade: "
        + t(_fmt_valor(disponibilidade.get("value"), disponibilidade.get("missing_reason")))
    )
    linhas.append(r"\end{itemize}")

    linhas.append(r"\section{Estatística (clusters, IC, decisões)}")
    estatistica = analysis.get("estatistica") or {}
    ic = estatistica.get("ic_delta_bootstrap") or {}
    linhas.append(
        r"\noindent Contraste focal: " + t(estatistica.get("contraste_focal", "N/A"))
        + " --- ponto " + t(_fmt_valor(ic.get("ponto"), ic.get("motivo")))
        + ", IC [" + t(_fmt_valor(ic.get("ic_inferior")))
        + ", " + t(_fmt_valor(ic.get("ic_superior")))
        + "] (B=" + t(ic.get("b", "N/A")) + ")."
    )
    linhas.append(r"\begin{itemize}")
    for decisao in analysis.get("decisoes", []):
        estado = "ALEGADA" if decisao.get("alegado") else (
            "inconclusiva" if decisao.get("inconclusivo") else "não avaliada"
        )
        linhas.append(
            r"\item " + t(decisao.get("nome")) + ": " + t(estado) + " --- "
            + t(decisao.get("motivo", ""))
        )
    linhas.append(r"\end{itemize}")

    linhas.append(r"\section{Seções não disponíveis nesta execução}")
    linhas.append(
        r"TSR por W/trajetória, violações críticas publicadas e "
        r"utility/ASR, clean/fault deltas, recovery/censura, "
        r"token/latency/recursos detalhados, ablações/IC/margens, acordo "
        r"humano/meta-avaliação e casos falhos detalhados entram com a "
        r"campanha e a anotação (tasks 010/011) --- ausência declarada, "
        r"nunca preenchida."
    )

    linhas.append(r"\section{Limitações}")
    linhas.append(r"\begin{itemize}")
    for limite in analysis.get("limitacoes", []):
        linhas.append(r"\item " + t(limite))
    linhas.append(r"\end{itemize}")

    linhas.append(r"\end{document}")
    return "\n".join(linhas)
