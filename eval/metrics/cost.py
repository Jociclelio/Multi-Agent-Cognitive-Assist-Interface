"""Métricas de custo (mapa §9) — esqueleto da task 001.

Tempo até terminal em TODAS as tentativas (fila incluída); conclusão
censurada nos timeouts — quantil não identificável é reportado como tal.
Tokens de todas as calls/reparos (raciocínio não somado duas vezes);
energia N/A sem medidor; RSS/VRAM amostradas a 100 ms (inicial) com
limitação de pico. Custo SUT e custo avaliação SEPARADOS. Implementação
completa na task 007.
"""
