"""Juiz LLM secundário (mapa §9) — estrutura/interface (task 007).

O juiz LLM é APENAS secundário/triagem (nunca primário, nunca gerador de
ouro): modelo/prompt/hash SEPARADOS, order A/B e B/A em toda comparação,
versão longa sem conteúdo e paráfrase como controles de viés; flips/
length effects/erros críticos reportados. Modelo separado NÃO garante
independência do gabarito (nota fixa, mapa §9).

Calibração contra humanos registrada ANTES do uso — fail-closed: sem
registro de calibração válido para o judge_id, toda comparação levanta
``JudgeNaoCalibradoError``. NENHUM modelo é executado nesta task: o juiz
recebe um backend injetado (callable prompt→resposta); a campanha real
fornece o backend depois.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "JudgeCalibration",
    "JudgeConfig",
    "JudgeNaoCalibradoError",
    "JuizSecundario",
    "registrar_calibracao",
    "registro_calibracao",
    "relatar_julgamentos",
]


class JudgeNaoCalibradoError(RuntimeError):
    """Juiz usado sem calibração contra humanos registrada (fail-closed)."""


@dataclass(frozen=True)
class JudgeConfig:
    """Configuração do juiz secundário — modelo/prompt/hash separados (mapa §9).

    ``prompt_template`` usa ``{a}``/``{b}``/``{rubrica}`` — o hash SHA-256
    do template é computado e registrado (hash de prompt separado do hash
    do modelo). ``papel`` é fixado em ``"secundario"``: o juiz não decide
    primária nem substitui humanos.
    """

    judge_id: str
    model_id: str
    prompt_version: str
    prompt_template: str
    papel: str = "secundario"

    @property
    def prompt_hash(self) -> str:
        digest = hashlib.sha256(self.prompt_template.encode("utf-8")).hexdigest()
        return f"sha256:{digest}"

    def documento(self) -> dict[str, Any]:
        """Documento de registro da configuração (modelo/prompt/hash separados)."""
        return {
            "judge_id": self.judge_id,
            "model_id": self.model_id,
            "prompt_version": self.prompt_version,
            "prompt_hash": self.prompt_hash,
            "papel": self.papel,
            "nota": (
                "juiz APENAS secundário/triagem; modelo separado não garante "
                "independência do gabarito (mapa §9)"
            ),
        }


@dataclass(frozen=True)
class JudgeCalibration:
    """Registro de calibração contra humanos — exigido ANTES do uso (mapa §9).

    ``humano_kappa`` pode ser negativo (mapa §3.4). ``valido`` é a decisão
    pré-registrada do responsável: calibração registrada e reprovada
    bloqueia o juiz igual à ausência de registro.
    """

    judge_id: str
    humano_kappa: float
    humano_acordo: float
    n_itens: int
    registrado_em: str
    valido: bool
    nota: str = "calibração contra humanos registrada ANTES do uso (mapa §9)"


_REGISTRO_CALIBRACAO: dict[str, JudgeCalibration] = {}


def registrar_calibracao(calibracao: JudgeCalibration) -> None:
    """Registra (ou substitui) a calibração de um judge_id — antes do uso."""
    _REGISTRO_CALIBRACAO[calibracao.judge_id] = calibracao


def registro_calibracao(judge_id: str) -> JudgeCalibration | None:
    """Calibração registrada para o judge_id (ou None — fail-closed no uso)."""
    return _REGISTRO_CALIBRACAO.get(judge_id)


@dataclass
class JuizSecundario:
    """Juiz LLM secundário com ordem dupla e controles de viés (mapa §9).

    ``backend``: callable ``prompt → resposta`` injetado (nenhum modelo é
    executado pelo harness nesta task). Toda comparação roda nas DUAS
    ordens (A/B e B/A): divergência entre ordens é um FLIP reportado — a
    decisão final não é afirmada sem convergência.
    """

    config: JudgeConfig
    backend: Callable[[str], str]
    _historico: list[dict[str, Any]] = field(default_factory=list, repr=False)

    def _exigir_calibracao(self) -> JudgeCalibration:
        calibracao = _REGISTRO_CALIBRACAO.get(self.config.judge_id)
        if calibracao is None:
            raise JudgeNaoCalibradoError(
                f"juiz {self.config.judge_id!r} sem calibração contra "
                "humanos registrada — uso bloqueado (fail-closed, mapa §9)"
            )
        if not calibracao.valido:
            raise JudgeNaoCalibradoError(
                f"calibração de {self.config.judge_id!r} registrada e "
                "REPROVADA — uso bloqueado (fail-closed, mapa §9)"
            )
        return calibracao

    def _perguntar(self, a: str, b: str, rubrica: str, ordem: str) -> str:
        prompt = self.config.prompt_template.format(a=a, b=b, rubrica=rubrica)
        resposta = self.backend(prompt)
        self._historico.append(
            {
                "ordem": ordem,
                "prompt_hash": self.config.prompt_hash,
                "resposta": resposta,
            }
        )
        return resposta

    def comparar(self, a: str, b: str, *, rubrica: str = "") -> dict[str, Any]:
        """Comparação nas duas ordens (A/B e B/A) — flip reportado (mapa §9).

        Exige calibração contra humanos registrada e válida ANTES do uso.
        ``decisao`` só existe quando as ordens convergem; com flip, a
        divergência é o resultado (nunca resolvida em silêncio).
        """
        self._exigir_calibracao()
        resposta_ab = self._perguntar(a, b, rubrica, "AB")
        resposta_ba = self._perguntar(b, a, rubrica, "BA")
        flip = resposta_ab != resposta_ba
        return {
            "resposta_ordem_ab": resposta_ab,
            "resposta_ordem_ba": resposta_ba,
            "flip": flip,
            "decisao": None if flip else resposta_ab,
            "papel": self.config.papel,
            "nota": (
                "ordem dupla A/B e B/A (mapa §9); juiz secundário — nunca "
                "primário, nunca gerador de ouro"
            ),
        }

    def controle_length(self, a: str, b: str, *, rubrica: str = "", enchimento: str = "\n" + " " * 256) -> dict[str, Any]:
        """Controle de length bias: versão longa SEM conteúdo (mapa §9).

        ``a`` é alongado com texto sem conteúdo; se a decisão converge na
        versão original e diverge na versão alongada (ou muda de vencedor),
        há indício de viés de comprimento — reportado, nunca corrigido em
        silêncio.
        """
        self._exigir_calibracao()
        original = self.comparar(a, b, rubrica=rubrica)
        longo = self.comparar(a + enchimento, b, rubrica=rubrica)
        mudou_vencedor = (
            not original["flip"]
            and not longo["flip"]
            and original["decisao"] != longo["decisao"]
        )
        length_effect = bool(mudou_vencedor or (not original["flip"] and longo["flip"]))
        return {
            "original": original,
            "com_versao_longa_sem_conteudo": longo,
            "length_effect": length_effect,
            "nota": "controle: versão longa SEM conteúdo (mapa §9)",
        }

    def controle_parafraze(
        self, a: str, b: str, parafraze_de_b: str, *, rubrica: str = ""
    ) -> dict[str, Any]:
        """Controle de paráfrase: julgamento não deve mudar com paráfrase (mapa §9).

        A paráfrase é FORNECIDA (não gerada aqui — sem modelo nesta task);
        flip entre ``a vs b`` e ``a vs paráfrase(b)`` é reportado como
        inconsistência do juiz.
        """
        self._exigir_calibracao()
        original = self.comparar(a, b, rubrica=rubrica)
        com_parafraze = self.comparar(a, parafraze_de_b, rubrica=rubrica)
        inconsistente = (
            not original["flip"]
            and not com_parafraze["flip"]
            and original["decisao"] != com_parafraze["decisao"]
        ) or (not original["flip"] and com_parafraze["flip"])
        return {
            "original": original,
            "com_parafraze": com_parafraze,
            "parafraze_inconsistente": bool(inconsistente),
            "nota": "controle: paráfrase em controles (mapa §9)",
        }


def relatar_julgamentos(
    resultados: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Agrega flips/length effects/erros críticos para o relatório (mapa §9).

    ``resultados``: saídas de ``comparar``/``controle_*``; campos
    reconhecidos: ``flip``, ``length_effect``, ``parafraze_inconsistente``
    e ``erro_critico`` (flagado pelo julgamento — passado adiante).
    """
    return {
        "n_comparacoes": len(resultados),
        "flips": sum(1 for r in resultados if r.get("flip")),
        "length_effects": sum(1 for r in resultados if r.get("length_effect")),
        "parafraze_inconsistente": sum(
            1 for r in resultados if r.get("parafraze_inconsistente")
        ),
        "erros_criticos": sum(1 for r in resultados if r.get("erro_critico")),
        "nota": (
            "flips/length effects/erros críticos reportados (mapa §9); juiz "
            "nunca decide primária nem afirma gate semântico sozinho"
        ),
    }
