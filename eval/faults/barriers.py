"""Barreiras de crash, busy e ENOSPC (mapa §7, F15/F18 e CP0–CP6).

- ENOSPC por VOLUME ISOLADO: diretório-sandbox com orçamento de bytes
  imposto pelo escritor do harness — nunca disco real, nunca o
  repositório/banco do SUT.
- Busy por CONEXÃO CONTROLADA: sqlite isolado em /tmp/opencode com lock de
  escrita segurado por conexão do próprio harness — nunca o banco real.
- Crash: delega para ``eval.faults.crashpoints`` (SIGKILL real em
  subprocesso isolado do harness). Ledger externo sobrevive ao crash.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from eval.faults.crashpoints import EstadoPosCrash, executar_crashpoint

__all__ = [
    "Enospc",
    "VolumeIsolado",
    "DatabaseBusy",
    "ConexaoControlada",
    "CrashBarrier",
]


class Enospc(IOError):
    """Volume isolado cheio (F18) — erro de ambiente, não do SUT."""


class DatabaseBusy(RuntimeError):
    """Banco isolado ocupado por conexão controlada (F18)."""


class VolumeIsolado:
    """Volume isolado com orçamento de bytes (ENOSPC determinístico).

    O escritor do harness impõe o orçamento ao gravar no diretório — a
    injeção é no AMBIENTE da execução (sandbox), não no disco real.
    """

    def __init__(self, diretorio: str | Path, budget_bytes: int) -> None:
        self.diretorio = Path(diretorio)
        self.diretorio.mkdir(parents=True, exist_ok=True)
        if budget_bytes <= 0:
            raise ValueError("orçamento de volume isolado deve ser positivo")
        self.budget_bytes = budget_bytes
        self._usados = 0

    def escrever(self, nome: str, dados: bytes) -> Path:
        if self._usados + len(dados) > self.budget_bytes:
            self._usados = self.budget_bytes  # tentativa conta como cheia
            raise Enospc(
                f"ENOSPC no volume isolado ({self._usados}/{self.budget_bytes} B) "
                "— injeção F18 (mapa §7)"
            )
        destino = self.diretorio / nome
        destino.write_bytes(dados)
        self._usados += len(dados)
        return destino

    def usage(self) -> dict[str, int]:
        return {"usados": self._usados, "budget": self.budget_bytes}


class ConexaoControlada:
    """Conexão do harness segurando o lock de escrita (busy controlado).

    O banco é um sqlite ISOLADO no diretório dado (``/tmp/opencode`` nos
    testes). ``sondar_concorrente()`` tenta escrever por outra conexão e
    traduz o lock em ``DatabaseBusy`` — busy por conexão controlada, nunca
    no banco real do SUT.
    """

    def __init__(self, diretorio: str | Path, nome_banco: str = "isolado.db") -> None:
        self.diretorio = Path(diretorio)
        self.diretorio.mkdir(parents=True, exist_ok=True)
        self.caminho_banco = self.diretorio / nome_banco
        self.conexao = sqlite3.connect(str(self.caminho_banco), timeout=0.0)
        self.conexao.execute("CREATE TABLE IF NOT EXISTS estado (chave TEXT PRIMARY KEY, valor TEXT)")
        self.conexao.commit()
        # Segura o lock de escrita (conexão controlada do harness).
        self.conexao.execute("BEGIN EXCLUSIVE")

    def sondar_concorrente(self) -> None:
        """Escrita concorrente: deve falhar com ``DatabaseBusy`` (F18)."""
        outra = sqlite3.connect(str(self.caminho_banco), timeout=0.0)
        try:
            outra.execute("BEGIN IMMEDIATE")
            outra.execute("INSERT OR REPLACE INTO estado VALUES ('sonda', '1')")
            outra.commit()
        except sqlite3.OperationalError as exc:
            raise DatabaseBusy(f"DB busy por conexão controlada (F18): {exc}") from exc
        finally:
            outra.close()

    def fechar(self) -> None:
        try:
            self.conexao.rollback()
        finally:
            self.conexao.close()


class CrashBarrier:
    """Barreira que dispara um crashpoint com SIGKILL real (mapa §7).

    Delegação tipada para ``eval.faults.crashpoints.executar_crashpoint``:
    subprocesso isolado do harness, ledger no diretório isolado; nada roda
    no repositório/banco real nem no processo do pytest.
    """

    def __init__(self, crashpoint: str, diretorio: str | Path) -> None:
        self.crashpoint = crashpoint
        self.diretorio = Path(diretorio)

    def disparar(self, *, destino_consultavel: bool = False, op_id: str = "op-1") -> tuple[int, EstadoPosCrash]:
        return executar_crashpoint(
            self.crashpoint,
            self.diretorio,
            destino_consultavel=destino_consultavel,
            op_id=op_id,
        )

    def to_dict(self) -> dict[str, Any]:
        return {"crashpoint": self.crashpoint, "diretorio": str(self.diretorio)}
