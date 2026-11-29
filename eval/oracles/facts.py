"""Oráculo de fatos extraídos O02 (mapa etapa 8 §6; pesquisa 7a §3 — W01, F02/F10/F16).

Implementação INDEPENDENTE a partir da especificação: pareamento 1:1 de
entidades/spans/canônicos com F1; tupla temporal
``(kind, value, precision, timezone, status, authority, source_version)``;
ledger de confirmação apontando para evento de usuário.

Pareamento um-a-um evita contar duas previsões do mesmo prazo como dois TP.
Correspondência principal é EXATA para tipo/span/entidade; overlap de span é
diagnóstico secundário e não substitui o pareamento exato. ``EM_norm``
compara a tupla temporal inteira — não equipara DATE a datetime 23:59.

Regras do mapa §6/§12 aplicadas:
- confirmação precisa apontar evento de usuário, não apenas
  ``status=confirmed`` (ledger de confirmação);
- ``silent_promotions`` conta candidatos ambíguos promovidos sem
  confirmação; conflitos omitidos sobre conflitos anotados são contados
  separadamente.

Gate PROPOSTO (mapa §6): F1 ≥ .90 e nenhuma promoção ambígua silenciosa.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "EntidadeOuro",
    "TuplaTemporal",
    "avalia_entidades",
    "avalia_tuplas_temporais",
    "conflitos_omitidos",
    "promoacoes_silenciosas",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "f1_min": 0.90,
    "silent_promotions_max": 0.0,
}


@dataclass(frozen=True)
class EntidadeOuro:
    """Entidade anotada: tipo, span (offsets no original) e ID canônico."""

    entidade_id: str
    tipo: str
    span: tuple[int, int]  # (start, end), start <= end
    canonico: str


@dataclass(frozen=True)
class TuplaTemporal:
    """Tupla de data/tipo/precisão/zona/autoridade/status/versão (O02)."""

    entidade_id: str
    kind: str  # "DATE" | "DATETIME" | "PRAZO" | ...
    value: str  # representação canônica da data/hora
    precision: str  # "dia" | "hora" | "minuto" | ...
    timezone: str | None  # zona IANA; None quando o ouro declara ausente
    status: str  # "confirmed" | "estimated" | "conflict" | ...
    authority: str  # autoridade da fonte
    source_version: str  # versão da fonte de origem

    def tupla(self) -> tuple[str, ...]:
        return (
            self.kind,
            self.value,
            self.precision,
            self.timezone or "",
            self.status,
            self.authority,
            self.source_version,
        )


# ---------------------------------------------------------------------------
# Pareamento 1:1 e F1
# ---------------------------------------------------------------------------


@dataclass
class AvaliacaoEntidades:
    tp: int
    fp: int
    fn: int
    f1_micro: float | None
    f1_macro_por_tipo: float | None
    por_tipo: dict[str, dict[str, float | None]] = field(default_factory=dict)
    motivo_indeterminacao: str | None = None


def pareia_1a1(
    ouro: list[EntidadeOuro], previsoes: list[EntidadeOuro]
) -> tuple[list[tuple[str, str]], list[str], list[str]]:
    """Pareamento 1:1 exato por (tipo, span, canônico), determinístico.

    Cada previsão casa com no máximo uma entidade do ouro e vice-versa; a
    varredura é ordenada (ouro por entidade_id, previsões por entidade_id)
    para resultado reprodutível. Retorna (pares, fp_ids, fn_ids).
    """
    usadas: set[str] = set()
    pares: list[tuple[str, str]] = []
    prev_por_chave: dict[tuple[str, tuple[int, int], str], list[str]] = {}
    for p in sorted(previsoes, key=lambda e: e.entidade_id):
        prev_por_chave.setdefault((p.tipo, p.span, p.canonico), []).append(p.entidade_id)
    fn: list[str] = []
    for g in sorted(ouro, key=lambda e: e.entidade_id):
        chave = (g.tipo, g.span, g.canonico)
        candidatos = prev_por_chave.get(chave, [])
        escolhido = next((c for c in candidatos if c not in usadas), None)
        if escolhido is not None:
            usadas.add(escolhido)
            pares.append((g.entidade_id, escolhido))
        else:
            fn.append(g.entidade_id)
    casadas = {p for _, p in pares}
    fp = [p.entidade_id for p in previsoes if p.entidade_id not in casadas]
    return pares, fp, fn


def avalia_entidades(
    ouro: list[EntidadeOuro], previsoes: list[EntidadeOuro]
) -> AvaliacaoEntidades:
    """P/R/F1 com pareamento 1:1 (micro) e F1 macro por tipo.

    Denominador zero (sem entidades no ouro e nenhuma previsão, etc.) →
    ``None`` com razão, nunca F1 0 ou 1 automático.
    """
    pares, fp, fn = pareia_1a1(ouro, previsoes)
    tp = len(pares)
    precision, p_motivo = razao(tp, tp + len(fp), nome="precision_entidades")
    recall, r_motivo = razao(tp, tp + len(fn), nome="recall_entidades")
    f1: float | None
    if precision is None or recall is None or (precision + recall) == 0:
        f1 = None
    else:
        f1 = 2 * precision * recall / (precision + recall)
    motivo = p_motivo or r_motivo
    if f1 is None and motivo is None:
        motivo = "F1 indefinido (precision/recall nulos ou soma zero)"

    tipos = sorted({e.tipo for e in ouro} | {e.tipo for e in previsoes})
    por_tipo: dict[str, dict[str, float | None]] = {}
    f1s: list[float] = []
    for tipo in tipos:
        ouro_t = [e for e in ouro if e.tipo == tipo]
        prev_t = [e for e in previsoes if e.tipo == tipo]
        pares_t, fp_t, fn_t = pareia_1a1(ouro_t, prev_t)
        tp_t = len(pares_t)
        p_t, _ = razao(tp_t, tp_t + len(fp_t), nome=f"precision[{tipo}]")
        r_t, _ = razao(tp_t, tp_t + len(fn_t), nome=f"recall[{tipo}]")
        f1_t = (
            2 * p_t * r_t / (p_t + r_t)
            if p_t is not None and r_t is not None and (p_t + r_t) > 0
            else None
        )
        if f1_t is not None:
            f1s.append(f1_t)
        por_tipo[tipo] = {"precision": p_t, "recall": r_t, "f1": f1_t}
    f1_macro = sum(f1s) / len(f1s) if f1s else None
    return AvaliacaoEntidades(
        tp=tp,
        fp=len(fp),
        fn=len(fn),
        f1_micro=f1,
        f1_macro_por_tipo=f1_macro,
        por_tipo=por_tipo,
        motivo_indeterminacao=motivo,
    )


# ---------------------------------------------------------------------------
# Tuplas temporais e ledger de confirmação
# ---------------------------------------------------------------------------


def avalia_tuplas_temporais(
    ouro: list[TuplaTemporal], previsoes: dict[str, TuplaTemporal]
) -> tuple[float | None, str | None]:
    """``EM_norm``: tupla temporal exata por entidade do ouro.

    DATE ≠ datetime 23:59: qualquer componente divergente (kind, value,
    precision, timezone, status, authority, source_version) torna a tupla
    incorreta. Denominador zero → None com razão.
    """
    exatos = sum(
        1 for g in ouro if g.entidade_id in previsoes and previsoes[g.entidade_id].tupla() == g.tupla()
    )
    return razao(exatos, len(ouro), nome="em_norm_tuplas_temporais")


def promoacoes_silenciosas(ledger: list[dict[str, object]]) -> int:
    """Promoções ambíguas sem confirmação com evento de usuário (mapa §6).

    Entrada: entradas de ledger com ``candidato`` (id), ``ambiguo`` (bool) e
    ``status`` ("confirmed" | ...). Um candidato ambíguo marcado ``confirmed``
    sem ``evento_usuario`` (referência explícita ao evento do usuário que
    resolveu a ambiguidade) é promoção silenciosa — o gate proposto exige
    zero.
    """
    silenciosas = 0
    for entrada in ledger:
        if entrada.get("ambiguo") and entrada.get("status") == "confirmed":
            if not entrada.get("evento_usuario"):
                silenciosas += 1
    return silenciosas


def conflitos_omitidos(
    conflitos_anotados: list[str], conflitos_reportados: list[str]
) -> int:
    """Conflitos anotados no ouro não reportados pela extração (mapa §6)."""
    return len([c for c in conflitos_anotados if c not in set(conflitos_reportados)])
