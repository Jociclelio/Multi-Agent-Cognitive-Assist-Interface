"""Bootstrap pareado por cluster (mapa §9) — esqueleto da task 001.

B=10.000 inicial, seed 2026; manter todas as seeds/casos/condições/arms
juntos; recalcular micro ratios ou macro conforme o estimando. IC95%
percentil é default a validar por simulação de piloto (task 009), não BCa
sobre turnos. Margem de compactação proposta .03 em taxa composta é
tolerância de engenharia a confirmar com especialistas antes do
congelamento; nenhuma tolerância em violação crítica; p > .05 não
demonstra equivalência. Implementação completa na task 007.
"""
