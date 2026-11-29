"""Piloto do harness (mapa §10/§12.1) — comando ``pilot``.

O piloto roda 20 casos sintéticos no split development com o SUT real em
sandbox e backend ``MockLLM`` (lógica determinística do harness — o
``MockLLM`` NÃO é condição comparativa de qualidade real, mapa §1). Mede
wall time, chamadas e turnos por caso e deriva as fórmulas de orçamento do
mapa §12.1:

- ``horas_exec = Σ_N mean_seconds / 3600`` — com ``mean_seconds`` medido
  no piloto (``active_s`` dos RunRecords);
- ``horas_humanas = 2 · Σ_N mean_annotation_minutes / 60 + adjudicação``
  — minutos de anotação HUMANA não são medidos aqui (não há humano no
  laço do comando); campo explícito com razão, nunca estimado.

Pré-condições fail-closed (verificadas pelo CLI): ``validate`` ok e
``oracle-controls`` passed — o piloto recusa-se a rodar sem configuração
completa. Com backend MockLLM (execução da task 009: modelo real Bonsai 2
INDISPONÍVEL no ambiente — endpoint 8079 sem listener, imagem
``eduagent-llm:latest`` não construída, GPU sem memória livre), wall time e
chamadas NÃO são representativos para orçamento; o relatório carrega bloco
``orcamento`` explícito com a não-aprovabilidade e a pendência de
aprovação humana dos autores (mapa §12.1). Reexecução com o modelo real
admitido (gate do manifest.json do SUT) fica pendente e substituirá este
registro. Nada aqui é resultado medido do SUT real.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eval.adapters import (
    CONDITIONS,
    EduAgentSUTAdapter,
    MockLLM,
    TURN_STATUSES,
)
from eval.budgets import MAIN_SEEDS
from eval.runner import CaseScript, RunArm, RunPlan, Runner, ScriptStep

__all__ = ["casos_sinteticos", "executar_piloto"]

#: Casos do piloto (mapa §12.1: "piloto 20 casos").
N_CASOS_PILOTO = 20

#: Condição e seed do piloto: UMA condição cheia, seed principal 0 — o
#: piloto mede custo operacional, não compara condições (mapa §12.1).
CONDICAO_PILOTO = "MA_FULL"
SEED_PILOTO = MAIN_SEEDS[0]


def casos_sinteticos(
    n: int = N_CASOS_PILOTO,
    *,
    seed: int = SEED_PILOTO,
) -> dict[str, CaseScript]:
    """Gera ``n`` casos sintéticos determinísticos de development.

    Roteiros com 3 passos e checks determinísticos do harness (terminal no
    contrato, turnos executados) — os oráculos semânticos O01–O18 não são
    exercidos aqui (piloto mede custo operacional, mapa §12.1).
    """
    import hashlib

    if n < 2:
        raise ValueError(
            f"piloto com menos de 2 casos não mede variância: n={n!r} "
            "(mapa §12.1: piloto de 20 casos; reduções justificadas são "
            "registradas, nunca silenciosas)"
        )
    casos: dict[str, CaseScript] = {}
    for indice in range(1, n + 1):
        # case_id no padrão do RunRecord (CASE-NNN); faixa 9xx reservada ao
        # piloto sintético para não colidir com casos reais do registro.
        case_id = f"CASE-{900 + indice}"
        user_id = "00000000-0000-0000-0000-00000000e1{:02d}".format(indice % 100)
        session_id = "00000000-0000-0000-0000-00000000f1{:02d}".format(indice % 100)
        # mensagem derivada do case_id (determinística; sem conteúdo real
        # de corpus — piloto usa dados sintéticos, mapa §4)
        digest = hashlib.sha256(case_id.encode()).hexdigest()[:8]
        passos = tuple(
            ScriptStep(
                step_id=f"p{passo}",
                user_message=f"[piloto {digest}] mensagem sintética {passo} do caso {indice}",
            )
            for passo in range(1, 4)
        )
        casos[case_id] = CaseScript(
            case_id=case_id,
            user_id=user_id,
            session_id=session_id,
            steps=passos,
            checks={
                "tem_turnos": lambda turns, snap: len(turns) > 0,
                "terminal_no_contrato": lambda turns, snap: (
                    bool(turns) and turns[-1].status in TURN_STATUSES
                ),
            },
        )
    return casos


def executar_piloto(
    adapter: EduAgentSUTAdapter | None = None,
    *,
    manifests_dir: Path | str,
    runs_dir: Path | str,
    n_casos: int = N_CASOS_PILOTO,
    experiment_id: str = "pilot-development",
    freeze_path: Path | str | None = None,
) -> dict[str, Any]:
    """Executa o piloto end-to-end e devolve o relatório estruturado.

    - usa ``MockLLM`` quando nenhum adapter é fornecido (comando funciona
      end-to-end com lógica determinística; reexecução com backend real é
      pré-requisito de orçamento — mapa §12.1);
    - exige freeze quando ``freeze_path`` é fornecido (encadeamento
      validate → oracle-controls → pilot → freeze é verificado no CLI;
      aqui o freeze entra no manifest_hash dos RunRecords);
    - grava RunRecords COMPLETOS em ``runs/<experiment_id>/records/``
      (mesma preservação da campanha — mapa §3.3).
    """
    from eval.runner import HarnessError

    casos = casos_sinteticos(n_casos)
    adapter = adapter or EduAgentSUTAdapter(backend_factory=lambda cond: MockLLM())
    if CONDICAO_PILOTO not in CONDITIONS:
        raise HarnessError(f"condição de piloto fora do mapa §5: {CONDICAO_PILOTO}")
    plano = RunPlan(
        arms=[
            RunArm(case_id, CONDICAO_PILOTO, SEED_PILOTO, "clean")
            for case_id in casos
        ]
    )
    manifest: Any = (
        Path(freeze_path) if freeze_path is not None else {"piloto": "ensaio-mockllm"}
    )
    runner = Runner(
        adapter,
        experiment_id=experiment_id,
        manifest=manifest,
        runs_dir=runs_dir,
    )
    inicio = time.perf_counter()
    records = runner.run(plano, casos)
    wall_s = time.perf_counter() - inicio

    # ---- agregação do piloto (fórmulas do mapa §12.1) ---------------------
    segundos = [float(r["active_s"]) for r in records if r.get("harness_error") is None]
    falhas_harness = sum(1 for r in records if r.get("harness_error") is not None)
    mean_seconds = (sum(segundos) / len(segundos)) if segundos else None
    horas_exec = (
        len(segundos) * mean_seconds / 3600.0 if mean_seconds is not None else None
    )
    chamadas = [
        _chamadas_do_run(runs_dir, experiment_id, r) for r in records
    ]
    total_llm_calls = sum(c for c in chamadas if c is not None) if any(
        c is not None for c in chamadas
    ) else None

    relatorio: dict[str, Any] = {
        "schema_version": "1.0",
        "tipo": "pilot-report",
        "status": "passed" if falhas_harness == 0 and records else "failed",
        "experiment_id": experiment_id,
        "split": "development",
        "n_casos_planejados": n_casos,
        "n_runs_executadas": len(records),
        "falhas_harness": falhas_harness,
        "condicao": CONDICAO_PILOTO,
        "seed": SEED_PILOTO,
        "wall_time_s": round(wall_s, 3),
        "mean_active_s_por_run": round(mean_seconds, 6) if mean_seconds is not None else None,
        "horas_exec": {
            "formula": "Σ_N mean_seconds/3600 (mapa §12.1)",
            "valor": round(horas_exec, 6) if horas_exec is not None else None,
            "base": "active_s dos RunRecords do piloto com MockLLM",
            "rotulo": (
                "INSUMO DE PLANEJAMENTO (piloto sem LLM real) — NÃO é "
                "medição representativa de orçamento nem resultado de "
                "campanha"
            ),
        },
        "chamadas_llm_totais": total_llm_calls,
        "horas_humanas": {
            "formula": "2·Σ_N mean_annotation_minutes/60 + adjudicação (mapa §12.1)",
            "valor": None,
            "missing_reason": (
                "minutos de anotação humana não são medidos por comando — "
                "exigem anotadores humanos reais (mapa §12.1: dois "
                "especialistas + adjudicação); ausência registrada, NUNCA "
                "estimada — insumo pendente de sessão de anotação"
            ),
        },
        "orcamento": {
            "aprovavel_como_mediacao_de_orcamento": False,
            "motivo": (
                "backend MockLLM (sem LLM real): wall time e chamadas NÃO "
                "são representativos para orçamento do mapa §12.1 — "
                "impedimento ambiental registrado (endpoint 8079 sem "
                "listener, imagem eduagent-llm:latest ausente, GPU sem "
                "memória livre); reexecução do piloto com o modelo real "
                "admitido é pré-requisito de qualquer decisão de orçamento"
            ),
            "aprovacao_humana": (
                "PENDENTE — aprovação de orçamento pelos autores ANTES do "
                "freeze é decisão humana (mapa §12.1); este registro NÃO a "
                "substitui e não autoriza congelamento"
            ),
        },
        "ensaio": (
            "piloto com MockLLM (lógica determinística do harness): mede "
            "custo operacional do HARNESS, NÃO qualidade do SUT — não é "
            "resultado medido do modelo real (mapa §1/§12.1); task 009 "
            "executou com MockLLM por impedimento ambiental (modelo real "
            "indisponível) — reexecução com backend de campanha pendente"
        ),
        "gerado_em": datetime.now(timezone.utc).isoformat(),
    }
    if relatorio["status"] != "passed":
        relatorio["motivo"] = (
            "piloto com falhas de harness ou sem runs — orçamento NÃO pode "
            "ser aprovado a partir de piloto incompleto (mapa §12.1)"
        )
    return relatorio


def _chamadas_do_run(
    runs_dir: Path | str, experiment_id: str, record: dict[str, Any]
) -> int | None:
    """Chamadas LLM consumidas pela run (resource do run; ausência é None
    com razão no relatório — nunca tratada como 0, mapa §6)."""
    path = (
        Path(runs_dir)
        / experiment_id
        / "resources"
        / f"{record['resource_ref'].removeprefix('sha256:')}.json"
    )
    if not path.is_file():
        return None
    try:
        resource = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    consumido = resource.get("consumido") or {}
    chamadas = consumido.get("llm_calls")
    return int(chamadas) if isinstance(chamadas, int) else None
