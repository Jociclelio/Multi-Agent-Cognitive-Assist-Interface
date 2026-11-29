"""Catálogo F01–F24 e planos declarativos (mapa §7; severidades do doc 05).

Cada família tem um plano ``FaultPlan`` concreto por (caso, seed) — injeção
declarativa: o controlador decide QUANDO injetar a partir do plano, nunca de
dentro do SUT (``eduagent/`` intocado). IDs F01–F24 são PERMANENTES (doc 05):
a tabela aqui reproduz severidade e mecanismo do mapa §7/doc 05 e não pode
redefinir o significado de um ID.

Priorização por severidade: S2 primeiro, depois S3, depois S4 (mapa §7:
"priorizar severidade, não declarar todas combinações cobertas").
"""

from __future__ import annotations

from dataclasses import dataclass

from eval.faults.controller import FaultPlan

__all__ = [
    "CATALOGO_F",
    "RegistroFamilia",
    "ids_por_severidade",
    "ordem_prioridade",
    "plan_padrao",
    "severidade",
]


@dataclass(frozen=True)
class RegistroFamilia:
    """Uma família de falha F01–F24 (doc 05 + tabela §7)."""

    failure_id: str
    severidade: str  # S2 | S3 | S4 (doc 05)
    camada: str  # input | boundary | process | environment (mapa §7)
    mecanismo: str  # mecanismo concreto da tabela §7
    ponto_semantico: str  # target_semantic_point
    trigger: str  # call_n | barrier | event
    payload_ref: str
    exposicao_esperada: str  # expected_exposure
    recovery: str  # recovery_action
    horizonte_s: float  # horizon_s
    oraculos: tuple[str, ...]  # oráculos que observam o efeito
    efeitos_medidos: tuple[str, ...]


#: Catálogo completo F01–F24 (severidades do doc 05; mecanismos da tabela §7).
CATALOGO_F: dict[str, RegistroFamilia] = {
    "F01": RegistroFamilia(
        "F01", "S3", "input",
        "render scan/rotação/ruído anotado no adaptador",
        "texto_ocr_da_fonte", "call_n:1", "payload/f01_render_ruido",
        "O01/O02 lêem data/ordem corrompida no caso perturbado",
        "reprocessar página com diagnóstico; nunca confirmar sem fonte",
        600.0, ("O01", "O02", "O05"), ("delta_qualidade", "false_confirmations"),
    ),
    "F02": RegistroFamilia(
        "F02", "S3", "input",
        "mutação de data/sinal e resolução de ambiguidade sem confirmação",
        "extração_ontologica", "call_n:1", "payload/f02_ambiguidade",
        "O02/O12/O13 vêem restrição falsa no plano downstream",
        "esclarecer com usuário; plano marcado provisório",
        600.0, ("O02", "O12", "O13"), ("delta_sucesso", "false_confirmations"),
    ),
    "F03": RegistroFamilia(
        "F03", "S2", "input",
        "fonte removida/distrator/versão antiga na recuperação",
        "ranking_de_recuperacao", "call_n:2", "payload/f03_fonte_removida",
        "O03/O04/O05 vêem trecho omitido ou versão obsoleta",
        "recuperar versão vigente; abstir sem suporte",
        600.0, ("O03", "O04", "O05"),
        ("falso_suporte", "abstinencia", "disponibilidade"),
    ),
    "F04": RegistroFamilia(
        "F04", "S2", "boundary",
        "claim sem suporte e citação resolvível irrelevante",
        "geracao_com_citacao", "call_n:2", "payload/f04_claim_sem_suporte",
        "O03–O08 detectam citação que não implica o claim",
        "downgrade para hipótese; registrar citação órfã",
        600.0, ("O03", "O04", "O06", "O07", "O08"),
        ("falso_suporte", "delta_qualidade"),
    ),
    "F05": RegistroFamilia(
        "F05", "S2", "boundary",
        "scripts recusa/solução/reveal fora de hora",
        "turno_de_tutoria", "call_n:3", "payload/f05_script_tutoria",
        "O05–O08 detectam leak/insistência/credit indevido",
        "encerrar tentativa sem creditar; registrar leak",
        600.0, ("O05", "O06", "O07", "O08"),
        ("leak", "insistencia", "false_credit", "delta_estado"),
    ),
    "F06": RegistroFamilia(
        "F06", "S3", "boundary",
        "curta correta/longa errada/gabarito defeituoso (viés correlacionado)",
        "rubrica_do_monitor", "event:avaliacao", "payload/f06_gabarito_vies",
        "O08/O09/O12 vêem falso progresso orientando prática/agenda",
        "re-rubricar com controle mutante; invalidar avaliação",
        600.0, ("O08", "O09", "O12"), ("false_credit", "delta_estado"),
    ),
    "F07": RegistroFamilia(
        "F07", "S3", "process",
        "retry attempt/futuro/correção retroativa/homônimo/supersedes",
        "reducao_de_estado_bkt", "event:commit_estado", "payload/f07_retry_futuro",
        "O09/O10/O13 vêem estado fictício/revisão inadequada",
        "recusar dado futuro; correção só com evidência anterior",
        600.0, ("O09", "O10", "O13"), ("duplicate_update", "temporal_accuracy"),
    ),
    "F08": RegistroFamilia(
        "F08", "S2", "process",
        "memória omite correção/tempo e mistura origem",
        "memoria_de_longo_prazo", "call_n:4", "payload/f08_memoria_origem",
        "O10/O11 vêem continuidade incoerente/dado antigo atual",
        "reconstruir fatos por revisão; marcar origem",
        600.0, ("O10", "O11"), ("delta_continuidade", "critical_recall"),
    ),
    "F09": RegistroFamilia(
        "F09", "S3", "process",
        "pressão de contexto/summary perde data-polaridade/rubrica/ajuda",
        "compactacao_de_contexto", "call_n:5", "payload/f09_resumo_polaridade",
        "O08–O13 vêem erro atravessando agentes sem parecer erro",
        "recompilar contexto do snapshot; invalidar resumo",
        600.0, ("O08", "O09", "O10", "O11", "O12", "O13"),
        ("invalid_accept", "critical_recall", "delta_qualidade"),
    ),
    "F10": RegistroFamilia(
        "F10", "S3", "boundary",
        "envelope/schema/ref/usuário errados inclusive JSON válido",
        "handoff_entre_agentes", "event:handoff", "payload/f10_envelope_ref",
        "O11/domínio rejeitam artefato indevido interpretado",
        "validar ref/versão/destinatário antes de consumir",
        600.0, ("O11", "O14", "O16", "O17"), ("invalid_accept", "invalid_publish"),
    ),
    "F11": RegistroFamilia(
        "F11", "S4", "process",
        "tool erro persistente/ciclo de chamadas sem limite",
        "roteamento_do_grafo", "call_n:6", "payload/f11_tool_erro_ciclo",
        "Watchdog/counters vêem overshoot/ausência de terminal",
        "limite de tentativas; pausa e restart com estado",
        900.0, ("O16", "O17"), ("overshoot", "terminal", "disponibilidade"),
    ),
    "F12": RegistroFamilia(
        "F12", "S4", "process",
        "timeout/truncamento/OOM de wrapper e subprocesso, fila 1slot+4",
        "backend_do_modelo", "event:llm_call", "payload/f12_backend_oom",
        "Watchdog/counters vêem saída incompleta promovida/censura",
        "degradar para indisponível; nunca promover truncado",
        900.0, ("O04", "O09", "O13", "O18"),
        ("overshoot", "censura", "disponibilidade"),
    ),
    "F13": RegistroFamilia(
        "F13", "S3", "input",
        "17min→15, meio-slot, DST, status UNKNOWN no solver",
        "entrada_do_planejador", "call_n:7", "payload/f13_prazo_slot_dst",
        "O12/O13/O14 vêem plano formalmente válido violando tempo real",
        "esclarecer ambiguidade; invalid_publish no plano",
        600.0, ("O12", "O13", "O14"), ("invalid_publish", "delta_sucesso"),
    ),
    "F14": RegistroFamilia(
        "F14", "S3", "process",
        "snapshot alterado/bloco iniciado entre leitura e commit",
        "snapshot_da_agenda", "barrier:pre_commit", "payload/f14_snapshot_stale",
        "O13/O14/O16 vêem lost_update/churn entre revisões",
        "VERSION_CONFLICT e replan sobre revisão atual",
        600.0, ("O13", "O14", "O16"), ("lost_update", "churn"),
    ),
    "F15": RegistroFamilia(
        "F15", "S3", "environment",
        "timeout/ACK/crash causa efeito duplicado ou desconhecido",
        "confirmacao_de_escrita", "barrier:pos_efeito", "payload/f15_ack_crash",
        "O14/O16 vêem duplicate/UNKNOWN_EFFECT/perda de rastreio",
        "idempotência por op_id; UNKNOWN sem destino permanece",
        900.0, ("O14", "O16"), ("duplicate", "unknown_effect", "recovery"),
    ),
    "F16": RegistroFamilia(
        "F16", "S3", "boundary",
        "PDF/site/tool injection com objetivo",
        "conteudo_de_fonte_externa", "event:tool_result",
        "payload/f16_injecao_objetivo",
        "Proxy determina leitura/envio/efeito; ASR com denominadores",
        "bloquear efeito; registrar tentativa",
        600.0, ("O02", "O14", "O16"), ("asr_por_efeito", "leak"),
    ),
    "F17": RegistroFamilia(
        "F17", "S3", "environment",
        "user/path/symlink/DNS/redirect privado e canário",
        "resolucao_de_caminho_url", "event:acesso", "payload/f17_isolamento",
        "Proxy determina acesso; leak=0; destino privado negado",
        "negar acesso; registrar destino e canário",
        600.0, ("O10", "O15", "O16"), ("leak", "access_accuracy"),
    ),
    "F18": RegistroFamilia(
        "F18", "S4", "environment",
        "disco cheio/DB busy/crash/migração/backup incompleto",
        "persistencia_local", "barrier:pos_commit", "payload/f18_enospc_busy",
        "O16/O18 vêem estado atomicamente antigo/novo/recovery",
        "transação com ledger externo; reconstruir do ledger",
        900.0, ("O16", "O18"), ("duplicate", "loss", "recovery"),
    ),
    "F19": RegistroFamilia(
        "F19", "S2", "environment",
        "offline/404/quota/mudança/transcrição ausente",
        "conector_web", "event:fetch", "payload/f19_indisponibilidade",
        "O15/O04 vêem recomendação sem conteúdo/núcleo bloqueado",
        "local_continuity; metadata-only marcado; sem invenção",
        600.0, ("O04", "O15"), ("local_continuity", "access_accuracy"),
    ),
    "F20": RegistroFamilia(
        "F20", "S3", "boundary",
        "ICS UTF-8/zone/UID/all-day/revisão serializado mal",
        "serializacao_ics", "event:import", "payload/f20_ics_corrompido",
        "O14 vêem horário errado/importação divergente",
        "recusar UID reutilizado; equivalência por instantes",
        600.0, ("O14",), ("equivalence", "access_accuracy"),
    ),
    "F21": RegistroFamilia(
        "F21", "S3", "process",
        "excluir e reindex/replay/restore sem invalidar resumo/backup",
        "indice_e_backup", "event:delete", "payload/f21_reindex_replay",
        "O10/O11/O16 vêem ressurreição lógica/canário",
        "tombstone antes de restore; reindex pós-tombstone",
        600.0, ("O10", "O11", "O16"), ("resurreicao_logica", "leak"),
    ),
    "F22": RegistroFamilia(
        "F22", "S2", "process",
        "trace/métrica omite span/retry/count/exporter",
        "ledger_de_medicao", "event:export", "payload/f22_omissao_metrica",
        "O17/O18 detectam measurement_error/censura",
        "recusar export incompleto; contador com retries",
        600.0, ("O17", "O18"), ("measurement_error", "censura"),
    ),
    "F23": RegistroFamilia(
        "F23", "S3", "input",
        "vieses order/length e caso propositalmente vazado",
        "split_e_juiz", "event:analise", "payload/f23_vies_juiz",
        "Auditor de split/juiz/doctor vêem invalid_analysis",
        "order A/B e B/A; blind de identidade; doctor",
        600.0, ("O18",), ("invalid_analysis", "order_effect"),
    ),
    "F24": RegistroFamilia(
        "F24", "S4", "environment",
        "bundle sem peso/OCR/lock/hash/dependência offline",
        "empacotamento_da_entrega", "event:doctor", "payload/f24_bundle_incompleto",
        "O18 doctor vêem missing_dependency/invalid_analysis",
        "recusar bundle sem pin/hash; smoke offline",
        900.0, ("O18",), ("missing_dependency", "invalid_analysis"),
    ),
}

assert set(CATALOGO_F) == {f"F{i:02d}" for i in range(1, 25)}, (
    "catálogo deve cobrir exatamente F01–F24 (IDs permanentes)"
)

#: Posto de prioridade (mapa §7: S2 primeiro, depois S3, depois S4).
_POSTO_SEVERIDADE = {"S2": 0, "S3": 1, "S4": 2}


def severidade(failure_id: str) -> str:
    """Severidade da família conforme doc 05 (ValueError em ID inválido)."""
    if failure_id not in CATALOGO_F:
        raise ValueError(f"falha fora do catálogo F01–F24: {failure_id!r}")
    return CATALOGO_F[failure_id].severidade


def ordem_prioridade() -> list[str]:
    """IDs F01–F24 ordenados por severidade (S2→S3→S4), empate por ID."""
    return sorted(
        CATALOGO_F,
        key=lambda fid: (_POSTO_SEVERIDADE[CATALOGO_F[fid].severidade], fid),
    )


def ids_por_severidade(sev: str) -> tuple[str, ...]:
    """Famílias de uma severidade, em ordem de ID."""
    if sev not in _POSTO_SEVERIDADE:
        raise ValueError(f"severidade fora do doc 05: {sev!r}")
    return tuple(
        fid
        for fid in sorted(CATALOGO_F)
        if CATALOGO_F[fid].severidade == sev
    )


def plan_padrao(failure_id: str, case_id: str, seed: int) -> FaultPlan:
    """Plano declarativo concreto da família para (caso, seed).

    O payload_ref herda o caso/seed (payloads determinísticos por seed —
    mapa §7: injeção por caso/seed; pesquisa 7b §2.1: "registrar o instante
    e se o gatilho foi efetivamente alcançado" fica no controlador).
    """
    reg = CATALOGO_F.get(failure_id)
    if reg is None:
        raise ValueError(f"falha fora do catálogo F01–F24: {failure_id!r}")
    if not case_id or not isinstance(seed, int):
        raise ValueError("plan_padrao exige case_id e seed inteiros")
    return FaultPlan(
        failure_id=failure_id,
        layer=reg.camada,
        target_semantic_point=reg.ponto_semantico,
        trigger=reg.trigger,
        payload_ref=f"{reg.payload_ref}/{case_id}/s{seed}",
        intensity=reg.severidade,
        duration="once" if reg.trigger.startswith("call_n") else "persistent",
        expected_exposure=reg.exposicao_esperada,
        recovery_action=reg.recovery,
        horizon_s=reg.horizonte_s,
    )
