"""Falhas de processo e recursos (mapa §7, F11/F12/F15) — esqueleto.

Timeout/truncamento/OOM de wrapper e subprocesso, fila de 1 slot + 4
saturada, crash barriers e busy/ENOSPC. Efeitos a medir: overshoot,
terminal, censura, disponibilidade (oráculos O16/O17). Implementação
completa na task 005; watchdog com margem de encerramento em
``eval.clock.Watchdog``/``eval.budgets``.
"""
