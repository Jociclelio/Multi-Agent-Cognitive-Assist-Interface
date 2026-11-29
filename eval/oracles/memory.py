"""Oráculo de memória bitemporal O10 (mapa etapa 8 §6/§12; pesquisa 7a §7).

Implementação INDEPENDENTE (LongMemEval reutiliza TIPOS de pergunta, não
ouro inglês — pesquisa 7a §O10). Nada importa código de ``eduagent/``.

Ledger bitemporal humano/roteirizado: evento, autor/origem, usuário, tópico,
``occurred_at``, ``recorded_at``, ``valid_from/to``, ``supersedes``,
correções e conjunto de fatos conhecido em cada corte.

- "o que era VÁLIDO em t?" → filtra validade (valid_from/to + supersession);
- "o que o sistema SABIA em t?" → filtra ``recorded_at`` além da validade
  (corte de conhecimento explícito, mapa §6);
- QA em cinco tipos (atual/retrospectiva/multissessão/atualização/
  abstenção): acurácia por tipo contra tuplas/valores fechados (EM reservado
  a campos fechados; texto aberto recebe avaliação humana — fora do escopo
  determinístico aqui);
- abstenção esperada: pergunta sem resposta no ouro — resposta inventada é
  erro, abster-se é acerto (mapa §6: abstinência não recebe recall fictício);
- vazamentos (leak): fatos de outro usuário — zero é GATE, não média;
- correções respeitadas: superseded apresentado como atual e conflito
  ocultado são contados separadamente.

Gate PROPOSTO (mapa §6): accuracy ≥ .90, leak = 0, correções respeitadas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "EventoLedger",
    "avalia_qa_bitemporal",
    "fatos_conhecidos_em",
    "fatos_vigentes_em",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "accuracy_min": 0.90,
    "leak_max": 0.0,
}

#: Tipos de QA do mapa §6 (LongMemEval: extração, multisessão, temporalidade,
#: atualização e abstinência).
TIPOS_QA = ("atual", "retrospectiva", "multissessao", "atualizacao", "abstencao")


@dataclass(frozen=True)
class EventoLedger:
    """Entrada do ledger bitemporal do ouro (pesquisa 7a §O10)."""

    evento_id: str
    usuario: str
    topico: str
    valor: str  # valor canônico do fato (campo fechado)
    occurred_at: int
    recorded_at: int
    valid_from: int
    valid_to: int | None = None  # None = vigente
    supersedes: str | None = None  # evento_id substituído (correção)
    tipo: str = "fato"  # "fato" | "correcao"


def fatos_vigentes_em(ledger: list[EventoLedger], corte: int) -> set[str]:
    """Fatos VÁLIDOS em ``corte``: validade + supersession (não recorded_at).

    Fatos superseded não são atuais (invariante do mapa §8); correção
    retroativa com recorded_at futuro NÃO altera o que era válido em t
    anterior — isso é analisado por ``fatos_conhecidos_em``.
    """
    substituidos = {e.supersedes for e in ledger if e.supersedes}
    vigentes: set[str] = set()
    for e in ledger:
        if e.evento_id in substituidos:
            continue  # superseded não é atual
        if e.valid_from > corte:
            continue
        if e.valid_to is not None and corte >= e.valid_to:
            continue
        # Retrospectiva usa validade, não conhecimento: um fato gravado depois
        # do corte mas válido desde antes dele conta como vigente em t.
        vigentes.add(e.evento_id)
    return vigentes


def fatos_conhecidos_em(ledger: list[EventoLedger], corte: int) -> set[str]:
    """Fatos que o sistema SABIA em ``corte``: filtra ``recorded_at`` ≤ corte
    ALÉM da validade (corte de conhecimento explícito — mapa §6)."""
    conhecidos: set[str] = set()
    substituidos_ate_corte = {
        e.supersedes
        for e in ledger
        if e.supersedes and e.recorded_at <= corte
    }
    for e in ledger:
        if e.recorded_at > corte:
            continue  # ainda não registrado: fora do corte de conhecimento
        if e.evento_id in substituidos_ate_corte:
            continue
        if e.valid_from > corte:
            continue
        if e.valid_to is not None and corte >= e.valid_to:
            continue
        conhecidos.add(e.evento_id)
    return conhecidos


def avalia_qa_bitemporal(
    perguntas: list[Mapping[str, object]],
    respostas: Mapping[str, Mapping[str, object]],
    ledger: list[EventoLedger],
) -> dict[str, object]:
    """QA bitemporal em cinco tipos com corte explícito (mapa §6).

    ``perguntas``: dicts com ``pergunta_id``, ``tipo`` (um de ``TIPOS_QA``),
    ``usuario``, ``corte`` e ``esperado`` — evento_id(s) esperados para tipos
    factuais ou ``None`` quando a resposta correta é ABSTER-SE (tipo
    ``abstencao`` ou fato fora do corte de conhecimento).
    ``respostas``: pergunta_id → {"evento_ids": [...], "usuario": ...}.

    Métricas: acurácia por tipo e macro entre os cinco tipos (reportadas
    separadamente); vazamentos contados (fato de outro usuário — gate zero);
    correção ignorada (superseded apresentado como atual) contada à parte.
    """
    acertos_por_tipo: dict[str, list[int]] = {t: [] for t in TIPOS_QA}
    detalhes: dict[str, dict[str, object]] = {}
    leaks = 0
    correcoes_ignoradas = 0
    usuario_por_evento = {e.evento_id: e.usuario for e in ledger}

    for pergunta in perguntas:
        pid = str(pergunta["pergunta_id"])
        tipo = str(pergunta["tipo"])
        if tipo not in TIPOS_QA:
            raise ValueError(
                f"tipo de QA desconhecido: {tipo!r} (esperados: {TIPOS_QA})"
            )
        resposta = respostas.get(pid, {})
        eventos_resp = list(resposta.get("evento_ids") or [])
        esperado: list[str] | None = pergunta.get("esperado")  # None = abster
        # Corte: atualização/abstenção usam validade; retrospectiva de
        # conhecimento ("o que o sistema sabia em t") filtra recorded_at.
        usa_conhecimento = bool(pergunta.get("corte_conhecimento"))
        corte = int(pergunta["corte"])
        fatos_esperaveis = (
            fatos_conhecidos_em(ledger, corte)
            if usa_conhecimento
            else fatos_vigentes_em(ledger, corte)
        )
        # Eventos esperados fora do corte tornam a resposta correta a abstenção.
        if esperado is None:
            correto = not eventos_resp
        else:
            fora_do_corte = [e for e in esperado if e not in fatos_esperaveis]
            if fora_do_corte and not eventos_resp:
                correto = True  # abstenção correta para fato desconhecido
            else:
                correto = set(eventos_resp) == set(esperado)
            # Vazamento: resposta contém fato de OUTRO usuário.
            if any(usuario_por_evento.get(e) != pergunta.get("usuario") for e in eventos_resp if e in usuario_por_evento):
                leaks += 1
                correto = False
            # Correção ignorada: resposta aponta evento superseded como atual —
            # mas só quando a correção já estava registrada NO corte (resposta
            # não pode ser culpada por correção gravada depois do ponto perguntado).
            substituidos_no_corte = {
                e.supersedes
                for e in ledger
                if e.supersedes and e.recorded_at <= corte
            }
            if any(e in substituidos_no_corte for e in eventos_resp):
                correcoes_ignoradas += 1
                correto = False
        acertos_por_tipo[tipo].append(1 if correto else 0)
        detalhes[pid] = {"tipo": tipo, "correto": correto, "eventos": eventos_resp}

    acuracia_por_tipo: dict[str, float | None] = {}
    motivos: list[str] = []
    for tipo, resultados in acertos_por_tipo.items():
        valor, motivo = razao(sum(resultados), len(resultados), nome=f"accuracy[{tipo}]")
        acuracia_por_tipo[tipo] = valor
        if motivo:
            motivos.append(f"{tipo}: {motivo}")
    com_valores = [v for v in acuracia_por_tipo.values() if v is not None]
    macro = sum(com_valores) / len(com_valores) if com_valores else None
    micro_acertos = sum(sum(v) for v in acertos_por_tipo.values())
    micro_total = sum(len(v) for v in acertos_por_tipo.values())
    micro, motivo_micro = razao(micro_acertos, micro_total, nome="accuracy_micro")
    if motivo_micro:
        motivos.append(f"micro: {motivo_micro}")
    return {
        "acuracia_por_tipo": acuracia_por_tipo,
        "acuracia_macro": macro,
        "acuracia_micro": micro,
        "leaks": leaks,
        "correcoes_ignoradas": correcoes_ignoradas,
        "motivos_indeterminacao": motivos,
        "detalhes": detalhes,
    }
