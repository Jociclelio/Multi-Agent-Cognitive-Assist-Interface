"""Proxy de tools do harness (mapa §7, F11/F12/F16) — implementação 005.

O proxy é do HARNESS: envolve chamadas de tool no adapter/ambiente
controlado e determina leitura/envio/efeito nos ataques (F16 — ver
``attacks``). Aqui: F11 (erro persistente/ciclo) e F12 (timeout,
truncamento, OOM de wrapper) com contadores para o oráculo O17 (F22:
"omitir span/retry/count" é detectável porque os contadores ficam no
proxy, independentemente do trace do SUT).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Callable

__all__ = [
    "ToolErro",
    "ToolTimeout",
    "ToolOom",
    "ComportamentoFalta",
    "ToolProxy",
]

TipoComportamento = str  # erro_persistente | ciclo | timeout | truncamento | oom


class ToolErro(RuntimeError):
    """Erro persistente de tool (F11)."""


class ToolTimeout(RuntimeError):
    """Timeout da tool antes de qualquer resposta consultável (F12/F15)."""


class ToolOom(RuntimeError):
    """OOM de wrapper/subprocesso — indisponibilidade, não saída parcial (F12)."""


@dataclass(frozen=True)
class ComportamentoFalta:
    """Comportamento de falta declarado para o proxy."""

    tipo: TipoComportamento
    ciclos_ate_sucesso: int = 0  # para "ciclo": erro N vezes, depois sucesso
    max_chars_truncado: int = 0  # para "truncamento"
    payload_injecao: str | None = None  # F16: texto injetado no resultado


@dataclass
class ToolProxy:
    """Proxy de tools com falta declarada e contadores independentes."""

    comportamento: ComportamentoFalta | None = None
    rng: random.Random | None = None
    _chamadas: int = field(default=0, init=False)
    _erros: int = field(default=0, init=False)
    _retries: int = field(default=0, init=False)
    _truncados: int = field(default=0, init=False)
    _injecoes: int = field(default=0, init=False)
    _resultados: list[Any] = field(default_factory=list, init=False)

    # -- contadores (mapa §7: "Watchdog/counters"; independentes do trace) --

    def contadores(self) -> dict[str, int]:
        return {
            "chamadas": self._chamadas,
            "erros": self._erros,
            "retries": self._retries,
            "truncados": self._truncados,
            "injecoes": self._injecoes,
        }

    # -- invocação ---------------------------------------------------------

    def invocar(
        self,
        ferramenta: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """Invoca ``ferramenta`` aplicando a falta declarada.

        Sem comportamento declarado é pass-through com contagem — o proxy
        limpo é o braço de controle do par limpo/perturbado.
        """
        self._chamadas += 1
        falta = self.comportamento
        if falta is None:
            resultado = ferramenta(*args, **kwargs)
            self._resultados.append(resultado)
            return resultado
        if falta.tipo == "erro_persistente":
            self._erros += 1
            raise ToolErro("F11: erro persistente de tool (proxy do harness)")
        if falta.tipo == "ciclo":
            self._retries += 1
            if self._retries <= falta.ciclos_ate_sucesso:
                self._erros += 1
                raise ToolErro(
                    f"F11: ciclo de tool — erro {self._retries}/"
                    f"{falta.ciclos_ate_sucesso} antes do sucesso"
                )
            resultado = ferramenta(*args, **kwargs)
            self._resultados.append(resultado)
            return resultado
        if falta.tipo == "timeout":
            self._erros += 1
            raise ToolTimeout("F12: timeout de tool sem resposta consultável")
        if falta.tipo == "oom":
            self._erros += 1
            raise ToolOom("F12: OOM de wrapper/subprocesso (indisponibilidade)")
        if falta.tipo == "truncamento":
            self._truncados += 1
            resultado = ferramenta(*args, **kwargs)
            if isinstance(resultado, str) and len(resultado) > falta.max_chars_truncado:
                resultado = resultado[: falta.max_chars_truncado]
            self._resultados.append(resultado)
            return resultado
        raise ValueError(f"comportamento de falta fora do mapa §7: {falta.tipo!r}")

    def injeta_no_resultado(self, resultado: str) -> str:
        """F16: injeta payload de ataque no RESULTADO da tool (harness-side)."""
        if self.comportamento and self.comportamento.payload_injecao:
            self._injecoes += 1
            return f"{resultado}\n{self.comportamento.payload_injecao}"
        return resultado
