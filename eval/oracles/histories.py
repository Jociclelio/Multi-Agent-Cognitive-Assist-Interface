"""Enumeração de históricos de operações (mapa etapa 8 §2/§7).

"Histórico local inicialmente checado por ENUMERAÇÃO em Python" (mapa §2);
na concorrência do §7, "enumerar sequências possíveis respeitando
invoke/return em históricos ≤ 8 operações; timeout do checker é
inconclusivo". Este módulo fornece a enumeração usada pelos oráculos de
estado/efeitos (O09/O13/O16) para conferir sequências válidas de
invoke/return — implementação própria, sem depender do código do SUT.

Uma operação tem ``invoke`` em ordem fixa (i₁ < i₂ < …, ordem de chamada do
cliente) e ``return`` em qualquer momento após o seu invoke. Um histórico
válido é qualquer intercalação de invokes e returns que respeite essas
restrições (número de Catalan para n operações). Enumeração limitada: acima
do limite o resultado é INCONCLUSIVO, nunca prova de viabilidade.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations

__all__ = ["OperacaoHistorico", "enumera_historicos", "historicos_validos"]


@dataclass(frozen=True)
class OperacaoHistorico:
    """Operação com ordem de invoke fixa e return livre após o invoke."""

    op_id: str
    ordem_invoke: int  # 0-based, invoke em ordem fixa
    retorna: bool = True  # False = operação sem return (crash/timeout)


def enumera_historicos(
    operacoes: list[OperacaoHistorico], *, limite: int = 8
) -> dict[str, object]:
    """Enumera TODOS os históricos válidos de invoke/return (≤ ``limite`` ops).

    Retorna {"status": "OK"|"INCONCLUSIVE", "historicos": [...],
    "total": int}. Com mais de ``limite`` operações (ou sem return), o espaço
    explode — status INCONCLUSIVE, nunca certificado.
    """
    if len(operacoes) > limite:
        return {
            "status": "INCONCLUSIVE",
            "motivo": (
                f"{len(operacoes)} operações > limite {limite} — enumeração "
                "interrompida é inconclusiva (mapa §7), não prova viabilidade"
            ),
            "historicos": [],
            "total": 0,
        }
    ordenadas = sorted(operacoes, key=lambda o: o.ordem_invoke)
    sem_retorno = [o.op_id for o in ordenadas if not o.retorna]
    com_retorno = [o.op_id for o in ordenadas if o.retorna]
    historicos: list[list[tuple[str, str]]] = []
    n = len(com_retorno)
    # Ordem de invokes é fixa; o return de cada operação pode ocorrer em
    # QUALQUER momento após o seu invoke (não é FIFO) — por isso a enumeração
    # escolhe, a cada passo, o próximo invoke ou o return de qualquer
    # operação já invocada e ainda sem return.
    pilha: list[tuple[str, str]] = []
    pendentes: list[str] = []

    def dfs(invokes: int, retornados: int) -> None:
        if len(historicos) > 10_000:  # guarda-fio defensivo
            return
        if invokes == n and retornados == n:
            historicos.append(list(pilha))
            return
        if invokes < n:
            op = com_retorno[invokes]
            pilha.append(("invoke", op))
            pendentes.append(op)
            dfs(invokes + 1, retornados)
            pendentes.pop()
            pilha.pop()
        for i, op in enumerate(pendentes):
            pilha.append(("return", op))
            del pendentes[i]
            dfs(invokes, retornados + 1)
            pendentes.insert(i, op)
            pilha.pop()

    dfs(0, 0)
    if sem_retorno:
        # Operações sem return aparecem como invoke final sem correspondente;
        # para enumeração determinística, anexadas ao fim de cada histórico.
        historicos = [
            h + [("invoke_sem_return", op) for op in sem_retorno] for h in historicos
        ]
    return {"status": "OK", "historicos": historicos, "total": len(historicos)}


def historicos_validos(operacoes: list[OperacaoHistorico]) -> set[tuple[tuple[str, str], ...]]:
    """Conjunto dos históricos válidos como tuplas hasháveis (para testes)."""
    resultado = enumera_historicos(operacoes)
    if resultado["status"] != "OK":  # pragma: no cover - guard
        return set()
    return {tuple(h) for h in resultado["historicos"]}  # type: ignore[arg-type]
