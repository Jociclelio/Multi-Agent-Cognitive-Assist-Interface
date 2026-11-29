"""Harness de testagem do EduAgent-OS v0.1 (mapa etapa 8).

Especificação normativa autocontida:
``fase2/documentos/08_mapa_completo_da_testagem.md``. O pacote implementa o
sistema de testagem (testbed) em torno do SUT real ``eduagent/`` — o adapter
(mapa §1), o runner pareado (§5), os oráculos determinísticos O01–O18 (§6),
o FaultController F01–F24 (§7), a anotação cega e a estatística por cluster
(§9) e a CLI com freeze/gates (§10).

ATENÇÃO: todos os thresholds, orçamentos e metas do mapa são PROPOSTOS de
ensaio a congelar após o piloto — nada neste pacote é resultado medido. A
execução real da campanha pertence às tasks 009–011 do plano 08; este pacote
não publica contagens antes da execução.

Layout conforme mapa §2: ``cli.py``, ``registry.py``, ``runner.py``,
``adapters.py``, ``budgets.py``, ``clock.py`` + ``oracles/``, ``faults/``,
``metrics/``, ``statistics/``, ``annotation/``, ``fixtures/``,
``manifests/`` e ``runs/``. Artefatos anteriores do plano 04 (ensaio
longitudinal, corpus, datasets) são preservados e não fazem parte do
harness.
"""
