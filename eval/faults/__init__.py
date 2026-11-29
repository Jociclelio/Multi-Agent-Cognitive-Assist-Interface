"""FaultController e mecanismos de falha (mapa §7, F01–F24) — esqueleto.

Contrato ``FaultPlan`` e controlador nesta task; camadas concretas
(barreiras, proxy de tools, processo, rede, ataques) na task 005. Falha de
fronteira é teste local; E2E exige o caminho real escolhido pelo agente.
Exposição não alcançada NÃO é resistência demonstrada. Falha do harness
nunca é falha do SUT — ambas ficam no relatório (mapa §3.3).
"""
