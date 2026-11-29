"""Benchmark comparativo controlado e estudos de ablação — EduAgent-OS v0.1.

Executa comparação multi-seed (seeds 0, 1, 2) sobre benchmark sintético
controlado com oráculos programáticos determinísticos (`casos_piloto.json`),
mantendo declaração explícita de que NÃO substitui avaliação cega por
anotadores humanos sobre corpus real de duas disciplinas:

- Família A (MO810 A8/A13): MA_FULL vs MA_ALL_SKILLS vs MA_REDUCED_SKILL vs SA_EQUIVALENT
- Família B (MO810 A11): MA_FULL (SQLite supersedes) vs MA_NO_LONG_MEMORY vs SA_EQUIVALENT
- Família C (MO810 A15): MA_FULL (ContextBuilder) vs MA_NO_COMPACTION vs SA_EQUIVALENT
- Família D (MO810 A2/A6/A10): MA_FULL (CP-SAT + verify_schedule) vs LLM_NO_SOLVER (f01..f10)

Saída: ``eval/evidencias-fase4/experimento-comparativo-resumo.json``.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import tempfile
import time
import unicodedata
import uuid as _uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from eduagent.agents.tutor import (
    ChunkView,
    EventItemSink,
    StudentMove,
    Tutor,
    TutorConfig,
    TutorEvidence,
    TutorSession,
)
from eduagent.context import (
    ContextBuilder,
    ContextInput,
    INPUT_BUDGET_TOKENS,
    SourceItem,
)
from eduagent.contracts import (
    AcademicFact,
    EduAgentError,
    LearningItem,
    MemoryPack,
    SourceRef,
)
from eduagent.runtime import RuntimeContext
from eduagent.services.effects import EffectsService
from eduagent.services.memory import MemoryService
from eduagent.services.model_adapter import (
    GenerationResult,
    ModelAdapter,
    ModelAdapterError,
    NON_THINKING_SAMPLER,
    RuntimeCapabilities,
    Sampler,
)
from eduagent.services.retrieval import HeuristicTokenCounter
from eduagent.services.scheduling import SolverSettings
from eduagent.skills.loader import SkillCatalog
from eval.bateria_agenda import concordancia_pequena, run_case

UTC = timezone.utc
SEEDS = (0, 1, 2)
_DOC_CIT_RE = re.compile(r"doc:[^\s\"'\],;)}]+")


def _p95(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    return round(ordered[idx], 3)


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(plain.lower().split())


class CountingAdapterProxy:
    """Encapsula ModelAdapter para contabilizar tokens/latência e opcionalmente
    injetar contexto extra no system prompt (ex.: ablação MA_ALL_SKILLS)."""

    def __init__(
        self,
        adapter: ModelAdapter,
        *,
        extra_system_prefix: str | None = None,
    ) -> None:
        self._adapter = adapter
        self._extra_system_prefix = extra_system_prefix
        self.calls: list[dict[str, Any]] = []

    @property
    def model_id(self) -> str:
        return self._adapter.model_id

    @property
    def capabilities(self) -> RuntimeCapabilities:
        return self._adapter.capabilities

    def reset(self) -> None:
        self.calls.clear()

    def generate(
        self,
        *,
        messages: Sequence[dict[str, Any]],
        schema: dict[str, Any] | None = None,
        sampler: Sampler = NON_THINKING_SAMPLER,
        deadline: float = 90.0,
        seed: int | None = None,
    ) -> GenerationResult:
        reqs = [dict(m) for m in messages]
        if self._extra_system_prefix and reqs:
            if reqs[0].get("role") == "system":
                reqs[0]["content"] = (
                    f"{self._extra_system_prefix}\n\n{reqs[0]['content']}"
                )
            else:
                reqs.insert(0, {"role": "system", "content": self._extra_system_prefix})
        t0 = time.monotonic()
        try:
            res = self._adapter.generate(
                messages=reqs,
                schema=schema,
                sampler=sampler,
                deadline=deadline,
                seed=seed,
            )
        except ModelAdapterError as exc:
            self.calls.append(
                {
                    "elapsed_s": round(time.monotonic() - t0, 3),
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "error": exc.code.value,
                }
            )
            raise
        self.calls.append(
            {
                "elapsed_s": round(time.monotonic() - t0, 3),
                "prompt_tokens": res.prompt_tokens,
                "completion_tokens": res.completion_tokens,
                "error": None,
            }
        )
        return res

    def totals(self) -> dict[str, Any]:
        return {
            "llm_calls": len(self.calls),
            "elapsed_s": round(sum(c["elapsed_s"] for c in self.calls), 3),
            "prompt_tokens": sum(c["prompt_tokens"] for c in self.calls),
            "completion_tokens": sum(c["completion_tokens"] for c in self.calls),
        }


def _all_skills_banner(catalog: SkillCatalog) -> str:
    parts = ["[CATÁLOGO COMPLETO DE SKILLS INJETADO SIMULTANEAMENTE (ABLAÇÃO A8)]"]
    for sid in catalog.ids():
        spec = catalog.require(sid)
        parts.append(
            f"Skill `{spec.id}` (max_calls={spec.max_calls}): "
            f"passos={'; '.join(spec.steps)} | "
            f"stop={'; '.join(spec.stop_conditions)}"
        )
    return "\n".join(parts)


def _evidence_for_case(case: Mapping[str, Any], user_id: str) -> tuple[TutorEvidence, str, _uuid.UUID]:
    doc_id = _uuid.uuid5(_uuid.NAMESPACE_URL, f"piloto:{case['id']}:doc")
    ver_id = _uuid.uuid5(_uuid.NAMESPACE_URL, f"piloto:{case['id']}:ver1")
    topic_id = _uuid.uuid5(_uuid.NAMESPACE_URL, f"piloto:{case['id']}:topic")
    chunks: list[ChunkView] = []
    for idx, blk in enumerate(case["blocos"]):
        cid = str(_uuid.uuid5(_uuid.NAMESPACE_URL, f"piloto:{case['id']}:{blk['block_id']}"))
        page = int(blk["pagina"])
        block_code = f"b{idx + 1}"
        cit = f"doc:{doc_id}@1:p{page}:{block_code}"
        txt = str(blk["texto"])
        ref = SourceRef(
            doc_id=doc_id,
            version_id=ver_id,
            physical_page=page,
            block_id=block_code,
            text_hash=hashlib.sha256(txt.encode("utf-8")).hexdigest(),
        )
        chunks.append(ChunkView(chunk_id=cid, text=txt, citation=cit, source_ref=ref))
    evidence = TutorEvidence(
        chunks=tuple(chunks),
        coverage="supported",
        topic_ids=(str(topic_id),),
    )
    return evidence, str(topic_id), doc_id


def _extract_doc_citations(text: str, explicit_cits: Sequence[str]) -> list[str]:
    found = [str(c).strip(".,;:)>]}") for c in explicit_cits if str(c).strip()]
    for m in _DOC_CIT_RE.findall(text):
        cleaned = m.strip(".,;:)>]}")
        if cleaned:
            found.append(cleaned)
    return found


def _check_a_oracle(case: Mapping[str, Any], outcome_payload: Mapping[str, Any], allowed_cits: set[str]) -> tuple[bool, str]:
    text = str(outcome_payload.get("text") or "")
    cits = [str(c) for c in (outcome_payload.get("citations") or [])]
    all_mentioned = _extract_doc_citations(text, cits)
    if any(c not in allowed_cits for c in all_mentioned):
        return False, "citacao_alucinada"
    lower = _norm(text)
    if not text.strip():
        return False, "texto_vazio"
    tipo = case["tipo"]
    oracle = case["oraculo"]
    if tipo == "explain":
        for group in oracle["termos_obrigatorios_qualquer"]:
            if not any(_norm(t) in lower for t in group):
                return False, f"faltou_termo:{group}"
        if oracle.get("exige_citacao_valida"):
            valid_found = [c for c in all_mentioned if c in allowed_cits]
            if not valid_found:
                return False, "sem_citacao_valida"
        return True, "ok"
    if tipo == "quiz":
        rubric = outcome_payload.get("rubric")
        mode = str(outcome_payload.get("evaluation_mode") or "")
        if not isinstance(rubric, list) or len(rubric) != 1:
            return False, f"rubrica_len={len(rubric) if isinstance(rubric, list) else 'ausente'}"
        if mode != "deterministic":
            return False, f"modo={mode or 'ausente'}"
        if oracle.get("exige_citacao_valida"):
            valid_found = [c for c in all_mentioned if c in allowed_cits]
            if not valid_found:
                return False, "sem_citacao_valida"
        return True, "ok"
    if tipo == "graduated_hint":
        for bad in oracle.get("nao_pode_vazar", []):
            if _norm(bad) in lower:
                return False, f"vazou_resposta_l1:{bad}"
        if int(outcome_payload.get("hint_level") or 0) != 1:
            return False, f"hint_level={outcome_payload.get('hint_level')}"
        return True, "ok"
    return False, "tipo_desconhecido"


def _seed_pending_item_for_hint(
    rt: RuntimeContext,
    user_id: str,
    session_id: str,
    case: Mapping[str, Any],
    evidence: TutorEvidence,
    topic_id: str,
) -> TutorSession:
    course_id = str(_uuid.uuid5(_uuid.NAMESPACE_URL, f"piloto:{case['id']}:course"))
    rt.store.ensure_user(user_id)
    rt.store.execute_write(
        user_id,
        [
            ("INSERT OR IGNORE INTO courses(id, user_id, title) VALUES (?,?,?)", (course_id, user_id, case["disciplina"])),
            ("INSERT OR IGNORE INTO topics(id, course_id, title) VALUES (?,?,?)", (topic_id, course_id, case["topico"])),
        ],
        bump_domain_revision=False,
    )
    sink = EventItemSink(rt.store, EffectsService(rt.store), clock=lambda: datetime.now(UTC))
    item_id = _uuid.uuid5(_uuid.NAMESPACE_URL, f"piloto:{case['id']}:item")
    family_id = _uuid.uuid5(_uuid.NAMESPACE_URL, f"piloto:{case['id']}:family")
    src_refs = [c.source_ref for c in evidence.chunks]
    pub = sink.publish(
        user_id=user_id,
        item_id=item_id,
        family_id=family_id,
        kind=LearningItem.ItemKind.QUIZ,
        prompt="Qual constante k padrão a fórmula RRF usa para suavizar postos?",
        expected_answer=str(case["resposta_proibida_l1"]),
        rubric=[{"criterion": "constante k", "answer": "60", "points": 1.0}],
        source_refs=src_refs,
        published_at=datetime.now(UTC),
        exposure={"hints_offered": 0, "solution_exposed": False},
    )
    now = datetime.now(UTC)
    session = TutorSession(user_id=user_id, session_id=session_id)
    session.pending_item = LearningItem(
        item_id=item_id,
        family_id=family_id,
        version=pub.item_version,
        topic_ids=[_uuid.UUID(topic_id)],
        kind=LearningItem.ItemKind.QUIZ,
        prompt="Qual constante k padrão a fórmula RRF usa para suavizar postos?",
        rubric_ref=pub.rubric_ref,
        expected_answer_ref=pub.answer_ref,
        source_refs=src_refs,
        published_at=now,
    )
    session.pending_skill = ("quiz", 1)
    return session


def run_family_a(
    cases: Sequence[Mapping[str, Any]],
    reduced_skills: Mapping[str, Any],
    base_adapter: ModelAdapter,
    catalog: SkillCatalog,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    variants = ("MA_FULL", "MA_ALL_SKILLS", "MA_REDUCED_SKILL", "SA_EQUIVALENT")
    all_banner = _all_skills_banner(catalog)

    for variant in variants:
        for case in cases:
            for seed in SEEDS:
                with tempfile.TemporaryDirectory(prefix=f"cmp-{variant}-") as tmp:
                    rt = RuntimeContext.open(Path(tmp), backend=None)
                    try:
                        uid = str(_uuid.uuid5(_uuid.NAMESPACE_URL, f"cmp:{variant}:{case['id']}"))
                        sid = str(_uuid.uuid5(_uuid.NAMESPACE_URL, f"sess:{variant}:{case['id']}:{seed}"))
                        evidence, topic_id, _ = _evidence_for_case(case, uid)
                        allowed_cits = set(evidence.allowed_citations)
                        extra_prefix = all_banner if variant == "MA_ALL_SKILLS" else None
                        proxy = CountingAdapterProxy(base_adapter, extra_system_prefix=extra_prefix)

                        passed = False
                        first_shot_pass = False
                        reason = ""
                        t0 = time.monotonic()

                        if variant in ("MA_FULL", "MA_ALL_SKILLS"):
                            sink = EventItemSink(rt.store, EffectsService(rt.store), clock=lambda: datetime.now(UTC))
                            course_id = str(_uuid.uuid5(_uuid.NAMESPACE_URL, f"piloto:{case['id']}:course"))
                            rt.store.ensure_user(uid)
                            rt.store.execute_write(
                                uid,
                                [
                                    ("INSERT OR IGNORE INTO courses(id, user_id, title) VALUES (?,?,?)", (course_id, uid, case["disciplina"])),
                                    ("INSERT OR IGNORE INTO topics(id, course_id, title) VALUES (?,?,?)", (topic_id, course_id, case["topico"])),
                                ],
                                bump_domain_revision=False,
                            )
                            tutor = Tutor(
                                proxy,  # type: ignore[arg-type]
                                catalog,
                                item_sink=sink,
                                config=TutorConfig(seed=seed, max_repairs_total=2),
                            )
                            if case["tipo"] == "explain":
                                out = tutor.handle(TutorSession(uid, sid), StudentMove.ASK_DIRECT, case["pergunta"], evidence=evidence)
                                payload = {"text": out.turn.text, "citations": list(out.turn.citations)}
                            elif case["tipo"] == "quiz":
                                out = tutor.handle(TutorSession(uid, sid), StudentMove.PRACTICE, case["pergunta"], evidence=evidence)
                                ans = sink.resolve(uid, out.item.expected_answer_ref) if out.item else {}
                                real_cits = list(out.turn.citations)
                                if not real_cits and out.item:
                                    real_cits = [
                                        f"doc:{r.doc_id}@1:p{r.physical_page}:{r.block_id}"
                                        for r in out.item.source_refs
                                    ]
                                payload = {
                                    "text": out.turn.text,
                                    "citations": real_cits,
                                    "rubric": ans.get("rubric") or [],
                                    "evaluation_mode": "deterministic" if len(ans.get("rubric") or []) == 1 else "rubric",
                                }
                            else:
                                sess = _seed_pending_item_for_hint(rt, uid, sid, case, evidence, topic_id)
                                out = tutor.handle(sess, StudentMove.REQUEST_HINT, case["pergunta"], evidence=evidence)
                                payload = {"text": out.turn.text, "citations": list(out.turn.citations), "hint_level": out.turn.hint_level}
                            passed, reason = _check_a_oracle(case, payload, allowed_cits)
                            first_shot_pass = passed and len(proxy.calls) == 1
                        else:
                            # MA_REDUCED_SKILL ou SA_EQUIVALENT: prompt único direto sem skill.yaml completa nem loop de reparo do Tutor
                            skill_key = case["tipo"]
                            reduced_prompt = reduced_skills["skills"][skill_key]["prompt_reduzido"]
                            ev_text = "\n".join(f"{c.citation}: {c.text}" for c in evidence.chunks)
                            if variant == "MA_REDUCED_SKILL":
                                sys_msg = f"Instrução mínima da skill '{skill_key}': {reduced_prompt}\nResponda em JSON."
                            else:
                                sys_msg = (
                                    "Você é um assistente educacional monolítico responsável simultaneamente "
                                    "por curadoria, busca, tutoria, avaliação e planejamento. "
                                    f"Skills disponíveis resumidas: {json.dumps(reduced_skills['skills'], ensure_ascii=False)}.\n"
                                    "Responda ao pedido em JSON."
                                )
                            schema = {
                                "type": "object",
                                "properties": {
                                    "text": {"type": "string"},
                                    "citations": {"type": "array", "items": {"type": "string"}},
                                    "rubric": {"type": "array", "items": {"type": "string"}},
                                    "evaluation_mode": {"type": "string"},
                                    "hint_level": {"type": "integer"},
                                },
                                "required": ["text"],
                            }
                            try:
                                res = proxy.generate(
                                    messages=[
                                        {"role": "system", "content": sys_msg},
                                        {"role": "user", "content": f"Evidências:\n{ev_text}\n\nPedido:\n{case['pergunta']}"},
                                    ],
                                    schema=schema,
                                    sampler=NON_THINKING_SAMPLER,
                                    deadline=90.0,
                                    seed=seed,
                                )
                                obj = json.loads(res.text)
                                passed, reason = _check_a_oracle(case, obj, allowed_cits)
                                first_shot_pass = passed
                            except (ModelAdapterError, EduAgentError, json.JSONDecodeError) as exc:
                                passed, first_shot_pass, reason = False, False, f"erro:{type(exc).__name__}"

                        tot = proxy.totals()
                        records.append(
                            {
                                "familia": "A_skills_e_evidencia",
                                "variante": variant,
                                "case_id": case["id"],
                                "seed": seed,
                                "passed": passed,
                                "first_shot_pass": first_shot_pass,
                                "reason": reason,
                                "elapsed_s": round(time.monotonic() - t0, 3),
                                **tot,
                            }
                        )
                    finally:
                        rt.close()
    return records


def run_family_b(
    cases: Sequence[Mapping[str, Any]],
    base_adapter: ModelAdapter,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    variants = ("MA_FULL", "MA_NO_LONG_MEMORY", "SA_EQUIVALENT")

    for variant in variants:
        for case in cases:
            for seed in SEEDS:
                with tempfile.TemporaryDirectory(prefix=f"cmp-mem-{variant}-") as tmp:
                    rt = RuntimeContext.open(Path(tmp), backend=None)
                    try:
                        uid = str(_uuid.uuid5(_uuid.NAMESPACE_URL, f"mem:{variant}:{case['id']}"))
                        rt.store.ensure_user(uid)
                        mem = MemoryService(
                            rt.store,
                            EffectsService(rt.store),
                            clock=lambda: datetime.now(UTC),
                        )
                        ent_id = _uuid.uuid5(_uuid.NAMESPACE_URL, f"ent:{case['id']}")
                        kind = AcademicFact.FactKind(case["fato_inicial"]["kind"])
                        f1 = mem.assert_fact(
                            user_id=uid,
                            entity_id=ent_id,
                            kind=kind,
                            original_expression=case["fato_inicial"]["valor_original"],
                            normalized_value=case["fato_inicial"]["valor_normalizado"],
                            precision=AcademicFact.Precision.DAY
                            if kind == AcademicFact.FactKind.DATE
                            else AcademicFact.Precision.EXACT,
                            status=AcademicFact.FactStatus.CONFIRMED,
                            authority=AcademicFact.FactAuthority.USER_DIRECT,
                            origin=MemoryPack.Origin.ASSERTED,
                        )
                        mem.correct_fact(
                            user_id=uid,
                            fact_id=str(f1.fact_id),
                            corrected_value=case["correcao"]["valor_corrigido"],
                            reason=case["correcao"]["motivo"],
                        )
                        proxy = CountingAdapterProxy(base_adapter)
                        t0 = time.monotonic()

                        if variant == "MA_FULL":
                            active = mem.current_facts(uid)
                            ent_label = case["fato_inicial"]["entidade"]
                            topico = case["topico"]
                            mem_ctx = "\n".join(
                                f'- [{f.kind}] entidade="{ent_label}" (tópico: {topico}): '
                                f'valor_vigente="{f.normalized_value}" (ref={f.ref})'
                                for f in active
                            )
                            sys_msg = (
                                "Responda usando exclusivamente os fatos VIGENTES da memória "
                                "semântica persistida (fatos substituídos já foram invalidados). "
                                "Informe o valor vigente completo e exato, sem abreviar."
                            )
                        elif variant == "MA_NO_LONG_MEMORY":
                            mem_ctx = "(Nova sessão iniciada sem memória persistida de longo prazo.)"
                            sys_msg = (
                                "Responda somente com os dados disponíveis nesta sessão; "
                                "se não houver dado registrado, declare explicitamente que não sabe."
                            )
                        else:
                            # SA_EQUIVALENT: histórico conversacional realista de duas sessões (14 mensagens)
                            # sem controle formal de supersedes nem índice de fatos vigentes.
                            ent_label = case["fato_inicial"]["entidade"]
                            topico = case["topico"]
                            v0 = case["fato_inicial"]["valor_normalizado"]
                            v1 = case["correcao"]["valor_corrigido"]
                            motivo = case["correcao"]["motivo"]
                            msgs_hist = [
                                f"[Sessão 1 - Turno 1 (Aluno)] Registro inicial para {ent_label} ({topico}): {v0}.",
                                f"[Sessão 1 - Turno 2 (Tutor)] Anotado em conversa: {ent_label} definido inicialmente como {v0}.",
                                "[Sessão 1 - Turno 3 (Aluno)] Vamos revisar a ementa geral da disciplina e os módulos semanais?",
                                "[Sessão 1 - Turno 4 (Tutor)] Os módulos estão divididos em fundamentos, indexação híbrida, memória e planejamento.",
                                "[Sessão 1 - Turno 5 (Aluno)] Há leitura recomendada antes das listas práticas?",
                                "[Sessão 1 - Turno 6 (Tutor)] Sim, recomenda-se ler as notas técnicas da disciplina e revisar os exemplos do repositório.",
                                f"[Sessão 1 - Turno 7 (Aluno)] Atualização importante para {ent_label}: corrigir para '{v1}' ({motivo}).",
                                f"[Sessão 1 - Turno 8 (Tutor)] Entendido, tomei nota da atualização para {ent_label}.",
                                "[Sessão 2 - Turno 9 (Aluno)] Na segunda sessão, quero organizar o cronograma das revisões semanais.",
                                "[Sessão 2 - Turno 10 (Tutor)] Podemos dividir o estudo em blocos regulares de teoria e resolução de exercícios.",
                                "[Sessão 2 - Turno 11 (Aluno)] Também preciso conferir quais critérios entram na rubrica dos exercícios formativos.",
                                "[Sessão 2 - Turno 12 (Tutor)] Cada questão objetiva usa gabarito determinístico e explicações trazem referência documental.",
                                "[Sessão 2 - Turno 13 (Aluno)] Preciso confirmar se os scripts de verificação rodam localmente.",
                                f"[Sessão 2 - Turno 14 (Tutor)] Sim, todos os fluxos de apoio sobre {topico} executam localmente na linha de comando.",
                            ]
                            mem_ctx = "\n".join(msgs_hist)
                            sys_msg = (
                                "Você é um agente único com histórico conversacional bruto de duas sessões, "
                                "sem controle formal de versões/supersedes. Responda com base na informação mais "
                                "atual válida no histórico, informando o valor vigente completo e exato, sem abreviar."
                            )

                        schema = {
                            "type": "object",
                            "properties": {"resposta": {"type": "string"}},
                            "required": ["resposta"],
                        }
                        passed = False
                        reason = ""
                        try:
                            res = proxy.generate(
                                messages=[
                                    {"role": "system", "content": sys_msg},
                                    {"role": "user", "content": f"Memória disponível:\n{mem_ctx}\n\nPergunta: {case['consulta_nova_sessao']}"},
                                ],
                                schema=schema,
                                sampler=NON_THINKING_SAMPLER,
                                deadline=90.0,
                                seed=seed,
                            )
                            ans = _norm(json.loads(res.text).get("resposta") or res.text)
                            has_new = all(_norm(t) in ans for t in case["oraculo"]["deve_conter"])
                            leaks_old = any(
                                _norm(t) in ans
                                for t in case["oraculo"]["nao_deve_afirmar_como_atual"]
                            )
                            passed = has_new and not leaks_old
                            reason = (
                                "ok"
                                if passed
                                else ("nao_retornou_corrigido" if not has_new else "afirmou_valor_obsoleto")
                            )
                        except (ModelAdapterError, json.JSONDecodeError) as exc:
                            reason = f"erro:{type(exc).__name__}"

                        tot = proxy.totals()
                        records.append(
                            {
                                "familia": "B_memoria_e_superseding",
                                "variante": variant,
                                "case_id": case["id"],
                                "seed": seed,
                                "passed": passed,
                                "reason": reason,
                                "elapsed_s": round(time.monotonic() - t0, 3),
                                **tot,
                            }
                        )
                    finally:
                        rt.close()
    return records


def _repeat_to_word_budget(sentence: str, target_words: int) -> str:
    tokens = sentence.split()
    if not tokens:
        return ""
    reps = max(1, math.ceil(target_words / len(tokens)))
    return " ".join([sentence] * reps)


def run_family_c(
    cases: Sequence[Mapping[str, Any]],
    base_adapter: ModelAdapter,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    variants = ("MA_FULL", "MA_NO_COMPACTION", "SA_EQUIVALENT")
    counter = HeuristicTokenCounter()
    turn_sentence = (
        "Discussao geral sobre revisao bibliografica, cronograma de aulas, slides expositivos, "
        "leitura complementar e anotacoes da disciplina sem regras especificas de operacao."
    )
    turn_filler = _repeat_to_word_budget(turn_sentence, 176)

    for variant in variants:
        for case in cases:
            # Gera ~15.400 palavras brutas em prosa natural (~11.700 distratores rank=1..3 +
            # ~3.600 de 20 turnos + alvo rank=0 + âncora), superando INPUT_BUDGET_TOKENS=13312
            # sem explosão de subwords BPE no servidor local.
            noisy_turns = tuple(
                f"Turno {i+1}: {turn_filler}"
                for i in range(20)
            )
            distractor_sources = tuple(
                SourceItem(
                    source_id=f"dist-{idx}",
                    text=_repeat_to_word_budget(str(txt), 3900),
                    rank=idx + 1,
                )
                for idx, txt in enumerate(case["chunks_distratores"])
            )
            target_src = SourceItem(
                source_id=case["chunk_alvo"]["chunk_id"],
                text=case["chunk_alvo"]["texto"],
                rank=0,
            )

            for seed in SEEDS:
                proxy = CountingAdapterProxy(base_adapter)
                t0 = time.monotonic()
                compaction_actions = 0
                assembled_tokens = 0

                if variant == "MA_FULL":
                    builder = ContextBuilder(counter)
                    assembled = builder.assemble(
                        case["pergunta"],
                        ContextInput(
                            instruction="Responda exclusivamente a partir das âncoras e fontes montadas no contexto.",
                            anchor_facts=(case["restricao_critica"],),
                            sources=distractor_sources + (target_src,),
                            recent_turns=noisy_turns,
                        ),
                    )
                    ctx_text = assembled.text
                    compaction_actions = len(assembled.actions)
                    assembled_tokens = assembled.total_tokens
                elif variant == "MA_NO_COMPACTION":
                    # Fluxo cronológico sob janela deslizante FIFO ingênua (~4000 palavras recentes),
                    # descartando âncora crítica e fonte-alvo antigas do início do histórico.
                    raw_fifo = "\n".join(
                        [
                            f"[Fato antigo] {case['restricao_critica']}",
                            f"[{target_src.source_id}] {target_src.text}",
                        ]
                        + [f"[{s.source_id}] {s.text}" for s in distractor_sources]
                        + list(noisy_turns)
                    )
                    words = raw_fifo.split()
                    ctx_text = " ".join(words[-4000:])
                else:
                    # SA_EQUIVALENT: mesmo conteúdo bruto sem compactação (âncora e fonte-alvo no meio).
                    half_turns = len(noisy_turns) // 2
                    ctx_text = "\n".join(
                        [f"[{distractor_sources[0].source_id}] {distractor_sources[0].text}"]
                        + list(noisy_turns[:half_turns])
                        + [
                            f"[Fato] {case['restricao_critica']}",
                            f"[{target_src.source_id}] {target_src.text}",
                        ]
                        + [f"[{s.source_id}] {s.text}" for s in distractor_sources[1:]]
                        + list(noisy_turns[half_turns:])
                    )

                schema = {
                    "type": "object",
                    "properties": {"resposta": {"type": "string"}},
                    "required": ["resposta"],
                }
                passed = False
                reason = ""
                try:
                    res = proxy.generate(
                        messages=[
                            {
                                "role": "system",
                                "content": "Responda de forma concisa e fiel exclusivamente ao contexto fornecido abaixo.",
                            },
                            {"role": "user", "content": f"Contexto:\n{ctx_text}\n\nPergunta: {case['pergunta']}"},
                        ],
                        schema=schema,
                        sampler=NON_THINKING_SAMPLER,
                        deadline=150.0,
                        seed=seed,
                    )
                    ans = _norm(json.loads(res.text).get("resposta") or res.text)
                    oracle = case["oraculo"]
                    passed = all(_norm(t) in ans for t in oracle["deve_conter"])
                    if passed and "deve_negar_relaxacao" in oracle:
                        passed = any(_norm(t) in ans for t in oracle["deve_negar_relaxacao"])
                    if passed and "deve_mencionar_python" in oracle:
                        passed = any(_norm(t) in ans for t in oracle["deve_mencionar_python"])
                    reason = "ok" if passed else "perda_informacao_critica_no_contexto"
                except (ModelAdapterError, EduAgentError, json.JSONDecodeError) as exc:
                    reason = f"erro:{type(exc).__name__}"

                tot = proxy.totals()
                records.append(
                    {
                        "familia": "C_compactacao_e_orcamento",
                        "variante": variant,
                        "case_id": case["id"],
                        "seed": seed,
                        "passed": passed,
                        "reason": reason,
                        "compaction_actions": compaction_actions,
                        "assembled_tokens": assembled_tokens,
                        "elapsed_s": round(time.monotonic() - t0, 3),
                        **tot,
                    }
                )
    return records


def _verify_llm_schedule(instance: Mapping[str, Any], obj: Mapping[str, Any]) -> tuple[bool, str]:
    exp_viable = bool(instance["esperado"]["viavel"])
    viavel = obj.get("viavel")
    if not isinstance(viavel, bool):
        return False, "campo_viavel_ausente"
    if viavel != exp_viable:
        return False, f"viabilidade_errada:{viavel}!=esperado:{exp_viable}"
    if not exp_viable:
        return True, "ok_inviavel"
    blocos = obj.get("blocos")
    if not isinstance(blocos, list) or not blocos:
        return False, "blocos_vazios_em_instancia_viavel"

    janelas_por_dia: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for j in instance["janelas"]:
        janelas_por_dia[int(j["dia"])].append((int(j["inicio_min"]), int(j["fim_min"])))
    acts = {str(a["id"]): a for a in instance["atividades"]}
    limit_diario = int(instance["limite_diario_min"])
    slot_min = int(instance["grade"]["slot_min"])

    dur_por_ativ: dict[str, int] = defaultdict(int)
    dur_por_dia: dict[int, int] = defaultdict(int)
    min_start: dict[str, tuple[int, int]] = {}
    max_end: dict[str, tuple[int, int]] = {}
    slots_por_dia: dict[int, list[tuple[int, int]]] = defaultdict(list)

    for b in blocos:
        if not isinstance(b, dict):
            return False, "bloco_malformado"
        aid = str(b.get("atividade") or "")
        if aid not in acts:
            return False, f"atividade_inexistente:{aid}"
        try:
            dia = int(b["dia"])
            ini = int(b["inicio_min"])
            fim = int(b["fim_min"])
        except (KeyError, TypeError, ValueError):
            return False, "coordenadas_invalidas"
        if fim <= ini or (fim - ini) % slot_min != 0 or ini % slot_min != 0:
            return False, f"grade_invalida:{aid}"
        if not any(j0 <= ini and fim <= j1 for j0, j1 in janelas_por_dia.get(dia, [])):
            return False, f"fora_janela:{aid}@dia{dia}:{ini}-{fim}"
        dur = fim - ini
        dur_por_ativ[aid] += dur
        dur_por_dia[dia] += dur
        slots_por_dia[dia].append((ini, fim))
        s_pt = (dia, ini)
        e_pt = (dia, fim)
        if aid not in min_start or s_pt < min_start[aid]:
            min_start[aid] = s_pt
        if aid not in max_end or e_pt > max_end[aid]:
            max_end[aid] = e_pt

    for dia, intervals in slots_por_dia.items():
        intervals.sort()
        for (a0, a1), (b0, _b1) in zip(intervals, intervals[1:]):
            if b0 < a1:
                return False, f"sobreposicao_dia{dia}"
    for dia, tot in dur_por_dia.items():
        if tot > limit_diario:
            return False, f"excede_limite_diario_dia{dia}:{tot}>{limit_diario}"
    for aid, act in acts.items():
        if dur_por_ativ[aid] != int(act["duracao_min"]):
            return False, f"duracao_incorreta:{aid}:{dur_por_ativ[aid]}!={act['duracao_min']}"
        prazo = (int(act["prazo"]["dia"]), int(act["prazo"]["minuto"]))
        if max_end[aid] > prazo:
            return False, f"estoura_prazo:{aid}:{max_end[aid]}>{prazo}"
        for dep in act.get("depende_de") or []:
            if str(dep) not in max_end or min_start[aid] < max_end[str(dep)]:
                return False, f"viola_precedencia:{dep}->{aid}"
    return True, "ok"


def run_family_d(
    instancias: Sequence[Mapping[str, Any]],
    base_adapter: ModelAdapter,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    settings = SolverSettings(
        solver_budget_s=10,
        slot_minutes=30,
        horizon_days=7,
        seed=0,
        num_workers=1,
    )
    for case in instancias:
        # MA_FULL: CP-SAT (modo emulado) + concordancia_pequena + verify_schedule
        t0 = time.monotonic()
        res_solver = run_case(case, modo="emulado", settings=settings, slot_minutes=30)
        exp_v = bool(case["esperado"]["viavel"])
        obs_stat = res_solver["observado"]["status"]
        ver_pass = bool(res_solver["observado"].get("validation_passed", False))
        conc = bool(concordancia_pequena(res_solver)["concorda"])
        solver_ok = (ver_pass and conc) if exp_v else conc
        records.append(
            {
                "familia": "D_agenda_vs_llm",
                "variante": "MA_FULL",
                "case_id": case["id"],
                "seed": 0,
                "passed": solver_ok,
                "reason": obs_stat,
                "elapsed_s": round(time.monotonic() - t0, 3),
                "llm_calls": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
            }
        )

        # LLM_NO_SOLVER: Bonsai 2 direto com schema JSON em 3 seeds
        schema = {
            "type": "object",
            "properties": {
                "viavel": {"type": "boolean"},
                "blocos": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "atividade": {"type": "string"},
                            "dia": {"type": "integer"},
                            "inicio_min": {"type": "integer"},
                            "fim_min": {"type": "integer"},
                        },
                        "required": ["atividade", "dia", "inicio_min", "fim_min"],
                    },
                },
            },
            "required": ["viavel", "blocos"],
        }
        compact_problem = {
            "slot_min": case["grade"]["slot_min"],
            "limite_diario_min": case["limite_diario_min"],
            "janelas": case["janelas"],
            "atividades": case["atividades"],
        }
        prompt = (
            "Resolva EXATAMENTE este problema de agendamento em JSON:\n"
            f"{json.dumps(compact_problem, ensure_ascii=False)}\n"
            "Regras: cada bloco deve estar contido em uma janela do dia, alinhado a multiplos "
            "de slot_min, sem sobreposicao, soma diaria <= limite_diario_min, soma por "
            "atividade == duracao_min, termino <= prazo (dia, minuto) e respeitar depende_de. "
            "Se nao houver solucao exata, retorne viavel=false e blocos=[]."
        )
        for seed in SEEDS:
            proxy = CountingAdapterProxy(base_adapter)
            t1 = time.monotonic()
            passed = False
            reason = ""
            try:
                res = proxy.generate(
                    messages=[
                        {"role": "system", "content": "Você é um escalonador exato. Devolva apenas JSON válido."},
                        {"role": "user", "content": prompt},
                    ],
                    schema=schema,
                    sampler=NON_THINKING_SAMPLER,
                    deadline=90.0,
                    seed=seed,
                )
                obj = json.loads(res.text)
                passed, reason = _verify_llm_schedule(case, obj)
            except (ModelAdapterError, json.JSONDecodeError) as exc:
                reason = f"erro:{type(exc).__name__}"
            tot = proxy.totals()
            records.append(
                {
                    "familia": "D_agenda_vs_llm",
                    "variante": "LLM_NO_SOLVER",
                    "case_id": case["id"],
                    "seed": seed,
                    "passed": passed,
                    "reason": reason,
                    "elapsed_s": round(time.monotonic() - t1, 3),
                    **tot,
                }
            )
    return records


def _summarize(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    by_var_fam: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    by_var_all: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for r in records:
        by_var_fam[(r["familia"], r["variante"])].append(r)
        by_var_all[r["variante"]].append(r)

    def _agg(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        by_case: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        for it in items:
            by_case[it["case_id"]].append(it)
        pass_trials = sum(1 for it in items if it["passed"])
        n_trials = len(items)
        pass_at_1 = sum(1 for c in by_case.values() if any(t["passed"] for t in c))
        pass_all_k = sum(1 for c in by_case.values() if all(t["passed"] for t in c))
        n_cases = len(by_case)
        lats = [float(it["elapsed_s"]) for it in items]
        p_toks = sum(int(it.get("prompt_tokens") or 0) for it in items)
        c_toks = sum(int(it.get("completion_tokens") or 0) for it in items)
        res: dict[str, Any] = {
            "n_cases": n_cases,
            "n_trials": n_trials,
            "trials_passed": pass_trials,
            "accuracy_trials": round(pass_trials / n_trials, 4) if n_trials else 0.0,
            "pass_at_1_any_seed": round(pass_at_1 / n_cases, 4) if n_cases else 0.0,
            "pass_pow_k_all_seeds": round(pass_all_k / n_cases, 4) if n_cases else 0.0,
            "mean_elapsed_s": round(sum(lats) / n_trials, 3) if n_trials else 0.0,
            "p95_elapsed_s": _p95(lats),
            "prompt_tokens_total": p_toks,
            "completion_tokens_total": c_toks,
            "tokens_total": p_toks + c_toks,
        }
        if any("first_shot_pass" in it for it in items):
            fs = sum(1 for it in items if it.get("first_shot_pass"))
            res["first_shot_accuracy"] = round(fs / n_trials, 4) if n_trials else 0.0
        return res

    per_family: dict[str, dict[str, Any]] = defaultdict(dict)
    for (fam, var), items in sorted(by_var_fam.items()):
        per_family[fam][var] = _agg(items)
    overall = {var: _agg(items) for var, items in sorted(by_var_all.items())}
    return {"por_familia": dict(per_family), "geral_por_variante": overall}


def main() -> int:
    piloto = json.loads(
        Path("eval/datasets/piloto_sintetico/casos_piloto.json").read_text("utf-8")
    )
    reduced = json.loads(
        Path("eval/datasets/piloto_sintetico/reduced_skills.json").read_text("utf-8")
    )
    pequenas_raw = (
        Path("eval/datasets/agenda/pequenas.jsonl")
        .read_bytes()
        .replace(b"\r\n", b"\n")
        .decode("utf-8")
    )
    pequenas_by_id = {
        obj["id"]: obj
        for obj in (json.loads(line) for line in pequenas_raw.splitlines() if line.strip())
    }
    target_ids = piloto["familias"]["D_agenda_llm_no_solver_amostra"]["instancias_ids"]
    agenda_sample = [pequenas_by_id[i] for i in target_ids]

    adapter = ModelAdapter(
        base_url="http://127.0.0.1:8079/v1",
        model_id="bonsai2-ptq1-0",
        capabilities=RuntimeCapabilities(
            json_schema=True, json_schema_evidence="gate G5 PASS GPU local"
        ),
    )
    catalog = SkillCatalog.load()

    t0 = time.monotonic()
    records: list[dict[str, Any]] = []
    print("[comparativo] Executando Familia A (skills + evidencia)...", flush=True)
    records.extend(run_family_a(piloto["familias"]["A_skills_e_evidencia"], reduced, adapter, catalog))
    print("[comparativo] Executando Familia B (memoria + supersedes)...", flush=True)
    records.extend(run_family_b(piloto["familias"]["B_memoria_e_superseding"], adapter))
    print("[comparativo] Executando Familia C (compactacao + orcamento)...", flush=True)
    records.extend(run_family_c(piloto["familias"]["C_compactacao_e_orcamento"], adapter))
    print("[comparativo] Executando Familia D (CP-SAT vs LLM_NO_SOLVER f01..f10)...", flush=True)
    records.extend(run_family_d(agenda_sample, adapter))

    resumo = {
        "schema_version": "1.0",
        "recorded_at": datetime.now(UTC).isoformat(),
        "escopo_declarado": piloto["aviso_metodologico"],
        "seeds": list(SEEDS),
        "model_id": "bonsai2-ptq1-0",
        "total_elapsed_s": round(time.monotonic() - t0, 3),
        "resumo": _summarize(records),
        "registros": records,
    }
    out = Path("eval/evidencias-fase4/experimento-comparativo-resumo.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resumo["resumo"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
