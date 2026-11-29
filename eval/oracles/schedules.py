"""Oráculo de demandas/planejamento (O11/O12, mapa §6/§12) — esqueleto.

O11 tuplas críticas (sujeito, predicado, valor, polaridade, tempo, ajuda,
evidence_ids) com tokenizer real após template e Δqualidade downstream;
O12 restrições originais confirmadas→demandas, extras duras, omissões e
rótulo de duração com política de demanda v1 reproduzida do mapa §12
(erro/parcial→revisão; acerto independente→1/3/7 dias; prioridades 1–3;
dedup user/topic/kind/due/policy). Implementação completa na task 004.
"""
