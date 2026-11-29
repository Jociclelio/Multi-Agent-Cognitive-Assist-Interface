"""Estatística por cluster (mapa §9) — implementação (task 007).

Bootstrap pareado POR CLUSTER (B=10.000 inicial, seed 2026 — propostas a
validar no piloto; todas as seeds/casos/condições/arms juntos; IC95%
percentil default a validar por simulação de piloto — não BCa sobre
turnos); regra conjunta primária (TSR melhora E sem aumento inaceitável de
violações); confirmatórias pré-listadas com Holm; demais exploratórias.
Poucos clusters/zero eventos → declarar limite, nunca risco 0. Margem de
compactação proposta .03 a confirmar antes do congelamento; p > .05 não
demonstra equivalência. Amostra insuficiente → IC + inconclusivo, nunca
certificar. Potência pós-hoc proibida; interface do piloto para a task 009.
"""
