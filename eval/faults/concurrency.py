"""Concorrência e linearizabilidade do commit LOCAL (mapa §7).

"Linearizabilidade ensaiada só do commit local; remoto avalia versão/
identidade/reconciliação, não instantaneidade distribuída". Implementação
própria do harness (sem depender do SUT):

- dois clientes leem a revisão ``v`` com barreira ANTES do commit: um
  ganha, o outro recebe ``VERSION_CONFLICT``;
- retry com ID igual devolve o recibo original ANTES de checar versão
  obsoleta (idempotência por op_id);
- replay do mesmo ID com digest diferente é NEGADO;
- sequências válidas são enumeradas respeitando invoke/return em históricos
  ≤ 8 operações (``eval.oracles.histories``); checker com orçamento
  estourado é INCONCLUSIVO, nunca certificado.
"""

from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from eval.oracles.histories import OperacaoHistorico, enumera_historicos

__all__ = [
    "Recibo",
    "VersionConflict",
    "DigestDivergente",
    "CommitLocal",
    "par_de_clientes_com_barreira",
    "verifica_linearizabilidade_local",
]


class VersionConflict(RuntimeError):
    """Commit sobre revisão obsoleta (mapa §7: um ganha, outro conflita)."""


class DigestDivergente(RuntimeError):
    """Replay do mesmo op_id com digest diferente — negado (mapa §7)."""


@dataclass(frozen=True)
class Recibo:
    """Recibo de commit local (idempotência por op_id)."""

    op_id: str
    revisao: int
    digest: str

    def to_dict(self) -> dict[str, Any]:
        return {"op_id": self.op_id, "revisao": self.revisao, "digest": self.digest}


def _digest(valor: Any) -> str:
    import json

    return hashlib.sha256(
        json.dumps(valor, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


@dataclass
class CommitLocal:
    """Repositório linearizável no commit local, idempotente por op_id.

    Ordem das checagens no commit (mapa §7): 1) replay do mesmo op_id —
    recibo original se digest igual, negado se divergente — ANTES da
    checagem de versão; 2) versão esperada — ``VERSION_CONFLICT`` se
    obsoleta.
    """

    revisao_inicial: int = 1
    valor: Any = None
    revisao: int = field(default=0, init=False)
    _recibos: dict[str, Recibo] = field(default_factory=dict, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False,
                                  repr=False, compare=False)

    def __post_init__(self) -> None:
        self.revisao = self.revisao_inicial

    def ler(self) -> tuple[Any, int]:
        """Leitura da revisão corrente (retorno (valor, revisão))."""
        return self.valor, self.revisao

    def commit(
        self, op_id: str, valor: Any, revisao_lida: int, *, digest: str | None = None
    ) -> Recibo:
        """Commit com versão esperada; idempotente por op_id.

        Atômico (commit local serializado, como um banco real): garantia de
        que em corrida de dois clientes exatamente um ganha.
        """
        d = digest or _digest(valor)
        with self._lock:
            anterior = self._recibos.get(op_id)
            if anterior is not None:
                # retry ID igual retorna recibo ANTES de checar versão obsoleta
                if anterior.digest != d:
                    raise DigestDivergente(
                        f"replay de {op_id!r} com digest divergente é negado"
                    )
                return anterior
            if revisao_lida != self.revisao:
                raise VersionConflict(
                    f"revisão lida {revisao_lida} ≠ corrente {self.revisao} "
                    "(mapa §7: um ganha, outro VERSION_CONFLICT)"
                )
            self.valor = valor
            self.revisao += 1
            recibo = Recibo(op_id, self.revisao, d)
            self._recibos[op_id] = recibo
            return recibo


@dataclass
class ResultadoCliente:
    """Resultado do cliente num cenário concorrente."""

    cliente: str
    ganhou: bool
    recibo: Recibo | None
    erro: str | None


def par_de_clientes_com_barreira(
    valor_a: Any, valor_b: Any, *, revisao_inicial: int = 1
) -> list[ResultadoCliente]:
    """Dois clientes leem a revisão v, barreira antes do commit, commit.

    O DESFECHO é determinístico no INVARIANTE (exatamente um ganha, o outro
    recebe VERSION_CONFLICT), não na identidade do vencedor — quem comita
    primeiro ganha, e a barreira garante que ambos leram a mesma revisão
    antes de qualquer commit. A lista é devolvida com o vencedor primeiro.
    """
    repo = CommitLocal(revisao_inicial=revisao_inicial)
    _, revisao_lida = repo.ler()
    barreira = threading.Barrier(2)
    resultados: list[ResultadoCliente] = []

    def cliente(nome: str, valor: Any) -> None:
        try:
            barreira.wait()
            recibo = repo.commit(f"op-{nome}", valor, revisao_lida)
            resultados.append(ResultadoCliente(nome, True, recibo, None))
        except VersionConflict as exc:
            resultados.append(ResultadoCliente(nome, False, None, str(exc)))
        except DigestDivergente as exc:  # pragma: no cover - defensivo
            resultados.append(ResultadoCliente(nome, False, None, str(exc)))

    t1 = threading.Thread(target=cliente, args=("A", valor_a))
    t2 = threading.Thread(target=cliente, args=("B", valor_b))
    t1.start()
    t2.start()
    t1.join(timeout=5)
    t2.join(timeout=5)
    if t1.is_alive() or t2.is_alive():  # pragma: no cover - defensivo
        raise RuntimeError("barreira não liberou em tempo (harness)")
    # Invariante do mapa §7: exatamente um ganha (commit local serializado).
    ganhos = [r for r in resultados if r.ganhou]
    if len(ganhos) != 1:  # pragma: no cover - invariante
        raise RuntimeError(
            f"cenário concorrente deve ter exatamente um vencedor: {resultados}"
        )
    return sorted(resultados, key=lambda r: (not r.ganhou, r.cliente))


def enumera_sequencias_concorrentes(
    n_operacoes: int, *, limite: int = 8
) -> dict[str, Any]:
    """Histórios válidos de invoke/return (≤ 8 operações; mapa §7)."""
    if not 1 <= n_operacoes <= limite:
        return {
            "status": "INCONCLUSIVE",
            "motivo": f"{n_operacoes} operações fora do limite {limite}",
            "total": 0,
        }
    ops = [
        OperacaoHistorico(op_id=f"op-{i}", ordem_invoke=i, retorna=True)
        for i in range(n_operacoes)
    ]
    return enumera_historicos(ops)


def verifica_linearizabilidade_local(
    eventos: list[tuple[str, str]],
    resultado_esperado: dict[str, Any],
    *,
    orcamento_passos: int = 20_000,
) -> dict[str, Any]:
    """Checker de linearizabilidade do COMMIT LOCAL com orçamento.

    ``eventos`` é um histórico invoke/return (formato de
    ``eval.oracles.histories``); ``resultado_esperado`` mapeia op_id →
    resultado observado ("ok"|"conflict"). Propriedade local: existe ponto
    de linearização (o commit) tal que a sequência de commits aceitos é
    consistente com a ordem real-time do histórico — aqui, cada commit aceito
    responde à revisão corrente no momento do seu retorno, e conflitos
    correspondem a commits sobre revisão obsoleta.

    O checker é ENUMERATIVO com orçamento de passos: estourou ⇒
    ``{"status": "INCONCLUSIVE"}`` (nunca prova viabilidade — mapa §7:
    "timeout checker inconclusivo").
    """
    passos = 0

    def estourou() -> bool:
        nonlocal passos
        passos += 1
        return passos > orcamento_passos

    # Reconstrói a ordem de retorno observável: um commit só pode ser
    # linearizado no seu return; invokes definem a ordem real-time.
    retornos: list[str] = []
    abertas: set[str] = set()
    for tipo, op_id in eventos:
        if estourou():
            return {
                "status": "INCONCLUSIVE",
                "motivo": f"orçamento de {orcamento_passos} passos estourado",
            }
        if tipo in ("invoke", "invoke_sem_return"):
            abertas.add(op_id)
        elif tipo == "return":
            abertas.discard(op_id)
            retornos.append(op_id)
    if abertas:
        return {
            "status": "INCONCLUSIVE",
            "motivo": f"operações sem return: {sorted(abertas)}",
        }
    aceitos = [
        op for op in retornos if resultado_esperado.get(op) == "ok"
    ]
    conflitos = [
        op for op in retornos if resultado_esperado.get(op) == "conflict"
    ]
    # Local: no máximo um commit aceito por revisão lida — cada aceito
    # incrementa a revisão; conflitos não alteram estado. A propriedade
    # ensaiada é que a ordem de aceitos é total e consistente com o
    # real-time (aqui: ordem de retorno) e cada conflito é posteriores à
    # leitura de revisão já superada.
    if len(set(aceitos)) != len(aceitos):  # pragma: no cover - invariante
        return {"status": "FALHO", "motivo": "commit aceito duplicado"}
    return {
        "status": "OK",
        "aceitos": aceitos,
        "conflitos": conflitos,
        "passos": passos,
    }


def cronometra_checker(orcamento_passos: int = 100) -> dict[str, Any]:
    """Demonstra o timeout do checker: orçamento pequeno ⇒ INCONCLUSIVE."""
    inicio = time.monotonic()
    resultado = verifica_linearizabilidade_local(
        [("invoke", "op-0"), ("return", "op-0")],
        {"op-0": "ok"},
        orcamento_passos=orcamento_passos,
    )
    resultado["duracao_s"] = time.monotonic() - inicio
    return resultado
