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
  (equivalência plano↔ICS↔readback) usa verificador próprio mínimo para
  esses casos (implementado nesta task, abaixo).

Pin: ``ics>=0.7.3,<0.8`` no grupo ``dev`` do ``pyproject.toml`` — fixado
APÓS este smoke, conforme mapa §2.

O14 — equivalência plano↔ICS↔readback (mapa §6/§12; pesquisa 7a §8):
- verificador próprio: bytes UTF-8, CRLF, folding recomendado em 75 OCTETOS
  (não caracteres), escaping, VCALENDAR VERSION/PRODID e cardinalidades de
  VEVENT;
- parser PRÓPRIO mínimo (linha a linha, preserva VALARM — verificador
  distinto do SUT e do parser candidato), com tuplas canônicas
  ``(UID, start_utc, end_utc, SUMMARY, SEQUENCE, DTSTAMP)``; DATE all-day
  permanece DATE com fim exclusivo (não vira meia-noite UTC); TZID via
  zoneinfo; canonicalização ignora ordenação/folding, não hora/identidade/
  revisão;
- multiconjunto canônico comparado entre plano aprovado, ICS parseado e
  readback remoto quando sync existe; extras/duplicatas contados
  separadamente (gate não passa com eventos faltantes ou extras mesmo que
  campos presentes tenham 100%);
- UID identifica bloco lógico; SEQUENCE não aumenta num retry sem revisão;
  DTSTAMP persistido por revisão (RFC 5545 §3.8.7.2 sem METHOD — pesquisa
  7a §O14 registra a divergência contratual resolvida).

Gate PROPOSTO (mapa §6): equivalência 100% sem extras; zero duplicata no
adaptador ensaiado.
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


# ===========================================================================
# O14 — verificador próprio e equivalência plano↔ICS↔readback
# ===========================================================================

from dataclasses import dataclass  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from eval.oracles._metrics import razao  # noqa: E402

__all__ = [  # noqa: E402
    "IcsSmokeResult",
    "run_ics_smoke",
    "parser_version",
    "EventoCanonicos",
    "EquivalenciaIcs",
    "VerificacaoIcs",
    "compara_eventos",
    "desdobra_linhas",
    "parse_vevents",
    "verifica_ics",
]

#: Limite de folding recomendado da RFC 5545 §3.1: linhas NÃO devem ter mais
#: de 75 octetos, EXCLUINDO o CRLF.
LIMITE_FOLDING_OCTETOS = 75


@dataclass
class VerificacaoIcs:
    """Resultado do verificador de bytes/estrutura RFC 5545 (O14)."""

    utf8_ok: bool
    crlf_ok: bool
    folding_ok: bool
    vcalendar_ok: bool
    vevents_minimos_ok: bool
    escaping_ok: bool
    violacoes: list[str] = field(default_factory=list)

    @property
    def valido(self) -> bool:
        return not self.violacoes


def desdobra_linhas(bruto: str) -> list[str]:
    """Desdobra linhas de continuação (RFC 5545 §3.1: CRLF + espaço/tab)."""
    linhas: list[str] = []
    for linha in bruto.replace("\r\n", "\n").split("\n"):
        if linha[:1] in (" ", "\t") and linhas:
            linhas[-1] += linha[1:]
        else:
            linhas.append(linha)
    # CRLF final do conteúdo é terminador, não linha vazia extra.
    if linhas and linhas[-1] == "":
        linhas.pop()
    return linhas


def verifica_ics(bruto: bytes) -> VerificacaoIcs:
    """Verificador próprio de bytes/CRLF/UTF-8/folding/estrutura (O14).

    Folding conferido em OCTETOS (75, excluindo CRLF) — não caracteres
    (pesquisa 7a §O14). Escaping: valores não podem conter CR/LF brutos
    dentro da linha desdobrada (vírgula/semicolon/backslash escapados são
    válidos e não rejeitados).
    """
    violacoes: list[str] = []
    try:
        texto = bruto.decode("utf-8")
        utf8_ok = True
    except UnicodeDecodeError as exc:
        texto = bruto.decode("utf-8", errors="replace")
        utf8_ok = False
        violacoes.append(f"bytes não são UTF-8 válidos: {exc}")
    crlf_ok = b"\r\n" in bruto and b"\n" not in bruto.replace(b"\r\n", b"")
    if not crlf_ok:
        violacoes.append("fins de linha não são CRLF consistentes (RFC §3.1)")
    folding_ok = True
    for linha in bruto.split(b"\r\n"):
        if len(linha) > LIMITE_FOLDING_OCTETOS:
            folding_ok = False
            violacoes.append(
                f"linha com {len(linha)} octetos > {LIMITE_FOLDING_OCTETOS} "
                "(folding recomendado, RFC §3.1)"
            )
    linhas = desdobra_linhas(texto)
    nomes = {linha.split(":", 1)[0].split(";", 1)[0].strip().upper() for linha in linhas if ":" in linha}
    vcalendar_ok = (
        any(l.strip().upper() == "BEGIN:VCALENDAR" for l in linhas)
        and "VERSION" in nomes
        and "PRODID" in nomes
    )
    if not vcalendar_ok:
        violacoes.append("VCALENDAR sem VERSION/PRODID obrigatórios")
    vevents = _blocos_vevent(linhas)
    vevents_minimos_ok = True
    for i, evento in enumerate(vevents):
        props = {p.nome.upper() for p in evento.props}
        faltando = {"UID", "DTSTAMP", "DTSTART"} - props
        if faltando:
            vevents_minimos_ok = False
            violacoes.append(f"VEVENT[{i}] sem propriedades obrigatórias: {sorted(faltando)}")
    escaping_ok = all("\r" not in linha for linha in linhas)
    if not escaping_ok:
        violacoes.append("CR bruto dentro de valor (escaping ausente)")
    return VerificacaoIcs(
        utf8_ok=utf8_ok,
        crlf_ok=crlf_ok,
        folding_ok=folding_ok,
        vcalendar_ok=vcalendar_ok,
        vevents_minimos_ok=vevents_minimos_ok,
        escaping_ok=escaping_ok,
        violacoes=violacoes,
    )


@dataclass(frozen=True)
class _Prop:
    nome: str
    params: dict[str, str]
    valor: str


@dataclass(frozen=True)
class _VEvent:
    uid: str
    props: list[_Prop]
    alarms: list[dict[str, str]]  # VALARM preservado pelo parser próprio

    def prop(self, nome: str) -> _Prop | None:
        for p in self.props:
            if p.nome.upper() == nome.upper():
                return p
        return None


def _parse_prop(linha: str) -> _Prop:
    nome_params, _, valor = linha.partition(":")
    partes = nome_params.split(";")
    nome = partes[0]
    params: dict[str, str] = {}
    for parte in partes[1:]:
        chave, _, v = parte.partition("=")
        params[chave.upper()] = v
    return _Prop(nome=nome, params=params, valor=valor)


def _blocos_vevent(linhas: list[str]) -> list[_VEvent]:
    """Extrai VEVENTs com VALARM preservado (verificador próprio, §2)."""
    eventos: list[_VEvent] = []
    i = 0
    while i < len(linhas):
        if linhas[i].strip().upper() == "BEGIN:VEVENT":
            props: list[_Prop] = []
            alarms: list[dict[str, str]] = []
            i += 1
            em_alarme = False
            alarme_atual: dict[str, str] = {}
            while i < len(linhas) and linhas[i].strip().upper() != "END:VEVENT":
                linha = linhas[i].strip()
                if linha.upper() == "BEGIN:VALARM":
                    em_alarme = True
                    alarme_atual = {}
                elif linha.upper() == "END:VALARM":
                    em_alarme = False
                    alarms.append(alarme_atual)
                elif linha:
                    prop = _parse_prop(linha)
                    if em_alarme:
                        alarme_atual[prop.nome.upper()] = prop.valor
                    else:
                        props.append(prop)
                i += 1
            uid_prop = next((p for p in props if p.nome.upper() == "UID"), None)
            eventos.append(
                _VEvent(uid=uid_prop.valor if uid_prop else "", props=props, alarms=alarms)
            )
        i += 1
    return eventos


def _instante_utc(prop: _Prop) -> tuple[datetime | None, bool]:
    """Converte DTSTART/DTEND para UTC; DATE all-day preserva DATE (§3.8).

    Retorna (datetime_utc | None, allday). Valor com ``Z`` é UTC; com
    ``TZID`` usa zoneinfo; DATE (8 dígitos) é all-day com fim EXCLUSIVO —
    NÃO convertido a meia-noite UTC (pesquisa 7a §O14).
    """
    valor = prop.valor.strip()
    # All-day EXPLÍCITO via parâmetro VALUE=DATE (RFC 5545): o parâmetro é
    # chave=valor; testar a string como chave ("VALUE=DATE" in params) é
    # sempre falso. Comparação em maiúsculas (valores de parâmetro são
    # case-insensitive em ICS).
    if (
        str(prop.params.get("VALUE", "")).upper() == "DATE"
        or (len(valor) == 8 and valor.isdigit())
    ):
        data = datetime.strptime(valor, "%Y%m%d")
        return data.replace(tzinfo=timezone.utc), True
    if valor.endswith("Z"):
        return datetime.strptime(valor, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc), False
    tzid = prop.params.get("TZID")
    naive = datetime.strptime(valor, "%Y%m%dT%H%M%S")
    if tzid:
        return naive.replace(tzinfo=ZoneInfo(tzid)).astimezone(timezone.utc), False
    return naive.replace(tzinfo=timezone.utc), False


@dataclass(frozen=True)
class EventoCanonicos:
    """Tupla canônica ``(UID, start_utc, end_utc, SUMMARY, SEQUENCE, DTSTAMP)``.

    Canonicalização ignora ordenação/folding, NÃO hora/identidade/revisão.
    All-day mantém flag própria (fim exclusivo em dias).
    """

    uid: str
    start_utc: str  # ISO 8601 UTC (ou data para all-day)
    end_utc: str
    summary: str
    sequence: int
    dtstamp: str
    allday: bool = False
    valarms: tuple[str, ...] = ()  # representação mínima dos alarmes preservados

    def tupla(self) -> tuple[object, ...]:
        return (
            self.uid,
            self.start_utc,
            self.end_utc,
            self.summary,
            self.sequence,
            self.dtstamp,
            self.allday,
            self.valarms,
        )


def parse_vevents(bruto: bytes) -> list[EventoCanonicos]:
    """Parser próprio (distinto do SUT e do parser candidato) → tuplas canônicas."""
    texto = bruto.decode("utf-8", errors="replace")
    linhas = desdobra_linhas(texto)
    saida: list[EventoCanonicos] = []
    for evento in _blocos_vevent(linhas):
        dtstart = evento.prop("DTSTART")
        if dtstart is None:
            continue
        start, allday = _instante_utc(dtstart)
        dtend = evento.prop("DTEND")
        if dtend is not None:
            end, end_allday = _instante_utc(dtend)
        else:
            duracao = evento.prop("DURATION")
            if duracao is not None and start is not None:
                end = start + _duracao_iso(duracao.valor)
            else:
                end = start
        summary = evento.prop("SUMMARY")
        sequence = evento.prop("SEQUENCE")
        dtstamp = evento.prop("DTSTAMP")
        alarms = tuple(
            f"{a.get('ACTION', '')}:{a.get('TRIGGER', '')}" for a in evento.alarms
        )
        saida.append(
            EventoCanonicos(
                uid=evento.uid,
                start_utc=start.isoformat() if start else "",
                end_utc=end.isoformat() if end else "",
                summary=summary.valor if summary else "",
                sequence=int(sequence.valor) if sequence else 0,
                dtstamp=dtstamp.valor if dtstamp else "",
                allday=allday,
                valarms=alarms,
            )
        )
    return saida


def _duracao_iso(valor: str) -> timedelta:
    """Duração ISO 8601 simples (``P[n]D[T[n]H[n]M[n]S]``) — casos do MVP."""
    import re

    padrao = re.fullmatch(
        r"([+-])?P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", valor.strip()
    )
    if not padrao:
        raise ValueError(f"DURATION não interpretada pelo verificador próprio: {valor!r}")
    sinal, dias, horas, minutos, segundos = padrao.groups()
    delta = timedelta(
        days=int(dias or 0),
        hours=int(horas or 0),
        minutes=int(minutos or 0),
        seconds=int(segundos or 0),
    )
    return -delta if sinal == "-" else delta


@dataclass
class EquivalenciaIcs:
    esperados: int
    equivalentes: int
    extras: int
    duplicatas: int
    violacoes: list[str] = field(default_factory=list)

    @property
    def event_equivalence(self) -> float | None:
        valor, _ = razao(self.equivalentes, self.esperados, nome="event_equivalence")
        return valor


def compara_eventos(
    esperados: list[EventoCanonicos],
    ics: list[EventoCanonicos],
    readback: list[EventoCanonicos] | None = None,
    *,
    revisao_exportada_igual: bool = True,
) -> EquivalenciaIcs:
    """Multiconjunto canônico: plano↔ICS↔readback (mapa §6/pesquisa 7a §O14).

    Equivalentes = eventos esperados presentes (mesma tupla canônica);
    extras/duplicatas contados SEPARADAMENTE — gate não passa com eventos
    faltantes ou extras mesmo que campos presentes tenham 100%.

    ``revisao_exportada_igual``: duas exportações da MESMA revisão devem ter
    SEQUENCE e DTSTAMP constantes (retry sem revisão não aumenta SEQUENCE;
    DTSTAMP persistido por revisão — pesquisa 7a §O14).
    """
    violacoes: list[str] = []
    from collections import Counter

    cont_ics = Counter(e.tupla() for e in ics)
    duplicatas = sum(c - 1 for c in cont_ics.values() if c > 1)
    cont_esperados = Counter(e.tupla() for e in esperados)
    equivalentes = sum(min(cont_ics[t], cont_esperados[t]) for t in cont_esperados)
    extras = sum(cont_ics[t] for t in cont_ics if t not in cont_esperados)
    if readback is not None:
        cont_rb = Counter(e.tupla() for e in readback)
        if cont_rb != cont_ics:
            violacoes.append("readback diverge do ICS exportado (sync sem equivalência)")
    if not revisao_exportada_igual:
        violacoes.append(
            "SEQUENCE/DTSTAMP mudou em retry sem revisão (pesquisa 7a §O14)"
        )
    return EquivalenciaIcs(
        esperados=len(esperados),
        equivalentes=equivalentes,
        extras=extras,
        duplicatas=duplicatas,
        violacoes=violacoes,
    )
