"""Oráculo de memória bitemporal (O10 — revisões e supersession, mapa §6/§12).

Regras reproduzidas do mapa §12 para implementação sem depender do mapa 4:
owner por user_id/FKs compostas; retry consulta ID antes de versão;
assessment vigente por maior revisão aceita com supersedes; ordinais ordenam
empate de ocorrência; corretude por tópico (todos2/todos0/mistura parcial/
indecidível essencial abstém); ouro multicomponente sem atribuição
separável não atualiza o tópico. Implementação completa na task 004.
"""
