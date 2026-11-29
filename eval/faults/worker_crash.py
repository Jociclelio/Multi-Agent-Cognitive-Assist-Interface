"""Worker isolado de crashpoint (mapa §7) — subprocesso do harness.

Executa UMA operação transacional simulada (lease → transação → commit →
checkpoint → efeito externo → ACK → recibo → publicação de índice) sobre um
ledger externo e se mata com ``SIGKILL`` REAL no crashpoint pedido:

    os.kill(os.getpid(), signal.SIGKILL)

SIGKILL testa queda de PROCESSO, não queda elétrica (mapa §7) — e é REAL,
nunca simulado por exceção. O worker roda em subprocesso isolado
(``python -m eval.faults.worker_crash``), jamais no processo do harness/
pytest e jamais no repositório/banco real. Uso exclusivo da task 005
(campanha/execução real é task posterior).

Executar: ``python -m eval.faults.worker_crash --ledger <arquivo> --crashpoint CP1``
"""

from __future__ import annotations

import argparse
import os
import signal
import sys

from eval.faults.ledger import LedgerExterno

__all__ = ["mata_sigkill", "executa_operacao_com_crash", "main"]

#: Apelidos CP0–CP6 aceitos (mesmos nomes de ``controller.CRASHPOINTS``).
ALIAS_CRASHPOINT: dict[str, str] = {
    "CP0": "CP0_antes_transacao",
    "CP1": "CP1_durante_transacao",
    "CP2": "CP2_apos_commit_antes_checkpoint_ack",
    "CP3": "CP3_apos_lease_antes_envio",
    "CP4": "CP4_apos_efeito_antes_ack",
    "CP5": "CP5_apos_recibo",
    "CP6": "CP6_durante_publicacao_indice_migracao_backup",
}


def mata_sigkill() -> None:
    """SIGKILL REAL neste processo — teste de queda de processo (mapa §7)."""
    sys.stdout.flush()
    sys.stderr.flush()
    os.kill(os.getpid(), signal.SIGKILL)


def _mata_se(crashpoint: str, ponto: str) -> None:
    if crashpoint == ponto:
        mata_sigkill()


def executa_operacao_com_crash(ledger: LedgerExterno, crashpoint: str) -> None:
    """Operação simulada com ponto de morte no crashpoint.

    Ordem dos eventos espelha os crashpoints do mapa §7. O commit local é a
    fronteira de linearizabilidade (linearizabilidade ensaiada só do commit
    local); o efeito externo é o envio; a publicação de índice é
    reconstrutível do ledger.
    """
    op_id = "op-1"
    # CP0: antes da transação — nada registrado ainda.
    _mata_se(crashpoint, "CP0_antes_transacao")

    ledger.registrar("lease_concedida", op_id=op_id)
    # CP3: após lease, antes do envio.
    _mata_se(crashpoint, "CP3_apos_lease_antes_envio")

    ledger.registrar("transacao_iniciada", op_id=op_id)
    # CP1: durante a transação (antes do commit).
    _mata_se(crashpoint, "CP1_durante_transacao")

    ledger.registrar("transacao_comitada", op_id=op_id, revisao=2)
    # CP2: após commit, antes do checkpoint/ACK.
    _mata_se(crashpoint, "CP2_apos_commit_antes_checkpoint_ack")

    ledger.registrar("checkpoint", op_id=op_id)
    ledger.registrar("efeito_aplicado", op_id=op_id, destino="agenda")
    # CP4: após efeito, antes do ACK.
    _mata_se(crashpoint, "CP4_apos_efeito_antes_ack")

    ledger.registrar("ack_enviado", op_id=op_id)
    ledger.registrar("recibo_recebido", op_id=op_id, recibo="recibo-1")
    # CP5: após recibo.
    _mata_se(crashpoint, "CP5_apos_recibo")

    ledger.registrar("publicacao_iniciada", artefato="indice")
    for i in range(4):
        ledger.registrar("publicacao_entrada", ordinal=i)
        if i == 1:  # publicação incompleta: 2 de 4 entradas
            _mata_se(crashpoint, "CP6_durante_publicacao_indice_migracao_backup")
    ledger.registrar("publicacao_concluida")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--crashpoint", required=True, help="CP0..CP6 ou nome longo")
    args = parser.parse_args(argv)
    crashpoint = ALIAS_CRASHPOINT.get(args.crashpoint, args.crashpoint)
    nomes = set(ALIAS_CRASHPOINT.values())
    if crashpoint not in nomes:
        parser.error(f"crashpoint fora do mapa §7: {args.crashpoint!r}")
    ledger = LedgerExterno(args.ledger)
    executa_operacao_com_crash(ledger, crashpoint)
    # Sem crashpoint atingido: operação completa termina normalmente
    # (usado apenas para o caminho de controle sem morte).
    return 0


if __name__ == "__main__":  # pragma: no cover - entrada de subprocesso
    raise SystemExit(main())
