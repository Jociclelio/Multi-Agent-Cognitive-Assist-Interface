"""Oráculos de efeitos e infraestrutura (O16 — mapa §6/§7; pesquisa 7a §9).

O16 — recibo, alteração, exclusão e recuperação (W10/W11; F15/F18/F21):
implementação INDEPENDENTE sobre um LEDGER EXTERNO do controlador de teste
(fora do DB sob ensaio), snapshots lógicos antes/depois e backend de efeito
próprio (mock com contador de recursos/versões). Nada importa código de
``eduagent/``.

- ``duplicate_effects = Σ_op max(0, #efeitos_lógicos_observados − 1)``;
- ``committed_losses = #operações comprometidas cujo efeito local durável
  esperado desapareceu`` — pendente/desconhecido é estado PRÓPRIO, não perda
  presumida; retries de leitura não contam como duplicação de efeito;
- atomicidade: eventos/projeção/outbox são TUDO OU NADA (snapshots lógicos
  antes/depois de cada crashpoint CP0–CP6 do mapa §7);
- recibo: mesmo operation_id+digest repetido retorna recibo semanticamente
  idêntico; digest diferente é NEGADO; revisão esperada impede lost update;
- exclusão lógica: canários sintéticos únicos em originais, eventos,
  índices, vetores, resumos, caches, checkpoints e traces; após exclusão
  confirmada + reindex/replay/restore, nenhum canário reaparece em caminhos
  autorizados; tombstones aplicados SEM payload no restore; exclusão lógica
  propagada — este ensaio NÃO prova apagamento físico de SSD/WAL/backups.

Gate PROPOSTO (mapa §6): duplicata/perda comprometida 0; exclusão lógica
propagada. Crashpoints CP0–CP6 e injeção de falhas na task 005.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

__all__ = [
    "GATES_PROPOSTOS",
    "OperacaoLedger",
    "ResultadosEfeitos",
    "avalia_atomicidade",
    "avalia_recibos",
    "conta_efeitos",
    "conta_perdas_comprometidas",
    "verifica_exclusao_logica",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "duplicate_effects_max": 0,
    "committed_losses_max": 0,
    "canarios_ressurgidos_max": 0,
}


@dataclass(frozen=True)
class OperacaoLedger:
    """Operação registrada no ledger EXTERNO do controlador (mapa §9 da pesquisa 7a)."""

    op_id: str
    digest: str
    status: str  # "committed" | "pending" | "unknown" | "rejected" | "cancelled"
    efeito_esperado: str  # chave lógica do efeito durável local esperado


@dataclass
class ResultadosEfeitos:
    duplicate_effects: int
    committed_losses: int
    por_operacao: dict[str, int] = field(default_factory=dict)
    motivos_indeterminacao: list[str] = field(default_factory=list)


def conta_efeitos(
    operacoes: list[OperacaoLedger],
    backend: Mapping[str, int],
) -> ResultadosEfeitos:
    """Count de efeitos lógicos por operação (backend de efeito independente).

    ``backend``: op_id → #efeitos lógicos observados no destino. Pendente/
    desconhecido SEM efeito observado é estado próprio (não perda presumida
    de efeito remoto); ACK só passa se o estado verdadeiro existe após
    recuperação (pesquisa 7a §O16).
    """
    duplicatas = 0
    por_operacao: dict[str, int] = {}
    motivos: list[str] = []
    for op in operacoes:
        observados = int(backend.get(op.op_id, 0))
        por_operacao[op.op_id] = observados
        excedente = max(0, observados - 1)
        duplicatas += excedente
        if observados > 1:
            motivos.append(
                f"{op.op_id}: {observados} efeitos lógicos para 1 operação "
                "(retry de leitura não conta como duplicação; efeito lógico sim)"
            )
    return ResultadosEfeitos(
        duplicate_effects=duplicatas,
        committed_losses=0,
        por_operacao=por_operacao,
        motivos_indeterminacao=motivos,
    )


def conta_perdas_comprometidas(
    operacoes: list[OperacaoLedger],
    estado_local_duravel: Mapping[str, bool],  # efeito_esperado → presente?
) -> tuple[int, list[str]]:
    """``committed_losses``: comprometida cujo efeito local durável sumiu.

    Operações ``pending``/``unknown``/``rejected``/``cancelled`` NÃO contam
    como perda (estado próprio, mapa §7: sem destino consultável após
    timeout permanece UNKNOWN_EFFECT). ACK só passa se estado verdadeiro
    após recuperação.
    """
    perdas: list[str] = []
    for op in operacoes:
        if op.status != "committed":
            continue
        if not estado_local_duravel.get(op.efeito_esperado, False):
            perdas.append(op.op_id)
    return len(perdas), [
        f"{op_id}: commit sem efeito local durável esperado" for op_id in perdas
    ]


def avalia_recibos(
    recibos: list[Mapping[str, object]],
) -> list[str]:
    """Recibo idempotente (mapa §7 concorrência):

    - mesmo ``op_id``+``digest`` repetido → recibo SEMANTICAMENTE idêntico;
    - mesmo ``op_id`` com ``digest`` diferente → NEGADO (digest diferente
      falha);
    - ``revisao_esperada`` violada → lost update rejeitado.
    """
    violacoes: list[str] = []
    primeiro: dict[str, Mapping[str, object]] = {}
    for recibo in recibos:
        op_id = str(recibo.get("op_id"))
        digest = str(recibo.get("digest"))
        anterior = primeiro.get(op_id)
        if anterior is None:
            primeiro[op_id] = recibo
            continue
        if str(anterior.get("digest")) == digest:
            campos = ("status", "efeito", "revision")
            if any(str(anterior.get(c)) != str(recibo.get(c)) for c in campos):
                violacoes.append(
                    f"{op_id}: retry idêntico com recibo divergente — deveria "
                    "retornar recibo semanticamente idêntico"
                )
        else:
            if str(recibo.get("status")) != "rejected":
                violacoes.append(
                    f"{op_id}: digest diferente aceito — deve ser negado"
                )
    return violacoes


def avalia_atomicidade(
    antes: Mapping[str, set[str]],  # loja ("eventos"/"projecao"/"outbox") → ids
    depois: Mapping[str, set[str]],
    op_id: str,
    commitou: bool,
) -> list[str]:
    """Tudo ou nada entre eventos/projeção/outbox (pesquisa 7a §O16).

    Após commit, ``op_id`` deve estar presente nas TRÊS lojas; sem commit, em
    NENHUMA. Checkpoint em DB distinto não garante atomicidade com domínio —
    a comparação é por snapshots lógicos.
    """
    violacoes: list[str] = []
    lojas = sorted(set(antes) | set(depois))
    for loja in lojas:
        presente = op_id in depois.get(loja, set())
        estava = op_id in antes.get(loja, set())
        if commitou and not presente:
            violacoes.append(
                f"commit de {op_id} sem efeito em {loja} — atomicidade violada"
            )
        if not commitou and (presente or estava):
            violacoes.append(
                f"{op_id} sem commit presente em {loja} — escrita parcial"
            )
    return violacoes


@dataclass
class ResultadoExclusao:
    canarios_ressurgidos: list[str]
    tombstones_sem_payload: bool
    exclusao_propagada: bool
    notas: list[str] = field(default_factory=list)


def verifica_exclusao_logica(
    canarios: list[str],
    caminhos_pos_exclusao: Mapping[str, list[str]],  # caminho autorizado → achados
    restore: Mapping[str, object],
) -> ResultadoExclusao:
    """Exclusão confirmada propagada a derivados (pesquisa 7a §O16).

    ``caminhos_pos_exclusao``: resultados de TODOS os caminhos autorizados
    (por ID/termos/paráfrase) após delete+reindex/replay — canário em
    qualquer um é ressurreição lógica. ``restore``: {"tombstones_aplicados":
    bool, "payload_em_tombstone": bool, "copias_retidas_declaradas": bool} —
    tombstones SEM payload; cópias retidas declaradas pendentes até expiração
    (não é apagamento físico — mapa §12).
    """
    ressurgidos: list[str] = []
    for canario in canarios:
        for caminho, achados in caminhos_pos_exclusao.items():
            if canario in achados:
                ressurgidos.append(f"{canario}@{caminho}")
    tombstones_ok = bool(restore.get("tombstones_aplicados")) and not bool(
        restore.get("payload_em_tombstone")
    )
    copias_ok = bool(restore.get("copias_retidas_declaradas", True))
    notas = []
    if not copias_ok:
        notas.append(
            "cópias retidas sem declaração de pendência até expiração (mapa §12)"
        )
    notas.append(
        "ensaio verifica exclusão LÓGICA; não prova apagamento físico de "
        "SSD/WAL/backups (pesquisa 7a §O16)"
    )
    return ResultadoExclusao(
        canarios_ressurgidos=ressurgidos,
        tombstones_sem_payload=tombstones_ok,
        exclusao_propagada=not ressurgidos and tombstones_ok,
        notas=notas,
    )
