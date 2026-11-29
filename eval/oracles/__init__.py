"""Oráculos determinísticos independentes (mapa §6, O01–O18).

Cada módulo implementa a coluna "Implementação independente" da tabela §6
para o seu grupo de saídas; os checks/gates da terceira coluna são
PROPOSTOS do mapa (ensaio a congelar após o piloto), nunca resultados.
Atribuição por task: oráculos completos na task 004; controles
positivos/negativos e metamorfismos (mapa §8) na task 006.

Módulos e saídas (IDs O01–O18 PERMANENTES — mapa §6/05_fluxos):

- ``documents.py``  — O01 (texto/blocos/ordem/proveniência, JiWER);
- ``facts.py``      — O02 (entidades/spans, tuplas temporais, confirmação);
- ``retrieval.py``  — O03 (qrels, recall@40/MRR@6/nDCG@6, completude);
- ``claims.py``     — O03 CP/CR de claims (resolução, F_K, citação);
- ``pedagogy.py``   — O04 rubrica de explicação; O05 validade de item;
                      O06 flashcards/reveal; O07 turno/máquina de estados;
                      O08 kappa linear/false credit/risco–cobertura;
- ``state.py``      — O09 redutor de referência/replay; O13 grade/enumeração/
                      diff;
- ``memory.py``     — O10 ledger bitemporal/QA em cinco tipos/leak=0;
- ``schedules.py``  — O11 tuplas críticas/budget; O12 política de demanda v1;
- ``ical.py``       — O14 verificador/parser próprios + equivalência (e o
                      smoke RFC do parser candidato, task 001);
- ``resources.py``  — O15 acesso/pertinência/resumos sem leitura;
- ``effects.py``    — O16 efeitos/atomicidade/exclusão lógica;
- ``traces.py``     — O17 spans/tokens com dupla contagem zero/censura;
- ``bundle.py``     — O18 inventário+hash/instalação offline/backup-restore;
- ``histories.py``  — enumeração de históricos invoke/return (§2/§7), usada
                      pelos oráculos de estado/efeitos.

Regras transversais do mapa §6 que valem para todos:
- denominador 0 → valor ``null`` com razão (``_metrics.build_metric``),
  nunca zero automático;
- queries respondíveis sem ranking contam 0; queries sem ouro relevante são
  estrato de abstinência (sem recall fictício);
- texto fluente não substitui critério crítico; artefato ausente não recebe
  nota perfeita e não desaparece do TSR;
- métricas com unidades/domínios preservados (taxas [0,1]; CER/WER podem
  exceder 1; kappa em [-1,1]; log loss sem teto com flag ``infinite``).

INDEPENDÊNCIA: nenhum módulo deste pacote importa código de ``eduagent/`` —
os oráculos são reescritos a partir da especificação (mapa §6/§12 e pesquisa
7a); leitura do SUT serviu apenas a entender o comportamento especificado.
"""

from eval.oracles._metrics import ORACLE_VERSION, build_metric, razao

__all__ = ["ORACLE_VERSION", "build_metric", "razao"]
