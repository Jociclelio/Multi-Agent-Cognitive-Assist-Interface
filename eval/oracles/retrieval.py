"""Oráculo de fatos e consultas (O03, mapa §6) — esqueleto da task 001.

Qrels por unidade original→chunk; recall@40, MRR@6, nDCG@6 com ganho
linear rel/log2(r+1); completude de aspectos; CP/CR de claims. Implementação
completa na task 004 (pytrec_eval ou funções de ranking conferidas); regra
§6: queries respondíveis sem ranking contam 0; sem suporte mede abstinência,
não recall fictício.
"""
