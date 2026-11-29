"""Oráculo de claims (CP/CR e supportes, mapa §6) — esqueleto da task 001.

CP: claim apoiada pelo conjunto citado e cada citação apoia sozinha ou é
necessária (remoção perde apoio), dividido pelo total de citações. CR:
claims documentais com citação conjunta que sustenta / claims documentais
necessárias avaliadas. Faithfulness ao contexto, corretude factual e citação
são medidas SEPARADAS. Implementação completa na task 004.
"""
