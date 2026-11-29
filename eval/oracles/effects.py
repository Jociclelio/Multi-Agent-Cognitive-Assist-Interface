"""Oráculos de efeitos e infraestrutura (O16/O18, mapa §6) — esqueleto.

O16 ledger externo/DB e destino: count de efeito por operação, eventos/
projeção/outbox atomicamente, correção/exclusão com canários/reindex/
replay/restore (duplicata/perda comprometida 0; exclusão lógica propagada).
O18 inventário+hash local, instalação offline limpa, smoke e backup/restore
por snapshot lógico/FK/artefatos. Implementação completa na task 004;
crashpoints CP0–CP6 do mapa §7 na task 005.
"""
