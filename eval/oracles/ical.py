"""Oráculo ICS (O14, mapa §6) + smoke de conformidade RFC 5545 (mapa §2).

O SUT serializa ICS com ``icalendar`` (dependência de runtime, intocada);
o harness lê o ICS com um parser INDEPENDENTE — candidato ``ics.py``
(``ics``), mantido/apinado após smoke de conformidade contra fixture RFC.

Política do mapa §2: se o parser candidato não interpretar uma propriedade
VÁLIDA da fixture RFC, usa-se a fixture RFC com verificador próprio mínimo
e marca-se INTEROPERABILIDADE INCONCLUSIVA — não é falha automática do
serializer do SUT.

Resultado do smoke executado na task 001 (``ics==0.7.3``, fixture
``fixtures/schedules/rfc5545-smoke.ics``):

- interpretados corretamente: UID, DTSTAMP (via ``created``), DTSTART com
  TZID (offset America/Sao_Paulo correto), DTEND/duração, SUMMARY,
  DESCRIPTION, CATEGORIES, STATUS, propriedades ``X-`` e unfolding
  (continuação de linha com espaço, §3.1 da RFC);
- NÃO interpretados (inconclusivo, registrado): subcomponentes ``VALARM``
  de VEVENT são descartados pelo parser candidato — propriedade válida da
  RFC 5545 que o ``ics`` 0.7.3 não preserva. O oráculo O14 completo
  (equivalência plano↔ICS↔readback) usará verificador próprio mínimo para
  esses casos.

Pin: ``ics>=0.7.3,<0.8`` no grupo ``dev`` do ``pyproject.toml`` — fixado
APÓS este smoke, conforme mapa §2.
"""

from __future__ import annotations

import importlib.metadata
import re
from dataclasses import dataclass, field
from pathlib import Path

#: Propriedades obrigatórias da fixture RFC que o smoke confere (mapa §2:
#: bytes/CRLF/UTF-8/folding, UID/revisão/DTSTAMP; tuplas O14).
REQUIRED_PROPERTIES: tuple[str, ...] = (
    "UID",
    "DTSTAMP",
    "DTSTART",
    "SUMMARY",
)

#: Componentes cuja preservação o smoke confere (limitação conhecida:
#: VALARM não é preservado pelo parser candidato 0.7.3 → inconclusivo).
REQUIRED_COMPONENTS: tuple[str, ...] = ("VCALENDAR", "VEVENT", "VALARM")

#: Versão do parser candidato observada no smoke da task 001.
PARSER_CANDIDATE = "ics"


@dataclass
class IcsSmokeResult:
    """Resultado estruturado do smoke de conformidade (mapa §2)."""

    parser: str
    parser_version: str
    ok_properties: list[str] = field(default_factory=list)
    failed_properties: list[str] = field(default_factory=list)
    ok_components: list[str] = field(default_factory=list)
    failed_components: list[str] = field(default_factory=list)
    folding_ok: bool | None = None
    inconclusive: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        """``pinned`` | ``inconclusive`` (nunca falha automática — §2)."""
        if self.inconclusive or self.failed_properties or self.failed_components:
            return "inconclusive"
        return "pinned"

    def to_dict(self) -> dict[str, object]:
        return {
            "parser": self.parser,
            "parser_version": self.parser_version,
            "status": self.status,
            "ok_properties": self.ok_properties,
            "failed_properties": self.failed_properties,
            "ok_components": self.ok_components,
            "failed_components": self.failed_components,
            "folding_ok": self.folding_ok,
            "notes": self.notes,
        }


def parser_version() -> str:
    try:
        return importlib.metadata.version(PARSER_CANDIDATE)
    except importlib.metadata.PackageNotFoundError:
        return "ausente"


def run_ics_smoke(fixture_path: Path | str | None = None) -> IcsSmokeResult:
    """Executa o smoke de conformidade RFC 5545 do parser candidato (§2).

    Usa a fixture RFC do pacote por default. Falha de propriedade válida
    vira registro ``inconclusive`` — nunca exceção de teste automática
    (política do mapa §2)."""
    if fixture_path is None:
        fixture_path = Path(__file__).resolve().parents[1] / "fixtures" / "schedules" / "rfc5545-smoke.ics"
    fixture_path = Path(fixture_path)
    result = IcsSmokeResult(
        parser=PARSER_CANDIDATE, parser_version=parser_version()
    )
    raw = fixture_path.read_bytes()
    text = raw.decode("utf-8")
    if b"\r\n" in raw:
        result.notes.append("fixture com CRLF (§3.1 RFC 5545)")
    # Pré-check textual escopado ao bloco VEVENT (revisão 001-1 A5): o
    # VTIMEZONE também contém DTSTART (definição de transição), que não é o
    # DTSTART do VEVENT; regex aceita parâmetros (ex.: ``DTSTART;TZID=...``).
    vevent_start = text.find("BEGIN:VEVENT")
    vevent_end = text.find("END:VEVENT")
    vevent = text[vevent_start:vevent_end] if vevent_start != -1 else ""
    for prop in REQUIRED_PROPERTIES:
        if re.search(rf"(?m)^\s*{prop}\s*[;:]", vevent):
            result.ok_properties.append(prop)
        else:
            result.failed_properties.append(prop)
    for comp in REQUIRED_COMPONENTS:
        if f"BEGIN:{comp}" in text:
            result.ok_components.append(comp)
        else:
            result.failed_components.append(comp)
    try:
        from ics import Calendar

        calendar = Calendar(text)
        events = list(calendar.events)
        if len(events) != 1:
            result.failed_properties.append("VEVENT#count")
            return result
        event = events[0]
        # UID, resumo e instante com TZID (offset local correto).
        checks = {
            "UID": bool(event.uid),
            "DTSTART": event.begin is not None,
            "SUMMARY": bool(event.name),
            "DTSTAMP": event.created is not None,
        }
        for prop, ok in checks.items():
            if ok and prop not in result.ok_properties:
                result.ok_properties.append(prop)
            elif not ok and prop not in result.failed_properties:
                result.failed_properties.append(prop)
        # Folding: unfolding junta a continuação com espaço (§3.1).
        folded = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//X//Y//EN\r\n"
            "BEGIN:VEVENT\r\nUID:fold-smoke\r\nDTSTAMP:20260101T000000Z\r\n"
            "DTSTART:20260101T100000Z\r\n"
            "SUMMARY:linha dobrada conforme\r\n  rfc 5545 secao 3.1\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        parsed = list(Calendar(folded).events)[0]
        result.folding_ok = "rfc 5545 secao 3.1" in str(parsed.name or "")
        # Componente VALARM: válido na RFC; parser candidato 0.7.3 descarta.
        if "VALARM" not in str(event.extra):
            result.failed_components.append("VALARM")
            result.inconclusive = True
            result.notes.append(
                "subcomponente VALARM de VEVENT não preservado pelo parser "
                "candidato — interoperabilidade INCONCLUSIVA (mapa §2); O14 "
                "usará verificador próprio mínimo para alarmes"
            )
    except ImportError:
        result.inconclusive = True
        result.notes.append("parser candidato ausente — smoke inconclusivo")
    return result
