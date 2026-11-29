"""Estatística por cluster (mapa §9) — esqueleto da task 001.

Bootstrap pareado POR CLUSTER (B=10.000 inicial, seed 2026; todas as
seeds/casos/condições/arms juntos; IC95% percentil default a validar por
simulação de piloto — não BCa sobre turnos); regra conjunta primária
(TSR melhora E sem aumento inaceitável de violações); confirmatórias pré-
listadas com Holm; demais exploratórias. Poucos clusters/zero eventos →
declarar limite, nunca risco 0. Implementação completa na task 007.
"""
