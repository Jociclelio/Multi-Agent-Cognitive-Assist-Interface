"""Sonda comparativa controlada: non-thinking vs thinking em Bonsai 2 27B.

Responde empiricamente à pendência do manifest.json (mapa §3.1; MO810 A9):
compara custo (tokens, latência) e aderência a JSON/oráculo entre
``NON_THINKING_SAMPLER`` e ``THINKING_SAMPLER`` no servidor local em GPU.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eduagent.services.model_adapter import (
    ModelAdapter,
    ModelAdapterError,
    NON_THINKING_SAMPLER,
    RuntimeCapabilities,
    Sampler,
    THINKING_SAMPLER,
)

PROMPTS: list[dict[str, Any]] = [
    {
        "id": "classify_json",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Classifique a intenção em JSON estrito no campo 'intent' "
                    "usando um valor entre: ask, practice, plan, export, cancel."
                ),
            },
            {
                "role": "user",
                "content": "Quero organizar meu cronograma de estudos desta semana.",
            },
        ],
        "schema": {
            "type": "object",
            "properties": {"intent": {"type": "string"}},
            "required": ["intent"],
            "additionalProperties": False,
        },
        "oracle": lambda obj: obj.get("intent") == "plan",
    },
    {
        "id": "tutor_explain_json",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Responda somente com base na evidência e retorne JSON com "
                    "campos 'answer' e 'citations' (lista de IDs)."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Evidência [src-1]: O commit idempotente exige operation_id "
                    "persistido na mesma transação SQLite WAL antes do recibo.\n"
                    "Pergunta: O que evita reaplicação em um retry?"
                ),
            },
        ],
        "schema": {
            "type": "object",
            "properties": {
                "answer": {"type": "string"},
                "citations": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["answer", "citations"],
            "additionalProperties": False,
        },
        "oracle": lambda obj: (
            "operation_id" in str(obj.get("answer", ""))
            and "src-1" in [str(c) for c in (obj.get("citations") or [])]
        ),
    },
    {
        "id": "planner_extract_json",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Extraia a demanda em JSON com 'title' (str), 'duration_min' "
                    "(int) e 'deadline' (str YYYY-MM-DD)."
                ),
            },
            {
                "role": "user",
                "content": "Entrega da Lista 2 de MO810 em 2026-12-10; estimativa de 180 minutos.",
            },
        ],
        "schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "duration_min": {"type": "integer"},
                "deadline": {"type": "string"},
            },
            "required": ["title", "duration_min", "deadline"],
            "additionalProperties": False,
        },
        "oracle": lambda obj: (
            obj.get("duration_min") == 180
            and str(obj.get("deadline")) == "2026-12-10"
        ),
    },
    {
        "id": "reasoning_capacity_check",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Analise a viabilidade e devolva JSON estrito com 'feasible' "
                    "(boolean), 'margin_min' (integer = disponivel - necessario) "
                    "e 'justification' (string)."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Disponibilidade total: segunda 120 min, terca 150 min, quarta 120 min. "
                    "Atividades obrigatorias ate quarta: A1 (180 min), A2 (150 min), A3 (90 min)."
                ),
            },
        ],
        "schema": {
            "type": "object",
            "properties": {
                "feasible": {"type": "boolean"},
                "margin_min": {"type": "integer"},
                "justification": {"type": "string"},
            },
            "required": ["feasible", "margin_min", "justification"],
            "additionalProperties": False,
        },
        "oracle": lambda obj: (
            obj.get("feasible") is False and obj.get("margin_min") == -30
        ),
    },
]


def main() -> int:
    adapter = ModelAdapter(
        base_url="http://127.0.0.1:8079/v1",
        model_id="bonsai2-ptq1-0",
        capabilities=RuntimeCapabilities(
            json_schema=True,
            json_schema_evidence="gate G5 PASS local GPU",
        ),
    )
    modes = {
        "non_thinking": Sampler(
            temperature=NON_THINKING_SAMPLER.temperature,
            top_p=NON_THINKING_SAMPLER.top_p,
            top_k=NON_THINKING_SAMPLER.top_k,
            min_p=NON_THINKING_SAMPLER.min_p,
            presence_penalty=NON_THINKING_SAMPLER.presence_penalty,
            repeat_penalty=NON_THINKING_SAMPLER.repeat_penalty,
            max_tokens=1024,
            thinking=False,
        ),
        "thinking": Sampler(
            temperature=THINKING_SAMPLER.temperature,
            top_p=THINKING_SAMPLER.top_p,
            top_k=THINKING_SAMPLER.top_k,
            min_p=THINKING_SAMPLER.min_p,
            presence_penalty=THINKING_SAMPLER.presence_penalty,
            repeat_penalty=THINKING_SAMPLER.repeat_penalty,
            max_tokens=1024,
            thinking=True,
        ),
    }

    trials: list[dict[str, Any]] = []
    summary_by_mode: dict[str, dict[str, Any]] = {}
    for mode_name, sampler in modes.items():
        latencies: list[float] = []
        prompt_toks: list[int] = []
        comp_toks: list[int] = []
        think_chars: list[int] = []
        json_ok = 0
        oracle_ok = 0
        for item in PROMPTS:
            t0 = time.monotonic()
            err: str | None = None
            parsed: dict[str, Any] | None = None
            text = ""
            thinking_txt = ""
            p_tok = 0
            c_tok = 0
            finish_reason = ""
            try:
                res = adapter.generate(
                    messages=item["messages"],
                    schema=item["schema"],
                    sampler=sampler,
                    deadline=90.0,
                    seed=42,
                )
                text = res.text
                thinking_txt = res.thinking or ""
                p_tok = res.prompt_tokens
                c_tok = res.completion_tokens
                finish_reason = res.finish_reason
                parsed = json.loads(text)
                is_json = isinstance(parsed, dict)
            except (ModelAdapterError, json.JSONDecodeError) as exc:
                err = str(exc)
                is_json = False
            elapsed = round(time.monotonic() - t0, 3)
            passed = bool(is_json and parsed is not None and item["oracle"](parsed))
            if is_json:
                json_ok += 1
            if passed:
                oracle_ok += 1
            latencies.append(elapsed)
            prompt_toks.append(p_tok)
            comp_toks.append(c_tok)
            think_chars.append(len(thinking_txt))
            trials.append(
                {
                    "mode": mode_name,
                    "prompt_id": item["id"],
                    "elapsed_s": elapsed,
                    "prompt_tokens": p_tok,
                    "completion_tokens": c_tok,
                    "thinking_chars": len(thinking_txt),
                    "finish_reason": finish_reason,
                    "json_valid": is_json,
                    "oracle_passed": passed,
                    "error": err,
                }
            )
        n = len(PROMPTS)
        summary_by_mode[mode_name] = {
            "n_prompts": n,
            "json_valid_count": json_ok,
            "oracle_passed_count": oracle_ok,
            "mean_elapsed_s": round(sum(latencies) / n, 3),
            "total_prompt_tokens": sum(prompt_toks),
            "total_completion_tokens": sum(comp_toks),
            "mean_thinking_chars": round(sum(think_chars) / n, 1),
        }

    report = {
        "schema_version": "1.0",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "model_id": "bonsai2-ptq1-0",
        "seed": 42,
        "max_tokens": 1024,
        "summary_by_mode": summary_by_mode,
        "trials": trials,
    }
    out = Path("eval/evidencias-fase4/sonda-thinking-vs-nonthinking.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary_by_mode, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
