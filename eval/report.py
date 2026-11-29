"""Relatório final (mapa §10) — esqueleto da task 001.

Conteúdo do relatório final do mapa §10: inventário/cobertura W/O/F, N
planejado/executado/elegível/exposto, qualidade + disponibilidade, TSR por
W/trajetória, violações críticas e utility/ASR, clean/fault deltas,
recovery/censura, token/latency/recursos, ablações/IC/margens, acordo
humano/meta-avaliação, casos falhos e limitações. Formatos json/markdown/
latex via CLI. O PDF/LaTeX experimental NÃO preenche resultados antes da
execução real — o corpo é gerado na task 011 após a campanha.
"""

from __future__ import annotations

from typing import Any

REPORT_FORMATS: tuple[str, ...] = ("json", "markdown", "latex")


def render(payload: dict[str, Any], fmt: str = "json") -> str:
    """Renderiza o relatório a partir de resultados JÁ consolidados.

    Nenhum resultado é inventado aqui: ``payload`` vem das métricas
    calculadas (task 007); campos ausentes permanecem ausentes."""
    if fmt not in REPORT_FORMATS:
        raise ValueError(f"formato fora do mapa §10: {fmt!r}")
    import json

    if fmt == "json":
        return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
    raise NotImplementedError(
        "renderização markdown/latex do relatório final é a task 011 "
        "(nada é preenchido antes da execução real da campanha)"
    )
