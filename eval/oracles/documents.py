"""Oráculos documentais (O01/O02, mapa §6) — esqueleto da task 001.

O01: JiWER edit distance sobre transcrição humana (CER/WER = (S+D+I)/N),
EM de número/sinal/unidade, ordem por pares de blocos, resolução de
versão/página/bbox. O02: pareamento 1:1 de entidades/spans/canônicos, F1,
tupla data/tipo/precisão/zona/autoridade/status, ledger de confirmação.

Implementação completa na task 004; controles (inserir página existente
errada deve falhar; nenhuma promoção ambígua silenciosa) na task 006.
"""
