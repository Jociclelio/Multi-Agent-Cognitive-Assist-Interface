"""Bateria determinística de agenda — EduAgent-OS v0.1 (plano 13, task 001).

Executa o conjunto ``eval/datasets/agenda/`` (100 instâncias sintéticas com
viabilidade/ótimo conhecidos **por construção**, decisão D2 do plano 06, +
6 bordas estruturais) contra o **solver CP-SAT real do SUT**
(``eduagent.services.scheduling.solve_schedule`` — a mesma ferramenta
``schedule.solve`` do mapa §10 que o Planejador invoca), chamado pela
superfície de API Python do SUT no ambiente congelado (``uv sync --frozen``).
``eduagent/``, ``manifest.json`` e ``uv.lock`` não são tocados.

**Estatuto (honestidade experimental):** nada aqui é apresentado como
resultado medido de qualidade pedagógica; é evidência executável de
concordância entre um oráculo por construção e o solver real. Metas e
thresholds permanecem **propostos**. O modelo local (Bonsai 2 do
``manifest.json``) NÃO está no laço por desenho: a bateria é determinística
e o solver não consome LLM; a disponibilidade do modelo não é condição
desta bateria (condições congeladas citadas em ``manifest.json``).

**Mapeamento oráculo → SUT (registrado, não escondido):** o oráculo do
conjunto é EDF **preemptivo** em chunks unitários de 30 min (verificador do
gerador); o solver do SUT coloca blocos **contíguos** e não divididos (§9),
um por demanda, sem atravessar meia-noite. O driver executa DOIS modos:

- ``emulado`` (modo primário): cada atividade vira a cadeia de seus chunks
  de 30 min como demandas obrigatórias independentes com o mesmo prazo —
  isomórfico ao modelo do oráculo (chunks unitários intercambiáveis, mesmo
  prazo, capacidade diária e janelas idênticas). É o modo com que a
  concordância esperado×observado é declarada.
- ``contiguo`` (modo secundário, observação): cada atividade vira uma única
  demanda — mapeamento natural, que expõe a diferença semântica
  (preempção × bloco contíguo) como resultado observado, não como defeito.

Bordas são executadas **individualmente** no modo ``contiguo`` (semântica
de atividade inteira), cada uma com resultado observado registrado; o
``esperado`` estrutural do conjunto NÃO é tratado como execução.

Uso::

    uv run python eval/bateria_agenda.py                    # bateria completa
    uv run python eval/bateria_agenda.py --limit 4          # fumo
    uv run python eval/bateria_agenda.py --only-bordas      # só as 6 bordas

Evidências JSON brutas: ``--evidence-dir`` (default
``eval/evidencias-fase4`` relativo à raiz do repositório).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DIAGNOSTIC = "eval/bateria_agenda.py"

#: Âncora arbitrária e FIXA do horizonte (o conjunto é relativo a dias;
#: segunda-feira; nenhuma execução depende da data corrente).
HORIZON_START = date(2026, 1, 5)
UTC = timezone.utc
EPOCH = datetime(2026, 1, 5, tzinfo=UTC)

#: Namespace UUID determinístico (RFC 4122 "DNS", fixo) + rótulo de versão do
#: harness: IDs de demanda estáveis entre execuções da mesma versão.
UUID_NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
HARNESS_VERSION = "bateria-agenda|v1"
CASE_NS = uuid.uuid5(UUID_NAMESPACE, HARNESS_VERSION)

STATUS_OK = ("OPTIMAL", "FEASIBLE")


# -- Entradas -----------------------------------------------------------------


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_lf_of(path: Path) -> str:
    raw = Path(path).read_bytes()
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def load_datasets(datasets_dir: Path) -> tuple[dict, list[dict], list[dict]]:
    """Carrega manifesto + casos, conferindo os SHA-256 registrados (tolerando
    normalização CRLF->LF quando checkout Windows/WSL preserva CRLF)."""
    manifesto = json.loads((datasets_dir / "manifesto.json").read_text("utf-8"))
    hashes = manifesto["hashes_sha256"]
    crlf_normalized: dict[str, bool] = {}
    for nome, esperado in hashes.items():
        path = datasets_dir / nome
        observado = sha256_of(path)
        if observado == esperado:
            crlf_normalized[nome] = False
        elif sha256_lf_of(path) == esperado:
            crlf_normalized[nome] = True
        else:
            raise SystemExit(
                f"{DIAGNOSTIC}: SHA-256 de {nome} diverge do manifesto "
                f"(esperado {esperado}, observado {observado})"
            )
    manifesto["crlf_normalized"] = crlf_normalized
    pequenas = [
        json.loads(line)
        for line in (datasets_dir / "pequenas.jsonl").read_text("utf-8").splitlines()
        if line.strip()
    ]
    bordas = [
        json.loads(line)
        for line in (datasets_dir / "borda.jsonl").read_text("utf-8").splitlines()
        if line.strip()
    ]
    return manifesto, pequenas, bordas


# -- Mapeamento caso → SchedulingProblem --------------------------------------


def _demanda_id(case_id: str, rotulo: str) -> uuid.UUID:
    return uuid.uuid5(CASE_NS, f"{case_id}|{rotulo}")


def build_problem_contiguo(case: dict) -> Any:
    """Modo ``contiguo``: atividade → demanda única (bloco contíguo do SUT)."""
    from eduagent.services.scheduling import SolverDemand

    instancia = case.get("instancia") or case
    ids = {
        a["id"]: _demanda_id(case["id"], a["id"]) for a in instancia["atividades"]
    }
    demands = []
    for a in instancia["atividades"]:
        prazo = a["prazo"]
        demands.append(
            SolverDemand(
                demand_id=ids[a["id"]],
                duration_minutes=a["duracao_min"],
                mandatory=True,
                priority_class=a["prioridade"],
                earliest_utc=EPOCH,
                deadline=EPOCH
                + timedelta(minutes=prazo["dia"] * 1440 + prazo["minuto"]),
                dependencies=tuple(ids[d] for d in a.get("depende_de", [])),
            )
        )
    return _problem(case, instancia, demands)


def build_problem_emulado(case: dict, slot_minutes: int) -> Any:
    """Modo ``emulado``: atividade → chunks unitários (isomórfico ao oráculo
    EDF do conjunto). Chunks de uma mesma atividade são intercambiáveis
    (mesmo prazo/duração unitária), exatamente como no verificador do
    gerador; o emparelhamento por slot do solver impede dois chunks no
    mesmo slot."""
    from eduagent.services.scheduling import SolverDemand

    instancia = case.get("instancia") or case
    slot = slot_minutes
    demands = []
    for a in instancia["atividades"]:
        dur = a["duracao_min"]
        n_chunks = -(-dur // slot)  # mesma reserva ceil(dur/slot) do §9
        base, extra = divmod(dur, n_chunks)
        sizes = [base + (1 if i < extra else 0) for i in range(n_chunks)]
        prazo = a["prazo"]
        deadline = EPOCH + timedelta(
            minutes=prazo["dia"] * 1440 + prazo["minuto"]
        )
        for k, tamanho in enumerate(sizes):
            demands.append(
                SolverDemand(
                    demand_id=_demanda_id(
                        case["id"], f"{a['id']}|chunk{k:04d}"
                    ),
                    duration_minutes=tamanho,
                    mandatory=True,
                    priority_class=a["prioridade"],
                    earliest_utc=EPOCH,
                    deadline=deadline,
                    dependencies=(),
                )
            )
    return _problem(case, instancia, demands)


def _problem(case: dict, instancia: dict, demands: list) -> Any:
    from eduagent.services.scheduling import (
        DailyStudyLimit,
        SchedulingProblem,
        TimeWindow,
    )

    grade = case["grade"]
    dias = grade["dias"]
    availability = tuple(
        TimeWindow(
            day=HORIZON_START + timedelta(days=j["dia"]),
            start_minute=j["inicio_min"],
            end_minute=j["fim_min"],
        )
        for j in instancia["janelas"]
    )
    daily_limits = tuple(
        DailyStudyLimit(
            day=HORIZON_START + timedelta(days=k),
            study_minutes=instancia["limite_diario_min"],
        )
        for k in range(dias)
    )
    return SchedulingProblem(
        user_id="bateria-agenda",
        horizon_start=HORIZON_START,
        local_timezone=None,  # zona do conjunto é null (pendência do plano 04)
        snapshot_version=0,
        demands=tuple(demands),
        availability=availability,
        daily_limits=daily_limits,
    )


# -- Execução de um caso -------------------------------------------------------


def _absolute_minute(dt: datetime) -> int:
    return int((dt - EPOCH).total_seconds()) // 60


def _observed(proposal: Any, result: Any, latency_ms: float) -> dict:
    blocks = proposal.blocks
    reserved = sum(
        int((b.end_utc - b.start_utc).total_seconds()) // 60 for b in blocks
    )
    return {
        "status": proposal.status.value,
        "n_blocks": len(blocks),
        "n_unmet": len(proposal.unmet_demands),
        "reserved_minutes": reserved,
        "validation_passed": proposal.validation.passed,
        "makespan_abs_min": (
            max(_absolute_minute(b.end_utc) for b in blocks) if blocks else None
        ),
        "inicio_abs_min": (
            min(_absolute_minute(b.start_utc) for b in blocks) if blocks else None
        ),
        "provas": [
            {"etapa": s.stage, "status": s.status, "valor": s.value}
            for s in result.proofs
        ],
        "latency_ms": round(latency_ms, 1),
    }


def run_case(
    case: dict, modo: str, settings: Any, slot_minutes: int
) -> dict:
    """Executa UM caso e devolve o registro esperado×observado. Nenhuma
    exceção do SUT é engolida: erro tipado é resultado observado."""
    from eduagent.contracts import SenderRole
    from eduagent.services.scheduling import solve_schedule

    if modo == "emulado":
        problem = build_problem_emulado(case, slot_minutes)
    else:
        problem = build_problem_contiguo(case)
    inicio = time.perf_counter()
    try:
        result = solve_schedule(
            problem, sender_role=SenderRole.PLANNER, settings=settings
        )
    except Exception as exc:  # erro tipado do SUT é observação, não crash
        observed = {
            "status": "ERRO_TIPADO",
            "error_code": getattr(getattr(exc, "code", None), "value", None),
            "error_message": str(exc)[:400],
            "n_blocks": 0,
            "latency_ms": round((time.perf_counter() - inicio) * 1000, 1),
        }
    else:
        observed = _observed(
            result.proposal, result, (time.perf_counter() - inicio) * 1000
        )
    return {
        "id": case["id"],
        "tipo": case["tipo"],
        "split": case.get("split"),
        "familia": case.get("familia_parametros"),
        "categoria": case.get("categoria"),
        "modo": modo,
        "n_demandas": len(problem.demands),
        "esperado": case["esperado"],
        "observado": observed,
    }


def concordancia_pequena(registro: dict) -> dict:
    """Regra de concordância do modo ``emulado`` contra o oráculo por
    construção (viável ⇒ OPTIMAL/FEASIBLE sem não alocadas; inviável ⇒
    INFEASIBLE; ótimo por construção ⇒ makespan observado igual)."""
    exp = registro["esperado"]
    obs = registro["observado"]
    status = obs["status"]
    if exp["viavel"]:
        ok = status in STATUS_OK and obs["n_unmet"] == 0
        detalhe = None
        if ok and exp.get("otimo_por_construcao"):
            alvo = exp.get("makespan_minimo")
            ok = obs["makespan_abs_min"] == alvo
            detalhe = f"makespan observado {obs['makespan_abs_min']} × {alvo}"
    else:
        ok = status == "INFEASIBLE"
        detalhe = None
    return {"concorda": ok, "detalhe": detalhe}


# -- Bordas --------------------------------------------------------------------


def run_bordas(bordas: list[dict], settings: Any, slot_minutes: int) -> list[dict]:
    """Executa cada borda individualmente (modo ``contiguo``) e registra o
    resultado observado; a sonda de orçamento da borda UNKNOWN usa budget
    mínimo para observar o caminho FEASIBLE/UNKNOWN do protocolo do solver."""
    registros = []
    for case in bordas:
        registro = run_case(case, "contiguo", settings, slot_minutes)
        registro["concordancia"] = concordancia_borda(registro)
        if case["categoria"] == "incumbent-unknown":
            probe_settings = settings.__class__(
                solver_budget_s=0.001,
                slot_minutes=settings.slot_minutes,
                horizon_days=settings.horizon_days,
                seed=settings.seed,
                num_workers=settings.num_workers,
            )
            sonda = run_case(case, "contiguo-sonda-orcamento", probe_settings, slot_minutes)
            registro["sonda_orcamento"] = {
                "budget_s": 0.001,
                "observado": sonda["observado"],
                "nota": (
                    "sonda de mecanismo: o incumbent UNKNOWN do conjunto é "
                    "protocolo de SAÍDA do solver (status com provas "
                    "parciais); a superfície do SUT não aceita incumbent "
                    "UNKNOWN como ENTRADA — a sonda observa o caminho de "
                    "orçamento esgotado, não o mecanismo completo"
                ),
            }
        if case["categoria"] == "zona-dst":
            registro["nota_mapeamento"] = (
                "zona do conjunto é null com transição DST marcada; o SUT "
                "opera com local_timezone=None (parede=UTC, escolha "
                "conservadora do plano 04) — o mecanismo de transição DST "
                "NÃO é exercitado; registrado como ausência parcial do caso"
            )
        registros.append(registro)
    return registros


def concordancia_borda(registro: dict) -> dict:
    """Concordância por borda: só onde o ``esperado`` estrutural formula
    asserto verificável na execução. Caso contrário, None + motivo."""
    cat = registro["categoria"]
    obs = registro["observado"]
    exp = registro["esperado"]
    if cat == "ciclo-de-dependencias":
        ok = (
            obs["status"] == "ERRO_TIPADO"
            and obs.get("error_code") == "SCHEMA_INVALID"
            and "cíclica" in obs.get("error_message", "")
        )
        return {"concorda": ok, "detalhe": "rejeição tipada com diagnóstico de ciclo"}
    if cat == "prazo-meio-slot":
        alvo = exp.get("fim_maximo_min")
        ok = obs["status"] in STATUS_OK and obs["makespan_abs_min"] == alvo
        return {
            "concorda": ok,
            "detalhe": f"fim máximo observado {obs['makespan_abs_min']} × {alvo}",
        }
    if cat == "duracao-nao-multipla-de-slot":
        alvo = exp.get("reserva_min")
        ok = obs["status"] in STATUS_OK and obs["reserved_minutes"] == alvo
        return {
            "concorda": ok,
            "detalhe": f"reserva observada {obs['reserved_minutes']} × {alvo}",
        }
    if cat == "prazo-na-borda-demanda-exata":
        ok = obs["status"] in STATUS_OK and obs["n_unmet"] == 0
        return {"concorda": ok, "detalhe": "único cronograma possível alocado"}
    if cat == "incumbent-unknown":
        return {
            "concorda": None,
            "detalhe": (
                "mecanismo incumbent-UNKNOWN é protocolo de saída do solver; "
                "superfície do SUT não o aceita como entrada — registrado "
                "como ausência parcial do caso (ver sonda de orçamento)"
            ),
        }
    if cat == "zona-dst":
        return {
            "concorda": None,
            "detalhe": (
                "viabilidade observada com zona null; mecanismo de transição "
                "DST não exercitado (timezone pendente, plano 04)"
            ),
        }
    return {"concorda": None, "detalhe": "sem asserto executável no esperado"}


# -- Agregação -----------------------------------------------------------------


def resume_pequenas(registros: list[dict]) -> dict:
    """Taxas APENAS sobre casos efetivamente executados."""
    executados = [r for r in registros if "concordancia" in r]
    por_familia: dict[str, dict] = {}
    for r in executados:
        familia = r["familia"]
        alvo = por_familia.setdefault(
            familia, {"executados": 0, "concordantes": 0, "divergentes": 0}
        )
        alvo["executados"] += 1
        if r["concordancia"]["concorda"]:
            alvo["concordantes"] += 1
        else:
            alvo["divergentes"] += 1
    total = sum(v["executados"] for v in por_familia.values())
    concordantes = sum(v["concordantes"] for v in por_familia.values())
    return {
        "executados": total,
        "concordantes": concordantes,
        "divergentes": total - concordantes,
        "taxa_concordancia": (
            round(concordantes / total, 4) if total else None
        ),
        "por_familia": por_familia,
    }


# -- Programa ------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bateria_agenda",
        description=(
            "Bateria determinística de agenda contra o solver CP-SAT real "
            "do SUT (plano 13, task 001)."
        ),
    )
    parser.add_argument(
        "--datasets-dir", default="eval/datasets/agenda"
    )
    parser.add_argument(
        "--evidence-dir",
        default=str(Path(__file__).resolve().parent / "evidencias-fase4"),
    )
    parser.add_argument(
        "--slot-minutes",
        type=int,
        default=30,
        help=(
            "grade do solver em minutos (default 30 = grade do conjunto; o "
            "default de ensaio do SUT é 15 — escolha registrada, não medida)"
        ),
    )
    parser.add_argument(
        "--budget-s",
        type=float,
        default=10.0,
        help="orçamento do solver por caso (default de ensaio do SUT: 10 s)",
    )
    parser.add_argument(
        "--limit", type=int, default=None, help="executa só as N primeiras pequenas (fumo)"
    )
    parser.add_argument(
        "--only-bordas", action="store_true", help="executa somente as 6 bordas"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    from eduagent.services.scheduling import SolverSettings

    args = build_parser().parse_args(argv)
    datasets_dir = Path(args.datasets_dir)
    evidence_dir = Path(args.evidence_dir)
    evidence_dir.mkdir(parents=True, exist_ok=True)

    manifesto, pequenas, bordas = load_datasets(datasets_dir)
    settings = SolverSettings(
        solver_budget_s=args.budget_s,
        slot_minutes=args.slot_minutes,
        horizon_days=7,
        seed=0,
        num_workers=1,
    )
    print(
        f"[bateria] conjunto={manifesto['conjunto']} "
        f"pequenas={len(pequenas)} bordas={len(bordas)} "
        f"slot={args.slot_minutes}min budget={args.budget_s}s "
        f"horizonte={HORIZON_START.isoformat()} (âncora fixa)"
    )

    if args.limit is not None:
        pequenas = pequenas[: args.limit]
    if not args.only_bordas:
        registros_emulado = []
        for i, case in enumerate(pequenas, 1):
            r = run_case(case, "emulado", settings, args.slot_minutes)
            r["concordancia"] = concordancia_pequena(r)
            registros_emulado.append(r)
            if i % 20 == 0 or i == len(pequenas):
                print(f"[bateria] emulado {i}/{len(pequenas)}")
        resumo_emulado = resume_pequenas(registros_emulado)
        print(
            f"[bateria] emulado: {resumo_emulado['concordantes']}/"
            f"{resumo_emulado['executados']} concordantes "
            f"(taxa {resumo_emulado['taxa_concordancia']})"
        )

        registros_contiguo = []
        for case in pequenas:
            r = run_case(case, "contiguo", settings, args.slot_minutes)
            # modo secundário: observação sem regra de concordância do oráculo
            r["concordancia"] = {
                "concorda": None,
                "detalhe": (
                    "observação secundária: mapeamento atividade→demanda "
                    "única (bloco contíguo); divergências frente ao oráculo "
                    "preemptivo são resultado, não defeito"
                ),
            }
            registros_contiguo.append(r)
        resumo_contiguo = {
            "executados": len(registros_contiguo),
            "por_status": _contagem_status(registros_contiguo),
        }
        print(f"[bateria] contiguo: {resumo_contiguo['por_status']}")
    else:
        registros_emulado = []
        resumo_emulado = {"executados": 0}
        registros_contiguo = []
        resumo_contiguo = {"executados": 0, "por_status": {}}

    registros_bordas = run_bordas(bordas, settings, args.slot_minutes)
    for r in registros_bordas:
        obs = r["observado"]
        linha = (
            f"[borda] {r['id']} [{r['categoria']}] → {obs['status']}"
            if obs["status"] != "ERRO_TIPADO"
            else f"[borda] {r['id']} [{r['categoria']}] → ERRO_TIPADO "
            f"({obs.get('error_code')})"
        )
        print(linha)

    ambiente = {
        "python": sys.version.split()[0],
        "plataforma": platform.platform(),
        "slot_minutes": args.slot_minutes,
        "solver_budget_s": args.budget_s,
        "horizon_days": 7,
        "seed": 0,
        "num_workers": 1,
        "horizonte_ancora": HORIZON_START.isoformat(),
        "harness": HARNESS_VERSION,
        "modelo_no_laco": False,
        "modelo_nota": (
            "bateria determinística: o solver CP-SAT não consome LLM; o "
            "modelo Bonsai 2 do manifest.json não é condição desta execução"
        ),
    }
    saida = {
        "estatuto": (
            "evidência executável de concordância oráculo×solver; metas e "
            "thresholds permanecem propostos; nenhum resultado de qualidade "
            "pedagógica é alegado"
        ),
        "manifesto_conjunto": str(datasets_dir / "manifesto.json"),
        "hashes_conferidos": True,
        "ambiente": ambiente,
        "mapeamento": {
            "emulado": "atividade → chunks unitários de 30 min (isomórfico ao oráculo EDF)",
            "contiguo": "atividade → demanda única (bloco contíguo do SUT, §9)",
            "bordas": "execução individual no modo contiguo",
        },
        "pequenas": {
            "emulado": {"resumo": resumo_emulado, "casos": registros_emulado},
            "contiguo": {"resumo": resumo_contiguo, "casos": registros_contiguo},
        },
        "bordas": registros_bordas,
    }
    destino = evidence_dir / "resultados-bateria-agenda.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, indent=1), "utf-8")
    print(f"[bateria] evidência bruta: {destino}")
    return 0


def _contagem_status(registros: list[dict]) -> dict:
    contagem: dict[str, int] = {}
    for r in registros:
        status = r["observado"]["status"]
        contagem[status] = contagem.get(status, 0) + 1
    return contagem


if __name__ == "__main__":
    raise SystemExit(main())
