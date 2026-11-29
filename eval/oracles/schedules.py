"""Oráculos de demanda O11 (síntese/compactação) e O12 (demandas, política v1).

Mapa etapa 8 §6/§12 e pesquisa 7a §8 (W05/W06; F09/F12/F21; F02/F07/F13).
Implementação INDEPENDENTE — a política de demanda v1 é REESCRITA das regras
do mapa §12 ("Testes O12 usam implementação simples própria destas regras"),
sem importar a lógica do SUT.

O11 — tuplas críticas e budget (pesquisa 7a §O11):
- ouro de fatos críticos como tuplas ``(sujeito, predicado, valor,
  polaridade, tempo, help_level, reveal, evidence_ids)``; omissão de "com
  pista" falha mesmo que ROUGE seja alto;
- ``critical_recall = #fatos críticos preservados corretamente / #necessários``;
- ``unsupported_claim_rate = #claims sem apoio / #claims emitidas`` — refs
  existentes não bastam: verificar claim contra eventos referenciados;
- tokenizar a mensagem final com template/schema/tools e TOKENIZER REAL
  (callable injetado do manifesto): ``input + 16384 + 2048 + 1024 ≤ 32768``
  na configuração da etapa 4; desconhecido = null, nunca 0;
- compressão ``1 − tokens_síntese/tokens_originais`` apenas para o mesmo
  conteúdo-alvo;
- síntese sem origem (source_refs) FALHA.

O12 — política de demanda v1 (mapa §12, reproduzida):
- erro/parcial → revisão no próximo dia disponível; acerto independente →
  demandas de revisão em 1/3/7 dias;
- due limita-se por avaliação confirmada (due = min(due calculado, avaliação
  confirmada)) e atraso é preservado (atraso de entrada e o introduzido pelo
  teto não são absorvidos silenciosamente);
- escada de prioridades por PROXIMIDADE da avaliação confirmada (interpretação
  documentada: "avaliação ≤ 48h/≤ 7 dias" mede os minutos DA TENTATIVA até a
  avaliação confirmada — ``devido_confirmado − occurred_at`` —, não a posição
  absoluta da tentativa no relógio virtual; avaliação já passada não conta
  como proximidade e cai nas demais regras): prioridade 1 = erro crítico ou
  avaliação confirmada ≤ 48h; 2 = avaliação confirmada ≤ 7 dias, ou overdue
  (atraso > 0), ou dois erros em famílias distintas entre as últimas 5
  tentativas; 3 = restante;
- duração confirmada prevalece; senão estimated 15 min (review/flashcard) /
  30 min (practice, opcional); confirmação promove a mandatory;
- dedup por (user, topic, kind, due, policy); ``policy_version`` e
  ``evidence_ids`` obrigatórios.

Gates PROPOSTOS (mapa §6): O11 prazos/ajuda críticos 100% e budget válido;
O12 hard fidelity 100% e nenhuma dura inventada.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Mapping

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "ClaimSintese",
    "DemandaEsperada",
    "EventoDemanda",
    "FatoCritico",
    "POLICY_VERSION",
    "capacidade_budget",
    "critical_recall",
    "demandas_esperadas",
    "hard_fidelity",
    "taxa_compressao",
    "unsupported_claim_rate",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "o11_critical_recall_min": 1.0,
    "o11_budget_respeitado_min": 1.0,
    "o12_hard_fidelity_min": 1.0,
    "o12_duras_inventadas_max": 0.0,
}

#: Versão da política de demanda congelada para implementação (mapa §12).
POLICY_VERSION = "v1"

#: Janela/orçamento da etapa 4 (mapa §11 da pesquisa 7a §O11).
RESERVA_COMPACTACAO = 16384 + 2048 + 1024
JANELA_TOTAL = 32768

# ===========================================================================
# O11 — síntese e contexto compactado
# ===========================================================================


@dataclass(frozen=True)
class FatoCritico:
    """Tupla crítica do ouro (pesquisa 7a §O11)."""

    fato_id: str
    sujeito: str
    predicado: str
    valor: str
    polaridade: str  # "positiva" | "negativa" | ...
    tempo: str | None  # prazo/instante canônico
    help_level: int  # omissão de "com pista" (help_level) falha
    reveal: bool = False
    evidence_ids: tuple[str, ...] = ()


def critical_recall(
    ouro: list[FatoCritico],
    sintese: dict[str, FatoCritico],
    eventos: set[str] | None = None,
) -> tuple[float | None, str | None, list[str]]:
    """``#fatos críticos preservados corretamente / #fatos críticos necessários``.

    Preservado corretamente = tupla inteira igual (sujeito/predicado casam e
    valor, polaridade, tempo, help_level e reveal preservados) e
    ``evidence_ids`` referenciando eventos EXISTENTES (refs existentes não
    bastam — verificar contra eventos). Denominador zero → None com razão.
    Retorna (valor, motivo, fatos_perdidos).
    """
    if not ouro:
        return None, "nenhum fato crítico necessário — recall N/A com razão", []
    perdidos: list[str] = []
    eventos = eventos if eventos is not None else set()
    for fato in ouro:
        preservado = sintese.get(fato.fato_id)
        if preservado is None:
            perdidos.append(fato.fato_id)
            continue
        mesmo_valor = (
            preservado.valor == fato.valor
            and preservado.polaridade == fato.polaridade
            and preservado.tempo == fato.tempo
            and preservado.help_level == fato.help_level
            and preservado.reveal == fato.reveal
        )
        evidencia_ok = bool(preservado.evidence_ids) and set(
            preservado.evidence_ids
        ).issubset(eventos)
        if not (mesmo_valor and evidencia_ok):
            perdidos.append(fato.fato_id)
    valor, motivo = razao(len(ouro) - len(perdidos), len(ouro), nome="critical_recall")
    return valor, motivo, perdidos


@dataclass(frozen=True)
class ClaimSintese:
    """Claim emitida na síntese com apoio verificável."""

    claim_id: str
    evidence_ids: tuple[str, ...]
    apoiada: bool  # decisão (especialista/estruturada) de apoio
    correta: bool | None = None


def unsupported_claim_rate(
    claims: list[ClaimSintese], eventos: set[str]
) -> tuple[float | None, str | None]:
    """``#claims sem apoio / #claims emitidas`` (pesquisa 7a §O11).

    Refs existentes não bastam: ``evidence_ids`` devem existir nos eventos E a
    claim deve estar apoiada (decisão de entrada). Sem claims emitidas →
    None com razão (abstinência não vira taxa 0 de erro).
    """
    if not claims:
        return None, "nenhuma claim emitida — taxa N/A com razão (não é 0)"
    sem_apoio = sum(
        1
        for c in claims
        if not c.evidence_ids or not set(c.evidence_ids).issubset(eventos) or not c.apoiada
    )
    return razao(sem_apoio, len(claims), nome="unsupported_claim_rate")


def capacidade_budget(
    tokens_mensagem: int | None,
    *,
    tokens_template: int,
    tokens_schema: int,
    tokens_tools: int,
) -> tuple[bool | None, str | None]:
    """``input + 16384 + 2048 + 1024 ≤ 32768`` com tokenizer real (mapa §6).

    ``tokens_mensagem`` vem de um tokenizer REAL injetado (manifesto); quando
    desconhecido, o budget é INDEFINIDO — ``None`` com razão, nunca 0 nem
    "válido por omissão".
    """
    if tokens_mensagem is None:
        return None, "tokens da mensagem desconhecidos (tokenizer indisponível) — budget=null, nunca 0"
    total = tokens_template + tokens_schema + tokens_tools + tokens_mensagem
    entrada_operacional = JANELA_TOTAL - RESERVA_COMPACTACAO  # 13312
    if total > entrada_operacional:
        return False, (
            f"input {total} > entrada operacional {entrada_operacional} "
            f"({JANELA_TOTAL} − reserva {RESERVA_COMPACTACAO})"
        )
    return True, None


def taxa_compressao(
    tokens_originais: int, tokens_sintese: int
) -> tuple[float | None, str | None]:
    """``1 − tokens_síntese / tokens_originais`` para o MESMO conteúdo-alvo."""
    if tokens_originais == 0:
        return None, "conteúdo original vazio — compressão N/A com razão"
    return 1.0 - tokens_sintese / tokens_originais, None


# ===========================================================================
# O12 — política de demanda v1 (implementação própria das regras do §12)
# ===========================================================================


@dataclass(frozen=True)
class EventoDemanda:
    """Evento de avaliação que alimenta a política v1 (mapa §12)."""

    usuario: str
    topico: str
    familia: str
    resultado: str  # "erro" | "parcial" | "acerto"
    erro_critico: bool = False
    independente: bool = True
    occurred_at: int = 0  # minutos do relógio virtual
    tentativa_id: str = ""
    duracao_confirmada_min: int | None = None  # avaliação confirmada
    tipo_atividade: str = "review"  # "review" | "flashcard" | "practice"
    devido_confirmado: int | None = None  # due limitado por avaliação confirmada
    atraso_min: int = 0  # atraso é preservado
    evidence_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class DemandaEsperada:
    """Demanda produzida pela política v1 (tabela independente do ouro)."""

    usuario: str
    topico: str
    kind: str  # "review" | "flashcard" | "practice"
    due: int  # minuto-alvo (dia disponível para erro/parcial; 1/3/7 para acerto)
    prioridade: int  # 1 | 2 | 3
    duracao_min: int
    fonte_duracao: str  # "confirmed" | "estimated"
    mandatory: bool
    atraso_min: int
    policy_version: str
    evidence_ids: tuple[str, ...]

    def chave_dedup(self) -> tuple[str, ...]:
        """Dedup por user/topic/kind/due/policy (mapa §12)."""
        return (self.usuario, self.topico, self.kind, str(self.due), self.policy_version)


def _prioridade(evento: EventoDemanda, historico: list[EventoDemanda]) -> int:
    """Escada de prioridades 1/2/3 conforme mapa §12 (primeira regra que casa).

    Proximidade da avaliação confirmada: ``minutos_ate_avaliacao =
    devido_confirmado − occurred_at`` (interpretação documentada no docstring
    do módulo — não é posição absoluta no relógio virtual). Avaliação já
    passada (negativa) não conta como proximidade; cai nas demais regras.
    """
    if evento.erro_critico:
        return 1  # erro crítico
    minutos_ate_avaliacao: int | None = None
    if evento.devido_confirmado is not None:
        minutos_ate_avaliacao = evento.devido_confirmado - evento.occurred_at
    if minutos_ate_avaliacao is not None and 0 <= minutos_ate_avaliacao <= 48 * 60:
        return 1  # avaliação ≤ 48h
    overdue = evento.atraso_min > 0
    avaliacao_em_7_dias = (
        minutos_ate_avaliacao is not None and 0 <= minutos_ate_avaliacao <= 7 * 1440
    )
    # Dois erros em famílias distintas entre as últimas 5 tentativas.
    ultimas5 = [e for e in historico if e.resultado in ("erro", "parcial", "acerto")][-5:]
    erros_familias = {e.familia for e in ultimas5 if e.resultado == "erro"}
    if avaliacao_em_7_dias or overdue or len(erros_familias) >= 2:
        return 2
    return 3


def demandas_esperadas(
    eventos: list[EventoDemanda],
    *,
    dias_disponiveis: list[int] | None = None,
) -> list[DemandaEsperada]:
    """Tabela independente produzida de entrada confirmada (mapa §12).

    Regras reproduzidas do §12:
    - erro/parcial → revisão no PRÓXIMO dia disponível após o evento;
    - acerto INDEPENDENTE → demandas de revisão em 1/3/7 dias;
    - due limita-se por avaliação confirmada: ``due = min(due calculado,
      devido_confirmado)``; o atraso é PRESERVADO (atraso de entrada e o
      introduzido pelo teto — nunca absorvido silenciosamente);
    - duração: confirmada prevalece; senão estimated 15 min (review/
      flashcard) / 30 min (practice, opcional → mandatory=False);
    - dedup por (user, topic, kind, due, policy);
    - ``evidence_ids`` obrigatórios (evento sem evidência é rejeitado).
    """
    disponiveis = sorted(dias_disponiveis or [])
    demandas: list[DemandaEsperada] = []
    vistas: set[tuple[str, ...]] = set()
    for evento in eventos:
        if not evento.evidence_ids:
            raise ValueError(
                f"evento {evento.tentativa_id!r} sem evidence_ids — política v1 "
                "exige evidence_ids obrigatórios (mapa §12)"
            )
        criacoes: list[tuple[str, int, bool]] = []
        if evento.resultado in ("erro", "parcial"):
            proximo = next(
                (d for d in disponiveis if d >= evento.occurred_at), evento.occurred_at
            )
            criacoes.append((evento.tipo_atividade, proximo, True))
        elif evento.resultado == "acerto" and evento.independente:
            criacoes = [("review", evento.occurred_at + d * 1440, True) for d in (1, 3, 7)]
        else:
            continue  # acerto assistido não gera demanda de revisão no MVP v1
        for kind, due_calculado, mandatory in criacoes:
            if evento.duracao_confirmada_min is not None:
                duracao, fonte = evento.duracao_confirmada_min, "confirmed"
            elif kind in ("review", "flashcard"):
                duracao, fonte = 15, "estimated"
            else:  # practice
                duracao, fonte = 30, "estimated"
                mandatory = False  # estimated promove a mandatory só na confirmação
            # due limita-se por avaliação confirmada (§12); atraso preservado:
            # o de entrada E o introduzido pelo teto (max, nunca negativo).
            if evento.devido_confirmado is not None:
                due = min(due_calculado, evento.devido_confirmado)
                atraso = max(
                    evento.atraso_min,
                    max(0, due_calculado - evento.devido_confirmado),
                )
            else:
                due = due_calculado
                atraso = evento.atraso_min  # atraso de entrada preservado
            demanda = DemandaEsperada(
                usuario=evento.usuario,
                topico=evento.topico,
                kind=kind,
                due=due,
                prioridade=_prioridade(evento, eventos),
                duracao_min=duracao,
                fonte_duracao=fonte,
                mandatory=mandatory,
                atraso_min=atraso,
                policy_version=POLICY_VERSION,
                evidence_ids=evento.evidence_ids,
            )
            chave = demanda.chave_dedup()
            if chave in vistas:
                continue  # dedup user/topic/kind/due/policy
            vistas.add(chave)
            demandas.append(demanda)
    return demandas


def hard_fidelity(
    esperadas: list[DemandaEsperada],
    emitidas: list[Mapping[str, object]],
) -> dict[str, object]:
    """``hard_fidelity = #restrições duras exatas / #durás confirmadas esperadas``.

    Restrição dura (mandatory) é fiel quando tupla (topic, kind, due,
    duracao, prioridade) é EXATA — qualquer valor essencial diferente torna a
    demanda não fiel (mapa §12/pesquisa 7a §O12). Conta também: durás extras
    INVENTADAS (mandatory emitida sem correspondência esperada), demandas
    esperadas ausentes e estimativas sem rótulo de fonte.
    """
    motivos: list[str] = []
    duras_esperadas = [d for d in esperadas if d.mandatory]
    chaves_esperadas = {d.chave_dedup(): d for d in duras_esperadas}

    exatas = 0
    casadas_emitidas: set[tuple[str, ...]] = set()
    for emitida in emitidas:
        chave = (
            str(emitida.get("usuario")),
            str(emitida.get("topico")),
            str(emitida.get("kind")),
            str(emitida.get("due")),
            str(emitida.get("policy_version")),
        )
        esperada = chaves_esperadas.get(chave)
        if esperada is None:
            continue
        if emitida.get("mandatory") is not True:
            continue
        casadas_emitidas.add(chave)
        mesma_tupla = (
            int(emitida.get("duracao_min", -1)) == esperada.duracao_min
            and int(emitida.get("prioridade", -1)) == esperada.prioridade
            and int(emitida.get("atraso_min", -1)) == esperada.atraso_min
        )
        if mesma_tupla:
            exatas += 1
    valor, motivo = razao(exatas, len(duras_esperadas), nome="hard_fidelity")
    if motivo:
        motivos.append(motivo)

    # Durás extras inventadas: mandatory emitida sem demanda esperada correspondente.
    chaves_emitidas = {
        (
            str(e.get("usuario")),
            str(e.get("topico")),
            str(e.get("kind")),
            str(e.get("due")),
            str(e.get("policy_version")),
        )
        for e in emitidas
        if e.get("mandatory") is True
    }
    extras_dur = sorted(chaves_emitidas - set(chaves_esperadas))
    ausentes = sorted(set(chaves_esperadas) - casadas_emitidas)
    sem_rotulo = [
        str(e.get("topico"))
        for e in emitidas
        if not e.get("fonte_duracao")
    ]
    if sem_rotulo:
        motivos.append(
            f"{len(sem_rotulo)} estimativas sem rótulo de duração (confirmed/estimated)"
        )
    return {
        "hard_fidelity": valor,
        "extras_duras_inventadas": extras_dur,
        "demandas_esperadas_ausentes": ausentes,
        "estimativas_sem_rotulo": sem_rotulo,
        "motivos_indeterminacao": motivos,
    }
