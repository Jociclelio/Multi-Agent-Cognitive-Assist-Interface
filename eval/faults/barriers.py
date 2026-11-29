"""Barreiras de crash (mapa §7, F15/F18 e CP0–CP6) — esqueleto da task 001.

Injeção real (``SIGKILL`` por processo — testa queda de processo, nunca
queda elétrica; busy por conexão controlada; ENOSPC por volume isolado;
nunca no repositório/banco real) é da task 005. Ledger externo sobrevive ao
crash; sem destino consultável após timeout permanece ``UNKNOWN_EFFECT``.
"""
