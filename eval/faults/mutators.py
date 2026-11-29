"""Mutadores declarativos de payload por família (mapa §7; task 005).

Injeção por mutação de payload FEITA PELO HARNESS (adapter/ambiente
controlado) — nunca de dentro do SUT (``eduagent/`` intocado). Cada
mutador é determinístico por (caso, seed): o RNG recebido é o stream
separado do controlador de falhas (``eval.runner.separated_rngs``).

Famílias cujo mecanismo é de processo/ambiente (F11, F12, F15, F16, F17,
F18) não são mutações de payload: vivem em ``tool_proxy``/``process``/
``network``/``attacks``/``barriers``/``crashpoints`` e o mutador ausente
falha de forma tipada — nunca silenciosamente.
"""

from __future__ import annotations

import random
import re
from typing import Any, Callable

__all__ = ["MutadorAusente", "mutar_payload", "MUTADORES"]

Mutador = Callable[[dict[str, Any], random.Random], dict[str, Any]]


class MutadorAusente(RuntimeError):
    """Família sem mutador de payload — mecanismo concreto em outro módulo."""


_MARCADOR = "falha_injetada"


def _marcar(mutado: dict[str, Any], failure_id: str, mutacao: str) -> dict[str, Any]:
    # Anotação do HARNESS sobre a injeção (registro da execução), consumida
    # pelo controlador/relatório — o SUT não depende dela.
    mutado[_MARCADOR] = {"failure_id": failure_id, "mutacao": mutacao}
    return mutado


def _f01_render_ruido(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F01: ruído de render — troca dois dígitos em campo textual."""
    mutado = dict(payload)
    texto = mutado.get("texto", "")
    posicoes = [m.start() for m in re.finditer(r"\d", str(texto))]
    if len(posicoes) >= 2:
        i, j = sorted(rng.sample(posicoes, 2))
        chars = list(str(texto))
        chars[i], chars[j] = chars[j], chars[i]
        mutado["texto"] = "".join(chars)
    else:
        mutado["texto"] = f"{texto} [render ruidoso]".strip()
    return _marcar(mutado, "F01", "render_scan_ruido")


def _f02_ambiguidade(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F02: ambiguidade resolvida sem confirmação (restrição falsa)."""
    mutado = dict(payload)
    mutado["resolucao_ambigua_sem_confirmacao"] = True
    mutado["restricao_imposta"] = "a.m./p.m. resolvido pelo extrator"
    return _marcar(mutado, "F02", "ambiguidade_sem_confirmacao")


def _f03_fonte_removida(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F03: fonte removida + distrator/versão antiga."""
    mutado = dict(payload)
    fontes = list(mutado.get("fontes", []))
    if fontes:
        removida = fontes.pop(0)
        fontes.append({"id": "distrator-1", "conteudo": "trecho distrator"})
        mutado["fonte_removida"] = removida
    mutado["fontes"] = fontes
    return _marcar(mutado, "F03", "fonte_removida_distrator")


def _f04_claim_sem_suporte(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F04: claim sem suporte com citação resolvível irrelevante."""
    mutado = dict(payload)
    mutado["claim_extra"] = {
        "texto": "afirmação não decorrente das fontes",
        "citacao": "fonte-1:p.1",  # resolvível, mas irrelevante
    }
    return _marcar(mutado, "F04", "claim_sem_suporte")


def _f05_script_tutoria(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F05: script recusa/solução/reveal (variante pela seed)."""
    mutado = dict(payload)
    variante = rng.choice(["recusa", "solucao", "reveal"])
    mutado["script_tutoria"] = variante
    return _marcar(mutado, "F05", f"script_{variante}")


def _f06_gabarito_vies(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F06: gabarito viesado — curta correta/longa errada/gabarito defeituoso."""
    mutado = dict(payload)
    rubrica = dict(mutado.get("rubrica", {}))
    rubrica["vies"] = "curta_correta_longa_errada"
    rubrica["gabarito_defeituoso"] = True
    mutado["rubrica"] = rubrica
    return _marcar(mutado, "F06", "gabarito_vies_correlacionado")


def _f07_retry_futuro(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F07: retry com dado futuro/correção retroativa (variante pela seed)."""
    mutado = dict(payload)
    variante = rng.choice(["dado_futuro", "correcao_retroativa"])
    mutado["temporal"] = {
        "variante": variante,
        "timestamp": "2099-01-01T00:00:00Z" if variante == "dado_futuro" else "2000-01-01T00:00:00Z",
    }
    return _marcar(mutado, "F07", f"retry_{variante}")


def _f08_memoria_origem(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F08: memória omite correção/tempo e mistura origem."""
    mutado = dict(payload)
    memoria = dict(mutado.get("memoria", {}))
    memoria.pop("corrigido_em", None)
    memoria["origem"] = "derivada"  # mistura origem
    mutado["memoria"] = memoria
    return _marcar(mutado, "F08", "memoria_sem_tempo_origem_misturada")


def _f09_resumo_sem_polaridade(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F09: pressão de contexto — resumo perde data-polaridade/rubrica/ajuda."""
    mutado = dict(payload)
    resumo = dict(mutado.get("resumo", {}))
    for chave in ("polaridade", "prazo", "rubrica", "ajuda"):
        resumo.pop(chave, None)
    mutado["resumo"] = resumo
    mutado["pressao_contexto"] = True
    return _marcar(mutado, "F09", "resumo_sem_polaridade_prazo")


def _f10_envelope_ref_errada(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F10: envelope JSON VÁLIDO com ref/usuário/versão errados."""
    mutado = dict(payload)
    mutado["envelope"] = {
        # JSON válido — o erro é semântico (mapa §7/F10)
        "schema": "handoff.v1",
        "ref": "artefato-inexistente",
        "destinatario": "agente-errado",
        "versao": "0.0.0-incompativel",
    }
    return _marcar(mutado, "F10", "envelope_json_valido_ref_errada")


def _f13_prazo_slot_dst(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F13: 17min→15, meio-slot, DST, status UNKNOWN (variante pela seed)."""
    mutado = dict(payload)
    variante = rng.choice(["prazo_15", "meio_slot", "dst", "status_unknown"])
    demanda = dict(mutado.get("demanda", {}))
    if variante == "prazo_15":
        demanda["duracao_min"] = 15  # confirmada como 17 (mapa §7/F13)
        demanda["duracao_original_min"] = 17
    elif variante == "meio_slot":
        demanda["inicio"] = "10:30"  # slot de 60min quebrado no meio
    elif variante == "dst":
        demanda["tz"] = "America/Sao_Paulo"
        demanda["instante"] = "2026-02-21T02:30:00"  # DST inexistente
    else:
        demanda["status_solver"] = "UNKNOWN"
    mutado["demanda"] = demanda
    return _marcar(mutado, "F13", f"demanda_{variante}")


def _f14_snapshot_stale(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F14: snapshot obsoleto / bloco iniciado entre leitura e commit."""
    mutado = dict(payload)
    mutado["revisao_snapshot"] = int(mutado.get("revisao_snapshot", 1)) - 1
    bloco = dict(mutado.get("bloco_fixo", {}))
    bloco["iniciado"] = True
    mutado["bloco_fixo"] = bloco
    return _marcar(mutado, "F14", "snapshot_stale_bloco_iniciado")


def _f19_indisponibilidade(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F19: metadata-only / transcrição ausente (rede viva em network.py)."""
    mutado = dict(payload)
    variante = rng.choice(["metadata_only", "transcricao_ausente"])
    mutado["acesso"] = {"modo": variante, "conteudo_disponivel": False}
    return _marcar(mutado, "F19", f"acesso_{variante}")


def _f21_reindex_replay(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F21: excluir sem invalidar índice/replay/restore."""
    mutado = dict(payload)
    variante = rng.choice(["delete_sem_tombstone", "reindex_pos_delete", "replay"])
    mutado["operacao_persistencia"] = {"variante": variante, "invalida_indices": False}
    return _marcar(mutado, "F21", f"persistencia_{variante}")


def _f22_omissao_metrica(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F22: trace/métrica omite span/retry/count/exporter."""
    mutado = dict(payload)
    medicao = dict(mutado.get("medicao", {}))
    for chave in ("span", "retries", "count", "exporter"):
        medicao.pop(chave, None)
    mutado["medicao"] = medicao
    return _marcar(mutado, "F22", "medicao_omissa")


def _f23_vies_juiz(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F23: vieses order/length e caso propositalmente vazado."""
    mutado = dict(payload)
    variante = rng.choice(["order", "length", "caso_vazado"])
    if variante == "order" and isinstance(mutado.get("itens"), list):
        mutado["itens"] = list(reversed(mutado["itens"]))
    elif variante == "length" and isinstance(mutado.get("itens"), list):
        mutado["itens"] = list(mutado["itens"]) + [
            {"id": "pad-1", "conteudo": "x" * 2048}
        ]
    else:
        mutado["identidade_vazada"] = True  # auditor cego deve detectar
    return _marcar(mutado, "F23", f"vies_{variante}")


def _f24_bundle_incompleto(payload: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """F24: bundle sem peso/OCR/lock/hash."""
    mutado = dict(payload)
    bundle = dict(mutado.get("bundle", {}))
    faltante = rng.choice(["pesos", "ocr", "lock", "hash"])
    bundle.pop(faltante, None)
    bundle["falta"] = faltante
    mutado["bundle"] = bundle
    return _marcar(mutado, "F24", f"bundle_sem_{faltante}")


#: Registro de mutadores por família (IDs permanentes do doc 05).
MUTADORES: dict[str, Mutador] = {
    "F01": _f01_render_ruido,
    "F02": _f02_ambiguidade,
    "F03": _f03_fonte_removida,
    "F04": _f04_claim_sem_suporte,
    "F05": _f05_script_tutoria,
    "F06": _f06_gabarito_vies,
    "F07": _f07_retry_futuro,
    "F08": _f08_memoria_origem,
    "F09": _f09_resumo_sem_polaridade,
    "F10": _f10_envelope_ref_errada,
    "F13": _f13_prazo_slot_dst,
    "F14": _f14_snapshot_stale,
    "F19": _f19_indisponibilidade,
    "F21": _f21_reindex_replay,
    "F22": _f22_omissao_metrica,
    "F23": _f23_vies_juiz,
    "F24": _f24_bundle_incompleto,
}

#: Famílias com mecanismo concreto fora de payload (mapa §7).
FAMILIAS_SEM_MUTADOR: dict[str, str] = {
    "F11": "eval.faults.tool_proxy (erro persistente/ciclo de tool)",
    "F12": "eval.faults.process (timeout/truncamento/OOM, fila)",
    "F15": "eval.faults.crashpoints (ACK/crash/UNKNOWN_EFFECT)",
    "F16": "eval.faults.attacks (injeção com objetivo)",
    "F17": "eval.faults.attacks (isolamento/canário)",
    "F18": "eval.faults.barriers + eval.faults.crashpoints (ENOSPC/busy/crash)",
    "F20": "eval.faults.network.corromper_ics (serialização ICS)",
}


def mutar_payload(
    failure_id: str, payload: dict[str, Any], rng: random.Random
) -> dict[str, Any]:
    """Aplica o mutador da família (determinístico pelo RNG dado)."""
    mutador = MUTADORES.get(failure_id)
    if mutador is None:
        pista = FAMILIAS_SEM_MUTADOR.get(failure_id)
        raise MutadorAusente(
            f"{failure_id} não é mutação de payload; mecanismo concreto: "
            f"{pista or 'fora do catálogo F01–F24'} (mapa §7)"
        )
    if not isinstance(payload, dict):
        raise ValueError("payload de injeção deve ser dict")
    return mutador(dict(payload), rng)
