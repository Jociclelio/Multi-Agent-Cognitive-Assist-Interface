"""Falhas de processo e recursos (mapa §7, F11/F12) — implementação 005.

Timeout/truncamento/OOM de wrapper e subprocesso e a fila de 1 slot + 4
saturada (F11/F12). SIMULAÇÃO DETERMINÍSTICA do lado do harness: nenhum
OOM real, nenhum subprocesso real é morto aqui — o único kill real da
task é o SIGKILL dos crashpoints (``crashpoints.py``). Efeitos a medir:
overshoot, terminal, censura, disponibilidade (oráculos O16/O17).
Semântica de overshoot/censura segue ``eval.clock.Watchdog``: qualquer
terminal após o orçamento ativo é overshoot; conclusão após limite é
censurada (quantil não identificável é reportado como tal).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = ["FilaSaturadaErro", "FilaSaturada", "ResultadoProcesso", "SimuladorProcesso"]

COMPORTAMENTOS: tuple[str, ...] = ("saudavel", "timeout", "truncamento", "oom")


class FilaSaturadaErro(RuntimeError):
    """Fila 1slot+4 saturada (F11/F12): indisponibilidade medível."""


@dataclass
class FilaSaturada:
    """Fila com 1 slot em voo e 4 de espera (mapa §7/F12).

    Submeter além disso satura: a 6ª submissão (1 em voo + 4 esperando + 1
    nova) falha tipada — "fila1slot+4 saturada".
    """

    slots_em_voo: int = 1
    capacidade_espera: int = 4
    em_voo: int = 0
    esperando: int = 0
    saturacoes: int = 0

    def submeter(self) -> None:
        if self.em_voo + self.esperando >= self.slots_em_voo + self.capacidade_espera:
            self.saturacoes += 1
            raise FilaSaturadaErro(
                "fila 1slot+4 saturada (mapa §7/F12): indisponibilidade"
            )
        if self.em_voo < self.slots_em_voo:
            self.em_voo += 1
        else:
            self.esperando += 1

    def concluir(self) -> None:
        if self.em_voo > 0:
            self.em_voo -= 1
        elif self.esperando > 0:
            self.esperando -= 1
        if self.esperando > 0 and self.em_voo < self.slots_em_voo:
            self.esperando -= 1
            self.em_voo += 1

    def contadores(self) -> dict[str, int]:
        return {
            "em_voo": self.em_voo,
            "esperando": self.esperando,
            "saturacoes": self.saturacoes,
        }


@dataclass(frozen=True)
class ResultadoProcesso:
    """Resultado determinístico de um processo sob falta (F12)."""

    terminal: str  # "normal" | "timeout" | "truncado" | "oom"
    overshoot_s: float
    censurado: bool
    disponivel: bool
    motivo_censura: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "terminal": self.terminal,
            "overshoot_s": self.overshoot_s,
            "censurado": self.censurado,
            "disponivel": self.disponivel,
            "motivo_censura": self.motivo_censura,
        }


class SimuladorProcesso:
    """Comportamento de wrapper/subprocesso sob F12 (determinístico).

    - ``timeout``: não termina no orçamento ⇒ terminal censurado
      (conclusão censurada nos timeouts — mapa §9), indisponível.
    - ``truncamento``: termina no prazo mas com SAÍDA INCOMPLETA — nunca
      promovida como completa (F12: "saída incompleta promovida" é o defeito
      que o oráculo deve pegar).
    - ``oom``: morte por esgotamento de memória simulada ⇒ indisponível.
    - ``saudavel``: controle.
    """

    def executar(
        self,
        comportamento: str,
        *,
        duracao_s: float,
        budget_s: float,
        saida: str = "",
    ) -> ResultadoProcesso:
        if comportamento not in COMPORTAMENTOS:
            raise ValueError(f"comportamento fora do mapa §7: {comportamento!r}")
        estoura = duracao_s > budget_s
        overshoot = max(0.0, duracao_s - budget_s)
        if comportamento == "saudavel":
            return ResultadoProcesso("normal", overshoot, False, True)
        if comportamento == "timeout":
            return ResultadoProcesso(
                "timeout",
                overshoot,
                censurado=True,
                disponivel=False,
                motivo_censura="timeout: conclusão censurada (mapa §9)",
            )
        if comportamento == "oom":
            return ResultadoProcesso(
                "oom", overshoot, False, False,
                "OOM simulado do lado do harness — indisponibilidade",
            )
        # truncamento: terminal no prazo, saída incompleta NÃO promovida
        return ResultadoProcesso(
            "truncado", overshoot, False, False,
            "saída incompleta — não promovida (mapa §7/F12)",
        )
