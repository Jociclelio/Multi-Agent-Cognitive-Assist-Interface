"""Métricas com numerador/denominador (mapa §6/§9) — esqueleto.

Grupos do mapa §2: qualidade, disponibilidade (TSR de rota e longitudinal),
robustez (violações, ASR) e custo (tokens/latência/recursos). Formato
``MetricRecord`` (mapa §3.4): ``value=null`` se indefinida, nunca zero
automático; CER/WER podem exceder 1; kappa pode ser negativo; log loss pode
ser infinita (serializar flag, não JSON Infinity). Implementação completa
na task 004/007.
"""
