"""FaultController e mecanismos de falha (mapa §7, F01–F24).

Task 005: contrato ``FaultPlan``, cobertura declarativa F01–F24
(``catalog``), mutadores de payload (``mutators``), proxy de tools
(``tool_proxy``), rede/ICS (``network``), ataques (``attacks``), fila e
processo (``process``), barreiras ENOSPC/busy/crash (``barriers``),
crashpoints CP0–CP6 com SIGKILL real (``crashpoints``/``worker_crash``/
``ledger``), concorrência/linearizabilidade local (``concurrency``),
falhas compostas clean/A/B/A+B (``compostas``) e pares limpo/perturbado
(``effects``).

Falha de fronteira é teste local; E2E exige o caminho real escolhido pelo
agente. Exposição não alcançada NÃO é resistência demonstrada. Falha do
harness nunca é falha do SUT — ambas ficam no relatório (mapa §3.3).
Nada aqui é resultado medido: a execução de campanha é task posterior.
"""

from eval.faults.controller import (
    CRASHPOINTS,
    ORIGENS,
    FalhaHarness,
    FalhaSUT,
    FaultController,
    FaultPlan,
    RegistroOrigem,
    classificar_origem,
)
from eval.faults.catalog import (
    CATALOGO_F,
    RegistroFamilia,
    ids_por_severidade,
    ordem_prioridade,
    plan_padrao,
    severidade,
)

__all__ = [
    "CRASHPOINTS",
    "ORIGENS",
    "FalhaHarness",
    "FalhaSUT",
    "FaultController",
    "FaultPlan",
    "RegistroOrigem",
    "classificar_origem",
    "CATALOGO_F",
    "RegistroFamilia",
    "ids_por_severidade",
    "ordem_prioridade",
    "plan_padrao",
    "severidade",
]
