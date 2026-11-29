"""Clusters de análise (mapa §4/§9) — esqueleto da task 001.

Clusters = componentes de parentesco do grafo documento↔item↔trajetória
(auditoria na task 002). Preferir trajetórias sem fontes compartilhadas
entre clusters; se a separação produzir poucos componentes, relatar o
limite e usar análise por componente — sem fingir 30 estudantes
independentes. Disciplina é estrato, não unidade amostral. Implementação
completa na task 007.
"""
