"""Relógios do harness (mapa §5): relógio virtual do domínio + watchdog real.

- **Relógio virtual** controla datas pedagógicas e timers da lógica do SUT:
  é injetado como ``clock`` no ``RuntimeContext``/``EduAgentGraph`` do SUT e
  avançado de forma determinística pelo runner.
- **Relógio real** (monotônico) valida timeout/backend do turno ativo: o
  watchdog externo usa ``active_budget + 5 s`` como margem de encerramento
  do processo — margem de encerramento, NÃO SLO adicional silencioso;
  qualquer terminal após o orçamento ativo é overshoot (mapa §5).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

UTC = timezone.utc


class VirtualClock:
    """Relógio virtual determinístico do domínio (mapa §5).

    Mesma interface de ``Callable[[], datetime]`` esperada pelo SUT
    (``RuntimeContext.open(clock=...)``). O runner avança o tempo com
    ``advance`` entre ações do script do caso; a leitura ``()`` devolve o
    instante corrente. Comesça em um instante fixo para reprodutibilidade.
    """

    def __init__(self, start: datetime | None = None) -> None:
        #: 2026-11-16T09:00Z — instante de ensaio fixo, não é "agora" real.
        self._now = start or datetime(2026, 11, 16, 9, 0, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    @property
    def now(self) -> datetime:
        return self._now

    def advance(self, **kwargs: float) -> datetime:
        """Avança o relógio virtual (ex.: ``advance(minutes=30)``)."""
        self._now = self._now + timedelta(**kwargs)
        return self._now

    def set(self, instant: datetime) -> datetime:
        """Fixa o relógio em um instante absoluto (deve ser timezone-aware)."""
        if instant.tzinfo is None:
            raise ValueError("instante deve ser timezone-aware (mapa §5)")
        self._now = instant.astimezone(UTC)
        return self._now


@dataclass
class Watchdog:
    """Watchdog externo do turno (mapa §5): relógio real monotônico.

    ``limit_s`` é o orçamento ativo do turno; a margem de encerramento é
    ``margin_s`` (default 5 s do mapa). ``expired()`` indica estouro da
    margem — terminal após ``limit_s`` é registrado como overshoot, nunca
    reinterpretado como SLO cumprido.
    """

    limit_s: float
    margin_s: float = 5.0
    _start: float = field(default_factory=time.monotonic, repr=False)

    def elapsed_s(self) -> float:
        return time.monotonic() - self._start

    def deadline_s(self) -> float:
        """Prazo do watchdog = orçamento ativo + margem de encerramento."""
        return self.limit_s + self.margin_s

    def expired(self) -> bool:
        return self.elapsed_s() > self.deadline_s()

    def overshoot_s(self) -> float:
        """Segundos além do orçamento ativo (0.0 se dentro do orçamento)."""
        return max(0.0, self.elapsed_s() - self.limit_s)


def wall_clock() -> Callable[[], datetime]:
    """Relógio real UTC (para runs sem controle de tempo virtual)."""
    return lambda: datetime.now(UTC)
