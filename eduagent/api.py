"""API HTTP loopback (127.0.0.1) do EduAgent-OS v0.1 (§12 + Interface Gráfica Local).

Superfície finíssima sobre :class:`EduAgentGraph` e os serviços de domínio.
Nenhuma lógica de negócio vive aqui — os endpoints chamam os mesmos
caminhos da CLI:

- ``POST /turns`` — executa um turno contra ``graph.run_turn``.
- ``POST /turns/{session_id}/resume`` — retoma interrupção de confirmação.
- ``POST /turns/{session_id}/cancel`` — cancela sessão ativa.
- ``GET /artifacts/{id}`` — lê artefato exportado (ex.: ``.ics``) confinado
  a ``data/<user_id>/exports/``.
- ``GET /health`` — verificação rápida de prontidão do processo e gates.
- Endpoints de leitura e staging da Interface Gráfica Local (exigem
  ``X-EduAgent-User``):
  - ``GET /courses`` e ``POST /courses``
  - ``GET /courses/{course_id}/sessions`` e ``GET /sessions/{session_id}``
  - ``GET /operations``
  - ``GET /graph`` — diagrama do grafo multiagente (SVG/DOT/Mermaid) e
    disparos do último turno (traces de ``data/telemetry``)
  - ``GET /calendar``
  - ``GET /progress``
  - ``GET /library`` e ``POST /library/upload``
  - ``GET /review/flashcards``
  - ``GET /search?q=...``
- Entrega estática da SPA local em ``GET /`` e ``GET /ui/*`` a partir de
  ``ui/dist/``.

Todas as rotas de usuário exigem o cabeçalho ``X-EduAgent-User`` com UUID
canônico e validam que o usuário existe no ``DomainStore`` (§5). O servidor
recusa bind fora de ``127.0.0.1`` / ``localhost``.
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import pathlib
import re
import sqlite3
import sys
import threading
from typing import Any
from urllib.parse import parse_qs, urlparse
import uuid
import webbrowser

from eduagent.config import resolve_timezone, validate_iana_timezone
from eduagent.contracts import EduAgentError, ErrorCode, TypedError
from eduagent.graph import TurnResult, _plus_one_hour
from eduagent.graph_view import build_view
from eduagent.policy import resolve_owned_path
from eduagent.runtime import RuntimeContext

DIAGNOSTIC = "eduagent/api.py"

#: Porta default da API loopback (escolha de ensaio local; o 8079 é do
#: runtime do modelo, mapa §3.1).
DEFAULT_PORT = 8094

#: Sessão estável da Conversa Geral (porta principal entre matérias): os
#: cards de confirmação de provas (§6.3) aparecem aqui, não no thread da
#: matéria. Mesmo UUID canônico usado pela UI.
GERAL_SESSION_ID = "00000000-0000-0000-0000-000000000099"

LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
AUTH_HEADER = "X-EduAgent-User"
USER_HEADER = AUTH_HEADER
COOKIE_USER_KEY = "eduagent_user"
MAX_BODY_BYTES = 64 * 1024 * 1024  # 64 MiB teto HTTP para acomodar envelope de upload de 50 MiB
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # §6.1: limite normativo de 50 MiB por documento

#: Mapa de erro tipado §4 → status HTTP do loopback.
HTTP_STATUS_BY_ERROR: dict[ErrorCode, int] = {
    ErrorCode.SCHEMA_INVALID: 400,
    ErrorCode.AMBIGUOUS_INPUT: 400,
    ErrorCode.SOURCE_UNRESOLVED: 404,
    ErrorCode.VERSION_CONFLICT: 409,
    ErrorCode.RESOURCE_LIMIT: 429,
    ErrorCode.TIMEOUT: 504,
    ErrorCode.TOOL_DENIED: 403,
    ErrorCode.MODEL_NOT_ADMITTED: 503,
    ErrorCode.NO_EVIDENCE: 422,
    ErrorCode.UNKNOWN_EFFECT: 500,
    ErrorCode.INTERNAL_FAILURE: 500,
    ErrorCode.CANCELLED: 200,
}

_SAFE_ARTIFACT_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_SAFE_FILENAME = re.compile(r"^[A-Za-z0-9._ -]{1,180}$")
_EVENT_REF_RE = re.compile(
    r"^event:([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})@\d+$"
)

_UI_DIST_DIR = pathlib.Path(__file__).resolve().parent.parent / "ui" / "dist"
_STATIC_MIMES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


def _json_safe(value: Any) -> Any:
    if isinstance(value, TypedError):
        return value.model_dump(mode="json")
    if isinstance(value, EduAgentError):
        return value.to_dict()
    if isinstance(value, (bytes, bytearray)):
        return {"bytes_len": len(value)}
    if isinstance(value, pathlib.Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


def _serialize_turn(result: TurnResult, session_id: str | None = None) -> dict[str, Any]:
    sid = str(session_id or result.state.session_id)
    intent_val = (
        result.state.intent.value
        if hasattr(result.state.intent, "value")
        else str(result.state.intent)
    )
    payload: dict[str, Any] = {
        "status": result.status,
        "session_id": sid,
        "turn_id": str(result.state.turn_id),
        "trace_id": str(result.state.trace_id),
        "intent": intent_val,
        "output": _json_safe(result.output),
        "errors": [
            e.model_dump(mode="json") if hasattr(e, "model_dump") else _json_safe(e)
            for e in (result.state.errors or [])
        ],
        "interrupted": (
            _json_safe(result.interrupt_payload) if result.waiting_interrupt else None
        ),
    }
    if result.waiting_interrupt:
        payload["waiting_for"] = "user"
        payload["question"] = _json_safe(result.interrupt_payload)
    return payload


def _safe_json_loads(raw: str | None, default: Any = None) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        return default


def _normalize_help_level(raw_val: Any) -> str:
    if raw_val is None:
        return "L0"
    if isinstance(raw_val, int):
        return f"L{max(0, min(3, raw_val))}"
    s = str(raw_val).strip().upper()
    if s in ("L0", "L1", "L2", "L3"):
        return s
    if s.isdigit():
        return f"L{max(0, min(3, int(s)))}"
    return "L0"


def _error_body(
    code: ErrorCode,
    message: str,
    *,
    retryable: bool | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    err_dict = EduAgentError(
        code=code,
        message=message,
        retryable=retryable,
        diagnostic=DIAGNOSTIC,
    ).to_dict()
    if details:
        err_dict["details"] = details
    return {"status": "failed", "error": err_dict}


def _compute_course_priority(
    course_row: sqlite3.Row,
    *,
    topics: list[dict[str, Any]],
    active_docs: list[dict[str, Any]],
    indexed_docs: list[dict[str, Any]],
    plan_blocks: list[dict[str, Any]],
    demands: list[dict[str, Any]],
    attempts_count: int,
    last_event: dict[str, Any] | None,
    topic_states: list[dict[str, Any]],
    ingesting_count: int = 0,
    extra_counts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Calcula a ordenação determinística em 4 faixas (Decisão D3) e o sinal
    'Pronta para estudar' (Decisão D4) sem alterar o DDL SQLite.

    Faixas (menor ``sort_tier`` tem maior prioridade):
    1. ``scheduled_block``: curso possui bloco planejado ativo ou agendado;
    2. ``critical_demand``: curso possui demanda aberta (crítica/alta ou com
       data de vencimento);
    3. ``new_curation``: curso possui versão documental ativa/indexada ainda
       sem tentativas registradas (curadoria recém-concluída);
    4. ``inactivity_days``: demais cursos, ordenados pela menor atividade
       recente e pelo título.
    """
    topic_ids = {t["id"] for t in topics}
    course_id_str = str(course_row["id"])
    course_title_lower = str(course_row["title"]).lower()
    # Datas de prova ainda não confirmadas/rejeitadas nos documentos da
    # matéria — badge "📅 N" no rail (confirmação pelo card da conversa).
    pending_exam_dates = 0
    if extra_counts and extra_counts.get("candidate_dates"):
        for ref in extra_counts["candidate_dates"]:
            if ref.get("course_id") == course_id_str:
                pending_exam_dates += 1

    all_course_demand_ids = {
        d["id"]
        for d in demands
        if d.get("topic_id") in topic_ids
        or (d.get("payload") or {}).get("course_id") == course_id_str
    }
    course_demands = [
        d
        for d in demands
        if d.get("status") not in ("completed", "cancelled", "rejected")
        and d["id"] in all_course_demand_ids
    ]
    course_blocks = [
        b
        for b in plan_blocks
        if b.get("status") in ("planned", "started", "in_progress", "confirmed", "active")
        and (
            b.get("source_demand_id") in all_course_demand_ids
            or course_title_lower in (b.get("summary") or "").lower()
            or course_id_str.lower() in (b.get("summary") or "").lower()
            or course_id_str.lower() in (b.get("uid") or "").lower()
        )
    ]

    active_doc_count = len(active_docs)
    indexed_doc_count = len(indexed_docs)
    ready_to_study = bool(
        active_doc_count > 0
        or indexed_doc_count > 0
        or len(course_demands) > 0
        or len(course_blocks) > 0
    )

    active_block = course_blocks[0] if course_blocks else None
    if active_block is not None:
        sort_tier = 1
        sort_key_secondary = str(active_block.get("planned_start_utc") or "")
        sort_reason_label = "Na agenda de hoje"
        recommended_intent = "/practice"
    elif course_demands:
        sort_tier = 2
        due_dates = [
            str(d.get("due_local_date") or "9999-12-31")
            for d in course_demands
        ]
        sort_key_secondary = min(due_dates)
        sort_reason_label = f"{len(course_demands)} demanda(s) pendente(s)"
        recommended_intent = "/practice" if ready_to_study else "/plan"
    elif (active_doc_count > 0 or indexed_doc_count > 0) and attempts_count == 0:
        sort_tier = 3
        sort_key_secondary = "0000-00-00"
        sort_reason_label = "Novo material indexado p/ praticar"
        recommended_intent = "/practice"
    else:
        sort_tier = 4
        last_ts = str((last_event or {}).get("occurred_at") or "0000-00-00T00:00:00Z")
        sort_key_secondary = last_ts
        sort_reason_label = (
            "Retomar estudo" if ready_to_study else "Aguardando ingestão de material"
        )
        recommended_intent = "/ask" if ready_to_study else "/ingest"

    status_counts = {"insufficient": 0, "mixed": 0, "favorable": 0}
    for ts in topic_states:
        st = (ts.get("payload") or {}).get("status")
        if st in status_counts:
            status_counts[st] += 1

    overall_status = "insufficient"
    if (
        status_counts["favorable"] > 0
        and status_counts["insufficient"] == 0
        and status_counts["mixed"] == 0
    ):
        overall_status = "favorable"
    elif status_counts["favorable"] > 0 or status_counts["mixed"] > 0:
        overall_status = "mixed"

    last_preview = "Nenhuma interação registrada nesta disciplina."
    if last_event:
        ev_payload = last_event.get("payload") or {}
        last_preview = str(
            ev_payload.get("message")
            or ev_payload.get("text")
            or ev_payload.get("summary")
            or f"Evento: {last_event.get('kind')}"
        )[:120]

    return {
        "id": course_row["id"],
        "user_id": course_row["user_id"],
        "title": course_row["title"],
        "aliases": _safe_json_loads(course_row["aliases_json"], []),
        "revision": int(course_row["revision"]),
        "topics": topics,
        "active_doc_count": active_doc_count,
        "indexed_doc_count": indexed_doc_count,
        "ready_to_study": ready_to_study,
        "ingesting_content": ingesting_count > 0,
        "ingesting_doc_count": ingesting_count,
        "sort_tier": sort_tier,
        "sort_key_secondary": sort_key_secondary,
        "sort_reason_label": sort_reason_label,
        "recommended_intent": recommended_intent,
        "pending_demands_count": len(course_demands),
        "active_plan_block": active_block,
        "last_turn_preview": last_preview,
        "last_activity_at": (last_event or {}).get("occurred_at"),
        "domain_status": overall_status,
        "topic_states_summary": status_counts,
        "attempts_count": attempts_count,
        "pending_exam_dates": extra_counts.get("pending_exam_dates", 0),
    }


class LoopbackAPI:
    """Servidor HTTP loopback concorrente (``ThreadingHTTPServer``) para CLI/UI local."""

    def __init__(
        self,
        runtime: RuntimeContext,
        *,
        host: str = "127.0.0.1",
        port: int = DEFAULT_PORT,
        ui_dir: pathlib.Path | None = None,
    ) -> None:
        if host not in LOOPBACK_HOSTS:
            raise EduAgentError(
                ErrorCode.TOOL_DENIED,
                f"LoopbackAPI só aceita bind em loopback; recebido {host!r}",
                diagnostic=DIAGNOSTIC,
            )
        self.runtime = runtime
        self.context = runtime
        self.host = host
        self._host = host
        self.port = port
        self._port = port
        self.ui_dir = (ui_dir or _UI_DIST_DIR).resolve()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def address(self) -> tuple[str, int]:
        if self._httpd is not None:
            addr = self._httpd.server_address
            return str(addr[0]), int(addr[1])
        return self.host, self.port

    @property
    def url(self) -> str:
        bound_host, bound_port = self.address
        return f"http://{bound_host}:{bound_port}"

    def _fetchall(
        self, sql: str, params: tuple[Any, ...] = ()
    ) -> list[sqlite3.Row]:
        return self.runtime.store.fetch_user_rows(sql, params)

    def _fetchone(
        self, sql: str, params: tuple[Any, ...] = ()
    ) -> sqlite3.Row | None:
        rows = self.runtime.store.fetch_user_rows(sql, params)
        return rows[0] if rows else None

    def start(self) -> tuple[str, int]:
        """Inicia o servidor concorrente em thread daemon e devolve ``(host, port)``."""
        if self._httpd is not None:
            return self.address
        api = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "EduAgentLoopback/0.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                # Silencia logs por padrão (evita poluir stdout JSON da CLI).
                return

            def do_OPTIONS(self) -> None:  # noqa: N802
                self.send_response(int(HTTPStatus.NO_CONTENT))
                self.send_header("Access-Control-Allow-Origin", "http://127.0.0.1")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
                self.send_header(
                    "Access-Control-Allow-Headers",
                    f"Content-Type, {USER_HEADER}",
                )
                self.end_headers()

            def do_GET(self) -> None:  # noqa: N802
                api._handle_get(self)

            def do_POST(self) -> None:  # noqa: N802
                api._handle_post(self)

            def do_DELETE(self) -> None:  # noqa: N802
                api._handle_delete(self)

        self._httpd = ThreadingHTTPServer((self.host, self.port), Handler)
        self._httpd.runtime = self.runtime  # type: ignore[attr-defined]
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="eduagent-loopback-api",
            daemon=True,
        )
        self._thread.start()
        return self.address

    def serve_forever(self) -> None:  # pragma: no cover
        self.start()
        assert self._httpd is not None
        self._httpd.serve_forever()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    # ------------------------------------------------------------------
    # Helpers HTTP e Banco
    # ------------------------------------------------------------------
    def _send_json(
        self,
        handler: BaseHTTPRequestHandler,
        status: HTTPStatus | int,
        body: dict[str, Any],
    ) -> None:
        raw = json.dumps(body, ensure_ascii=False, default=str).encode("utf-8")
        handler.send_response(int(status))
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(raw)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(raw)

    def _send_static(
        self,
        handler: BaseHTTPRequestHandler,
        rel_path: str,
    ) -> None:
        if not self.ui_dir.exists():
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED,
                    "diretório ui/dist não encontrado",
                ),
            )
            return
        if ".." in rel_path.split("/") or ".." in rel_path.split("\\"):
            self._send_json(
                handler,
                HTTPStatus.FORBIDDEN,
                _error_body(ErrorCode.TOOL_DENIED, "caminho estático inválido (traversal bloqueado)"),
            )
            return
        clean = rel_path.lstrip("/") or "index.html"
        target = (self.ui_dir / clean).resolve()
        try:
            target.relative_to(self.ui_dir)
        except ValueError:
            self._send_json(
                handler,
                HTTPStatus.FORBIDDEN,
                _error_body(ErrorCode.TOOL_DENIED, "caminho estático inválido"),
            )
            return
        if not target.exists() or not target.is_file():
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED,
                    f"arquivo estático não encontrado: {clean}",
                ),
            )
            return
        mime = _STATIC_MIMES.get(target.suffix.lower(), "application/octet-stream")
        raw = target.read_bytes()
        handler.send_response(int(HTTPStatus.OK))
        handler.send_header("Content-Type", mime)
        handler.send_header("Content-Length", str(len(raw)))
        handler.send_header("Cache-Control", "no-cache")
        handler.end_headers()
        handler.wfile.write(raw)

    def _require_user(self, handler: BaseHTTPRequestHandler) -> str | None:
        raw = (handler.headers.get(USER_HEADER) or "").strip()
        if not raw:
            # Fallback explícito: navegações diretas do navegador (ex.: abrir
            # o PDF original em nova aba) não carregam headers de fetch, mas
            # carregam o cookie gravado pela UI com o usuário ativo da
            # sessão — mesmo contexto, sem default implícito.
            cookie = handler.headers.get("Cookie") or ""
            for part in cookie.split(";"):
                if part.strip().startswith(f"{COOKIE_USER_KEY}="):
                    raw = part.strip().split("=", 1)[1].strip()
                    break
        if not raw:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    f"escrita/leitura exige cabeçalho {USER_HEADER} obrigatório (sem default implícito)",
                ),
            )
            return None
        try:
            uid = str(uuid.UUID(raw))
        except ValueError:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    f"{USER_HEADER} inválido: esperado UUID canônico",
                    details={"user_id": raw},
                ),
            )
            return None
        row = self._fetchone("SELECT id FROM users WHERE id = ?", (uid,))
        if row is None:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED,
                    f"usuário {uid} não encontrado no DomainStore",
                    details={"user_id": uid},
                ),
            )
            return None
        return uid

    def _read_json_body(
        self, handler: BaseHTTPRequestHandler
    ) -> dict[str, Any] | None:
        length_raw = handler.headers.get("Content-Length", "0")
        try:
            length = int(length_raw)
        except ValueError:
            length = 0
        if length > MAX_BODY_BYTES:
            self._send_json(
                handler,
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                _error_body(
                    ErrorCode.RESOURCE_LIMIT,
                    f"corpo HTTP excede {MAX_BODY_BYTES} bytes",
                ),
            )
            return None
        if length <= 0:
            return {}
        raw = handler.rfile.read(length)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    f"JSON inválido no corpo da requisição: {exc}",
                ),
            )
            return None
        if not isinstance(parsed, dict):
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    "corpo JSON deve ser um objeto",
                ),
            )
            return None
        return parsed

    def _resolve_item_answer_and_rubric(
        self,
        user_id: str,
        answer_ref_raw: str | None,
        rubric_ref_raw: str | None,
    ) -> tuple[Any, list[Any]]:
        ans_str = str(answer_ref_raw or "")
        rub_str = str(rubric_ref_raw or "")
        expected_answer: Any = None
        rubric_list: list[Any] | None = None

        ans_match = _EVENT_REF_RE.fullmatch(ans_str)
        if ans_match:
            ev_id = ans_match.group(1)
            ev_row = self._fetchone(
                "SELECT payload_json FROM events WHERE user_id = ? AND id = ?",
                (user_id, ev_id),
            )
            if ev_row and ev_row["payload_json"]:
                ev_payload = _safe_json_loads(ev_row["payload_json"], {}) or {}
                expected_answer = ev_payload.get("expected_answer")
                if isinstance(ev_payload.get("rubric"), list):
                    rubric_list = ev_payload.get("rubric")
        else:
            expected_answer = _safe_json_loads(ans_str, ans_str if ans_str else None)

        if rubric_list is None:
            rub_match = _EVENT_REF_RE.fullmatch(rub_str)
            if rub_match:
                rub_row = self._fetchone(
                    "SELECT payload_json FROM events WHERE user_id = ? AND id = ?",
                    (user_id, rub_match.group(1)),
                )
                if rub_row and rub_row["payload_json"]:
                    rub_payload = _safe_json_loads(rub_row["payload_json"], {}) or {}
                    if isinstance(rub_payload.get("rubric"), list):
                        rubric_list = rub_payload.get("rubric")
            if rubric_list is None:
                rubric_parsed = _safe_json_loads(rub_str, [])
                rubric_list = rubric_parsed if isinstance(rubric_parsed, list) else []

        return expected_answer, rubric_list

    def _build_health_payload(self) -> dict[str, Any]:
        cfg = self.runtime.config or {}
        model_admitted = bool(
            getattr(self.runtime.graph, "_tutor", None) is not None
            or getattr(self.runtime.graph, "_backend", None) is not None
            or (cfg.get("model") or {}).get("gguf_path")
        )
        user_rows = self._fetchall(
            "SELECT id, timezone, domain_revision FROM users ORDER BY id LIMIT 10"
        )
        primary_user = dict(user_rows[0]) if user_rows else None
        user_tz = (
            str(primary_user["timezone"])
            if primary_user and primary_user.get("timezone")
            else None
        )
        resolved_tz, tz_source = resolve_timezone(
            cfg.get("timezone"),
            user_tz=user_tz,
            auto_detect=True,
            prompt_fallback=False,
        )
        if resolved_tz and primary_user and not user_tz:
            try:
                self.runtime.store.execute_write(
                    str(primary_user["id"]),
                    [
                        (
                            "UPDATE users SET timezone = ? WHERE id = ?",
                            (resolved_tz, str(primary_user["id"])),
                        )
                    ],
                    bump_domain_revision=False,
                )
            except Exception:  # noqa: BLE001
                pass
        return {
            "status": "ok",
            "service": "eduagent-loopback",
            "mode": "MVP local single-threaded (mapa §1)",
            "gates": {
                "model_admitted": model_admitted,
                "model_status": "admitted" if model_admitted else "MODEL_NOT_ADMITTED",
                "model_label": (
                    getattr(
                        getattr(self.runtime.graph, "_backend", None), "label", None
                    )
                    if model_admitted
                    else None
                ),
                "timezone": resolved_tz,
                "timezone_source": tz_source,
                "timezone_needs_prompt": bool(resolved_tz is None),
                "network_enabled": bool(cfg.get("network_enabled", False)),
                "web_connector": (
                    "enabled"
                    if (cfg.get("web_search") or {}).get("enabled")
                    else "CONNECTOR_DISABLED"
                ),
                "calendar_sync_enabled": bool(
                    (cfg.get("calendar") or {}).get("remote_enabled", False)
                ),
                "reranker_enabled": bool(
                    (cfg.get("retrieval") or {}).get("reranker_enabled", False)
                ),
                "sqlite_version": sqlite3.sqlite_version,
                "domain_revision": (
                    int(primary_user["domain_revision"]) if primary_user else 0
                ),
                "ui_available": (self.ui_dir / "index.html").exists(),
                "registered_users": [str(r["id"]) for r in user_rows],
            },
        }

    def _handle_get(self, handler: BaseHTTPRequestHandler) -> None:
        raw_path = handler.path
        parsed = urlparse(raw_path)
        raw_unnormalized_path = parsed.path
        if "/ui/" in raw_unnormalized_path and ".." in raw_unnormalized_path:
            self._send_json(
                handler,
                HTTPStatus.FORBIDDEN,
                _error_body(
                    ErrorCode.TOOL_DENIED,
                    "traversal em rota estática bloqueado",
                ),
            )
            return

        path = raw_unnormalized_path.rstrip("/") or "/"
        query = parse_qs(parsed.query)

        try:
            if path == "/health":
                self._send_json(handler, HTTPStatus.OK, self._build_health_payload())
                return

            # Estado ao vivo da geração corrente (fases reading/thinking/
            # answering + deltas acumulados) — consumido pela UI enquanto o
            # POST /turns está em voo.
            if path == "/generation/live":
                from eduagent.services.model_adapter import live_generation_state

                self._send_json(handler, HTTPStatus.OK, live_generation_state())
                return

            # Histórico persistente da conversa (linha do tempo sobrevive a
            # reload/troca de matéria; card de gates pendentes incluído).
            if path.startswith("/chat/") and path.endswith("/messages"):
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                session_id = path[len("/chat/") : -len("/messages")]
                self._handle_get_chat_messages(handler, user_id, session_id)
                return

            # Entrega estática da Interface Gráfica Local (GET / e GET /ui/*)
            if path in ("/", "/index.html"):
                self._send_static(handler, "index.html")
                return
            if path.startswith("/ui/"):
                rel = path[len("/ui/") :]
                self._send_static(handler, rel)
                return

            if path.startswith("/artifacts/"):
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                artifact_id = path[len("/artifacts/") :]
                self._handle_get_artifact(handler, user_id, artifact_id)
                return

            if path == "/courses":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                include_archived = (query.get("include_archived") or ["0"])[0] == "1"
                self._handle_get_courses(handler, user_id, include_archived=include_archived)
                return

            if path == "/courses/suggestions":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                self._handle_get_course_suggestions(handler, user_id)
                return

            if path.startswith("/courses/suggestions/") and "/files/" in path:
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                rest = path[len("/courses/suggestions/") :]
                suggestion_id, _, filename = rest.partition("/files/")
                self._handle_get_course_suggestion_file(
                    handler, user_id, suggestion_id, filename
                )
                return

            if path.startswith("/courses/") and path.endswith("/sessions"):
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                parts = path.strip("/").split("/")
                if len(parts) == 3 and parts[0] == "courses" and parts[2] == "sessions":
                    self._handle_get_course_sessions(handler, user_id, parts[1])
                    return

            if path.startswith("/sessions/"):
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                session_id = path[len("/sessions/") :]
                course_filter = (query.get("course_id") or [None])[0]
                self._handle_get_session_detail(
                    handler, user_id, session_id, course_id=course_filter
                )
                return

            if path.startswith("/documents/") and path.endswith("/original"):
                # Serve o arquivo original da biblioteca do estudante
                # (ownership verificado; fonte clicável nos cartões, §6.7).
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                doc_id = path[len("/documents/") : -len("/original")]
                self._handle_get_document_original(handler, user_id, doc_id)
                return

            if path == "/graph":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                self._handle_get_graph(handler)
                return

            if path == "/operations":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                self._handle_get_operations(handler, user_id)
                return

            if path == "/calendar":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                self._handle_get_calendar(handler, user_id)
                return

            if path == "/progress":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                self._handle_get_progress(handler, user_id)
                return

            if path == "/library":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                course_filter = (query.get("course_id") or [None])[0]
                self._handle_get_library(handler, user_id, course_id=course_filter)
                return

            if path == "/review/flashcards":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                course_filter = (query.get("course_id") or [None])[0]
                self._handle_get_flashcards(handler, user_id, course_id=course_filter)
                return

            if path == "/search":
                user_id = self._require_user(handler)
                if user_id is None:
                    return
                q = (query.get("q") or [""])[0]
                self._handle_get_search(handler, user_id, q)
                return

            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(ErrorCode.SOURCE_UNRESOLVED, f"rota não encontrada: {path}"),
            )
        except EduAgentError as exc:
            self._send_json(
                handler,
                HTTP_STATUS_BY_ERROR.get(exc.code, 500),
                {"status": "failed", "error": exc.to_dict()},
            )
        except Exception as exc:  # noqa: BLE001
            self._send_json(
                handler,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                _error_body(
                    ErrorCode.INTERNAL_FAILURE,
                    f"falha interna da API: {type(exc).__name__}: {exc}",
                ),
            )

    def _doc_display_name(self, user_id: str, doc_id: Any) -> str:
        """Nome de exibição do documento (original_filename do manifest da
        última versão; fallback: hash do arquivo). Com cache por chamada."""
        cache = getattr(self, "_doc_name_cache", None)
        if cache is None:
            cache = {}
            self._doc_name_cache = cache
        key = str(doc_id or "")
        if key in cache:
            return cache[key]
        rows = self._fetchall(
            """
            SELECT extractor_manifest FROM doc_versions
            WHERE doc_id = ? AND user_id = ?
            ORDER BY rowid DESC LIMIT 1
            """,
            (key, user_id),
        )
        name = ""
        if rows:
            manifest = _safe_json_loads(rows[0]["extractor_manifest"], {}) or {}
            name = str(manifest.get("original_filename") or "")
        if not name:
            ref_rows = self._fetchall(
                "SELECT original_ref FROM doc_versions WHERE doc_id = ? AND user_id = ? ORDER BY rowid DESC LIMIT 1",
                (key, user_id),
            )
            name = (ref_rows[0]["original_ref"] or "").split("/")[-1] if ref_rows else key
        cache[key] = name
        return name

    def _handle_get_document_original(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        doc_id: str,
    ) -> None:
        """Serve o arquivo original do acervo do estudante (fonte clicável
        nos cartões de prática, §6.7). Ownership verificado; conteúdo e
        Content-Type vêm da versão ativa/mais recente do documento."""
        rows = self._fetchall(
            """
            SELECT v.original_ref, v.mime, v.status
            FROM documents d
            JOIN doc_versions v ON v.doc_id = d.id AND v.user_id = d.user_id
            WHERE d.id = ? AND d.user_id = ?
            ORDER BY v.rowid DESC
            LIMIT 1
            """,
            (doc_id, user_id),
        )
        if not rows:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED,
                    "documento inexistente ou fora do ownership do usuário",
                ),
            )
            return
        original_ref = str(rows[0]["original_ref"] or "")
        mime = str(rows[0]["mime"] or "application/octet-stream")
        data_root = pathlib.Path(self.runtime.data_root).resolve()
        user_dir = (data_root / user_id).resolve()
        target = (data_root / original_ref).resolve()
        try:
            # confinamento duplo: dentro do data_root E do diretório do usuário
            target.relative_to(data_root)
            target.relative_to(user_dir)
        except ValueError:
            self._send_json(
                handler,
                HTTPStatus.FORBIDDEN,
                _error_body(ErrorCode.TOOL_DENIED, "caminho fora do confinamento"),
            )
            return
        if not target.exists():
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(ErrorCode.SOURCE_UNRESOLVED, "arquivo original ausente"),
            )
            return
        data = target.read_bytes()
        handler.send_response(HTTPStatus.OK)
        handler.send_header("Content-Type", mime)
        handler.send_header("Content-Length", str(len(data)))
        handler.send_header("Content-Disposition", "inline")
        handler.send_header("Cache-Control", "private, max-age=0")
        handler.end_headers()
        handler.wfile.write(data)

    def _handle_delete_document(
        self, handler: BaseHTTPRequestHandler, user_id: str, doc_id: str
    ) -> None:
        rows = self._fetchall(
            """
            SELECT v.original_ref
            FROM documents d JOIN doc_versions v
              ON v.doc_id = d.id AND v.user_id = d.user_id
            WHERE d.id = ? AND d.user_id = ?
            """,
            (doc_id, user_id),
        )
        if not rows:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(ErrorCode.SOURCE_UNRESOLVED, "documento não encontrado"),
            )
            return
        refs = {str(row["original_ref"] or "") for row in rows}
        self.runtime.store.execute_write(
            user_id,
            [("DELETE FROM documents WHERE id = ? AND user_id = ?", (doc_id, user_id))],
        )
        # Remove o original somente se outra versão não reutilizar o mesmo caminho.
        data_root = pathlib.Path(self.runtime.data_root).resolve()
        user_dir = (data_root / user_id).resolve()
        for ref in refs:
            remaining = self._fetchall(
                "SELECT 1 FROM doc_versions WHERE user_id = ? AND original_ref = ? LIMIT 1",
                (user_id, ref),
            )
            if remaining:
                continue
            target = (data_root / ref).resolve()
            try:
                target.relative_to(user_dir)
            except ValueError:
                continue
            target.unlink(missing_ok=True)
        self._send_json(handler, HTTPStatus.OK, {"status": "ok", "deleted": doc_id})

    def _handle_get_artifact(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        artifact_id: str,
    ) -> None:
        if not _SAFE_ARTIFACT_ID.match(artifact_id) or ".." in artifact_id or "/" in artifact_id:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    "identificador de artefato inválido",
                    details={"artifact_id": artifact_id},
                ),
            )
            return
        rel = f"exports/{artifact_id}"
        rel_ics = rel if rel.endswith(".ics") else f"{rel}.ics"
        target = resolve_owned_path(self.runtime.data_root, user_id, rel)
        if not target.exists():
            target = resolve_owned_path(
                self.runtime.data_root, user_id, rel_ics
            )
        if not target.exists() or not target.is_file():
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED,
                    f"artefato {artifact_id} não encontrado em exports/",
                    details={"artifact_id": artifact_id},
                ),
            )
            return
        content = target.read_text(encoding="utf-8", errors="replace")
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "artifact": {
                    "id": artifact_id,
                    "path": str(target),
                    "kind": "ics" if target.suffix == ".ics" else "file",
                    "content": content,
                },
            },
        )

    def _handle_get_courses(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        include_archived: bool = False,
    ) -> None:
        where = "" if include_archived else " AND archived_at IS NULL"
        course_rows = self._fetchall(
            "SELECT id, user_id, title, aliases_json, revision, archived_at "
            f"FROM courses WHERE user_id = ?{where}",
            (user_id,),
        )
        topic_rows = self._fetchall(
            """
            SELECT t.id, t.course_id, t.title, t.aliases_json, t.revision
            FROM topics t
            JOIN courses c ON c.id = t.course_id
            WHERE c.user_id = ?
            ORDER BY t.title
            """,
            (user_id,),
        )
        doc_rows = self._fetchall(
            """
            SELECT d.id, d.course_id, d.active_version,
                   v.id AS version_id, v.status AS version_status, v.original_ref
            FROM documents d
            LEFT JOIN doc_versions v ON v.doc_id = d.id AND v.user_id = d.user_id
            WHERE d.user_id = ?
            """,
            (user_id,),
        )
        # Datas de prova candidate (badge do rail): fonte do fato → documento
        # → matéria.
        candidate_dates: list[dict[str, Any]] = []
        for fact_row in self._fetchall(
            "SELECT id, source_refs_json FROM facts "
            "WHERE user_id = ? AND kind = 'date' AND status = 'candidate'",
            (user_id,),
        ):
            refs = _safe_json_loads(fact_row["source_refs_json"], []) or []
            doc_id = str(refs[0].get("doc_id")) if refs else None
            course_of_doc = next(
                (
                    str(d["course_id"])
                    for d in doc_rows
                    if doc_id and str(d["id"]) == doc_id
                ),
                None,
            )
            candidate_dates.append(
                {"fact_id": str(fact_row["id"]), "course_id": course_of_doc}
            )
        demand_rows = self._fetchall(
            """
            SELECT id, topic_id, activity_kind, due_local_date, status, payload_json
            FROM demands
            WHERE user_id = ?
            """,
            (user_id,),
        )
        block_rows = self._fetchall(
            """
            SELECT id, uid, status, planned_start_utc, planned_end_utc,
                   source_demand_id, summary
            FROM logical_blocks
            WHERE user_id = ?
            ORDER BY planned_start_utc ASC
            """,
            (user_id,),
        )
        ts_rows = self._fetchall(
            "SELECT topic_id, revision, payload_json FROM topic_states WHERE user_id = ?",
            (user_id,),
        )
        attempt_rows = self._fetchall(
            """
            SELECT a.id, a.item_id, i.source_refs_json
            FROM attempts a
            LEFT JOIN items i ON i.id = a.item_id AND i.user_id = a.user_id
            WHERE a.user_id = ?
            """,
            (user_id,),
        )
        event_rows = self._fetchall(
            """
            SELECT id, session_id, kind, payload_json, occurred_at
            FROM events
            WHERE user_id = ? AND purged_at IS NULL
            ORDER BY occurred_at DESC
            LIMIT 200
            """,
            (user_id,),
        )

        topics_by_course: dict[str, list[dict[str, Any]]] = {}
        for tr in topic_rows:
            cid = str(tr["course_id"])
            topics_by_course.setdefault(cid, []).append(
                {
                    "id": str(tr["id"]),
                    "course_id": cid,
                    "title": str(tr["title"]),
                    "aliases": _safe_json_loads(tr["aliases_json"], []),
                    "revision": int(tr["revision"]),
                }
            )

        demands_list = [
            {
                "id": str(r["id"]),
                "topic_id": r["topic_id"],
                "activity_kind": r["activity_kind"],
                "due_local_date": r["due_local_date"],
                "status": r["status"],
                "payload": _safe_json_loads(r["payload_json"], {}),
            }
            for r in demand_rows
        ]
        blocks_list = [dict(r) for r in block_rows]
        ts_by_topic: dict[str, dict[str, Any]] = {
            str(r["topic_id"]): {
                "topic_id": str(r["topic_id"]),
                "revision": int(r["revision"]),
                "payload": _safe_json_loads(r["payload_json"], {}),
            }
            for r in ts_rows
        }
        events_parsed = [
            {
                "id": str(r["id"]),
                "session_id": str(r["session_id"]),
                "kind": str(r["kind"]),
                "payload": _safe_json_loads(r["payload_json"], {}),
                "occurred_at": str(r["occurred_at"]),
            }
            for r in event_rows
        ]

        courses_out: list[dict[str, Any]] = []
        for crow in course_rows:
            cid = str(crow["id"])
            ctopics = topics_by_course.get(cid, [])
            ctopic_ids = {t["id"] for t in ctopics}
            cdocs = [r for r in doc_rows if str(r["course_id"]) == cid]
            cdoc_ids = {str(r["id"]) for r in cdocs}
            active_docs = [
                dict(r)
                for r in cdocs
                if r["active_version"] is not None or r["version_status"] == "active"
            ]
            indexed_docs = [
                dict(r)
                for r in cdocs
                if r["version_status"] in ("indexed", "active")
            ]
            # In-flight (§6.1): documento com versão extraída/indexada mas
            # ainda SEM ativação — não aparece como "Pronta para estudar".
            ingesting_docs = [
                dict(r)
                for r in cdocs
                if r["active_version"] is None
                and r["version_status"] in ("pending", "indexed")
            ]
            course_attempts = 0
            for ar in attempt_rows:
                srefs = _safe_json_loads(ar["source_refs_json"], [])
                if isinstance(srefs, list) and srefs:
                    if any(
                        isinstance(sr, dict)
                        and (
                            str(sr.get("doc_id") or "") in cdoc_ids
                            or str(sr.get("course_id") or "") == cid
                        )
                        for sr in srefs
                    ):
                        course_attempts += 1
                elif len(course_rows) == 1:
                    course_attempts += 1

            course_ts = [
                ts_by_topic[tid] for tid in ctopic_ids if tid in ts_by_topic
            ]
            course_events = [
                ev
                for ev in events_parsed
                if (ev["payload"] or {}).get("course_id") == cid
                or (ev["payload"] or {}).get("topic_id") in ctopic_ids
            ]
            last_ev = (
                course_events[0]
                if course_events
                else (events_parsed[0] if events_parsed and len(course_rows) == 1 else None)
            )
            courses_out.append(
                _compute_course_priority(
                    crow,
                    topics=ctopics,
                    active_docs=active_docs,
                    indexed_docs=indexed_docs,
                    plan_blocks=blocks_list,
                    demands=demands_list,
                    attempts_count=course_attempts,
                    last_event=last_ev,
                    topic_states=course_ts,
                    ingesting_count=len(ingesting_docs),
                    extra_counts={"candidate_dates": candidate_dates},
                )
            )

        courses_out.sort(
            key=lambda c: (
                int(c["sort_tier"]),
                str(c["sort_key_secondary"]),
                str(c["title"]).lower(),
            )
        )
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "courses": courses_out,
                "total": len(courses_out),
            },
        )

    def _handle_post_courses(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        body: dict[str, Any],
    ) -> None:
        title = str(body.get("title") or "").strip()
        if not title:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    "campo 'title' é obrigatório para criar disciplina",
                ),
            )
            return
        raw_course_id = body.get("course_id") or body.get("id")
        if raw_course_id:
            try:
                course_id = str(uuid.UUID(str(raw_course_id)))
            except ValueError:
                self._send_json(
                    handler,
                    HTTPStatus.BAD_REQUEST,
                    _error_body(
                        ErrorCode.SCHEMA_INVALID,
                        "course_id deve ser um UUID canônico",
                    ),
                )
                return
        else:
            course_id = str(uuid.uuid4())

        aliases = body.get("aliases") if isinstance(body.get("aliases"), list) else []
        topics_in = body.get("topics") if isinstance(body.get("topics"), list) else []
        statements: list[tuple[str, tuple[Any, ...]]] = [
            (
                "INSERT INTO courses(id, user_id, title, aliases_json, revision) "
                "VALUES (?, ?, ?, ?, 1) "
                "ON CONFLICT(id) DO UPDATE SET title = excluded.title, "
                "aliases_json = excluded.aliases_json, revision = courses.revision + 1",
                (course_id, user_id, title, json.dumps(aliases, ensure_ascii=False)),
            )
        ]
        created_topics: list[dict[str, Any]] = []
        for idx, t_entry in enumerate(topics_in):
            if isinstance(t_entry, str):
                t_title = t_entry.strip()
                t_id = str(uuid.uuid4())
            elif isinstance(t_entry, dict):
                t_title = str(t_entry.get("title") or f"Tópico {idx + 1}").strip()
                t_id = str(t_entry.get("id") or uuid.uuid4())
            else:
                continue
            if not t_title:
                continue
            statements.append(
                (
                    "INSERT INTO topics(id, course_id, title, aliases_json, revision) "
                    "VALUES (?, ?, ?, '[]', 1) "
                    "ON CONFLICT(id) DO UPDATE SET title = excluded.title",
                    (t_id, course_id, t_title),
                )
            )
            created_topics.append({"id": t_id, "course_id": course_id, "title": t_title})

        if not created_topics and body.get("create_default_topic", True):
            default_tid = str(uuid.uuid4())
            statements.append(
                (
                    "INSERT INTO topics(id, course_id, title, aliases_json, revision) "
                    "VALUES (?, ?, ?, '[]', 1)",
                    (default_tid, course_id, f"Fundamentos de {title}"),
                )
            )
            created_topics.append(
                {
                    "id": default_tid,
                    "course_id": course_id,
                    "title": f"Fundamentos de {title}",
                }
            )

        self.runtime.store.execute_write(
            user_id,
            statements,
            bump_domain_revision=True,
        )
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "course": {
                    "id": course_id,
                    "user_id": user_id,
                    "title": title,
                    "aliases": aliases,
                    "topics": created_topics,
                },
            },
        )

    def _handle_get_course_sessions(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        course_id: str,
    ) -> None:
        rows = self._fetchall(
            """
            SELECT session_id, COUNT(*) AS event_count,
                   MIN(occurred_at) AS started_at,
                   MAX(occurred_at) AS last_event_at
            FROM events
            WHERE user_id = ? AND purged_at IS NULL
            GROUP BY session_id
            ORDER BY last_event_at DESC
            """,
            (user_id,),
        )
        sessions = [
            {
                "session_id": str(r["session_id"]),
                "course_id": course_id,
                "event_count": int(r["event_count"]),
                "started_at": str(r["started_at"]),
                "last_event_at": str(r["last_event_at"]),
            }
            for r in rows
        ]
        self._send_json(
            handler,
            HTTPStatus.OK,
            {"status": "ok", "course_id": course_id, "sessions": sessions},
        )

    def _handle_get_session_detail(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        session_id: str,
        *,
        course_id: str | None = None,
    ) -> None:
        event_rows = self._fetchall(
            """
            SELECT id, session_id, kind, payload_json, occurred_at, recorded_at
            FROM events
            WHERE user_id = ? AND session_id = ? AND purged_at IS NULL
            ORDER BY occurred_at ASC, recorded_at ASC
            """,
            (user_id, session_id),
        )
        events = []
        for r in event_rows:
            ev_payload = _safe_json_loads(r["payload_json"], {})
            if isinstance(ev_payload, dict) and r["kind"] == "item_published":
                ev_payload = {
                    k: v for k, v in ev_payload.items() if k != "expected_answer"
                }
            events.append(
                {
                    "id": str(r["id"]),
                    "session_id": str(r["session_id"]),
                    "kind": str(r["kind"]),
                    "payload": ev_payload,
                    "occurred_at": str(r["occurred_at"]),
                }
            )

        # Recupera itens e tentativas do usuário sem vazar gabarito quando revealed=0 (§7.3).
        # Com ``course_id`` (disciplina ativa da UI), filtra itens pelas fontes
        # documentais da disciplina — cada disciplina tem a sua conversa.
        item_rows = self._fetchall(
            f"""
            SELECT i.id, i.family_id, i.version, i.prompt, i.answer_ref,
                   i.rubric_ref, i.source_refs_json,
                   a.id AS attempt_id, a.help_level, a.revealed, a.attempt_ordinal, a.independent
            FROM items i
            LEFT JOIN attempts a ON a.item_id = i.id AND a.user_id = i.user_id
            WHERE i.user_id = ?
            {"" if not course_id else """
            AND EXISTS (
                SELECT 1 FROM json_each(i.source_refs_json) je, documents d
                WHERE d.id = json_extract(je.value, '$.doc_id')
                  AND d.course_id = ?
            )"""}
            ORDER BY i.rowid DESC
            LIMIT 30
            """,
            (user_id, course_id) if course_id else (user_id,),
        )
        items_out: list[dict[str, Any]] = []
        for ir in item_rows:
            revealed = bool(ir["revealed"])
            help_level = _normalize_help_level(ir["help_level"])
            answer_data, rubric_data = self._resolve_item_answer_and_rubric(
                user_id, ir["answer_ref"], ir["rubric_ref"]
            )
            # Invariante Fail-Closed: NUNCA expor expected_answer antes de L3 ou revealed=True
            safe_answer = answer_data if (revealed or help_level == "L3") else None
            items_out.append(
                {
                    "id": str(ir["id"]),
                    "family_id": str(ir["family_id"]),
                    "version": int(ir["version"]),
                    "prompt": str(ir["prompt"]),
                    "help_level": help_level,
                    "revealed": revealed,
                    "expected_answer": safe_answer,
                    "rubric": rubric_data,
                    "source_refs": _safe_json_loads(ir["source_refs_json"], []),
                    "attempt_id": ir["attempt_id"],
                    "attempt_ordinal": ir["attempt_ordinal"],
                    "independent": (
                        bool(ir["independent"])
                        if ir["independent"] is not None
                        else (help_level in ("L0", "L1") and not revealed)
                    ),
                }
            )

        assessment_rows = self._fetchall(
            f"""
            SELECT id, attempt_id, assessor_version, payload_json, assessment_revision
            FROM assessments
            WHERE attempt_user_id = ?
            {"" if not course_id else """
            AND EXISTS (
                SELECT 1 FROM attempts at2, items i2,
                     json_each(i2.source_refs_json) je2, documents d2
                WHERE at2.id = assessments.attempt_id
                  AND i2.id = at2.item_id
                  AND d2.id = json_extract(je2.value, '$.doc_id')
                  AND d2.course_id = ?
            )"""}
            ORDER BY assessment_revision DESC
            LIMIT 20
            """,
            (user_id, course_id) if course_id else (user_id,),
        )
        assessments_out = [
            {
                "id": str(r["id"]),
                "attempt_id": str(r["attempt_id"]),
                "assessor_version": str(r["assessor_version"]),
                "revision": int(r["assessment_revision"]),
                "payload": _safe_json_loads(r["payload_json"], {}),
            }
            for r in assessment_rows
        ]

        # Chunks recentes como EvidencePack auditável para a gaveta direita
        chunk_rows = self._fetchall(
            """
            SELECT c.id, c.version_id, c.block_refs_json, c.text,
                   v.doc_id, v.original_ref, v.extractor_manifest,
                   v.status AS version_status
            FROM chunks c
            JOIN doc_versions v ON v.id = c.version_id AND v.user_id = c.user_id
            WHERE c.user_id = ?
            ORDER BY c.rowid DESC
            LIMIT 15
            """,
            (user_id,),
        )
        evidence_chunks = [
            {
                "chunk_id": str(r["id"]),
                "doc_id": str(r["doc_id"]),
                "version_id": str(r["version_id"]),
                "original_ref": str(r["original_ref"]),
                "display_name": str(
                    (_safe_json_loads(r["extractor_manifest"], {}) or {}).get(
                        "original_filename"
                    )
                    or (r["original_ref"] or "").split("/")[-1]
                    or str(r["doc_id"])
                ),
                "version_status": str(r["version_status"]),
                "block_refs": _safe_json_loads(r["block_refs_json"], []),
                "text": str(r["text"]),
            }
            for r in chunk_rows
        ]

        checkpoint = None
        cancelled_item_ids: set[str] = set()
        try:
            tup = self.runtime.checkpointer.get_tuple(
                {"configurable": {"thread_id": session_id}}
            )
            if tup is not None:
                cp_values = (tup.checkpoint or {}).get("channel_values") or {}
                tutor_session_checkpoint = cp_values.get("tutor_session") or {}
                cancelled_item_ids = {
                    str(item_id)
                    for item_id in (
                        tutor_session_checkpoint.get("cancelled_item_ids") or []
                    )
                }
                checkpoint = {
                    "step": (tup.metadata or {}).get("step") if tup.metadata else None,
                    "status": cp_values.get("status"),
                    "interrupted": _json_safe(cp_values.get("pending_question")),
                    "pending_item_ref": cp_values.get("pending_item_ref"),
                    "cancelled_item_ids": sorted(cancelled_item_ids),
                }
        except Exception:  # noqa: BLE001
            checkpoint = None

        for item in items_out:
            item["cancelled"] = item["id"] in cancelled_item_ids

        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "session_id": session_id,
                "events": events,
                "items": items_out,
                "assessments": assessments_out,
                "evidence_pack": {
                    "coverage": "sufficient" if evidence_chunks else "insufficient",
                    "chunks": evidence_chunks,
                },
                "checkpoint": checkpoint,
            },
        )

    def _record_chat_history(
        self,
        user_id: str,
        session_id: str,
        *,
        user_message: str | None,
        assistant_payload: dict[str, Any] | None,
    ) -> None:
        """Persiste o turno no histórico da conversa (migração 0011): linha
        do estudante + resposta serializada do agente. Falha de histórico é
        best-effort — nunca derruba o turno que já foi executado."""
        try:
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            statements: list[tuple[str, tuple[Any, ...]]] = []
            if user_message:
                statements.append(
                    (
                        "INSERT INTO chat_messages(id, user_id, session_id, "
                        "role, content_json, created_at) VALUES (?,?,?,?,?,?)",
                        (
                            str(uuid.uuid4()),
                            user_id,
                            session_id,
                            "user",
                            json.dumps({"text": user_message}, ensure_ascii=False),
                            now,
                        ),
                    )
                )
            if assistant_payload is not None:
                statements.append(
                    (
                        "INSERT INTO chat_messages(id, user_id, session_id, "
                        "role, content_json, created_at) VALUES (?,?,?,?,?,?)",
                        (
                            str(uuid.uuid4()),
                            user_id,
                            session_id,
                            "assistant",
                            json.dumps(assistant_payload, ensure_ascii=False),
                            now,
                        ),
                    )
                )
            if statements:
                self.runtime.store.execute_write(user_id, statements)
        except Exception as exc:  # noqa: BLE001
            print(
                json.dumps(
                    {
                        "status": "warning",
                        "where": "record_chat_history",
                        "session_id": session_id,
                        "error": str(exc)[:200],
                    }
                ),
                flush=True,
            )

    def _handle_get_chat_messages(
        self, handler: BaseHTTPRequestHandler, user_id: str, session_id: str
    ) -> None:
        """Histórico da conversa (GET /chat/{session_id}/messages): linhas na
        ordem de ocorrência; cada ``content`` é o payload que a UI renderiza
        (mensagem do estudante ou resposta completa do turno, incluindo
        card de gate pendente)."""
        rows = self._fetchall(
            "SELECT id, role, content_json, created_at FROM chat_messages "
            "WHERE user_id = ? AND session_id = ? ORDER BY created_at, rowid",
            (user_id, session_id),
        )
        messages = [
            {
                "id": str(r["id"]),
                "role": str(r["role"]),
                "content": _safe_json_loads(r["content_json"], {}),
                "created_at": str(r["created_at"]),
            }
            for r in rows
        ]
        self._send_json(
            handler, HTTPStatus.OK, {"status": "ok", "messages": messages}
        )

    def _handle_post_facts(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        path: str,
        body: dict[str, Any],
    ) -> None:
        """Confirmação/correção/rejeição de fatos pelo estudante (§6.3).

        - ``POST /facts/{id}/confirm``   → ``confirmed`` com
          ``user_confirms=True``; ``exam_time`` (HH:MM) opcional vira ISO
          datetime com offset do fuso confirmado (``user_direct``).
        - ``POST /facts/{id}/correct``   → valor novo como ``direct_value``
          (autoridade ``user_direct``) já confirmado.
        - ``POST /facts/{id}/reject``    → ``rejected``.
        - ``POST /facts/bulk-reject``    → rejeição em massa de fatos
          ``candidate`` de um kind (limpeza de ruído numérico do PDF).
        """
        curator = getattr(self.runtime.graph, "_curator", None)
        if curator is None:
            self._send_json(
                handler,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                _error_body(
                    ErrorCode.INTERNAL_FAILURE,
                    "curador indisponível no runtime",
                ),
            )
            return
        parts = [p for p in path.split("/") if p]  # ["facts", ...]
        # Bulk: /facts/bulk-reject
        if len(parts) == 2 and parts[1] == "bulk-reject":
            kind = str(body.get("kind") or "number")
            only_status = str(body.get("status") or "candidate")
            if kind not in ("number", "date", "any"):
                self._send_json(
                    handler,
                    HTTPStatus.BAD_REQUEST,
                    _error_body(
                        ErrorCode.SCHEMA_INVALID,
                        "kind deve ser 'number', 'date' ou 'any'",
                    ),
                )
                return
            params: list[Any] = [user_id, only_status]
            kind_clause = ""
            if kind != "any":
                kind_clause = " AND kind = ?"
                params.append(kind)
            with self.runtime.store.write_transaction(user_id) as tx:
                cursor = tx.execute(
                    "UPDATE facts SET status = 'rejected', "
                    "revision = revision + 1 "
                    f"WHERE user_id = ? AND status = ?{kind_clause}",
                    tuple(params),
                )
                rejected = int(cursor.rowcount or 0)
            self._send_json(
                handler,
                HTTPStatus.OK,
                {"status": "ok", "rejected": rejected, "kind": kind},
            )
            return
        # Individual: /facts/{id}/{action}
        if len(parts) != 3:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED, f"rota não encontrada: {path}"
                ),
            )
            return
        fact_id, action = parts[1], parts[2]
        if action == "confirm":
            exam_time = str(body.get("exam_time") or "").strip()
            if exam_time:
                fact = self._fetchone(
                    "SELECT value_json FROM facts WHERE id = ? AND user_id = ?",
                    (fact_id, user_id),
                )
                value = _safe_json_loads(
                    fact["value_json"] if fact else None, {}
                ) or {}
                normalized = str(value.get("normalized_value") or "")
                if not normalized:
                    self._send_json(
                        handler,
                        HTTPStatus.UNPROCESSABLE_ENTITY,
                        _error_body(
                            ErrorCode.SOURCE_UNRESOLVED,
                            f"fato {fact_id} não tem valor normalizado",
                        ),
                    )
                    return
                offset = self.runtime.graph._exam_offset_for(user_id, normalized)
                direct = f"{normalized}T{exam_time}:00{offset}"
                record = curator.set_fact_status(
                    user_id, fact_id, "confirmed", direct_value=direct
                )
            else:
                record = curator.set_fact_status(
                    user_id, fact_id, "confirmed", user_confirms=True
                )
        elif action == "correct":
            new_value = str(body.get("value") or "").strip()
            if not new_value:
                self._send_json(
                    handler,
                    HTTPStatus.BAD_REQUEST,
                    _error_body(
                        ErrorCode.SCHEMA_INVALID,
                        "correção exige 'value' (entrada direta do usuário)",
                    ),
                )
                return
            record = curator.set_fact_status(
                user_id, fact_id, "confirmed", direct_value=new_value
            )
        elif action == "reject":
            record = curator.set_fact_status(user_id, fact_id, "rejected")
        else:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED, f"ação desconhecida: {action}"
                ),
            )
            return
        self._send_json(
            handler, HTTPStatus.OK, {"status": "ok", "fact": record}
        )

    def _handle_get_graph(self, handler: BaseHTTPRequestHandler) -> None:
        """Diagrama do grafo compilado + disparos do último turno (§10/§12).

        Somente leitura: usa ``drawable_graph()`` da instância viva e os
        traces de ``data/telemetry``; nunca invoca o grafo nem toca
        checkpoint/domínio.
        """
        try:
            drawable = self.runtime.graph.drawable_graph()
            payload = build_view(
                drawable,
                telemetry_dir=getattr(self.runtime, "telemetry_dir", None),
            )
        except Exception as exc:  # noqa: BLE001 — visualização é diagnóstico
            self._send_json(
                handler,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {
                    "status": "error",
                    "error": {
                        "code": ErrorCode.INTERNAL_FAILURE.value,
                        "message": f"falha ao montar o diagrama do grafo: {exc}",
                    },
                },
            )
            return
        self._send_json(handler, HTTPStatus.OK, payload)

    def _handle_get_operations(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
    ) -> None:
        op_rows = self._fetchall(
            """
            SELECT id, digest, state, expected_version, receipt_json
            FROM operations
            WHERE user_id = ?
            ORDER BY rowid DESC
            LIMIT 50
            """,
            (user_id,),
        )
        fact_rows = self._fetchall(
            """
            SELECT id, kind, value_json, authority, recorded_at, status, revision,
                   source_refs_json
            FROM facts
            WHERE user_id = ? AND status IN ('candidate', 'ambiguous')
            ORDER BY recorded_at DESC
            """,
            (user_id,),
        )
        plan_rows = self._fetchall(
            """
            SELECT id, revision, snapshot_version, payload_json, approval_ref
            FROM plans
            WHERE user_id = ? AND approval_ref IS NULL
            ORDER BY revision DESC
            """,
            (user_id,),
        )
        conf_rows = self._fetchall(
            """
            SELECT id, artifact_id, artifact_revision, digest, occurred_at
            FROM confirmations
            WHERE user_id = ?
            ORDER BY occurred_at DESC
            LIMIT 30
            """,
            (user_id,),
        )

        operations = [
            {
                "id": str(r["id"]),
                "digest": str(r["digest"]),
                "state": str(r["state"]),
                "expected_version": r["expected_version"],
                "receipt": _safe_json_loads(r["receipt_json"], {}),
            }
            for r in op_rows
        ]
        pending_facts = [
            {
                "id": str(r["id"]),
                "kind": str(r["kind"]),
                "value": _safe_json_loads(r["value_json"], {}),
                "authority": str(r["authority"]),
                "recorded_at": str(r["recorded_at"]),
                "status": str(r["status"]),
                "revision": int(r["revision"]),
                "source_refs": [
                    {
                        **ref,
                        "display_name": self._doc_display_name(user_id, ref.get("doc_id")),
                    }
                    for ref in _safe_json_loads(r["source_refs_json"], [])
                ],
            }
            for r in fact_rows
        ]
        unapproved_plans = [
            {
                "id": str(r["id"]),
                "revision": int(r["revision"]),
                "snapshot_version": int(r["snapshot_version"]),
                "payload": _safe_json_loads(r["payload_json"], {}),
                "approval_ref": r["approval_ref"],
            }
            for r in plan_rows
        ]
        confirmations = [dict(r) for r in conf_rows]
        pending_ops = [op for op in operations if op["state"] not in ("committed", "completed")]
        pending_count = len(pending_ops) + len(pending_facts) + len(unapproved_plans)

        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "pending_count": pending_count,
                "operations": operations,
                "pending_facts": pending_facts,
                "unapproved_plans": unapproved_plans,
                "confirmations": confirmations,
            },
        )

    def _handle_get_calendar(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
    ) -> None:
        demand_rows = self._fetchall(
            """
            SELECT id, topic_id, activity_kind, due_local_date, status, revision, payload_json
            FROM demands
            WHERE user_id = ?
            ORDER BY COALESCE(due_local_date, '9999-12-31') ASC
            """,
            (user_id,),
        )
        plan_rows = self._fetchall(
            """
            SELECT id, revision, snapshot_version, payload_json, approval_ref
            FROM plans
            WHERE user_id = ?
            ORDER BY revision DESC
            LIMIT 10
            """,
            (user_id,),
        )
        block_rows = self._fetchall(
            """
            SELECT id, uid, revision, status, planned_start_utc, planned_end_utc,
                   actual_start_utc, actual_end_utc, source_demand_id,
                   end_conflict, summary
            FROM logical_blocks
            WHERE user_id = ?
            ORDER BY planned_start_utc ASC
            """,
            (user_id,),
        )
        exports_list: list[dict[str, Any]] = []
        try:
            exports_dir = resolve_owned_path(self.runtime.data_root, user_id, "exports")
            if exports_dir.exists() and exports_dir.is_dir():
                for f in sorted(exports_dir.glob("*.ics")):
                    exports_list.append(
                        {
                            "id": f.stem,
                            "filename": f.name,
                            "size_bytes": f.stat().st_size,
                        }
                    )
        except EduAgentError:
            pass

        # Provas confirmadas (§6.3) na agenda: fatos de data confirmados com
        # a matéria de origem resolvida. Prova com horário carrega ISO
        # datetime local; sem horário, só a data.
        exam_rows = self._fetchall(
            """
            SELECT id, value_json, source_refs_json
            FROM facts
            WHERE user_id = ? AND kind = 'date' AND status = 'confirmed'
            ORDER BY value_json ASC
            """,
            (user_id,),
        )
        doc_course = {
            str(r["doc_id"]): (str(r["course_id"] or ""), str(r["title"] or ""))
            for r in self._fetchall(
                "SELECT d.id AS doc_id, d.course_id AS course_id, "
                "c.title AS title FROM documents d "
                "LEFT JOIN courses c ON c.id = d.course_id WHERE d.user_id = ?",
                (user_id,),
            )
        }
        exams: list[dict[str, Any]] = []
        for r in exam_rows:
            value = _safe_json_loads(r["value_json"], {}) or {}
            refs = _safe_json_loads(r["source_refs_json"], []) or []
            doc_id = str(refs[0].get("doc_id")) if refs else None
            when = str(value.get("normalized_value") or "")
            course_title = doc_course.get(doc_id, ("", ""))[1] or None
            start_time = when[11:16] if len(when) > 10 else None
            # Fim da prova: faixa da aula no relatório de matrícula
            # (``time_end``); sem ela, 1h de duração padrão.
            end_time = str(value.get("time_end") or "") or None
            if start_time and not end_time:
                try:
                    end_time = _plus_one_hour(
                        int(start_time[:2]), int(start_time[3:5])
                    )
                except (TypeError, ValueError):
                    end_time = None
            exams.append(
                {
                    "fact_id": str(r["id"]),
                    "label": str(value.get("label") or "") or None,
                    "expression": str(value.get("original_expression") or ""),
                    "when": when,
                    "date": when[:10] or None,
                    "time": start_time,
                    "end_time": end_time,
                    "time_source": str(value.get("time_source") or "") or None,
                    "doc_id": doc_id,
                    "doc_name": (
                        self.runtime.graph._doc_names.name(user_id, doc_id)
                        if doc_id
                        else None
                    ),
                    "page": refs[0].get("physical_page") if refs else None,
                    "course_title": course_title,
                }
            )

        demands = [
            {
                "id": str(r["id"]),
                "topic_id": r["topic_id"],
                "activity_kind": r["activity_kind"],
                "due_local_date": r["due_local_date"],
                "status": str(r["status"]),
                "revision": int(r["revision"]),
                "payload": _safe_json_loads(r["payload_json"], {}),
            }
            for r in demand_rows
        ]
        plans = [
            {
                "id": str(r["id"]),
                "revision": int(r["revision"]),
                "snapshot_version": int(r["snapshot_version"]),
                "payload": _safe_json_loads(r["payload_json"], {}),
                "approval_ref": r["approval_ref"],
            }
            for r in plan_rows
        ]
        blocks = [dict(r) for r in block_rows]

        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "demands": demands,
                "plans": plans,
                "active_plan": plans[0] if plans else None,
                "logical_blocks": blocks,
                "exams": exams,
                "exports": exports_list,
            },
        )

    def _handle_get_progress(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
    ) -> None:
        rows = self._fetchall(
            """
            SELECT t.id AS topic_id, t.title AS topic_title,
                   c.id AS course_id, c.title AS course_title,
                   ts.revision AS state_revision, ts.payload_json
            FROM topics t
            JOIN courses c ON c.id = t.course_id
            LEFT JOIN topic_states ts ON ts.topic_id = t.id AND ts.user_id = c.user_id
            WHERE c.user_id = ?
            ORDER BY c.title ASC, t.title ASC
            """,
            (user_id,),
        )
        attempt_rows = self._fetchall(
            """
            SELECT id, item_id, help_level, revealed, independent
            FROM attempts
            WHERE user_id = ?
            """,
            (user_id,),
        )
        topics_progress: list[dict[str, Any]] = []
        counts = {"insufficient": 0, "mixed": 0, "favorable": 0}
        for r in rows:
            payload = _safe_json_loads(r["payload_json"], {}) or {}
            status = str(payload.get("status") or "insufficient")
            if status not in counts:
                status = "insufficient"
            counts[status] += 1
            topics_progress.append(
                {
                    "topic_id": str(r["topic_id"]),
                    "topic_title": str(r["topic_title"]),
                    "course_id": str(r["course_id"]),
                    "course_title": str(r["course_title"]),
                    "revision": int(r["state_revision"] or 0),
                    "status": status,
                    # Invariante §8.1: estimate numérico permanece SEMPRE null na v0.1
                    "estimate": None,
                    "rationale": payload.get(
                        "rationale",
                        "Sem evidência independente suficiente acumulada neste tópico.",
                    ),
                    "critical_errors": payload.get("critical_errors", []),
                    "independent_attempts": int(payload.get("independent_attempts", 0)),
                    "assisted_attempts": int(payload.get("assisted_attempts", 0)),
                }
            )

        independent_total = sum(1 for a in attempt_rows if a["independent"])
        assisted_total = sum(1 for a in attempt_rows if not a["independent"])
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "summary": {
                    "counts_by_status": counts,
                    "total_topics": len(topics_progress),
                    "total_attempts": len(attempt_rows),
                    "independent_attempts": independent_total,
                    "assisted_attempts": assisted_total,
                    "estimate": None,
                },
                "topics": topics_progress,
            },
        )

    def _handle_get_library(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        *,
        course_id: str | None = None,
    ) -> None:
        if course_id:
            doc_rows = self._fetchall(
                """
                SELECT d.id AS doc_id, d.course_id, d.active_version,
                       c.title AS course_title,
                       v.id AS version_id, v.sha256, v.mime, v.original_ref,
                       v.extractor_manifest, v.status AS version_status
                FROM documents d
                JOIN courses c ON c.id = d.course_id
                LEFT JOIN doc_versions v ON v.id = (
                    SELECT vv.id FROM doc_versions vv
                    WHERE vv.doc_id = d.id AND vv.user_id = d.user_id
                    ORDER BY vv.rowid DESC LIMIT 1
                )
                WHERE d.user_id = ? AND d.course_id = ?
                ORDER BY d.rowid DESC
                """,
                (user_id, course_id),
            )
        else:
            doc_rows = self._fetchall(
                """
                SELECT d.id AS doc_id, d.course_id, d.active_version,
                       c.title AS course_title,
                       v.id AS version_id, v.sha256, v.mime, v.original_ref,
                       v.extractor_manifest, v.status AS version_status
                FROM documents d
                JOIN courses c ON c.id = d.course_id
                LEFT JOIN doc_versions v ON v.id = (
                    SELECT vv.id FROM doc_versions vv
                    WHERE vv.doc_id = d.id AND vv.user_id = d.user_id
                    ORDER BY vv.rowid DESC LIMIT 1
                )
                WHERE d.user_id = ?
                ORDER BY d.rowid DESC
                """,
                (user_id,),
            )

        chunk_counts_rows = self._fetchall(
            """
            SELECT version_id, COUNT(*) AS chunk_count
            FROM chunks
            WHERE user_id = ?
            GROUP BY version_id
            """,
            (user_id,),
        )
        chunk_counts = {
            str(r["version_id"]): int(r["chunk_count"]) for r in chunk_counts_rows
        }
        progress_map: dict[str, dict[str, int]] = {}
        try:
            progress_map = self.runtime.ingestion.active_progress()
        except AttributeError:
            progress_map = {}

        documents = [
            {
                "doc_id": str(r["doc_id"]),
                "course_id": str(r["course_id"]),
                "course_title": str(r["course_title"]),
                "active_version": r["active_version"],
                "version_id": r["version_id"],
                "sha256": r["sha256"],
                "mime": r["mime"],
                "original_ref": r["original_ref"],
                "display_name": str(
                    (_safe_json_loads(r["extractor_manifest"], {}) or {}).get(
                        "original_filename"
                    )
                    or (r["original_ref"] or "").split("/")[-1]
                    or str(r["doc_id"]),
                ),
                "version_status": (
                    "active"
                    if (
                        r["active_version"] is not None
                        and r["version_id"] is not None
                        and str(r["active_version"]) == str(r["version_id"])
                    )
                    else (r["version_status"] or "pending")
                ),
                "chunk_count": chunk_counts.get(str(r["version_id"]), 0),
                "progress": progress_map.get(str(r["version_id"])),
                "extractor_manifest": _safe_json_loads(r["extractor_manifest"], {}),
            }
            for r in doc_rows
        ]

        fact_rows = self._fetchall(
            """
            SELECT id, kind, value_json, authority, recorded_at, source_refs_json, status, revision
            FROM facts
            WHERE user_id = ?
            ORDER BY recorded_at DESC
            LIMIT 50
            """,
            (user_id,),
        )
        facts = [
            {
                "id": str(r["id"]),
                "kind": str(r["kind"]),
                "value": _safe_json_loads(r["value_json"], {}),
                "authority": str(r["authority"]),
                "recorded_at": str(r["recorded_at"]),
                "source_refs": _safe_json_loads(r["source_refs_json"], []),
                "status": str(r["status"]),
                "revision": int(r["revision"]),
            }
            for r in fact_rows
        ]

        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "documents": documents,
                "facts": facts,
            },
        )

    def _handle_post_library_upload(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        body: dict[str, Any],
    ) -> None:
        raw_filename = str(body.get("filename") or "").strip()
        if (
            not raw_filename
            or "/" in raw_filename
            or "\\" in raw_filename
            or ".." in raw_filename
            or not _SAFE_FILENAME.match(raw_filename)
        ):
            self._send_json(
                handler,
                HTTPStatus.FORBIDDEN,
                _error_body(
                    ErrorCode.TOOL_DENIED,
                    "nome de arquivo inválido ou fora do confinamento permitido",
                    details={"filename": raw_filename},
                ),
            )
            return

        content_b64 = body.get("content_base64")
        content_text = body.get("content_text")
        if isinstance(content_b64, str):
            try:
                raw_bytes = base64.b64decode(content_b64, validate=True)
            except Exception as exc:  # noqa: BLE001
                self._send_json(
                    handler,
                    HTTPStatus.BAD_REQUEST,
                    _error_body(
                        ErrorCode.SCHEMA_INVALID,
                        f"content_base64 inválido: {exc}",
                    ),
                )
                return
        elif isinstance(content_text, str):
            raw_bytes = content_text.encode("utf-8")
        else:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    "forneça 'content_base64' ou 'content_text'",
                ),
            )
            return

        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            self._send_json(
                handler,
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                _error_body(
                    ErrorCode.RESOURCE_LIMIT,
                    f"documento excede o limite de 50 MiB ({len(raw_bytes)} bytes)",
                    details={"size_bytes": len(raw_bytes), "max_bytes": MAX_UPLOAD_BYTES},
                ),
            )
            return

        target = resolve_owned_path(
            self.runtime.data_root, user_id, f"originals/{raw_filename}"
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw_bytes)

        ingest_result_serialized: dict[str, Any] | None = None
        if body.get("auto_ingest") and body.get("course_id"):
            ingest_result_serialized = self._ingest_original_file(
                user_id,
                raw_filename,
                raw_bytes,
                str(body["course_id"]),
                activate=bool(body.get("activate", True)),
            )

        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "saved_path": str(target),
                "size_bytes": len(raw_bytes),
                "ingested": bool(
                    ingest_result_serialized
                    and ingest_result_serialized.get("status") == "completed"
                ),
                "upload": {
                    "filename": raw_filename,
                    "stored_path": str(target),
                    "relative_ref": f"originals/{raw_filename}",
                    "size_bytes": len(raw_bytes),
                },
                "ingest_turn": ingest_result_serialized,
            },
        )

    def _ingest_original_file(
        self,
        user_id: str,
        filename: str,
        raw_bytes: bytes,
        course_id: str,
        *,
        activate: bool = True,
    ) -> dict[str, Any]:
        """Ingestão completa de um arquivo pelo caminho normal do Curador
        (turno ``/ingest`` → Docling → chunks → índice → ativação).

        Compartilhado por ``/library/upload`` (auto_ingest) e pela confirmação
        de sugestões de matérias (fluxo "+Nova") — nenhum caminho paralelo de
        ingestão, mapa §6.1.
        """
        session_id = str(uuid.uuid4())
        turn_res = self.runtime.graph.run_turn(
            user_id=user_id,
            session_id=session_id,
            message=f"/ingest {filename}",
            payload={
                "data": raw_bytes,
                "course_id": course_id,
                "filename": filename,
            },
        )
        idx_info = (turn_res.output or {}).get("index") or {}
        doc_id = idx_info.get("doc_id")
        version_id = idx_info.get("version_id")
        if (
            turn_res.status == "completed"
            and doc_id
            and version_id
            and idx_info.get("version_status") == "indexed"
        ):
            retrieval = getattr(self.runtime, "retrieval", None) or getattr(
                self.runtime.graph, "_retrieval", None
            )
            embedder = getattr(self.runtime.graph, "_embedder", None)
            ingestion = getattr(self.runtime, "ingestion", None) or getattr(
                self.runtime.graph, "_ingestion", None
            )
            if retrieval is not None and embedder is not None:
                try:
                    retrieval.index_version(
                        user_id, str(doc_id), str(version_id), embedder=embedder
                    )
                except Exception as exc:  # noqa: BLE001
                    # Visível no log do servidor: falha silenciosa aqui deixava
                    # a versão 'indexed' sem chunks — eternamente "⏳ Ingerindo".
                    print(
                        json.dumps(
                            {
                                "status": "warning",
                                "where": "index_version",
                                "doc_id": str(doc_id),
                                "version_id": str(version_id),
                                "error": str(exc)[:300],
                            }
                        ),
                        flush=True,
                    )
            if ingestion is not None and activate:
                try:
                    ingestion.activate_version(user_id, str(doc_id), str(version_id))
                except Exception as exc:  # noqa: BLE001
                    print(
                        json.dumps(
                            {
                                "status": "warning",
                                "where": "activate_version",
                                "doc_id": str(doc_id),
                                "version_id": str(version_id),
                                "error": str(exc)[:300],
                            }
                        ),
                        flush=True,
                    )
        # Etiqueta o acervo (classificação rápida por sha256, migração 0010):
        # best-effort — falha aqui NÃO falha a ingestão.
        try:
            self.runtime.doc_classifier.classify_bytes_if_needed(
                filename, raw_bytes
            )
        except Exception:  # noqa: BLE001
            pass
        # Mensagem proativa de confirmação de provas (§6.3): a ingestão
        # produziu datas candidatas → a Conversa Geral recebe o card (turno
        # sistema "/exams" no thread estável da Geral — a porta principal
        # entre matérias). Best-effort: falha aqui não falha a ingestão.
        if turn_res.status == "completed" and doc_id:
            try:
                self._maybe_trigger_exam_confirmation(
                    user_id, str(doc_id), course_id
                )
            except Exception as exc:  # noqa: BLE001
                print(
                    json.dumps(
                        {
                            "status": "warning",
                            "where": "exam_confirmation_trigger",
                            "doc_id": str(doc_id),
                            "error": str(exc)[:300],
                        }
                    ),
                    flush=True,
                )
        return _serialize_turn(turn_res, session_id)

    def _maybe_trigger_exam_confirmation(
        self, user_id: str, doc_id: str, course_id: str
    ) -> dict[str, Any] | None:
        """Dispara o card de confirmação de provas na **Conversa Geral**
        (porta principal entre matérias) quando a ingestão acabou de
        produzir fatos de data ``candidate``. O card lista **todos** os
        fatos de data pendentes do usuário (fila única na Geral), com a
        matéria de origem identificada em cada linha. Com card já aguardando
        resposta e proposta inalterada, não empilha outro gate (a fila de
        Gates §6.3 segue operável); com proposta melhorada (horários do
        relatório), o card é renovado. Best-effort por design."""
        graph = self.runtime.graph
        # Relatório de Matrícula enviado antes da confirmação: extrai o
        # horário de aula e sugere horário para as provas pendentes (§6.3).
        # Best-effort — falha não impede o card.
        try:
            enriched = graph.enrich_exam_times_from_document(user_id, doc_id)
        except Exception:  # noqa: BLE001 — enriquecimento é best-effort
            enriched = 0
        pending = graph._pending_exam_facts(user_id, course_id=None, doc_id=None)
        if not pending:
            return None
        try:
            waiting = self.runtime.checkpointer.list_waiting_sessions()
        except Exception:  # noqa: BLE001 —varredura de gates é best-effort
            waiting = []
        gate_waiting = any(
            str(entry.get("session_id")) == GERAL_SESSION_ID for entry in waiting
        )
        if gate_waiting and enriched == 0:
            return None
        return self._refresh_exam_card(user_id)

    def _refresh_exam_card(self, user_id: str) -> dict[str, Any] | None:
        """Reemite o card de confirmação de provas com o estado atual dos
        fatos pendentes (fila única na Geral). Card antigo vira "resolvido"
        no histórico antes do novo ser gravado — é o que permite aceitar as
        provas **individualmente**: cada decisão retomada reemite o card com
        o restante; sem pendências, nenhum card novo é emitido. Retorna o
        turno serializado do novo card ou ``None``."""
        graph = self.runtime.graph
        pending = graph._pending_exam_facts(user_id, course_id=None, doc_id=None)
        if not pending:
            return None
        self._mark_exam_gates_resolved(user_id, GERAL_SESSION_ID)
        exam_turn = graph.run_turn(
            user_id=user_id,
            session_id=GERAL_SESSION_ID,
            message="/exams",
            payload={},
        )
        serialized = _serialize_turn(exam_turn, GERAL_SESSION_ID)
        self._record_chat_history(
            user_id,
            GERAL_SESSION_ID,
            user_message=None,
            assistant_payload=serialized,
        )
        return serialized

    def _mark_exam_gates_resolved(self, user_id: str, session_id: str) -> None:
        """Marca no histórico os cards de prova já respondidos desta sessão
        (``resolved: true``) para a UI renderizá-los como encerrados, sem
        botões. Best-effort: falha de histórico nunca derruba o turno."""
        try:
            rows = self.runtime.store.fetch_user_rows(
                "SELECT id, content_json FROM chat_messages "
                "WHERE user_id = ? AND session_id = ? AND role = 'assistant' "
                "ORDER BY rowid DESC LIMIT 200",
                (user_id, session_id),
            )
        except Exception:  # noqa: BLE001
            return
        updates: list[tuple[str, tuple[Any, ...]]] = []
        for row in rows:
            content = _safe_json_loads(row["content_json"])
            if not isinstance(content, dict) or content.get("resolved"):
                continue
            question = content.get("question")
            if (
                isinstance(question, dict)
                and question.get("kind") == "exam_confirmation"
            ):
                content["resolved"] = True
                updates.append(
                    (
                        "UPDATE chat_messages SET content_json = ? WHERE id = ?",
                        (
                            json.dumps(content, ensure_ascii=False),
                            str(row["id"]),
                        ),
                    )
                )
        if not updates:
            return
        try:
            self.runtime.store.execute_write(user_id, updates)
        except Exception:  # noqa: BLE001
            return

    def _handle_get_course_suggestions(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
    ) -> None:
        """Rascunhos de matérias pendentes de aprovação (fluxo "+Nova")."""
        suggestions = self.runtime.course_suggestions.list_pending(user_id)
        self._send_json(
            handler,
            HTTPStatus.OK,
            {"status": "ok", "suggestions": suggestions},
        )

    def _handle_post_course_suggestions(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        body: dict[str, Any],
    ) -> None:
        """Fase 2 do +Nova: agrega um batch já classificado (staging) em
        rascunhos pendentes. Body: {batch_id}."""
        batch_id = str(body.get("batch_id") or "").strip()
        if not batch_id or "/" in batch_id or ".." in batch_id:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    "campo 'batch_id' é obrigatório (vem de "
                    "/courses/suggestions/classify)",
                ),
            )
            return
        created = self.runtime.course_suggestions.aggregate_batch(user_id, batch_id)
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "suggestions": created,
                "message": (
                    f"{len(created)} matéria(s) proposta(s) — aguardando "
                    "aprovação no rail de disciplinas"
                ),
            },
        )

    def _handle_post_course_suggestion_classify(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        body: dict[str, Any],
    ) -> None:
        """Fase 1 do +Nova: um arquivo por chamada — staging + classificação
        rápida. Body: {filename, content_base64, batch_id?}."""
        raw_filename = str(body.get("filename") or "").strip()
        if (
            not raw_filename
            or "/" in raw_filename
            or "\\" in raw_filename
            or ".." in raw_filename
            or not _SAFE_FILENAME.match(raw_filename)
        ):
            self._send_json(
                handler,
                HTTPStatus.FORBIDDEN,
                _error_body(
                    ErrorCode.TOOL_DENIED,
                    "nome de arquivo inválido ou fora do confinamento permitido",
                    details={"filename": raw_filename},
                ),
            )
            return
        content_b64 = body.get("content_base64")
        if not isinstance(content_b64, str):
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    f"content_base64 ausente em '{raw_filename}'",
                ),
            )
            return
        try:
            raw_bytes = base64.b64decode(content_b64, validate=True)
        except Exception as exc:  # noqa: BLE001
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    f"content_base64 inválido em '{raw_filename}': {exc}",
                ),
            )
            return
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            self._send_json(
                handler,
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                _error_body(
                    ErrorCode.RESOURCE_LIMIT,
                    f"documento excede o limite de 50 MiB ({len(raw_bytes)} bytes)",
                    details={"size_bytes": len(raw_bytes), "max_bytes": MAX_UPLOAD_BYTES},
                ),
            )
            return
        batch_id = body.get("batch_id")
        batch_id = str(batch_id).strip() if isinstance(batch_id, str) and batch_id.strip() else None
        result = self.runtime.course_suggestions.classify_staged(
            user_id, raw_filename, raw_bytes, batch_id
        )
        self._send_json(handler, HTTPStatus.OK, {"status": "ok", **result})

    def _handle_post_library_classify_pending(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        body: dict[str, Any],
    ) -> None:
        """Backfill: classifica versões ativas do acervo sem classificação
        (uma chamada de modelo por sha256 novo; best-effort por documento)."""
        rows = self._fetchall(
            """
            SELECT v.id AS version_id, v.sha256, v.original_ref,
                   d.id AS doc_id, d.course_id
            FROM documents d
            JOIN doc_versions v ON v.doc_id = d.id AND v.user_id = d.user_id
            WHERE d.user_id = ? AND v.status IN ('active', 'indexed')
              AND v.sha256 IS NOT NULL
            GROUP BY v.sha256
            """,
            (user_id,),
        )
        classifier = self.runtime.doc_classifier
        pending = [
            r
            for r in rows
            if classifier.get_by_sha256(str(r["sha256"])) is None
        ]
        if not pending:
            self._send_json(
                handler,
                HTTPStatus.OK,
                {"status": "ok", "classified": 0, "pending": 0},
            )
            return
        data_root = pathlib.Path(self.runtime.data_root).resolve()
        user_dir = (data_root / user_id).resolve()
        classified = 0
        failed = 0
        for row in pending:
            ref = str(row["original_ref"] or "")
            target = (data_root / ref).resolve()
            try:
                target.relative_to(user_dir)
            except ValueError:
                continue
            if not target.exists():
                continue
            try:
                result = classifier.classify_bytes(ref.rsplit("/", 1)[-1], target.read_bytes())
                classified += 1
            except EduAgentError:
                failed += 1
                continue
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "classified": classified,
                "failed": failed,
                "pending": max(0, len(pending) - classified - failed),
            },
        )

    def _handle_post_course_suggestion_confirm(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        suggestion_id: str,
        body: dict[str, Any],
    ) -> None:
        """Aprova o rascunho: cria a matéria, move os arquivos de staging e
        ingere pelo caminho normal do Curador."""
        service = self.runtime.course_suggestions
        suggestion = service.get_pending(user_id, suggestion_id)
        title = str(body.get("title") or "").strip() or suggestion["title"]
        raw_topics = body.get("topics")
        topics = (
            [str(t).strip() for t in raw_topics if str(t).strip()]
            if isinstance(raw_topics, list)
            else [str(t) for t in suggestion["topics"]]
        )
        result = service.confirm(user_id, suggestion_id, title=title, topics=topics)
        self._send_json(handler, HTTPStatus.OK, {"status": "ok", **result})

    def _handle_post_library_ingest_original(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        body: dict[str, Any],
    ) -> None:
        """Ingesta um arquivo JÁ EM ``originals/`` (fluxo pós-confirmação do
        +Nova): a UI chama arquivo a arquivo — o popup fecha na hora e o
        progresso aparece no Acervo, igual ao upload da Biblioteca."""
        course_id = str(body.get("course_id") or "").strip()
        filename = str(body.get("filename") or "").strip()
        try:
            uuid.UUID(course_id)
        except ValueError:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(ErrorCode.SCHEMA_INVALID, "course_id deve ser um UUID canônico"),
            )
            return
        if (
            not filename
            or "/" in filename
            or "\\" in filename
            or ".." in filename
            or not _SAFE_FILENAME.match(filename)
        ):
            self._send_json(
                handler,
                HTTPStatus.FORBIDDEN,
                _error_body(ErrorCode.TOOL_DENIED, "nome de arquivo inválido"),
            )
            return
        course = self._fetchall(
            "SELECT id FROM courses WHERE id = ? AND user_id = ?",
            (course_id, user_id),
        )
        if not course:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(ErrorCode.SOURCE_UNRESOLVED, "disciplina não encontrada"),
            )
            return
        target = resolve_owned_path(
            self.runtime.data_root, user_id, f"originals/{filename}"
        )
        if not target.exists():
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED,
                    "arquivo ausente em originals/ (ingestão já concluída ou "
                    "arquivo removido)",
                ),
            )
            return
        raw = target.read_bytes()
        turn = self._ingest_original_file(user_id, filename, raw, course_id)
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "filename": filename,
                "ingested": bool(turn.get("status") == "completed"),
                "ingest_turn": turn,
            },
        )

    def _handle_get_course_suggestion_file(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        suggestion_id: str,
        filename: str,
    ) -> None:
        """Serve arquivo em staging (preview no popup de revisão; ownership
        verificado; Content-Disposition inline)."""
        if (
            not filename
            or "/" in filename
            or "\\" in filename
            or ".." in filename
            or not _SAFE_FILENAME.match(filename)
        ):
            self._send_json(
                handler,
                HTTPStatus.FORBIDDEN,
                _error_body(ErrorCode.TOOL_DENIED, "nome de arquivo inválido"),
            )
            return
        service = self.runtime.course_suggestions
        suggestion = service.get_pending(user_id, suggestion_id)
        known = any(
            str(meta.get("filename")) == filename
            for meta in suggestion["files"]
        )
        if not known:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED,
                    "arquivo não pertence a esta sugestão",
                ),
            )
            return
        path = service.staged_file_path(user_id, suggestion_id, filename)
        if not path.exists():
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(
                    ErrorCode.SOURCE_UNRESOLVED, "arquivo ausente no staging"
                ),
            )
            return
        mime, _ = mimetypes.guess_type(filename)
        payload = path.read_bytes()
        handler.send_response(HTTPStatus.OK)
        handler.send_header("Content-Type", mime or "application/octet-stream")
        handler.send_header("Content-Length", str(len(payload)))
        handler.send_header(
            "Content-Disposition", f'inline; filename="{filename}"'
        )
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(payload)

    def _handle_delete_course_suggestion(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        suggestion_id: str,
    ) -> None:
        self.runtime.course_suggestions.reject(user_id, suggestion_id)
        self._send_json(
            handler,
            HTTPStatus.OK,
            {"status": "ok", "rejected": suggestion_id},
        )

    def _handle_post_course_archive(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        course_id: str,
        body: dict[str, Any],
    ) -> None:
        """Arquiva (``archived: true``) ou desarquiva (``false``) uma matéria.

        Arquivar é lógico (``courses.archived_at``, migração 0009): sai do
        rail e de ``GET /courses`` default; nada de domínio é apagado.
        """
        try:
            uuid.UUID(course_id)
        except ValueError:
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(ErrorCode.SCHEMA_INVALID, "course_id deve ser um UUID canônico"),
            )
            return
        archived = body.get("archived")
        if not isinstance(archived, bool):
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    "campo 'archived' booleano é obrigatório (true = arquivar, false = desarquivar)",
                ),
            )
            return
        exists = self._fetchall(
            "SELECT id FROM courses WHERE id = ? AND user_id = ?",
            (course_id, user_id),
        )
        if not exists:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(ErrorCode.SOURCE_UNRESOLVED, "disciplina não encontrada"),
            )
            return
        stamp = datetime.now(timezone.utc).isoformat() if archived else None
        self.runtime.store.execute_write(
            user_id,
            [
                (
                    "UPDATE courses SET archived_at = ? WHERE id = ? AND user_id = ?",
                    (stamp, course_id, user_id),
                )
            ],
            bump_domain_revision=False,
        )
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "course_id": course_id,
                "archived": archived,
                "archived_at": stamp,
            },
        )

    def _handle_delete_course(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        course_id: str,
    ) -> None:
        """Exclui a matéria com cascade (tópicos, documentos, versões, chunks,
        estados de tópico — FKs §5/§15.1) e limpa originais órfãos no disco.
        Histórico de itens/tentativas/eventos é por usuário e sobrevive."""
        rows = self._fetchall(
            "SELECT title FROM courses WHERE id = ? AND user_id = ?",
            (course_id, user_id),
        )
        if not rows:
            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(ErrorCode.SOURCE_UNRESOLVED, "disciplina não encontrada"),
            )
            return
        doc_rows = self._fetchall(
            """
            SELECT v.original_ref
            FROM documents d JOIN doc_versions v
              ON v.doc_id = d.id AND v.user_id = d.user_id
            WHERE d.course_id = ? AND d.user_id = ?
            """,
            (course_id, user_id),
        )
        refs = {str(row["original_ref"] or "") for row in doc_rows}
        self.runtime.store.execute_write(
            user_id,
            [("DELETE FROM courses WHERE id = ? AND user_id = ?", (course_id, user_id))],
        )
        data_root = pathlib.Path(self.runtime.data_root).resolve()
        user_dir = (data_root / user_id).resolve()
        removed = 0
        for ref in refs:
            if not ref:
                continue
            remaining = self._fetchall(
                "SELECT 1 FROM doc_versions WHERE user_id = ? AND original_ref = ? LIMIT 1",
                (user_id, ref),
            )
            if remaining:
                continue
            target = (data_root / ref).resolve()
            try:
                target.relative_to(user_dir)
            except ValueError:
                continue
            target.unlink(missing_ok=True)
            removed += 1
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "deleted_course": course_id,
                "originals_removed": removed,
            },
        )

    def _handle_get_flashcards(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        *,
        course_id: str | None = None,
    ) -> None:
        item_rows = self._fetchall(
            """
            SELECT i.id, i.family_id, i.prompt, i.answer_ref, i.rubric_ref, i.source_refs_json,
                   a.help_level, a.revealed
            FROM items i
            LEFT JOIN attempts a ON a.item_id = i.id AND a.user_id = i.user_id
            WHERE i.user_id = ?
            ORDER BY i.rowid DESC
            LIMIT 40
            """,
            (user_id,),
        )
        chunk_rows = self._fetchall(
            """
            SELECT c.id, c.text, v.doc_id, d.course_id, co.title AS course_title
            FROM chunks c
            JOIN doc_versions v ON v.id = c.version_id AND v.user_id = c.user_id
            JOIN documents d ON d.id = v.doc_id AND d.user_id = c.user_id
            JOIN courses co ON co.id = d.course_id
            WHERE c.user_id = ?
            ORDER BY c.rowid DESC
            LIMIT 25
            """,
            (user_id,),
        )

        cards: list[dict[str, Any]] = []
        for ir in item_rows:
            answer_data, rubric = self._resolve_item_answer_and_rubric(
                user_id, ir["answer_ref"], ir["rubric_ref"]
            )
            source_refs = _safe_json_loads(ir["source_refs_json"], [])
            # Separação estrita Frente/Verso: o verso sintetiza os critérios públicos
            # da rubrica e só inclui gabarito literal se o item já tiver sido revelado.
            revealed = bool(ir["revealed"])
            help_level = _normalize_help_level(ir["help_level"])
            criteria_summary = "; ".join(
                str(c.get("description") or "")
                for c in (rubric if isinstance(rubric, list) else [])
                if isinstance(c, dict) and c.get("description")
            )
            back_content = (
                str(answer_data)
                if (revealed or help_level == "L3") and answer_data is not None
                else (
                    criteria_summary
                    or "Verifique sua explicação contra a fonte citada antes de revelar a resposta completa no modo Prática."
                )
            )
            cards.append(
                {
                    "id": f"card-item-{ir['id']}",
                    "kind": "item_review",
                    "front": str(ir["prompt"]),
                    "back": back_content,
                    "revealed": revealed or help_level == "L3",
                    "source_refs": source_refs,
                    "course_id": course_id,
                }
            )

        for cr in chunk_rows:
            if course_id and str(cr["course_id"]) != course_id:
                continue
            text = str(cr["text"]).strip()
            if not text:
                continue
            cards.append(
                {
                    "id": f"card-chunk-{cr['id']}",
                    "kind": "concept_recall",
                    "front": f"[{cr['course_title']}] Explique com suas próprias palavras (Método Feynman) o conceito central do trecho #{str(cr['id'])[:8]}:",
                    "back": text,
                    "revealed": False,
                    "source_refs": [
                        {"doc_id": str(cr["doc_id"]), "chunk_id": str(cr["id"])}
                    ],
                    "course_id": str(cr["course_id"]),
                }
            )

        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "flashcards": cards,
                "total": len(cards),
            },
        )

    def _handle_get_search(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        query_text: str,
    ) -> None:
        q = query_text.strip()
        if not q:
            self._send_json(
                handler,
                HTTPStatus.OK,
                {"status": "ok", "query": "", "results": []},
            )
            return
        like_pat = f"%{q}%"
        results: list[dict[str, Any]] = []

        course_rows = self._fetchall(
            "SELECT id, title FROM courses WHERE user_id = ? AND title LIKE ? LIMIT 10",
            (user_id, like_pat),
        )
        for r in course_rows:
            results.append(
                {
                    "kind": "course",
                    "id": str(r["id"]),
                    "title": str(r["title"]),
                    "snippet": f"Disciplina: {r['title']}",
                }
            )

        topic_rows = self._fetchall(
            """
            SELECT t.id, t.course_id, t.title, c.title AS course_title
            FROM topics t
            JOIN courses c ON c.id = t.course_id
            WHERE c.user_id = ? AND t.title LIKE ?
            LIMIT 10
            """,
            (user_id, like_pat),
        )
        for r in topic_rows:
            results.append(
                {
                    "kind": "topic",
                    "id": str(r["id"]),
                    "course_id": str(r["course_id"]),
                    "title": str(r["title"]),
                    "snippet": f"Tópico em {r['course_title']}",
                }
            )

        chunk_rows = self._fetchall(
            """
            SELECT c.id, c.text, v.doc_id
            FROM chunks c
            JOIN doc_versions v ON v.id = c.version_id AND v.user_id = c.user_id
            WHERE c.user_id = ? AND c.text LIKE ?
            LIMIT 10
            """,
            (user_id, like_pat),
        )
        for r in chunk_rows:
            results.append(
                {
                    "kind": "chunk",
                    "id": str(r["id"]),
                    "doc_id": str(r["doc_id"]),
                    "title": f"Evidência #{str(r['id'])[:8]}",
                    "snippet": str(r["text"])[:160],
                }
            )

        self._send_json(
            handler,
            HTTPStatus.OK,
            {"status": "ok", "query": q, "results": results},
        )

    def _handle_post_settings_timezone(
        self,
        handler: BaseHTTPRequestHandler,
        user_id: str,
        body: dict[str, Any],
    ) -> None:
        raw_tz = body.get("timezone")
        source = str(body.get("source") or "user_manual").strip() or "user_manual"
        if raw_tz is None or not str(raw_tz).strip():
            self._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                _error_body(
                    ErrorCode.SCHEMA_INVALID,
                    "campo 'timezone' é obrigatório (ex.: 'America/Sao_Paulo')",
                ),
            )
            return
        validated_tz = validate_iana_timezone(str(raw_tz))
        assert validated_tz is not None
        self.runtime.store.execute_write(
            user_id,
            [("UPDATE users SET timezone = ? WHERE id = ?", (validated_tz, user_id))],
            bump_domain_revision=False,
        )
        if self.runtime.config is not None:
            self.runtime.config["timezone"] = validated_tz
            self.runtime.config["timezone_source"] = source
        self._send_json(
            handler,
            HTTPStatus.OK,
            {
                "status": "ok",
                "user_id": user_id,
                "timezone": validated_tz,
                "timezone_source": source,
            },
        )

    def _handle_post(self, handler: BaseHTTPRequestHandler) -> None:
        user_id = self._require_user(handler)
        if user_id is None:
            return
        body = self._read_json_body(handler)
        if body is None:
            return
        path = urlparse(handler.path).path.rstrip("/")

        try:
            if path == "/courses":
                self._handle_post_courses(handler, user_id, body)
                return

            if path == "/courses/suggestions":
                self._handle_post_course_suggestions(handler, user_id, body)
                return

            if path == "/courses/suggestions/classify":
                self._handle_post_course_suggestion_classify(
                    handler, user_id, body
                )
                return

            if path == "/library/classify-pending":
                self._handle_post_library_classify_pending(
                    handler, user_id, body
                )
                return

            if path.startswith("/courses/") and path.endswith("/archive"):
                course_id = path[len("/courses/") : -len("/archive")]
                self._handle_post_course_archive(handler, user_id, course_id, body)
                return

            if path.startswith("/courses/suggestions/") and path.endswith(
                "/confirm"
            ):
                suggestion_id = path[len("/courses/suggestions/") : -len("/confirm")]
                self._handle_post_course_suggestion_confirm(
                    handler, user_id, suggestion_id, body
                )
                return

            if path == "/settings/timezone":
                self._handle_post_settings_timezone(handler, user_id, body)
                return

            if path == "/library/upload":
                self._handle_post_library_upload(handler, user_id, body)
                return

            if path == "/library/ingest-original":
                self._handle_post_library_ingest_original(handler, user_id, body)
                return

            if path == "/turns":
                session_id = str(body.get("session_id") or uuid.uuid4())
                message = str(body.get("message") or "")
                payload = body.get("payload")
                if payload is not None and not isinstance(payload, dict):
                    self._send_json(
                        handler,
                        HTTPStatus.BAD_REQUEST,
                        _error_body(
                            ErrorCode.SCHEMA_INVALID,
                            "campo 'payload' deve ser objeto JSON",
                        ),
                    )
                    return
                intent = body.get("intent")
                result = self.runtime.graph.run_turn(
                    user_id=user_id,
                    session_id=session_id,
                    message=message,
                    payload=dict(payload or {}),
                    intent=str(intent) if intent else None,
                )
                serialized = _serialize_turn(result, session_id)
                self._record_chat_history(
                    user_id,
                    session_id,
                    user_message=message,
                    assistant_payload=serialized,
                )
                self._send_json(handler, HTTPStatus.OK, serialized)
                return

            # Confirmação/correção/rejeição de fatos (§6.3): superfície
            # auditável — passa por CuratorAgent.set_fact_status com a
            # autoridade do usuário (user_confirms / user_direct).
            if path.startswith("/facts/"):
                self._handle_post_facts(handler, user_id, path, body)
                return

            # /turns/{session_id}/resume ou /turns/{session_id}/cancel
            parts = [p for p in path.split("/") if p]
            if len(parts) == 3 and parts[0] == "turns" and parts[2] in ("resume", "cancel"):
                session_id = parts[1]
                action = parts[2]
                if action == "cancel":
                    result = self.runtime.graph.run_turn(
                        user_id=user_id,
                        session_id=session_id,
                        message="/cancel",
                        cancel_requested=True,
                        payload={
                            "cancel_activity": bool(body.get("cancel_activity"))
                        },
                    )
                    serialized = _serialize_turn(result, session_id)
                    self._record_chat_history(
                        user_id,
                        session_id,
                        user_message=None,
                        assistant_payload=serialized,
                    )
                    self._send_json(handler, HTTPStatus.OK, serialized)
                    return
                resume_payload = body.get("resume", body)
                result = self.runtime.graph.resume_turn(
                    session_id=session_id,
                    resume=resume_payload,
                    user_id=user_id,
                )
                serialized = _serialize_turn(result, session_id)
                self._record_chat_history(
                    user_id,
                    session_id,
                    user_message=(
                        str(resume_payload.get("text"))
                        if isinstance(resume_payload, dict)
                        and resume_payload.get("text")
                        else None
                    ),
                    assistant_payload=serialized,
                )
                # Gate consumido com decisão final (não waiting, não failed):
                # cards de prova anteriores desta sessão viram "resolvidos".
                if serialized.get("status") not in (
                    "waiting",
                    "waiting_student",
                    "failed",
                ):
                    self._mark_exam_gates_resolved(user_id, session_id)
                    # Aceitação individual (§6.3): uma decisão no card de
                    # provas reemite o card com as provas restantes — sem
                    # pendências, nenhum card novo é emitido.
                    if serialized.get("intent") == "exam_confirm":
                        try:
                            self._refresh_exam_card(user_id)
                        except Exception as exc:  # noqa: BLE001
                            print(
                                json.dumps(
                                    {
                                        "status": "warning",
                                        "where": "exam_card_refresh",
                                        "error": str(exc)[:300],
                                    }
                                ),
                                flush=True,
                            )
                self._send_json(handler, HTTPStatus.OK, serialized)
                return

            self._send_json(
                handler,
                HTTPStatus.NOT_FOUND,
                _error_body(ErrorCode.SOURCE_UNRESOLVED, f"rota POST desconhecida: {path}"),
            )
        except EduAgentError as exc:
            self._send_json(
                handler,
                HTTP_STATUS_BY_ERROR.get(exc.code, 500),
                {"status": "failed", "error": exc.to_dict()},
            )
        except Exception as exc:  # noqa: BLE001
            self._send_json(
                handler,
                HTTPStatus.INTERNAL_SERVER_ERROR,
                _error_body(
                    ErrorCode.INTERNAL_FAILURE,
                    f"falha interna da API: {type(exc).__name__}: {exc}",
                ),
            )

    def _handle_delete(self, handler: BaseHTTPRequestHandler, *args) -> None:
        user_id = self._require_user(handler)
        if user_id is None:
            return
        path = urlparse(handler.path).path.rstrip("/")
        parts = [part for part in path.split("/") if part]
        try:
            if len(parts) == 2 and parts[0] == "documents":
                self._handle_delete_document(handler, user_id, parts[1])
                return
            if len(parts) == 2 and parts[0] == "courses":
                self._handle_delete_course(handler, user_id, parts[1])
                return
            if (
                len(parts) == 3
                and parts[0] == "courses"
                and parts[1] == "suggestions"
            ):
                self._handle_delete_course_suggestion(handler, user_id, parts[2])
                return
        except EduAgentError as exc:
            self._send_json(
                handler,
                HTTP_STATUS_BY_ERROR.get(exc.code, 500),
                {"status": "failed", "error": exc.to_dict()},
            )
            return
        self._send_json(
            handler,
            HTTPStatus.NOT_FOUND,
            _error_body(ErrorCode.SOURCE_UNRESOLVED, f"rota não encontrada: {path}"),
        )


def serve_ui_forever(
    context: RuntimeContext,
    *,
    host: str = "127.0.0.1",
    port: int = 8080,
    open_browser: bool = False,
) -> int:
    """Inicia a LoopbackAPI servindo a Interface Gráfica Local até Ctrl+C."""
    server = LoopbackAPI(context, host=host, port=port)
    bound_host, bound_port = server.start()
    url = f"http://{bound_host}:{bound_port}/"
    print(
        json.dumps(
            {
                "status": "listening",
                "service": "eduagent-loopback-ui",
                "url": url,
                "host": bound_host,
                "port": bound_port,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass
    try:
        if server._thread is not None:
            while server._thread.is_alive():
                server._thread.join(timeout=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m eduagent.api",
        description="Servidor HTTP loopback + Interface Gráfica Local do EduAgent-OS v0.1",
    )
    parser.add_argument("--data-root", default="data", help="Diretório raiz de dados")
    parser.add_argument("--user", default=None, help="UUID canônico para garantir usuário inicial")
    parser.add_argument("--host", default="127.0.0.1", help="Host loopback (127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="Porta TCP local (default: 8080)")
    parser.add_argument("--open-browser", action="store_true", help="Abre navegador automaticamente")
    parser.add_argument(
        "--model-url",
        default=None,
        help=(
            "URL OpenAI-compatible do runtime do modelo (ex.: "
            "http://127.0.0.1:8081/v1); sem ela a UI roda sem geração "
            "(MODEL_NOT_ADMITTED bloqueia a tutoria, mapa §3.1)"
        ),
    )
    parser.add_argument(
        "--model-id",
        default="bonsai-27b-ada",
        help="ID do modelo no runtime (default: bonsai-27b-ada)",
    )
    parser.add_argument(
        "--model-label",
        default=None,
        help=(
            "rótulo exibido no banner de gates da UI (ex.: 'GLM-5.3-Flash "
            "Admitido'); default deriva do --model-id"
        ),
    )
    parser.add_argument(
        "--embedder-dir",
        default=None,
        help=(
            "diretório do BGE-M3 local (mapa §6.5); sem ele, a rota "
            "ask/practice recusa com SOURCE_UNRESOLVED"
        ),
    )
    parser.add_argument(
        "--model-capabilities",
        choices=("manifest", "off"),
        default="manifest",
        help=(
            "origem da capacidade json_schema alegada ao runtime: 'manifest' "
            "lê do manifesto congelado (gate G5, válido para o runtime Bonsai "
            "verificado); 'off' não alega capacidade verificada (use para "
            "runtimes não cobertos pelo manifesto, ex.: GLM/sglang) — "
            "fail-closed, mapa §3.1"
        ),
    )
    args = parser.parse_args(argv)

    # Backend do modelo (mapa §3.1): capacidade json_schema lida do manifesto
    # congelado e verificada por hash (gate G5 da task 002); sem manifesto a
    # capacidade NÃO é presumida — mesmo contrato da CLI (cli.py).
    backend = None
    if args.model_url:
        from eduagent.services.model_adapter import ModelAdapter, RuntimeCapabilities

        manifest_path = pathlib.Path("manifest.json")
        json_schema = False
        evidence = "não verificada — sem manifesto"
        if args.model_capabilities == "manifest" and manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                caps = (manifest.get("capacidades") or {}).get("json_schema") or {}
                json_schema = bool(caps.get("suportada"))
                evidence = f"manifesto congelado ({manifest_path})"
            except (OSError, json.JSONDecodeError):
                pass
        backend = ModelAdapter(
            base_url=args.model_url,
            model_id=args.model_id,
            capabilities=RuntimeCapabilities(
                json_schema=json_schema,
                json_schema_evidence=evidence,
            ),
        )
        backend.label = args.model_label or args.model_id

    embedder = None
    if args.embedder_dir:
        from eduagent.services.retrieval import BgeM3Embedder

        embedder = BgeM3Embedder(args.embedder_dir)

    ctx = RuntimeContext.open(args.data_root, backend=backend, embedder=embedder)
    try:
        if args.user:
            ctx.store.ensure_user(str(uuid.UUID(args.user)))
        else:
            existing = ctx.store.fetch_user_rows("SELECT id FROM users LIMIT 1")
            if not existing:
                default_uid = "00000000-0000-0000-0000-000000000001"
                ctx.store.ensure_user(default_uid)
                ctx.store.execute_write(
                    default_uid,
                    [
                        (
                            "INSERT OR IGNORE INTO courses(id, user_id, title) VALUES (?, ?, ?)",
                            (
                                "00000000-0000-0000-0000-000000000021",
                                default_uid,
                                "MO810 — Sistemas Multiagente",
                            ),
                        ),
                        (
                            "INSERT OR IGNORE INTO topics(id, course_id, title) VALUES (?, ?, ?)",
                            (
                                "00000000-0000-0000-0000-000000000011",
                                "00000000-0000-0000-0000-000000000021",
                                "Arquitetura Cognitiva e Orquestração LangGraph",
                            ),
                        ),
                    ],
                    bump_domain_revision=False,
                )
        return serve_ui_forever(
            ctx,
            host=args.host,
            port=args.port,
            open_browser=args.open_browser,
        )
    finally:
        ctx.close()


__all__ = ["DEFAULT_PORT", "LoopbackAPI", "main", "serve_ui_forever"]


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
