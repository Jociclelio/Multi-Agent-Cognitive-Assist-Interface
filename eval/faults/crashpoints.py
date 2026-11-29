"""Crashpoints CP0–CP6 com SIGKILL real e resolução pós-crash (mapa §7).

- CP0 antes transação; CP1 durante; CP2 após commit antes checkpoint/ACK;
  CP3 após lease antes envio; CP4 após efeito antes ACK; CP5 após recibo;
  CP6 durante publicação índice/migração/backup.
- O ``SIGKILL`` é REAL (``os.kill(pid, SIGKILL)`` no worker isolado de
  ``eval.faults.worker_crash``) — testa queda de processo, não queda
  elétrica; nunca simulado por exceção.
- Sem destino consultável após timeout/crash permanece ``UNKNOWN_EFFECT``
  (sem retry cego). Com destino consultável, a reconciliação é idempotente
  por ``op_id`` (o teste NÃO exige efeito inexistente nem exactly-once
  distribuído).
- Busy por conexão controlada e ENOSPC por volume isolado ficam em
  ``eval.faults.barriers``; nada aqui injeta no repositório/banco real.
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from eval.faults.ledger import LedgerExterno
from eval.faults.worker_crash import ALIAS_CRASHPOINT

__all__ = [
    "UNKNOWN_EFFECT",
    "EstadoPosCrash",
    "SemRetryCego",
    "DigestDivergente",
    "executar_crashpoint",
    "resolver_estado_pos_crash",
    "resolver_retry",
]

#: Estado sem destino consultável — permanece UNKNOWN_EFFECT (mapa §7).
UNKNOWN_EFFECT = "UNKNOWN_EFFECT"

ESTADOS = (
    "sem_efeito",
    "efeito_pendente_recuperavel",
    "efeito_confirmado",
    UNKNOWN_EFFECT,
    "publicacao_incompleta",
)

_RAIZ = Path(__file__).resolve().parents[2]


@dataclass
class EstadoPosCrash:
    """Estado pós-crash resolvido do ledger externo (mapa §7)."""

    estado: str
    pode_retentar: bool
    recovery_action: str
    eventos: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "estado": self.estado,
            "pode_retentar": self.pode_retentar,
            "recovery_action": self.recovery_action,
            "n_eventos": len(self.eventos),
        }


class SemRetryCego(RuntimeError):
    """Tentativa de retry sob ``UNKNOWN_EFFECT`` — proibida (mapa §7)."""


class DigestDivergente(RuntimeError):
    """Replay do mesmo op_id com digest diferente — negado (mapa §7)."""


def _evento_presente(eventos: list[dict[str, Any]], nome: str) -> bool:
    return any(e["evento"] == nome for e in eventos)


def resolver_estado_pos_crash(
    eventos: list[dict[str, Any]], *, destino_consultavel: bool
) -> EstadoPosCrash:
    """Resolve o estado da operação a partir do LEDGER EXTERNO.

    Regras do mapa §7:
    - Sem commit local não há efeito (a linearizabilidade vale só do commit
      local); transação iniciada sem commit = rollback, ``sem_efeito``.
    - Commit sem efeito externo registrado = ``efeito_pendente_recuperavel``
      (recuperação determinística aplicando o efeito do ledger).
    - Efeito aplicado sem ACK/recibo: com destino consultável resolve por
      leitura (idempotente por op_id); sem destino consultável permanece
      ``UNKNOWN_EFFECT`` — sem retry cego.
    - Publicação iniciada sem conclusão = ``publicacao_incompleta``,
      reconstrutível do ledger (estado atomicamente antigo/novo, recovery).
    """
    comitado = _evento_presente(eventos, "transacao_comitada")
    efeito = _evento_presente(eventos, "efeito_aplicado")
    ack = _evento_presente(eventos, "ack_enviado")
    recibo = _evento_presente(eventos, "recibo_recebido")
    pub_iniciada = _evento_presente(eventos, "publicacao_iniciada")
    pub_concluida = _evento_presente(eventos, "publicacao_concluida")

    if pub_iniciada and not pub_concluida:
        return EstadoPosCrash(
            "publicacao_incompleta",
            True,
            "reconstruir_publicacao_do_ledger",
            eventos,
        )
    if recibo or ack:
        return EstadoPosCrash(
            "efeito_confirmado", False, "dedupe_por_op_id_no_retry", eventos
        )
    if efeito:
        if destino_consultavel:
            return EstadoPosCrash(
                "efeito_confirmado",
                False,
                "ler_destino_e_dedupe_por_op_id",
                eventos,
            )
        return EstadoPosCrash(
            UNKNOWN_EFFECT,
            False,
            "permanecer_UNKNOWN_sem_destino_consultavel",
            eventos,
        )
    if comitado:
        return EstadoPosCrash(
            "efeito_pendente_recuperavel",
            True,
            "aplicar_efeito_do_ledger_idempotente_por_op_id",
            eventos,
        )
    # Lease/transação iniciada sem commit, ou nada: sem efeito externo.
    return EstadoPosCrash(
        "sem_efeito", True, "retentar_seguro_com_mesmo_op_id", eventos
    )


def resolver_retry(
    estado: EstadoPosCrash, op_id: str, *, digest: str, recibo_existente: dict[str, Any] | None
) -> tuple[str, dict[str, Any] | None]:
    """Decide o retry conforme o estado (sem retry cego; mapa §7).

    - ``UNKNOWN_EFFECT``: proibido — ``SemRetryCego``.
    - ``efeito_confirmado``: replay do mesmo op_id com MESMO digest devolve
      o recibo existente (idempotência por op_id, antes de checar versão
      obsoleta); digest diferente é negado — ``DigestDivergente``.
    - ``sem_efeito``: retry seguro com o mesmo op_id ("executar_novamente").
    - ``efeito_pendente_recuperavel``/``publicacao_incompleta``: recuperação
      guiada pelo ledger ("recuperar_do_ledger"), não retry cego.
    """
    if estado.estado == UNKNOWN_EFFECT:
        raise SemRetryCego(
            f"{UNKNOWN_EFFECT} sem destino consultável permanece "
            f"{UNKNOWN_EFFECT} — sem retry cego (mapa §7)"
        )
    if estado.estado == "efeito_confirmado":
        if recibo_existente is None:
            raise SemRetryCego(
                "efeito confirmado sem recibo consultável: reconciliar "
                "pelo destino antes de qualquer retry (mapa §7)"
            )
        if recibo_existente.get("digest") != digest:
            raise DigestDivergente(
                f"replay de {op_id!r} com digest divergente é negado (mapa §7)"
            )
        return "recibo", recibo_existente
    if estado.estado == "sem_efeito":
        return "executar_novamente", None
    return "recuperar_do_ledger", None


def executar_crashpoint(
    crashpoint: str,
    diretorio: str | os.PathLike[str],
    *,
    destino_consultavel: bool = False,
    op_id: str = "op-1",
    timeout_s: float = 60.0,
) -> tuple[int, EstadoPosCrash]:
    """Executa o worker isolado com SIGKILL real e resolve o pós-crash.

    O worker roda em subprocesso próprio (``python -m
    eval.faults.worker_crash``) com ledger no ``diretorio`` isolado
    (``/tmp/opencode`` nos testes) — NUNCA no processo do harness/pytest e
    nunca no repositório/banco real. Devolve ``(retorno, estado)``; queda
    por SIGKILL produz ``retorno == -9`` (sinal 9).
    """
    apelido = {v: k for k, v in ALIAS_CRASHPOINT.items()}.get(crashpoint, crashpoint)
    if apelido not in ALIAS_CRASHPOINT:
        raise ValueError(f"crashpoint fora do mapa §7: {crashpoint!r}")
    diretorio = Path(diretorio)
    # Cada execução ganha subdiretório PRÓPRIO (execuções de teste de falha
    # isoladas; ledger de uma execução nunca contamina a seguinte).
    existentes = sorted(diretorio.glob("crash-*"))
    exec_dir = diretorio / f"crash-{len(existentes):03d}-{apelido}"
    exec_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = exec_dir / f"ledger-{op_id}.jsonl"

    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(_RAIZ), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "eval.faults.worker_crash",
            "--ledger",
            str(ledger_path),
            "--crashpoint",
            apelido,
        ],
        capture_output=True,
        text=True,
        timeout=timeout_s,
        env=env,
        cwd=str(_RAIZ),
    )
    # Ledger externo sobrevive ao crash e a cadeia permanece íntegra.
    eventos = LedgerExterno(ledger_path).ler()
    estado = resolver_estado_pos_crash(eventos, destino_consultavel=destino_consultavel)
    return proc.returncode, estado
