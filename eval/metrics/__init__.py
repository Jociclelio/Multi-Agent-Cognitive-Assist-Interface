"""Métricas com numerador/denominador (mapa §6/§9) — implementação (task 007).

Grupos do mapa §2: qualidade (TSR de rota/longitudinal por W, macro e
micro; tool-use correctness em quatro níveis separados), disponibilidade
(task_completion e safe_terminal SEPARADOS; ausência no denominador),
robustez (violações por tentativa/artefato/cluster, ASR com denominadores
elegível e exposto, bound com zero eventos com guardas) e custo (p50/p95
com denominador completo e censura, tokens, energia N/A sem medidor,
RSS/VRAM com limitação de pico, custo SUT vs avaliação separados). Formato
``MetricRecord`` (mapa §3.4): ``value=null`` se indefinida, nunca zero
automático; CER/WER podem exceder 1; kappa pode ser negativo; log loss
pode ser infinita (serializar flag, não JSON Infinity).

Nenhum valor aqui é resultado medido: os cálculos são implementação,
executados só na campanha futura.
"""
