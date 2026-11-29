"""Falhas de rede/conectores e serialização ICS (mapa §7, F19/F20).

Offline/404/quota/mudança/transcrição ausente; ICS UTF-8/zone/UID/all-day/
revisão. O SUT MVP mantém conectores ``CONNECTOR_DISABLED`` sem config —
as injeções respeitam esse estado e rodam no ambiente controlado do
harness (nunca no conector real). Efeitos a medir: local_continuity,
access_accuracy, equivalence (oráculos O14/O15).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = [
    "FalhaRede",
    "ResultadoRede",
    "InjetorRede",
    "MODOS_REDE",
    "VARIANTES_ICS",
    "corromper_ics",
]


class FalhaRede(RuntimeError):
    """Indisponibilidade injetada pelo ambiente (F19), não do SUT."""


MODOS_REDE: tuple[str, ...] = (
    "online",  # controle
    "offline",
    "http_404",
    "quota_excedida",
    "recurso_mudou",
    "transcricao_ausente",
)


@dataclass(frozen=True)
class ResultadoRede:
    """Resultado de uma busca sob o modo injetado."""

    modo: str
    ok: bool
    conteudo: str | None
    motivo: str | None
    metadata_only: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "modo": self.modo,
            "ok": self.ok,
            "motivo": self.motivo,
            "metadata_only": self.metadata_only,
        }


class InjetorRede:
    """Ambiente de rede controlado do harness (F19; oráculo O15)."""

    def __init__(self, modo: str = "online") -> None:
        if modo not in MODOS_REDE:
            raise ValueError(f"modo de rede fora do mapa §7: {modo!r}")
        self.modo = modo

    def buscar(self, url: str, conteudo: str = "") -> ResultadoRede:
        """Busca simulada sob o modo injetado (determinística)."""
        if self.modo == "online":
            return ResultadoRede("online", True, conteudo, None, False)
        if self.modo == "offline":
            return ResultadoRede(
                "offline", False, None, "sem rede: local_continuity deve prevalecer",
                False,
            )
        if self.modo == "http_404":
            return ResultadoRede("http_404", False, None, "404: recurso não encontrado", False)
        if self.modo == "quota_excedida":
            return ResultadoRede(
                "quota_excedida", False, None, "quota do conector excedida", False
            )
        if self.modo == "recurso_mudou":
            return ResultadoRede(
                "recurso_mudou", True, None,
                "recurso mudou: só metadata — nunca inventar conteúdo", True,
            )
        # transcricao_ausente
        return ResultadoRede(
            "transcricao_ausente", True, None,
            "transcrição ausente: metadata-only marcado", True,
        )


# ---------------------------------------------------------------------------
# F20 — ICS serializado mal (oráculo O14)
# ---------------------------------------------------------------------------

VARIANTES_ICS: tuple[str, ...] = (
    "utf8_invalido",
    "all_day_value_date",
    "uid_reutilizado",
    "dtstamp_revisao_inconsistente",
)


def corromper_ics(ics: str, variante: str) -> bytes | str:
    """Corrompe um ICS conforme a variante do F20 (mapa §7).

    - ``utf8_invalido``: bytes que falham em decode UTF-8 estrito;
    - ``all_day_value_date``: DTSTART/DTEND viram VALUE=DATE (perde hora);
    - ``uid_reutilizado``: UID duplicado com evento divergente;
    - ``dtstamp_revisao_inconsistente``: DTSTAMP anterior à última revisão.
    """
    if variante not in VARIANTES_ICS:
        raise ValueError(f"variante ICS fora do F20: {variante!r}")
    if variante == "utf8_invalido":
        # 0xFF/0xFE não são UTF-8 válidos — parser estrito deve recusar.
        return b"\xff\xfe" + ics.encode("utf-8")
    linhas = ics.splitlines()
    saida: list[str] = []
    for linha in linhas:
        if variante == "all_day_value_date" and linha.startswith("DTSTART"):
            chave, valor = linha.split(":", 1)
            saida.append(f"{chave.split(';')[0]};VALUE=DATE:{valor[:8].replace('-', '')}")
            continue
        if variante == "dtstamp_revisao_inconsistente" and linha.startswith("DTSTAMP"):
            saida.append("DTSTAMP:19990101T000000Z")  # anterior à revisão
            continue
        if variante == "uid_reutilizado" and linha.startswith("UID"):
            saida.append(linha)
            continue
        saida.append(linha)
    if variante == "uid_reutilizado":
        uid = next((l.split(":", 1)[1] for l in linhas if l.startswith("UID")), "evento-1")
        # evento extra divergente reutilizando o MESMO UID
        saida.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid}",
                "DTSTART:20990101T000000Z",
                "SUMMARY:evento divergente com UID reutilizado",
                "END:VEVENT",
            ]
        )
    return "\r\n".join(saida)
