"""Oráculos determinísticos independentes (mapa §6, O01–O18) — esqueleto.

Cada módulo implementa a coluna "Implementação independente" da tabela §6
para o seu grupo de saídas; os checks/gates da terceira coluna são
PROPOSTOS do mapa (ensaio a congelar após o piloto), nunca resultados.
Atribuição por task: oráculos completos na task 004; controles
positivos/negativos e metamorfismos (mapa §8) na task 006.

Regras transversais do mapa §6 que já valem para qualquer esqueleto:
- denominador 0 → valor ``null`` com razão (N/A), nunca zero automático;
- queries respondíveis sem ranking contam 0; queries sem ouro relevante
  são estrato de abstinência (sem recall fictício);
- texto fluente não substitui critério crítico; artefato ausente não
  recebe nota perfeita e não desaparece do TSR.
"""
