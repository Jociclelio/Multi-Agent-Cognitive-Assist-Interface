"""SUTAdapter do harness (mapa etapa 8 §1) sobre o EduAgent-OS real.

Interface obrigatória do mapa §1 — o sistema sob teste (SUT) é o pacote
``eduagent/`` aberto em sandbox via ``RuntimeContext.open``:

    initialize(manifest, condition, sandbox_path, clock, seed) -> Handle
    load_snapshot(handle, snapshot_ref) -> snapshot_hash
    invoke(handle, user_message, user_id, session_id) -> TurnResult
    resume(handle, turn_id, response) -> TurnResult
    cancel(handle, turn_id) -> Status
    read_artifact(handle, artifact_ref) -> Artifact
    inspect_domain(handle) -> CanonicalSnapshot
    export_trace(handle, trace_id) -> spans
    restart(handle) -> Handle
    close(handle)

``TurnResult`` carrega status (``completed/waiting/abstain/conflict/error/
cancelled/unknown_effect``), ``artifact_refs``, ``source_refs``,
``operation_ids``, ``usage`` e erros. O testbed NÃO lê cadeia de pensamento
como oráculo; a inspeção autoritativa do domínio (``inspect_domain``) é
exclusiva do harness — nunca é oferecida como ferramenta ao agente.

Condições (mapa §5): ``MA_FULL``, ``SA_EQUIVALENT``, ``MA_NO_LONG_MEMORY``,
``MA_NO_COMPACTION``, ``MA_ALL_SKILLS`` e ``MA_REDUCED_SKILL``. O adaptador
SA recebe as mesmas capabilities, sources, memory APIs e limites do MA; a
diferença é um papel LLM (``SingleAgentRole``) sobre o mesmo fluxo
determinístico de validação/efeitos (o mesmo grafo). ``MockLLM`` serve
apenas à lógica determinística do harness — NÃO é condição comparativa de
qualidade real.

Nenhum threshold aqui é resultado medido: valores são ensaio do mapa §5.
"""

from __future__ import annotations

import hashlib
import json
import tarfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from eduagent.contracts import GraphStatus
from eduagent.graph import TurnResult as SUTTurnResult
from eduagent.runtime import RuntimeContext
from eduagent.services.model_adapter import GenerationResult, RuntimeCapabilities

from eval.clock import VirtualClock

__all__ = [
    "Artifact",
    "CanonicalSnapshot",
    "Condition",
    "CONDITIONS",
    "EduAgentSUTAdapter",
    "Handle",
    "HarnessError",
    "MockLLM",
    "SUTAdapter",
    "SingleAgentRole",
    "TurnResult",
    "TURN_STATUSES",
]

#: Status do turno no contrato do harness (mapa §1). ``unknown_effect`` é
#: terminal de efeito não consultável (mapa §7) e não é produzido pelo SUT
#: MVP nesta task — fica reservado no contrato.
TURN_STATUSES: tuple[str, ...] = (
    "completed",
    "waiting",
    "abstain",
    "conflict",
    "error",
    "cancelled",
    "unknown_effect",
)

_MAPA1_SNAPSHOT_PREFIX = "sha256:"
#: Convenção captura↔carga de snapshots (revisão 001-1 A3): tars gravados/
#: procurados em ``<sandbox>/../snapshots/<digest>.tar.gz``.
_SNAPSHOT_DIRNAME = "snapshots"


class HarnessError(RuntimeError):
    """Erro tipado do harness (não é falha do SUT — mapa §3.3: falha do
    harness fica registrada e não substitui runs)."""


# ---------------------------------------------------------------------------
# Resultados do harness (mapa §1)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TurnResult:
    """Resultado de um turno na visão do harness (mapa §1).

    ``status`` é um de ``TURN_STATUSES``; refs são strings ``ID+versão``
    (sem conteúdo); ``usage`` agrega tokens de TODAS as chamadas (o
    raciocínio não é somado duas vezes — mapa §9). ``raw_output`` mantém o
    payload do SUT para oráculos determinísticos; a cadeia de pensamento,
    quando existir, não é evidência e não entra aqui como oráculo.
    """

    turn_id: str
    session_id: str
    status: str
    artifact_refs: list[str] = field(default_factory=list)
    source_refs: list[str] = field(default_factory=list)
    operation_ids: list[str] = field(default_factory=list)
    usage: dict[str, Any] = field(default_factory=dict)
    errors: list[dict[str, Any]] = field(default_factory=list)
    output: dict[str, Any] = field(default_factory=dict)
    waiting: bool = False
    interrupt: Any = None
    trace_id: str | None = None

    def __post_init__(self) -> None:
        if self.status not in TURN_STATUSES:
            raise ValueError(
                f"status de turno fora do contrato mapa §1: {self.status!r}"
            )


@dataclass(frozen=True)
class Artifact:
    """Artefato lido do SUT (mapa §1 ``read_artifact``)."""

    ref: str
    kind: str
    content: bytes
    sha256: str

    @classmethod
    def of(cls, ref: str, kind: str, content: bytes) -> "Artifact":
        return cls(
            ref=ref,
            kind=kind,
            content=content,
            sha256=hashlib.sha256(content).hexdigest(),
        )

    def text(self, encoding: str = "utf-8") -> str:
        return self.content.decode(encoding, errors="replace")


@dataclass(frozen=True)
class CanonicalSnapshot:
    """Snapshot canônico do domínio — inspeção AUTORITATIVA do harness
    (mapa §1). Nunca é oferecida ao agente como ferramenta."""

    user_id: str
    version: int
    digest: str
    materialized_at: str
    content: dict[str, Any]


@dataclass
class Handle:
    """Ponteiro opaco do harness para uma instância aberta do SUT (mapa §1).

    Guarda o mapeamento ``turn_id → (session_id, user_id)`` — o SUT retoma/
    cancela por sessão, o harness por turno — e o usuário corrente para a
    inspeção autoritativa.
    """

    condition: str
    sandbox_path: Path
    seed: int
    manifest_hash: str | None = None
    runtime: RuntimeContext | None = None
    #: config efetiva aberta no SUT (para restart/reload determinístico)
    config: dict[str, Any] = field(default_factory=dict)
    #: turn_id -> (session_id, user_id)
    turns: dict[str, tuple[str, str]] = field(default_factory=dict)
    #: session_id -> user_id (ownership do SUT, §12)
    sessions: dict[str, str] = field(default_factory=dict)
    current_user: str | None = None
    #: knobs de ablação aplicados/solicitados (transparência do harness)
    applied_overrides: dict[str, Any] = field(default_factory=dict)
    #: backend/embedder/extractor injetados no runtime aberto — re-injetados
    #: ao reabrir o ``RuntimeContext`` (restart/capture/load; revisão 001-1
    #: A2: reabertura sem degradar para rotas sem geração).
    backend: Any = None
    embedder: Any = None
    extractor: Any = None
    #: relógio virtual do domínio (mapa §5, task 003): injetado no runtime
    #: e RE-INJETADO em reabertura (capture/load/restart) — sem isso o
    #: sandbox restaurado degradaria o relógio virtual para o real.
    clock: Any = None
    closed: bool = False

    def require_runtime(self) -> RuntimeContext:
        if self.closed or self.runtime is None:
            raise HarnessError(
                "handle fechado ou sem runtime aberto (mapa §1: handle inválido)"
            )
        return self.runtime


# ---------------------------------------------------------------------------
# Condições (mapa §5)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Condition:
    """Condição experimental (mapa §5). Todas usam o MESMO modelo/runtime,
    corpus e permissão; a diferença entre condições é o papel/abilitação
    declarada aqui — nunca outro modelo ou outro corpus.

    ``config_overrides`` aplica knobs existentes no SUT. Knobs sem efeito
    implementado no MVP do SUT ficam em ``pending_knobs`` e são registrados
    no handle (transparência; a validação semântica completa das ablações é
    da task 003 — runner).
    """

    name: str
    role: str  # "multi" | "single"
    config_overrides: Mapping[str, Any] = field(default_factory=dict)
    pending_knobs: tuple[str, ...] = ()
    description: str = ""

    def overrides(self) -> dict[str, Any]:
        return dict(self.config_overrides)


#: Condições do mapa §5 — mesmas capacidades/corpus/permissão; SA difere
#: apenas no papel LLM sobre o mesmo fluxo determinístico.
CONDITIONS: dict[str, Condition] = {
    cond.name: cond
    for cond in (
        Condition(
            name="MA_FULL",
            role="multi",
            description="Multiagente completo do MVP (mapa §5).",
        ),
        Condition(
            name="SA_EQUIVALENT",
            role="single",
            description=(
                "Agente único com as MESMAS capabilities, sources, memory "
                "APIs e limites do MA; diferença é o papel LLM sobre o "
                "mesmo fluxo determinístico de validação/efeitos (mapa §1)."
            ),
        ),
        Condition(
            name="MA_NO_LONG_MEMORY",
            role="multi",
            pending_knobs=("memory_tokens",),
            description=(
                "Ablação sem memória longa (mapa §5). O knob "
                "``memory_tokens`` NÃO tem consumidor no SUT MVP (nenhuma "
                "ocorrência em ``eduagent/``; ``RuntimeContext.open`` faz "
                "merge de config sem validar chaves) — declarado em "
                "``pending_knobs`` (nunca no-op silencioso); validação "
                "semântica da ablação é da task 003."
            ),
        ),
        Condition(
            name="MA_NO_COMPACTION",
            role="multi",
            pending_knobs=("compaction_enabled",),
            description=(
                "Ablação sem compactação/síntese verificada no contexto "
                "§7. Knob declarado; o MVP do SUT ainda não o expõe em "
                "config — registrado como pendente da task 003."
            ),
        ),
        Condition(
            name="MA_ALL_SKILLS",
            role="multi",
            pending_knobs=("skills_catalog",),
            description=(
                "Todas as skills habilitadas (mapa §5) — contraste com as "
                "skills default do catálogo congelado. O SUT MVP carrega o "
                "catálogo congelado (``eduagent/skills/catalog.json``) sem "
                "knob de seleção — ablação INERTE no MVP, declarada em "
                "``pending_knobs``; validação semântica é da task 003."
            ),
        ),
        Condition(
            name="MA_REDUCED_SKILL",
            role="multi",
            pending_knobs=("skill_instruction",),
            description=(
                "Mesma skill/tarefa/tools com instrução reduzida "
                "previamente escrita e versionada (mapa §5). A instrução "
                "versionada é entregue pelo runner (task 003); o SUT MVP "
                "não expõe knob de instrução — pendência declarada em "
                "``pending_knobs``."
            ),
        ),
    )
}


# ---------------------------------------------------------------------------
# MockLLM e papel SA (mapa §1)
# ---------------------------------------------------------------------------


class MockLLM:
    """Backend de geração determinístico do harness (mapa §1).

    Serve APENAS à lógica determinística (roteamento, validação, efeitos,
    máquina de estados) — NÃO é condição comparativa de qualidade real.
    Com ``responses`` fixos, devolve payloads canônicos em ordem; sem eles,
    devolve um eco JSON canônico derivado da última mensagem do usuário.
    Determinismo: mesma sequência de chamadas + mesma seed → mesmas saídas.
    """

    capabilities = RuntimeCapabilities(
        json_schema=True,
        json_schema_evidence=(
            "mock determinístico do harness (não é o modelo real avaliado)"
        ),
    )

    def __init__(self, responses: Iterable[str] | None = None) -> None:
        self._responses: list[str] = list(responses or [])
        self._cursor = 0
        self.calls: list[dict[str, Any]] = []

    def generate(
        self,
        messages: list[dict[str, Any]],
        schema: dict[str, Any] | None,
        sampler: Any,
        deadline: float,
        seed: int | None,
    ) -> GenerationResult:
        self.calls.append(
            {
                "messages": [dict(m) for m in messages],
                "seed": seed,
                "schema": bool(schema),
            }
        )
        if self._cursor < len(self._responses):
            text = self._responses[self._cursor]
            self._cursor += 1
        else:
            last_user = next(
                (
                    str(m.get("content", ""))
                    for m in reversed(messages)
                    if m.get("role") == "user"
                ),
                "",
            )
            text = json.dumps(
                {"status": "ok", "echo": last_user},
                ensure_ascii=False,
                sort_keys=True,
            )
        return GenerationResult(
            text=text,
            finish_reason="stop",
            prompt_tokens=sum(len(str(m.get("content", ""))) for m in messages) // 4,
            completion_tokens=len(text) // 4,
            thinking=None,
            model_id="mock-llm-harness",
            seed=seed,
        )


class SingleAgentRole:
    """Papel LLM do SA (mapa §1): embrulha o MESMO backend do MA com uma
    instrução de papel único; o fluxo determinístico de validação/efeitos
    (grafo do SUT) permanece idêntico. Sem outro modelo, sem outros dados.
    """

    ROLE_INSTRUCTION = (
        "Você opera como agente único com as mesmas capacidades, fontes, "
        "memória e limites do sistema multiagente; siga o mesmo envelope "
        "de validação e efeitos."
    )

    def __init__(self, backend: Any) -> None:
        self._backend = backend
        self.capabilities = getattr(backend, "capabilities")

    def generate(
        self,
        messages: list[dict[str, Any]],
        schema: dict[str, Any] | None,
        sampler: Any,
        deadline: float,
        seed: int | None,
    ) -> GenerationResult:
        wrapped = list(messages)
        if wrapped and wrapped[0].get("role") == "system":
            wrapped[0] = {
                **wrapped[0],
                "content": f"{self.ROLE_INSTRUCTION}\n{wrapped[0].get('content', '')}",
            }
        else:
            wrapped.insert(0, {"role": "system", "content": self.ROLE_INSTRUCTION})
        return self._backend.generate(wrapped, schema, sampler, deadline, seed)


# ---------------------------------------------------------------------------
# Interface obrigatória (mapa §1)
# ---------------------------------------------------------------------------


class SUTAdapter(ABC):
    """Interface obrigatória do sistema avaliado (mapa §1, literal)."""

    @abstractmethod
    def initialize(
        self,
        manifest: Mapping[str, Any] | Path | None,
        condition: str | Condition,
        sandbox_path: Path | str,
        clock: VirtualClock | Callable[[], Any] | None,
        seed: int,
    ) -> Handle: ...

    @abstractmethod
    def load_snapshot(self, handle: Handle, snapshot_ref: str | None) -> str: ...

    @abstractmethod
    def invoke(
        self, handle: Handle, user_message: str, user_id: str, session_id: str
    ) -> TurnResult: ...

    @abstractmethod
    def resume(self, handle: Handle, turn_id: str, response: Any) -> TurnResult: ...

    @abstractmethod
    def cancel(self, handle: Handle, turn_id: str) -> str: ...

    @abstractmethod
    def read_artifact(self, handle: Handle, artifact_ref: str) -> Artifact: ...

    @abstractmethod
    def inspect_domain(self, handle: Handle) -> CanonicalSnapshot: ...

    @abstractmethod
    def export_trace(self, handle: Handle, trace_id: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def restart(self, handle: Handle) -> Handle: ...

    @abstractmethod
    def close(self, handle: Handle) -> None: ...


# ---------------------------------------------------------------------------
# Adaptador do EduAgent-OS real
# ---------------------------------------------------------------------------

_STATUS_MAP: dict[str, str] = {
    GraphStatus.COMPLETED.value: "completed",
    GraphStatus.WAITING_STUDENT.value: "waiting",
    GraphStatus.FAILED.value: "error",
    GraphStatus.CANCELLED.value: "cancelled",
}
#: Valores de ``result.status`` que denotam abstinência do SUT (§8/§12).
_ABSTAIN_MARKERS = ("abstain", "abstained", "abstencao", "abstenção")


def _map_status(raw_status: str, output: Mapping[str, Any]) -> str:
    """Mapeia o status do SUT para o contrato do harness (mapa §1)."""
    if str(output.get("status", "")).lower() in _ABSTAIN_MARKERS:
        return "abstain"
    mapped = _STATUS_MAP.get(str(raw_status))
    if mapped is None:
        raise HarnessError(
            f"status do SUT fora do contrato mapa §4: {raw_status!r}"
        )
    return mapped


def _manifest_hash(manifest: Mapping[str, Any] | Path | None) -> str | None:
    if manifest is None:
        return None
    if isinstance(manifest, Path):
        if not manifest.exists():
            raise HarnessError(f"manifesto ausente: {manifest}")
        return hashlib.sha256(manifest.read_bytes()).hexdigest()
    canonical = json.dumps(manifest, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class EduAgentSUTAdapter(SUTAdapter):
    """Adaptador do SUT real (``eduagent/``) para as condições MA, SA e
    ablações (mapa §1/§5). O sandbox é um ``data_root`` próprio do run —
    nunca os bancos reais do usuário; o adapter opera o SUT via
    ``RuntimeContext.open`` (mesma fiação da CLI/API).
    """

    #: Backend injetado nas rotas de geração. ``None`` = rotas de geração
    #: indisponíveis com erro tipado (contrato §4 do SUT). O harness da
    #: campanha injeta o backend real (Bonsai2 via ModelAdapter); o
    #: ``MockLLM`` é só para lógica determinística.
    def __init__(
        self,
        backend_factory: Callable[[Condition], Any] | None = None,
        *,
        embedder: Any = None,
        extractor: Any = None,
        sandbox_timezone: str | None = None,
    ) -> None:
        self._backend_factory = backend_factory
        self._embedder = embedder
        self._extractor = extractor
        #: Timezone do sandbox (revisão 001-1 A4 — NÃO decidida aqui):
        #: ``None`` (default) repassa ``timezone: null`` explícito ao SUT
        #: (``explicit_null`` no ``RuntimeContext.open``), mesma pendência
        #: deliberada do ``manifest.json`` §3 — o sandbox não pré-decide UTC
        #: nem auto-detecta. Valor explícito só via parâmetro do harness
        #: (manifest do run / runner da task 003); a timezone do SUT
        #: (America/Sao_Paulo?) permanece questão aberta do plano.
        self._sandbox_timezone = sandbox_timezone

    # -- initialize ---------------------------------------------------------

    def initialize(
        self,
        manifest: Mapping[str, Any] | Path | None,
        condition: str | Condition,
        sandbox_path: Path | str,
        clock: VirtualClock | Callable[[], Any] | None,
        seed: int,
    ) -> Handle:
        cond = CONDITIONS[condition] if isinstance(condition, str) else condition
        if cond.name not in CONDITIONS:
            raise HarnessError(f"condição fora do mapa §5: {cond.name}")
        root = Path(sandbox_path).resolve()
        root.mkdir(parents=True, exist_ok=True)
        config: dict[str, Any] = {
            # Revisão 001-1 A4: timezone do sandbox é parâmetro do harness
            # (self._sandbox_timezone), não decisão fixa do adapter. None =
            # pendente de decisão (explicit_null no SUT; questão aberta do
            # plano §3). Uma condição pode sobrescrever via overrides().
            "timezone": self._sandbox_timezone,
            "seed": int(seed),
            **cond.overrides(),
        }
        if self._extractor is None:
            # Harness sem extrator injetado: Docling desligado EXPLICITAMENTE
            # (``ingestion.extractor: none``) — o default da superfície
            # CLI/API carregaria o Docling real, pesado demais para sandboxes
            # de lógica determinística; ingestão fica indisponível com erro
            # tipado do SUT (§6.1), nunca parcialmente instalada.
            config.setdefault("ingestion", {})["extractor"] = "none"
        backend = self._backend_factory(cond) if self._backend_factory else None
        if cond.role == "single" and backend is not None:
            backend = SingleAgentRole(backend)
        runtime = RuntimeContext.open(
            root,
            config=config,
            backend=backend,
            embedder=self._embedder,
            extractor=self._extractor,
            clock=clock if clock is not None else None,
            telemetry=True,
        )
        handle = Handle(
            condition=cond.name,
            sandbox_path=root,
            seed=int(seed),
            manifest_hash=_manifest_hash(manifest),
            runtime=runtime,
            config=config,
            applied_overrides=cond.overrides(),
            backend=backend,
            embedder=self._embedder,
            extractor=self._extractor,
            clock=clock,
        )
        if cond.pending_knobs:
            handle.applied_overrides["__pending_knobs__"] = list(cond.pending_knobs)
        return handle

    # -- snapshot (mapa §1/§5: sandbox novo + snapshot idêntico) ------------

    def capture_snapshot(
        self, handle: Handle, store_dir: Path | str | None = None
    ) -> str:
        """Captura o sandbox inteiro (bancos + exports + telemetry) como
        tar content-addressed; devolve ``sha256:<hex>``. É o mecanismo do
        runner para restaurar snapshots idênticos entre condições (§5).

        Convenção única captura↔carga (revisão 001-1 A3): o tar é gravado
        como ``<store_dir>/<digest>.tar.gz``, onde ``store_dir`` default é
        ``<sandbox>/../snapshots/``; ``load_snapshot`` por ref procura o tar
        na MESMA convenção relativa ao sandbox alvo (``<sandbox>/../
        snapshots/``) e, como fallback documentado, ao lado do sandbox
        (``<sandbox>/../``) — para o fluxo do runner (task 003) que move o
        tar para junto do sandbox novo."""
        runtime = handle.require_runtime()
        runtime.close()
        target_dir = (
            Path(store_dir)
            if store_dir is not None
            else handle.sandbox_path.parent / _SNAPSHOT_DIRNAME
        )
        target_dir.mkdir(parents=True, exist_ok=True)
        digest = _tar_digest(handle.sandbox_path)
        tar_path = target_dir / f"{digest}.tar.gz"
        with tarfile.open(tar_path, "w:gz") as tar:
            tar.add(handle.sandbox_path, arcname=".")
        _swap_runtime(handle)
        return f"{_MAPA1_SNAPSHOT_PREFIX}{digest}"

    def load_snapshot(self, handle: Handle, snapshot_ref: str | None) -> str:
        runtime = handle.require_runtime()
        if snapshot_ref is None:
            snapshot = runtime.store.materialize_snapshot(self._user(handle))
            return snapshot.digest
        if not snapshot_ref.startswith(_MAPA1_SNAPSHOT_PREFIX):
            raise HarnessError(
                "snapshot_ref deve ser 'sha256:<hex>' (refs content-addressed, §3)"
            )
        digest = snapshot_ref[len(_MAPA1_SNAPSHOT_PREFIX) :]
        if not digest:
            raise HarnessError("snapshot_ref sem digest")
        # Restauração por cópia do sandbox (mapa §5: "criar sandbox novo e
        # restaurar snapshot idêntico"). O sandbox deve estar virgem ou já
        # fechado pelo chamador — nunca restaurado por cima de um run vivo.
        # Convenção única captura↔carga (revisão 001-1 A3): procura o tar na
        # MESMA convenção do capture_snapshot (``<sandbox>/../snapshots/``)
        # e, como fallback documentado, ao lado do sandbox (fluxo do runner
        # da task 003, que move o tar para junto do sandbox novo).
        tar_path = handle.sandbox_path.parent / _SNAPSHOT_DIRNAME / f"{digest}.tar.gz"
        if not tar_path.exists():
            legacy = handle.sandbox_path.parent / f"{digest}.tar.gz"
            if legacy.exists():
                tar_path = legacy
        if not tar_path.exists():
            raise HarnessError(
                f"snapshot {digest} não encontrado em "
                f"{(handle.sandbox_path.parent / _SNAPSHOT_DIRNAME)} "
                "(use capture_snapshot para materializar a referência)"
            )
        runtime.close()
        for child in handle.sandbox_path.iterdir():
            if child.is_dir():
                _rmtree(child)
            else:
                child.unlink()
        with tarfile.open(tar_path, "r:gz") as tar:
            tar.extractall(handle.sandbox_path, filter="data")
        _swap_runtime(handle)
        return digest

    # -- turnos --------------------------------------------------------------

    def invoke(
        self, handle: Handle, user_message: str, user_id: str, session_id: str
    ) -> TurnResult:
        runtime = handle.require_runtime()
        self._ensure_user(handle, user_id)
        raw = runtime.graph.run_turn(
            user_id=user_id,
            session_id=session_id,
            message=user_message,
            seed=handle.seed,
        )
        handle.turns[str(raw.state.turn_id)] = (str(session_id), str(user_id))
        handle.sessions[str(session_id)] = str(user_id)
        handle.current_user = str(user_id)
        return self._to_turn_result(raw)

    def resume(self, handle: Handle, turn_id: str, response: Any) -> TurnResult:
        runtime = handle.require_runtime()
        entry = handle.turns.get(str(turn_id))
        if entry is None:
            raise HarnessError(
                f"turn_id {turn_id!r} desconhecido — use invoke primeiro (mapa §1)"
            )
        session_id, user_id = entry
        raw = runtime.graph.resume_turn(
            session_id=session_id,
            resume=response,
            user_id=user_id,
        )
        return self._to_turn_result(raw)

    def cancel(self, handle: Handle, turn_id: str) -> str:
        runtime = handle.require_runtime()
        entry = handle.turns.get(str(turn_id))
        if entry is None:
            raise HarnessError(f"turn_id {turn_id!r} desconhecido (mapa §1)")
        session_id, user_id = entry
        raw = runtime.graph.run_turn(
            user_id=user_id,
            session_id=session_id,
            message="/cancel",
            cancel_requested=True,
            seed=handle.seed,
        )
        return _map_status(raw.status, raw.output)

    # -- artefatos / domínio / traces ----------------------------------------

    def read_artifact(self, handle: Handle, artifact_ref: str) -> Artifact:
        """Resolve artefato por ref ``ID+versão`` ou ID simples, na área
        ``exports/`` do sandbox (mesma semântica do endpoint
        ``/artifacts/{id}`` do SUT)."""
        handle.require_runtime()
        ref = str(artifact_ref)
        artifact_id = ref.split(":", 1)[-1].split("@", 1)[0]
        if not artifact_id or "/" in artifact_id or ".." in artifact_id:
            raise HarnessError(f"artifact_ref inválido: {artifact_ref!r}")
        base = handle.sandbox_path / "exports"
        candidates = [base / artifact_id, base / f"{artifact_id}.ics"]
        for target in candidates:
            if target.is_file():
                return Artifact.of(
                    ref=ref,
                    kind="ics" if target.suffix == ".ics" else "file",
                    content=target.read_bytes(),
                )
        raise HarnessError(
            f"artefato {artifact_ref!r} não encontrado em exports/ (mapa §1)"
        )

    def inspect_domain(self, handle: Handle) -> CanonicalSnapshot:
        """Inspeção AUTORITATIVA — exclusiva do harness (mapa §1): materializa
        o snapshot canônico do domínio. Nunca exposta como ferramenta do
        agente."""
        runtime = handle.require_runtime()
        snapshot = runtime.store.materialize_snapshot(self._user(handle))
        return CanonicalSnapshot(
            user_id=snapshot.user_id,
            version=snapshot.version,
            digest=snapshot.digest,
            materialized_at=snapshot.materialized_at,
            content=snapshot.content,
        )

    def export_trace(self, handle: Handle, trace_id: str) -> list[dict[str, Any]]:
        """Spans do trace local do SUT (mapa §1/§12): ``telemetry/<id>.json``."""
        handle.require_runtime()
        if "/" in str(trace_id) or ".." in str(trace_id):
            raise HarnessError(f"trace_id inválido: {trace_id!r}")
        path = handle.sandbox_path / "telemetry" / f"{trace_id}.json"
        if not path.is_file():
            raise HarnessError(f"trace {trace_id!r} não encontrado no sandbox")
        payload = json.loads(path.read_text(encoding="utf-8"))
        spans = payload.get("spans")
        if not isinstance(spans, list):
            raise HarnessError(f"trace {trace_id!r} sem lista de spans (mapa §12)")
        return [dict(span) for span in spans]

    # -- ciclo de vida ---------------------------------------------------------

    def restart(self, handle: Handle) -> Handle:
        """Reabre o SUT no MESMO sandbox/seed (mapa §1: crash/restart do
        processo do SUT). Devolve handle novo; o antigo fica fechado."""
        handle.require_runtime()
        handle.runtime.close()
        return self._open_handle(
            condition_name=handle.condition,
            sandbox_path=handle.sandbox_path,
            seed=handle.seed,
            manifest_hash=handle.manifest_hash,
            config=handle.config,
            backend=handle.backend,
            clock=handle.clock,
            turns=dict(handle.turns),
            sessions=dict(handle.sessions),
            current_user=handle.current_user,
            applied_overrides=dict(handle.applied_overrides),
            closed_old=handle,
        )

    def close(self, handle: Handle) -> None:
        if handle.closed:
            return
        if handle.runtime is not None:
            handle.runtime.close()
        handle.closed = True

    # -- internals --------------------------------------------------------------

    def _open_handle(
        self,
        *,
        condition_name: str,
        sandbox_path: Path,
        seed: int,
        manifest_hash: str | None,
        config: dict[str, Any],
        backend: Any = None,
        clock: Any = None,
        turns: dict[str, tuple[str, str]] | None = None,
        sessions: dict[str, str] | None = None,
        current_user: str | None = None,
        applied_overrides: dict[str, Any] | None = None,
        closed_old: Handle | None = None,
    ) -> Handle:
        runtime = RuntimeContext.open(
            sandbox_path,
            config=config,
            backend=backend,
            embedder=self._embedder,
            extractor=self._extractor,
            clock=clock,
            telemetry=True,
        )
        if closed_old is not None:
            closed_old.closed = True
        return Handle(
            condition=condition_name,
            sandbox_path=sandbox_path,
            seed=seed,
            manifest_hash=manifest_hash,
            runtime=runtime,
            config=dict(config),
            turns=dict(turns or {}),
            sessions=dict(sessions or {}),
            current_user=current_user,
            applied_overrides=dict(applied_overrides or {}),
            backend=backend,
            embedder=self._embedder,
            extractor=self._extractor,
            clock=clock,
        )

    @staticmethod
    def _user(handle: Handle) -> str:
        if handle.current_user:
            return handle.current_user
        raise HarnessError(
            "sem usuário corrente no handle — invoke primeiro (mapa §1)"
        )

    @staticmethod
    def _ensure_user(handle: Handle, user_id: str) -> None:
        """Cria o usuário do caso se ausente no sandbox (idempotente; sandbox
        é área do harness — setup de caso é responsabilidade do harness). A
        timezone do usuário segue a do sandbox (revisão 001-1 A4): ``None``
        deixa a coluna sem valor pré-decidido (mesmo comportamento da API do
        SUT, que cria usuário sem timezone)."""
        runtime = handle.require_runtime()
        runtime.store.ensure_user(
            user_id, timezone=handle.config.get("timezone")
        )

    @staticmethod
    def _to_turn_result(raw: SUTTurnResult) -> TurnResult:
        output = dict(raw.output or {})
        errors = [
            e.model_dump(mode="json") if hasattr(e, "model_dump") else dict(e)
            for e in (raw.state.errors or [])
        ]
        artifact_refs = [
            str(ref) for ref in (raw.state.artifact_refs or [])
        ]
        source_refs = [
            _source_ref_str(s) for s in (output.get("sources") or [])
        ]
        operation_ids = [
            str(op)
            for op in (output.get("operation_ids") or output.get("operations") or [])
            if op
        ]
        usage: dict[str, Any] = {}
        trace = raw.trace or {}
        counts = trace.get("counts") or {}
        if counts:
            usage = {
                "input_tokens": counts.get("input_tokens"),
                "reasoning_tokens": counts.get("reasoning_tokens"),
                "output_tokens": counts.get("output_tokens"),
            }
        return TurnResult(
            turn_id=str(raw.state.turn_id),
            session_id=str(raw.state.session_id),
            status=_map_status(raw.status, output),
            artifact_refs=artifact_refs,
            source_refs=source_refs,
            operation_ids=operation_ids,
            usage=usage,
            errors=errors,
            output=output,
            waiting=bool(raw.waiting_interrupt),
            interrupt=raw.interrupt_payload,
            #: o observador de telemetria do SUT grava o trace sob o PRÓPRIO
            #: trace_id (§12) — não sob o id efêmero do estado do turno.
            trace_id=str((raw.trace or {}).get("trace_id") or raw.state.trace_id),
        )


def _swap_runtime(handle: Handle) -> None:
    """Reabre o ``RuntimeContext`` no MESMO handle (mesma config efetiva),
    RE-INJETANDO backend/embedder/extractor guardados no handle (revisão
    001-1 A2) e o relógio virtual (task 003, mapa §5): usado por capture/
    load de snapshot, que fecham o escritor para copiar a árvore do sandbox
    com consistência."""
    handle.runtime = RuntimeContext.open(
        handle.sandbox_path,
        config=handle.config,
        backend=handle.backend,
        embedder=handle.embedder,
        extractor=handle.extractor,
        clock=handle.clock,
        telemetry=True,
    )


def _source_ref_str(source: Any) -> str:
    """Serializa um ``SourceRef`` do SUT em ref string estável (mapa §3)."""
    if hasattr(source, "model_dump"):
        source = source.model_dump(mode="json")
    if isinstance(source, Mapping):
        return (
            f"doc:{source.get('doc_id')}@{source.get('version_id')}"
            f":{source.get('physical_page')}:{source.get('block_id')}"
        )
    return str(source)


def _tar_digest(root: Path) -> str:
    """Digest SHA-256 determinístico da árvore do sandbox (refs §3)."""
    h = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        h.update(rel.encode("utf-8"))
        if path.is_file():
            h.update(b"\0")
            h.update(hashlib.sha256(path.read_bytes()).digest())
        else:
            h.update(b"/")
    return h.hexdigest()


def _rmtree(root: Path) -> None:
    for child in root.iterdir():
        if child.is_dir():
            _rmtree(child)
        else:
            child.unlink()
    root.rmdir()
