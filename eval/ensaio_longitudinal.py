"""Ensaio longitudinal offline do EduAgent-OS v0.1 (task 017; mapa §13.8/§13.10).

Protocolo mecânico de rota completa em dados de teste locais: ingestão →
pergunta/prática com pausas e retomadas → avaliação → replanejamento →
exportação ICS → crash/recuperação — cada passo é uma invocação separada
(pausa/retomada do próprio protocolo, dentro do limite de 10 min por
execução local). Nada aqui é resultado medido de qualidade: é evidência
executável de aceite funcional (mapa §13.235).

Uso (cada passo grava JSON de evidência em --evidence-dir):

    python eval/ensaio_longitudinal.py setup   --data-root DIR ...
    python eval/ensaio_longitudinal.py doctor  --data-root DIR --model-url URL
    python eval/ensaio_longitudinal.py ingest  --data-root DIR --file PDF ...
    python eval/ensaio_longitudinal.py ask     --data-root DIR --message "..."
    python eval/ensaio_longitudinal.py practice --data-root DIR ...
    python eval/ensaio_longitudinal.py hint    --data-root DIR ...
    python eval/ensaio_longitudinal.py submit  --data-root DIR --answer "..."
    python eval/ensaio_longitudinal.py submit-known --data-root DIR ...
    python eval/ensaio_longitudinal.py plan    --data-root DIR
    python eval/ensaio_longitudinal.py resume  --data-root DIR --data '{"confirmed":true}'
    python eval/ensaio_longitudinal.py approve --data-root DIR
    python eval/ensaio_longitudinal.py export  --data-root DIR
    python eval/ensaio_longitudinal.py cancel  --data-root DIR
    python eval/ensaio_longitudinal.py backup  --data-root DIR
    python eval/ensaio_longitudinal.py restore --data-root DIR --to DIR
    python eval/ensaio_longitudinal.py crash   --data-root DIR
    python eval/ensaio_longitudinal.py state   --data-root DIR

Componentes reais (não dobras de teste): extrator Docling (fiação default do
runtime), embedder BGE-M3 (--embedder-dir) e modelo Bonsai 2 via runtime
loopback pinado (--model-url), com capacidade json_schema lida do manifesto
congelado (--manifest). O "student" mecânico usa o gabarito do domínio
somente em ``submit-known`` (privilégio de harness registrado no relatório).
"""

from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
import time
import uuid as _uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eduagent.cli import run as run_cli
from eduagent.contracts import EduAgentError
from eduagent.services.model_adapter import ModelAdapter
from eduagent.services.retrieval import BgeM3Embedder
from eduagent.runtime import RuntimeContext

UTC = timezone.utc
DIAGNOSTIC = "eval/ensaio_longitudinal.py"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ensaio_longitudinal",
        description="Ensaio longitudinal offline (task 017 / Fase 4).",
    )
    parser.add_argument(
        "--data-root", "--root", dest="data_root", default="/tmp/opencode/017/ensaio"
    )
    parser.add_argument("--model-url", default=None)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--embedder-dir", default=None)
    parser.add_argument(
        "--manifest", default=None, help="manifesto congelado (default: manifest.json)"
    )
    parser.add_argument(
        "--evidence-dir", default="/tmp/opencode/017/evidencias"
    )
    parser.add_argument("--step", required=True)
    parser.add_argument("--file", default=None, help="PDF para ingest")
    parser.add_argument("--message", default=None)
    parser.add_argument("--answer", default=None)
    parser.add_argument("--session", default=None)
    parser.add_argument("--course", default=None)
    parser.add_argument("--topic", action="append", default=[])
    parser.add_argument("--data", default=None, help="JSON de retomada")
    parser.add_argument("--to", default=None, help="diretório do restore")
    parser.add_argument("--config", default=None, help="config YAML do ensaio")
    parser.add_argument(
        "--crash-delay-s",
        type=float,
        default=25.0,
        help="atraso antes do SIGKILL no passo crash (s)",
    )
    parser.add_argument(
        "--summary-out",
        default=None,
        help="caminho opcional para JSON consolidado do ensaio (--step all)",
    )
    return parser


def _manifest_capabilities(manifest_path: Path) -> dict[str, Any] | None:
    if not manifest_path.exists():
        return None
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def open_runtime(args: argparse.Namespace) -> RuntimeContext:
    manifest = _manifest_capabilities(
        Path(args.manifest) if args.manifest else Path("manifest.json")
    )
    backend = None
    if args.model_url:
        from eduagent.services.model_adapter import RuntimeCapabilities

        if manifest is None:
            capabilities = RuntimeCapabilities(
                json_schema=False,
                json_schema_evidence="sem manifesto (capacidade não presumida)",
            )
        else:
            capabilities = RuntimeCapabilities(
                json_schema=bool(
                    (manifest.get("capacidades") or {})
                    .get("json_schema", {})
                    .get("suportada")
                ),
                json_schema_evidence=(
                    "manifesto congelado; verificação registrada no gate G5 "
                    "da task 002 (ensaio 017)"
                ),
            )
        backend = ModelAdapter(
            base_url=args.model_url,
            model_id=args.model_id or "bonsai2-ptq1-0",
            capabilities=capabilities,
        )
    embedder = BgeM3Embedder(args.embedder_dir) if args.embedder_dir else None
    return RuntimeContext.open(
        args.data_root,
        config_path=args.config,
        backend=backend,
        embedder=embedder,
    )


def _record(args: argparse.Namespace, step: str, payload: dict[str, Any]) -> None:
    evidence_dir = Path(args.evidence_dir)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).isoformat()
    out = {"step": step, "recorded_at": stamp, **payload}
    target = evidence_dir / f"{step}.json"
    target.write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    print(json.dumps(out, ensure_ascii=False, default=str))


def _elapsed(start: float) -> float:
    return round(time.monotonic() - start, 2)


def step_setup(args: argparse.Namespace) -> int:
    """Fixture mecânica do ensaio: usuário/disciplina/tópico no domínio."""
    start = time.monotonic()
    runtime = open_runtime(args)
    try:
        user_id = str(_uuid.uuid5(_uuid.NAMESPACE_URL, "ensaio017:user"))
        course_id = str(_uuid.uuid5(_uuid.NAMESPACE_URL, "ensaio017:course"))
        topic_id = str(_uuid.uuid5(_uuid.NAMESPACE_URL, "ensaio017:topic"))
        runtime.store.ensure_user(user_id)
        runtime.store.execute_write(
            user_id,
            [
                (
                    "INSERT OR IGNORE INTO courses(id, user_id, title) VALUES (?,?,?)",
                    (course_id, user_id, "MO810"),
                ),
                (
                    "INSERT OR IGNORE INTO topics(id, course_id, title) VALUES (?,?,?)",
                    (topic_id, course_id, "Commit idempotente e recibos"),
                ),
            ],
            bump_domain_revision=False,
        )
        _record(
            args,
            "setup",
            {
                "user_id": user_id,
                "course_id": course_id,
                "topic_id": topic_id,
                "elapsed_s": _elapsed(start),
                "note": "fixture mecânica do ensaio (registrada no relatório)",
            },
        )
    finally:
        runtime.close()
    return 0


def step_cli(args: argparse.Namespace, name: str, extra: list[str]) -> int:
    """Passo executado pela própria CLI (superfície real do MVP)."""
    import io as _io

    start = time.monotonic()
    argv = [
        "--data-root", args.data_root,
        "--user", _fixed_ids()["user"],
    ]
    if args.model_url:
        argv += ["--model-url", args.model_url]
    if args.embedder_dir:
        argv += ["--embedder-dir", args.embedder_dir]
    if args.manifest:
        argv += ["--manifest", args.manifest]
    if args.config:
        argv += ["--config", args.config]
    argv += [name] + extra
    buffer = _io.StringIO()
    code = run_cli(argv, stdout=buffer)
    stdout_text = buffer.getvalue()
    try:
        cli_payload = json.loads(stdout_text)
    except json.JSONDecodeError:
        cli_payload = {"stdout": stdout_text}
    _record(
        args,
        name,
        {"exit_code": code, "elapsed_s": _elapsed(start), "cli": cli_payload},
    )
    print(f"exit={code} elapsed={_elapsed(start)}s")
    return code


def _fixed_ids() -> dict[str, str]:
    return {
        "user": str(_uuid.uuid5(_uuid.NAMESPACE_URL, "ensaio017:user")),
        "course": str(_uuid.uuid5(_uuid.NAMESPACE_URL, "ensaio017:course")),
        "topic": str(_uuid.uuid5(_uuid.NAMESPACE_URL, "ensaio017:topic")),
    }


def step_ingest(args: argparse.Namespace) -> int:
    """Ingestão real (Docling) + confirmação do gate (§6.3) + indexação
    densa real (BGE-M3) + ativação após indexação completa (§6.1)."""
    start = time.monotonic()
    pdf_path = _ensure_sample_pdf(args)
    code = step_cli(
        args, "ingest",
        ["--file", pdf_path, "--course", _fixed_ids()["course"],
         "--session", _session(args)],
    )
    if code != 0:
        return code
    evidence = Path(args.evidence_dir) / "ingest.json"
    payload = json.loads(evidence.read_text(encoding="utf-8"))
    cli_payload = payload.get("cli") or {}
    if str(cli_payload.get("status")) == "waiting_student" or cli_payload.get(
        "waiting_for"
    ):
        # Gate de confirmação (§6.3): fatos ambíguos/prazos só-de-dia ficam
        # candidatos até confirmação — pausa/retomada do próprio protocolo.
        code = step_cli(
            args, "resume",
            ["--session", _session(args), "--data", '{"confirmed": true}'],
        )
        if code != 0:
            return code
    ids = _fixed_ids()
    runtime = open_runtime(args)
    try:
        rows = runtime.store.fetch_user_rows(
            "SELECT id, active_version FROM documents WHERE user_id = ?",
            (ids["user"],),
        )
        doc_id = str(rows[-1]["id"])
        pending = runtime.store.fetch_user_rows(
            "SELECT id, status FROM doc_versions WHERE doc_id = ? ORDER BY rowid DESC LIMIT 1",
            (doc_id,),
        )
        version_id = str(pending[0]["id"])
        if args.embedder_dir:
            # Índice denso real (BGE-M3) SEMPRE publicado antes da ativação
            # (§6.1: nova versão só ativa após indexação completa); a
            # publicação é atômica e reconstrói o índice da versão (007).
            from eduagent.services.retrieval import RetrievalService

            retrieval = RetrievalService(runtime.store, runtime.data_root)
            retrieval.index_version(
                ids["user"], doc_id, version_id,
                embedder=BgeM3Embedder(args.embedder_dir),
            )
        # Ativação só após indexação completa (§6.1); idempotente.
        runtime.graph._ingestion.activate_version(  # noqa: SLF001 — fronteira do ensaio (harness)
            ids["user"], doc_id, version_id
        )
        active = runtime.store.fetch_user_rows(
            "SELECT active_version FROM documents WHERE id = ?", (doc_id,)
        )
        _record(
            args,
            "ingest_index",
            {
                "doc_id": doc_id,
                "version_id": version_id,
                "active_version": str(active[0]["active_version"]) if active else None,
                "elapsed_s": _elapsed(start),
                "note": "índice denso publicado (BGE-M3 real) e versão ativada após indexação completa (§6.1)",
            },
        )
    finally:
        runtime.close()
    return 0


def step_state(args: argparse.Namespace) -> int:
    """Estado do domínio (inspeção autoritativa do harness, §12)."""
    ids = _fixed_ids()
    runtime = open_runtime(args)
    try:
        user = ids["user"]
        counts = {}
        user_columns = {"assessments": "attempt_user_id"}
        for table in (
            "documents", "doc_versions", "facts",
            "items", "attempts", "assessments", "demands", "plans",
            "confirmations", "logical_blocks", "operations",
        ):
            column = user_columns.get(table, "user_id")
            rows = runtime.store.fetch_user_rows(
                f"SELECT COUNT(*) AS n FROM {table} WHERE {column} = ?",
                (user,),
            )
            counts[table] = int(rows[0]["n"]) if rows else 0
        for table in ("blocks", "chunks", "events"):
            rows = runtime.store.fetch_user_rows(
                f"SELECT COUNT(*) AS n FROM {table} WHERE user_id = ?", (user,)
            )
            counts[table] = int(rows[0]["n"]) if rows else 0
        pending = runtime.store.fetch_user_rows(
            "SELECT id, status FROM demands "
            "WHERE user_id = ? AND status = 'pending'",
            (user,),
        )
        _record(
            args,
            "state",
            {
                "counts": counts,
                "pending_demands": [str(r["id"]) for r in pending],
                "domain_revision": runtime.store.domain_revision(user),
                "elapsed_s": 0.0,
            },
        )
    finally:
        runtime.close()
    return 0


def step_crash(args: argparse.Namespace) -> int:
    """Crash/recuperação: processo do SUT morto com SIGKILL no meio de um
    turno; reabertura e retomada provam checkpoint + domínio autoritativo."""
    start = time.monotonic()
    marker = Path(args.data_root) / "ensaio-crash.marker"
    if marker.exists():
        marker.unlink()
    child = subprocess.Popen(
        [
            sys.executable, __file__,
            "--data-root", args.data_root,
            "--model-url", args.model_url or "",
            "--embedder-dir", args.embedder_dir or "",
            "--manifest", args.manifest or "manifest.json",
            "--evidence-dir", args.evidence_dir,
            "--step", "crash-child",
            "--message", "Resuma o que acontece em um retry com o mesmo operation_id.",
            "--session", "crash-session-017",
            "--course", _fixed_ids()["course"],
            "--topic", _fixed_ids()["topic"],
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # Espera o filho registrar o início do turno e mata no meio do voo.
    deadline = time.monotonic() + 120
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    delay = max(0.05, float(getattr(args, "crash_delay_s", 25.0)))
    time.sleep(delay)
    killed_in_flight = child.poll() is None
    if killed_in_flight:
        child.send_signal(signal.SIGKILL)
    child.wait(timeout=30)
    runtime = open_runtime(args)
    try:
        integrity = runtime.store.fetch_user_rows(
            "PRAGMA integrity_check", ()
        )[0]["integrity_check"]
        crash_session = str(_uuid.uuid5(
            _uuid.NAMESPACE_URL, "ensaio017:sessao:crash-session-017"
        ))
        sessions = runtime.store.fetch_user_rows(
            "SELECT DISTINCT session_id FROM events WHERE user_id = ?",
            (_fixed_ids()["user"],),
        )
        evidence = {
            "child_killed": "SIGKILL durante turno em voo"
            if killed_in_flight
            else "filho encerrou antes do SIGKILL",
            "killed_in_flight": killed_in_flight,
            "crash_delay_s": delay,
            "domain_integrity_after_crash": str(integrity),
            "sessions_in_domain": sorted(str(r["session_id"]) for r in sessions),
            "crash_session": crash_session,
            "recovery": "reabertura e novo turno na MESMA sessão (passo ask-crash-recovery)",
            "elapsed_s": _elapsed(start),
        }
        _record(args, "crash", evidence)
    finally:
        runtime.close()
    return 0


def step_crash_child(args: argparse.Namespace) -> int:
    """Processo vítima: marca início do turno e roda ask (morre no meio)."""
    marker = Path(args.data_root) / "ensaio-crash.marker"
    marker.write_text("turn-started", encoding="utf-8")
    return step_cli(args, "ask", [
        args.message or "resumo",
        "--course", _fixed_ids()["course"],
        "--session", _session(args),
    ])


def step_backup(args: argparse.Namespace) -> int:
    start = time.monotonic()
    code = step_cli(args, "backup", [])
    if code == 0:
        _record(args, "backup_done", {"elapsed_s": _elapsed(start)})
    return code


def step_restore(args: argparse.Namespace) -> int:
    start = time.monotonic()
    runtime = open_runtime(args)
    try:
        from eduagent.services.backup import BackupCatalog

        catalog = BackupCatalog(Path(args.data_root).parent / "backups")
        entries = catalog.entries()
        active = [e for e in entries if e.get("status") == "active"]
        latest = active[-1] if active else None
    finally:
        runtime.close()
    if latest is None:
        _record(args, "restore", {"status": "sem backup no catálogo"})
        return 3
    code = step_cli(args, "restore", ["--from", str(latest["directory"]), "--to", args.to or ""])
    if code == 0:
        _record(args, "restore_done", {"elapsed_s": _elapsed(start), "from": str(latest["directory"])})
    return code


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    steps = {
        "setup": step_setup,
        "doctor": lambda a: step_cli(a, "doctor", []),
        "ingest": step_ingest,
        "ask": lambda a: step_cli(a, "ask", [
            a.message or "",
            "--course", _fixed_ids()["course"],
            "--session", _session(a),
        ]),
        "practice": lambda a: step_cli(a, "practice", [
            a.message or "quero praticar",
            "--course", _fixed_ids()["course"],
            "--topic", *_fixed_topic(a),
            "--session", _session(a),
        ]),
        "hint": lambda a: step_cli(a, "practice", [
            a.message or "quero uma pista",
            "--course", _fixed_ids()["course"],
            "--topic", *_fixed_topic(a),
            "--session", _session(a),
        ]),
        "submit": lambda a: step_cli(a, "submit", [
            a.answer or "",
            "--session", _session(a),
        ]),
        "submit-known": step_submit_known,
        "plan": lambda a: step_cli(a, "plan", ["--session", _session(a)]),
        "resume": lambda a: step_cli(a, "resume", [
            "--session", _session(a),
            "--data", a.data or "{}",
        ]),
        "approve": lambda a: step_cli(a, "approve", ["--session", _session(a)]),
        "export": lambda a: step_cli(a, "export", ["--session", _session(a)]),
        "cancel": lambda a: step_cli(a, "cancel", ["--session", _session(a)]),
        "trace": lambda a: step_cli(a, "trace", ["--last"]),
        "backup": step_backup,
        "restore": step_restore,
        "crash": step_crash,
        "crash-child": step_crash_child,
        "state": step_state,
        "all": step_all,
    }
    handler = steps.get(args.step)
    if handler is None:
        print(f"passo desconhecido: {args.step}", file=sys.stderr)
        return 4
    try:
        return int(handler(args))
    except EduAgentError as exc:
        _record(args, args.step, {"failed": exc.to_dict()})
        return 4


def _session(args: argparse.Namespace) -> str:
    """Sessões são UUIDs (contrato GraphState, mapa §4): o nome pedido pelo
    protocolo é derivado deterministicamente para um UUID de sessão."""
    return str(
        _uuid.uuid5(
            _uuid.NAMESPACE_URL,
            f"ensaio017:sessao:{args.session or 'main'}",
        )
    )


def _fixed_topic(args: argparse.Namespace) -> list[str]:
    return args.topic or [_fixed_ids()["topic"]]


def step_submit_known(args: argparse.Namespace) -> int:
    """Submissão com o gabarito lido do domínio (privilégio de harness,
    registrado no relatório): prova o caminho CORRETO da avaliação."""
    start = time.monotonic()
    ids = _fixed_ids()
    runtime = open_runtime(args)
    try:
        ev = runtime.store.fetch_user_rows(
            "SELECT payload_json FROM events WHERE user_id = ? AND kind = 'item_published' "
            "ORDER BY occurred_at DESC LIMIT 1",
            (ids["user"],),
        )
        if not ev:
            _record(args, "submit-known", {"status": "sem item publicado"})
            return 3
        payload = json.loads(ev[0]["payload_json"])
        expected = str(payload.get("expected_answer", ""))
    finally:
        runtime.close()
    code = step_cli(args, "submit", [expected, "--session", _session(args)])
    if code == 0:
        _record(args, "submit-known_done", {"elapsed_s": _elapsed(start), "gabarito": "lido do domínio (harness)"})
    return code


def _pdf_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    )


def _build_sample_academic_pdf(target: Path) -> Path:
    """Gera PDF acadêmico mínimo multi-página para ensaio sem arquivo externo."""
    target.parent.mkdir(parents=True, exist_ok=True)
    pages_lines = [
        [
            "MO810 - Sistemas Multiagente com LLMs (Nota Tecnica)",
            "Tema: Commit idempotente e recibos em SQLite WAL",
            "Regra 1: Toda mutacao persistente exige operation_id unico gravado na",
            "mesma transacao SQLite antes de retornar o recibo ao chamador.",
            "Regra 2: Em caso de retry com o mesmo operation_id, o servico localiza",
            "o recibo e devolve o mesmo identificador de commit sem duplicar efeitos.",
            "Regra 3: A recuperacao hibrida combina BM25 com embeddings BGE-M3",
            "usando Reciprocal Rank Fusion (RRF) com k=60 e bloco evidence rotulado.",
        ],
        [
            "MO810 - Cronograma e Avaliacao da Disciplina",
            "Entrega do Trabalho Pratico de MO810 sobre Commit Idempotente: 2026-12-10",
            "Duracao estimada de preparacao: 120 minutos.",
            "Revisao para avaliacao P1: dia 14 (confirmacao manual pendente).",
            "Estado | Transacao | Efeito apos retry",
            "pending | aberta | bloqueado sem recibo",
            "committed | encerrada | replay devolve recibo original",
        ],
    ]
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 5 0 R /Resources << /Font << /F1 7 0 R >> >> >>"
        ),
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 6 0 R /Resources << /Font << /F1 7 0 R >> >> >>"
        ),
    ]
    for lines in pages_lines:
        ops = ["BT", "/F1 11 Tf", "72 740 Td", "18 TL"]
        for idx, line in enumerate(lines):
            escaped = _pdf_escape(line)
            if idx == 0:
                ops.append(f"({escaped}) Tj")
            else:
                ops.append(f"T* ({escaped}) Tj")
        ops.append("ET")
        stream = "\n".join(ops).encode("latin-1", errors="replace")
        objects.append(
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream"
        )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for idx, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{idx} 0 obj\n".encode("ascii") + body + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode("ascii")
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("ascii")
    target.write_bytes(bytes(out))
    return target


def _ensure_sample_pdf(args: argparse.Namespace) -> str:
    if args.file:
        return str(args.file)
    default_pdf = Path(args.data_root) / "fixture-mo810.pdf"
    if not default_pdf.exists():
        _build_sample_academic_pdf(default_pdf)
    return str(default_pdf)


def _summarize_trace(trace_path: Path) -> dict[str, Any]:
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    counts = data.get("counts") or {}
    llm_events = list(data.get("llm") or [])
    spans = list(data.get("spans") or [])
    spans_by_kind: dict[str, dict[str, Any]] = {}
    for sp in spans:
        kind = str(sp.get("kind") or "unknown")
        bucket = spans_by_kind.setdefault(kind, {"count": 0, "active_s": 0.0})
        bucket["count"] += 1
        active = sp.get("active_s")
        if isinstance(active, (int, float)):
            bucket["active_s"] = round(bucket["active_s"] + float(active), 4)
    in_tok = counts.get("input_tokens", {}).get("value")
    out_tok = counts.get("output_tokens", {}).get("value")
    reas_tok = counts.get("reasoning_tokens", {}).get("value")
    llm_active_s = round(
        sum(
            float(ev["active_s"])
            for ev in llm_events
            if isinstance(ev.get("active_s"), (int, float))
        ),
        4,
    )
    return {
        "trace_id": data.get("trace_id"),
        "status": data.get("status"),
        "intent": data.get("intent"),
        "timing_total_s": (data.get("timing") or {}).get("total_s"),
        "llm_calls": len(llm_events),
        "llm_active_s": llm_active_s,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "reasoning_tokens": reas_tok,
        "spans_by_kind": spans_by_kind,
        "error_codes": [
            str(err.get("code"))
            for err in (data.get("errors") or [])
            if isinstance(err, dict) and err.get("code")
        ],
    }


def _clone_args(
    args: argparse.Namespace, **overrides: Any
) -> argparse.Namespace:
    data = vars(args).copy()
    data.update(overrides)
    return argparse.Namespace(**data)


def step_all(args: argparse.Namespace) -> int:
    """Executa a bateria longitudinal completa de 16 passos e grava resumo
    sanitizado com telemetria LLM e estado final do domínio."""
    overall_start = time.monotonic()
    pdf_path = _ensure_sample_pdf(args)
    base_evidence_dir = Path(args.evidence_dir)
    base_evidence_dir.mkdir(parents=True, exist_ok=True)
    restore_target = Path(args.data_root).parent / "ensaio-restored"

    setup_code = step_setup(args)
    if setup_code != 0:
        return setup_code

    runtime = open_runtime(args)
    telemetry_dir = Path(runtime.telemetry_dir)
    runtime.close()
    seen_traces: set[str] = (
        {p.name for p in telemetry_dir.glob("*.json")}
        if telemetry_dir.exists()
        else set()
    )

    def _collect_new_traces() -> list[dict[str, Any]]:
        if not telemetry_dir.exists():
            return []
        current = sorted(telemetry_dir.glob("*.json"))
        added: list[dict[str, Any]] = []
        for path in current:
            if path.name not in seen_traces:
                seen_traces.add(path.name)
                added.append(_summarize_trace(path))
        return added

    def _run_numbered(
        num: int, name: str, fn: Any, step_args: argparse.Namespace
    ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        t0 = time.monotonic()
        code = int(fn(step_args))
        elapsed = round(time.monotonic() - t0, 3)
        traces = _collect_new_traces()
        ev_file = Path(step_args.evidence_dir) / f"{name.split(':')[0]}.json"
        raw_ev = (
            json.loads(ev_file.read_text(encoding="utf-8"))
            if ev_file.exists()
            else None
        )
        cli_status = (
            (raw_ev or {}).get("cli", {}).get("status")
            if isinstance(raw_ev, dict)
            else None
        )
        in_sum = sum(
            int(t["input_tokens"])
            for t in traces
            if isinstance(t.get("input_tokens"), int)
        )
        out_sum = sum(
            int(t["output_tokens"])
            for t in traces
            if isinstance(t.get("output_tokens"), int)
        )
        llm_sum = sum(int(t.get("llm_calls") or 0) for t in traces)
        record = {
            "passo": num,
            "nome": name,
            "exit_code": code,
            "elapsed_s": elapsed,
            "cli_status": cli_status,
            "traces": traces,
            "llm_calls": llm_sum,
            "input_tokens": in_sum if llm_sum > 0 else None,
            "output_tokens": out_sum if llm_sum > 0 else None,
        }
        return record, raw_ev

    steps_report: list[dict[str, Any]] = []

    rec, _ = _run_numbered(
        1, "doctor", lambda a: step_cli(a, "doctor", []), args
    )
    steps_report.append(rec)

    rec, _ = _run_numbered(
        2, "ingest", step_ingest, _clone_args(args, file=pdf_path, session="s-ingest")
    )
    steps_report.append(rec)

    rec, _ = _run_numbered(
        3,
        "ask",
        lambda a: step_cli(
            a,
            "ask",
            [
                "Por que o commit idempotente evita efeitos duplicados e qual papel tem o operation_id?",
                "--course",
                _fixed_ids()["course"],
                "--session",
                _session(a),
            ],
        ),
        _clone_args(args, session="s-ask"),
    )
    steps_report.append(rec)

    rec, _ = _run_numbered(
        4,
        "practice",
        lambda a: step_cli(
            a,
            "practice",
            [
                "quero praticar commit idempotente",
                "--course",
                _fixed_ids()["course"],
                "--topic",
                *_fixed_topic(a),
                "--session",
                _session(a),
            ],
        ),
        _clone_args(args, session="s-tutor"),
    )
    steps_report.append(rec)

    rec, _ = _run_numbered(
        5,
        "hint",
        lambda a: step_cli(
            a,
            "practice",
            [
                "quero uma pista",
                "--course",
                _fixed_ids()["course"],
                "--topic",
                *_fixed_topic(a),
                "--session",
                _session(a),
            ],
        ),
        _clone_args(args, session="s-tutor"),
    )
    steps_report.append(rec)

    rec, _ = _run_numbered(
        6,
        "submit",
        lambda a: step_cli(
            a,
            "submit",
            [
                "basta tentar de novo sem identificador nem recibo",
                "--session",
                _session(a),
            ],
        ),
        _clone_args(args, session="s-tutor"),
    )
    steps_report.append(rec)

    def _run_submit_known_with_reopen(a: argparse.Namespace) -> int:
        rc = step_submit_known(a)
        if rc != 0:
            p_rc = step_cli(
                a,
                "practice",
                [
                    "novo exercicio sobre commit idempotente",
                    "--course",
                    _fixed_ids()["course"],
                    "--topic",
                    *_fixed_topic(a),
                    "--session",
                    _session(a),
                ],
            )
            if p_rc != 0:
                return p_rc
            rc = step_submit_known(a)
        return rc

    rec, _ = _run_numbered(
        7,
        "submit-known",
        _run_submit_known_with_reopen,
        _clone_args(args, session="s-tutor"),
    )
    steps_report.append(rec)

    plan_args = _clone_args(args, session="s-plan")
    rec, plan_ev = _run_numbered(
        8,
        "plan",
        lambda a: step_cli(a, "plan", ["--session", _session(a)]),
        plan_args,
    )
    steps_report.append(rec)

    def _run_resume_plan(a: argparse.Namespace) -> int:
        raw_text = json.dumps(plan_ev or {}, ensure_ascii=False)
        if "Aprovar o plano" in raw_text:
            _record(
                a,
                "resume",
                {
                    "exit_code": 0,
                    "skipped_confirm_already_at_approval_gate": True,
                    "cli": {"status": "waiting_student", "gate": "plan_approval"},
                },
            )
            return 0
        return step_cli(
            a,
            "resume",
            ["--session", _session(a), "--data", '{"confirmed": true}'],
        )

    rec, _ = _run_numbered(9, "resume", _run_resume_plan, plan_args)
    steps_report.append(rec)

    rec, _ = _run_numbered(
        10,
        "approve",
        lambda a: step_cli(a, "approve", ["--session", _session(a)]),
        plan_args,
    )
    steps_report.append(rec)

    rec, _ = _run_numbered(
        11,
        "export",
        lambda a: step_cli(a, "export", ["--session", _session(a)]),
        plan_args,
    )
    steps_report.append(rec)

    cancel_args = _clone_args(args, session="s-cancel")
    rec, _ = _run_numbered(
        12,
        "cancel",
        lambda a: step_cli(a, "cancel", ["--session", _session(a)]),
        cancel_args,
    )
    steps_report.append(rec)

    rec, _ = _run_numbered(13, "crash", step_crash, args)
    steps_report.append(rec)

    rec, _ = _run_numbered(
        14,
        "ask-crash-recovery",
        lambda a: step_cli(
            a,
            "ask",
            [
                "Resuma o que acontece em um retry com o mesmo operation_id.",
                "--course",
                _fixed_ids()["course"],
                "--session",
                _session(a),
            ],
        ),
        _clone_args(args, session="crash-session-017"),
    )
    steps_report.append(rec)

    def _run_backup_restore(a: argparse.Namespace) -> int:
        b_rc = step_backup(a)
        if b_rc != 0:
            return b_rc
        return step_restore(a)

    rec, _ = _run_numbered(
        15,
        "backup-restore",
        _run_backup_restore,
        _clone_args(args, to=str(restore_target)),
    )
    steps_report.append(rec)

    def _run_state_and_trace(a: argparse.Namespace) -> int:
        s_rc = step_state(a)
        t_rc = step_cli(a, "trace", ["--last"])
        return s_rc if s_rc != 0 else t_rc

    rec, _ = _run_numbered(16, "state-trace", _run_state_and_trace, args)
    steps_report.append(rec)

    state_file = base_evidence_dir / "state.json"
    state_payload = (
        json.loads(state_file.read_text(encoding="utf-8"))
        if state_file.exists()
        else {}
    )
    crash_file = base_evidence_dir / "crash.json"
    crash_payload = (
        json.loads(crash_file.read_text(encoding="utf-8"))
        if crash_file.exists()
        else {}
    )

    total_llm_calls = sum(int(s.get("llm_calls") or 0) for s in steps_report)
    total_input_tokens = sum(
        int(s["input_tokens"])
        for s in steps_report
        if isinstance(s.get("input_tokens"), int)
    )
    total_output_tokens = sum(
        int(s["output_tokens"])
        for s in steps_report
        if isinstance(s.get("output_tokens"), int)
    )
    tutor_llm_calls = sum(
        int(s.get("llm_calls") or 0)
        for s in steps_report
        if s["nome"] in ("ask", "practice", "hint", "submit", "submit-known", "ask-crash-recovery")
    )

    summary = {
        "schema_version": "1.0",
        "recorded_at": datetime.now(UTC).isoformat(),
        "data_root": str(args.data_root),
        "model_url": args.model_url,
        "model_id": args.model_id or "bonsai2-ptq1-0",
        "embedder_dir": args.embedder_dir,
        "total_elapsed_s": round(time.monotonic() - overall_start, 3),
        "num_passos": len(steps_report),
        "passos_ok_exit0": sum(1 for s in steps_report if s["exit_code"] == 0),
        "total_llm_calls": total_llm_calls,
        "tutor_and_ask_llm_calls": tutor_llm_calls,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "domain_state": state_payload,
        "crash_recovery": {
            "killed_in_flight": crash_payload.get("killed_in_flight"),
            "integrity_after_crash": crash_payload.get(
                "domain_integrity_after_crash"
            ),
        },
        "passos": steps_report,
    }
    summary_target = (
        Path(args.summary_out)
        if args.summary_out
        else base_evidence_dir / "ensaio-longitudinal-resumo.json"
    )
    summary_target.parent.mkdir(parents=True, exist_ok=True)
    summary_target.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _record(args, "all_done", {"summary_path": str(summary_target), "total_llm_calls": total_llm_calls, "total_input_tokens": total_input_tokens, "total_output_tokens": total_output_tokens})
    return 0


if __name__ == "__main__":  # pragma: no cover — ponto de entrada do ensaio
    raise SystemExit(main())
