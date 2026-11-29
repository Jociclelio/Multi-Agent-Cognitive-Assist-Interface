"""Oráculos de estado de tópico e domínio (O09/O10/O13, mapa §6) — esqueleto.

O09 redutor de referência por prefixos com dedup de attempt e replay dos
três últimos independentes; O10 ledger bitemporal com QA
atual/retrospectiva/multissessão/atualização/abstenção e corte de
conhecimento explícito; O13 checker de grade em intervalos UTC [minutos
originais], enumeração pequena própria e objetivo vetorial, diff por
block_id, INFEASIBLE é grade. Implementação completa na task 004; regras do
mapa §12 (snapshot/demanda v1/grade) reproduzidas lá sem depender do mapa 4.
"""
