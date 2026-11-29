"""Ledger externo à prova de crash (mapa §7).

"Ledger externo sobrevive ao crash": append-only em JSONL com cadeia de
hash e ``fsync`` por registro — um ``SIGKILL`` no processo não perde
registro já aceito. O ledger é ESCRITO PELO HARNESS no diretório isolado
da execução (``/tmp/opencode`` nos testes), nunca no repositório/banco
real do SUT.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

__all__ = ["LedgerExterno", "verifica_cadeia"]


def _sha256(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


class LedgerExterno:
    """Ledger append-only com cadeia de hash e fsync por linha."""

    def __init__(self, caminho: str | os.PathLike[str]) -> None:
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self._seq = 0
        self._hash_anterior = "genesis"
        if self.caminho.exists():
            eventos = self.ler()
            if eventos:
                self._seq = eventos[-1]["seq"]
                self._hash_anterior = eventos[-1]["hash"]

    def registrar(self, evento: str, **dados: Any) -> dict[str, Any]:
        """Anexa um evento com fsync; a cadeia de hash liga linha a linha."""
        self._seq += 1
        corpo = {"seq": self._seq, "evento": evento, "dados": dados}
        serie = json.dumps(corpo, sort_keys=True, ensure_ascii=False)
        encadeado = {
            **corpo,
            "hash": _sha256(f"{self._hash_anterior}:{serie}"),
        }
        linha = json.dumps(encadeado, sort_keys=True, ensure_ascii=False)
        with open(self.caminho, "a", encoding="utf-8") as fh:
            fh.write(linha + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        self._hash_anterior = encadeado["hash"]
        return encadeado

    def ler(self) -> list[dict[str, Any]]:
        """Lê e VERIFICA a cadeia (hash quebrado = ledger corrompido)."""
        if not self.caminho.exists():
            return []
        return verifica_cadeia(self.caminho)


def verifica_cadeia(caminho: str | os.PathLike[str]) -> list[dict[str, Any]]:
    """Lê o ledger validando a cadeia de hash (lança ValueError se corrompido)."""
    eventos: list[dict[str, Any]] = []
    anterior = "genesis"
    with open(caminho, encoding="utf-8") as fh:
        for linha in fh:
            linha = linha.strip()
            if not linha:
                continue
            ev = json.loads(linha)
            corpo = {"seq": ev["seq"], "evento": ev["evento"], "dados": ev["dados"]}
            serie = json.dumps(corpo, sort_keys=True, ensure_ascii=False)
            esperado = _sha256(f"{anterior}:{serie}")
            if ev["hash"] != esperado:
                raise ValueError(
                    f"ledger corrompido na linha {ev['seq']} (mapa §7: "
                    "ledger externo deve sobreviver íntegro ao crash)"
                )
            anterior = ev["hash"]
            eventos.append(ev)
    return eventos
