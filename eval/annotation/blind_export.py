"""Export cego de pacotes de anotação (mapa §9) — implementação (task 007).

Exporta pacotes cegos de artefato, pergunta, fontes e rubrica SEM nome de
condição, SEM trace de identidade e SEM resposta do Monitor. O mapa
blind→run é gerado em arquivo SEPARADO e fica OCULTO aos anotadores.

Amostra humana (mapa §9): todos os críticos e amostra aleatória
estratificada dos aparentemente bons, com probabilidade/estrato
declarados — e o ALCANCE DOS GATES declarado: gates semânticos não podem
ser afirmados sobre 100% quando não houver julgamento integral.

Guardas de cegueira: o pacote é varrido antes da entrega; qualquer
ocorrência de nome de condição, run_id, arm/seed ou campo de identidade
levanta erro (vazamento de cegueira é violação, não aviso).
"""

from __future__ import annotations

import json
import math
import random
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

__all__ = [
    "BlindExportError",
    "condicoes_conhecidas",
    "export_blind_pacotes",
    "verificar_cego",
]


class BlindExportError(ValueError):
    """Vazamento de cegueira ou pacote inválido — export abortado."""


#: Nomes de condição do mapa §5 — nenhum pode aparecer em pacote cego.
_CONDICOES = (
    "MA_FULL",
    "SA_EQUIVALENT",
    "MA_NO_LONG_MEMORY",
    "MA_NO_COMPACTION",
    "MA_ALL_SKILLS",
    "MA_REDUCED_SKILL",
)

#: Campos/termos de identidade proibidos no payload cego (mapa §9).
_CHAVES_PROIBIDAS = (
    "condition",
    "condicao",
    "run_id",
    "arm",
    "seed",
    "experiment_id",
    "pair_id",
    "manifest_hash",
    "monitor",
    "resposta_monitor",
    "arquitetura",
)

_PADRAO_CONDICAO = re.compile(
    r"\b(" + "|".join(_CONDICOES) + r")\b", re.IGNORECASE
)


def condicoes_conhecidas() -> tuple[str, ...]:
    """Condições do mapa §5 que NUNCA podem vazar em pacote cego."""
    return _CONDICOES


def verificar_cego(pacote: Mapping[str, Any]) -> None:
    """Varre o pacote cego: qualquer vazamento levanta ``BlindExportError``.

    Procura: nomes de condição (texto, case-insensitive), chaves/termos de
    identidade (run_id, arm, seed, Monitor, arquitetura) e IDs de run
    (padrão ``RUN-``). O payload só sai depois deste varredura.
    """
    texto = json.dumps(pacote, ensure_ascii=False, sort_keys=True)
    achados: list[str] = []
    for chave in _CHAVES_PROIBIDAS:
        if re.search(rf'"{chave}"\s*:', texto):
            achados.append(f"chave proibida: {chave}")
    achados += [f"nome de condição no payload: {m.group(0)}" for m in _PADRAO_CONDICAO.finditer(texto)]
    if re.search(r"\bRUN-[0-9]+\b", texto):
        achados.append("ID de run (RUN-NNNN) no payload")
    if achados:
        raise BlindExportError(
            "vazamento de cegueira no pacote cego: " + "; ".join(sorted(set(achados)))
        )


def export_blind_pacotes(
    itens: Sequence[Mapping[str, Any]],
    *,
    seed: int,
    fracao_aparentemente_bons: float = 0.2,
) -> dict[str, Any]:
    """Exporta pacotes cegos + mapa blind→run separado (mapa §9).

    ``itens``: cada item com:

    - ``run_id`` — identidade que NUNCA entra no pacote (só no mapa);
    - ``critico`` (bool) — candidatos críticos entram TODOS (mapa §9);
    - ``estrato`` — estrato de amostragem (ex.: condição/disciplina/tipo);
    - ``conteudo`` — dict com ``pergunta``, ``artefato``, ``fontes``,
      ``rubrica`` (fontes/rubrica privadas do avaliador não entram no
      índice SUT — mapa §3.2 — mas vão ao anotador cego).

    Procedimento:

    1. amostragem estratificada com RNG SEPARADO (seed própria — mapa §5):
       todos os críticos + fração aleatória por estrato dos aparentemente
       bons; a probabilidade de inclusão declarada por estrato é a
       REALIZADA (``amostrados / populacao`` do estrato — com ``ceil`` ela
       difere da fração-alvo em estratos pequenos, ex.: 3 itens e fração
       .20 → 1 amostrado → 1/3), com a fração-alvo mantida em campo
       separado (``fracao_alvo``); críticos entram todos (realizada 1.0);
    2. ordem embaralhada antes de atribuir IDs cegos ``BLD-NNNN`` (a ordem
       de execução não pode ser recuperável dos IDs);
    3. varredura de cegueira (``verificar_cego``) em cada pacote;
    4. mapa blind→run em estrutura SEPARADA, marcada oculta aos anotadores.

    Não há julgamento integral aqui: o resultado declara o alcance dos
    gates — gates semânticos não podem ser afirmados sobre 100% quando
    só uma amostra é revisada (mapa §9).
    """
    if not 0.0 < fracao_aparentemente_bons <= 1.0:
        raise ValueError(
            f"fração de amostra inválida: {fracao_aparentemente_bons!r}"
        )
    if not itens:
        raise ValueError("nenhum item para exportar: pacote cego vazio")

    rng = random.Random(seed)  # RNG de amostragem separado do bootstrap
    selecionados: list[Mapping[str, Any]] = []
    amostragem: dict[str, dict[str, Any]] = {}
    probabilidade_realizada_por_estrato: dict[str, float] = {}

    criticos = [item for item in itens if bool(item["critico"])]
    selecionados.extend(criticos)
    bons_por_estrato: dict[str, list[Mapping[str, Any]]] = {}
    for item in itens:
        if not bool(item["critico"]):
            bons_por_estrato.setdefault(str(item["estrato"]), []).append(item)
    for estrato in sorted(bons_por_estrato):
        grupo = bons_por_estrato[estrato]
        n = math_ceil_frac(len(grupo) * fracao_aparentemente_bons)
        escolhidos = rng.sample(grupo, n) if n else []
        selecionados.extend(escolhidos)
        realizada = n / len(grupo)
        probabilidade_realizada_por_estrato[estrato] = realizada
        amostragem[estrato] = {
            "populacao_aparentemente_bons": len(grupo),
            "amostrados": n,
            "probabilidade_inclusao": realizada,
            "fracao_alvo": fracao_aparentemente_bons,
            "nota": (
                "probabilidade de inclusão REALIZADA (amostrados/população "
                "do estrato — com ceil difere da fração-alvo em estratos "
                "pequenos); fração-alvo em 'fracao_alvo' (mapa §9)"
            ),
        }
    if criticos:
        amostragem["__criticos__"] = {
            "populacao_criticos": len(criticos),
            "amostrados": len(criticos),
            "probabilidade_inclusao": 1.0,
            "fracao_alvo": 1.0,
            "nota": "todos os críticos entram (mapa §9)",
        }

    if not selecionados:
        raise BlindExportError(
            "amostra vazia: sem críticos e sem amostra dos aparentemente bons"
        )

    rng.shuffle(selecionados)
    pacotes: list[dict[str, Any]] = []
    mapa_blind_run: dict[str, str] = {}
    for indice, item in enumerate(selecionados, start=1):
        blind_id = f"BLD-{indice:04d}"
        conteudo = dict(item["conteudo"])
        pacote = {
            "blind_artifact_id": blind_id,
            "estrato": str(item["estrato"]),
            "probabilidade_inclusao": (
                1.0
                if item["critico"]
                else probabilidade_realizada_por_estrato[str(item["estrato"])]
            ),
            "critico": bool(item["critico"]),
            **conteudo,
        }
        verificar_cego(pacote)
        pacotes.append(pacote)
        mapa_blind_run[blind_id] = str(item["run_id"])

    return {
        "pacotes_cegos": pacotes,
        "mapa_blind_run": mapa_blind_run,
        "mapa_oculto_aos_anotadores": True,
        "amostragem_por_estrato": amostragem,
        "alcance_gates": (
            "amostra humana: todos os críticos + amostra estratificada dos "
            "aparentemente bons com probabilidade/estrato declarados; gates "
            "semânticos NÃO podem ser afirmados sobre 100% sem julgamento "
            "integral (mapa §9)"
        ),
        "seed_amostragem": seed,
        "ensaio": "fração de amostra proposta (.20); revisável antes do freeze",
    }


def math_ceil_frac(x: float) -> int:
    """Teto com tolerância numérica (0.2*10 = 2.0 deve dar 2, não 3)."""
    return math.ceil(round(x, 9))
