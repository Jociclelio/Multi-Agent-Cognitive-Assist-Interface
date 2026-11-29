"""Oráculo de traces e custo (O17, mapa §6) — esqueleto da task 001.

Chamadas/tempos/contadores do proxy externo versus spans; total de tokens
de TODAS as calls sem somar raciocínio duas vezes; p50/p95/censura/
overhead. Spans obrigatórios 100%, falhas incluídas, unknown = null.
Implementação completa na task 004; a separação custo SUT × custo
avaliação segue o mapa §9.
"""
