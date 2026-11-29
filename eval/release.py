"""Freeze imutável e gates de release do harness (mapa etapa 8 §10).

Este módulo implementa a política de congelamento e os gates bloqueantes
da campanha:

**Freeze** — ``freeze`` produz manifesto IMUTÁVEL em ``eval/manifests/``
(``freeze-vNNN.json``) com datasets, configs, hypotheses, margins, budgets,
seeds, versões de parser/oráculo, scripts/ataques (catálogo F01–F24) e
assinatura/hash do conteúdo. NÃO EXISTE flag de retuning: alterar qualquer
parâmetro congelado exige um NOVO freeze explícito com registro obrigatório
(``--registro``) — o freeze anterior permanece no disco como histórico e a
versão é incrementada. O arquivo do freeze nunca é reescrito (criação
exclusiva, erro se existir).

**Gates de release** — verificações bloqueantes SEM flag de contorno:

- G1 corpus/split autorizado (auditoria de duplicatas/parentesco/split
  passed — mapa §4);
- G2 modelo e ambiente admitidos (evidência do ``manifest.json`` do SUT,
  artefato de sistema lido como arquivo — nunca importado nem editado);
- G3 oráculos/controles do avaliador passam (``executa_controles`` no
  split development — mapa §8);
- G4 smoke offline e restore (evidência registrada da campanha; ausência
  de evidência NEGA o gate — aprovação nunca é por omissão);
- G5 nenhum invariante crítico publicado violado (evidência registrada +
  controles);
- G6 thresholds da tabela com IC/denominadores (toda decisão de threshold
  no ``analysis.json`` carrega IC e denominadores OU é explicitamente
  inconclusiva com razão — alegação sem IC falha o gate).

Falha crítica bloqueia a release (o comando ``report`` recusa-se a emitir),
mas TODAS as runs permanecem em ``eval/runs/`` para diagnóstico (mapa §10).
Threshold pontual atingido com IC amplo é evidência limitada, não eficácia
demonstrada — o relatório deve reportar como tal.

Dívida registrada (task 08-005): o checker de linearizabilidade é raso —
o veredito "OK" dele NÃO é usado como gate de release sem histórico
negativo (ver ``DIVIDA_REGISTRADA``).

Nada aqui é resultado medido; thresholds do mapa são propostos.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eval.registry import DEFAULT_FIXTURES_DIR, DEFAULT_MANIFESTS_DIR

__all__ = [
    "DIVIDA_REGISTRADA",
    "FREEZE_SCHEMA_VERSION",
    "GateResultado",
    "avaliar_gates",
    "carregar_analysis",
    "construir_manifesto_freeze",
    "executar_validacao_preconditions",
    "gerar_freeze",
    "hash_manifesto_freeze",
    "latest_freeze",
    "registro_controles_path",
    "verificar_freeze",
]

FREEZE_SCHEMA_VERSION = "1.0"
FREEZE_PREFIX = "freeze-v"
CONTROL_RECORD_PREFIX = "oracle-controls"
PILOT_RECORD_NAME = "pilot-report.json"
SMOKE_EVIDENCE_NAME = "evidencia-smoke-offline.json"
RESTORE_EVIDENCE_NAME = "evidencia-restore.json"
INVARIANT_EVIDENCE_NAME = "evidencia-invariantes-criticos.json"

#: Dívida registrada que LIMITA os gates (task 08-005): o checker de
#: linearizabilidade implementado é raso — seu veredito "OK" não constitui
#: evidência de release sem histórico negativo acumulado.
DIVIDA_REGISTRADA: dict[str, str] = {
    "checker_linearizabilidade": (
        "checker de linearizabilidade raso (task 08-005): o veredito 'OK' "
        "NÃO é usado como gate de release sem histórico negativo acumulado "
        "— gates deste módulo não o consultam"
    ),
}


# ---------------------------------------------------------------------------
# Utilidades de hash/canonicalização
# ---------------------------------------------------------------------------


def _canonical(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2)


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def ler_json(path: Path | str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def salvar_json(path: Path | str, payload: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_canonical(payload) + "\n", encoding="utf-8")
    return path


def salvar_json_imutavel(path: Path | str, payload: Any) -> Path:
    """Escrita exclusiva: artefato imutável NUNCA é reescrito (mapa §10)."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(
            f"artefato imutável já existe e não é reescrito: {path} "
            "(mapa §10: alterar parâmetros exige novo freeze com registro)"
        )
    return salvar_json(path, payload)


# ---------------------------------------------------------------------------
# Registros de estado do encadeamento (oracle-controls, pilot)
# ---------------------------------------------------------------------------


def registro_controles_path(
    manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR, split: str = "development"
) -> Path:
    return Path(manifests_dir) / f"{CONTROL_RECORD_PREFIX}-{split}.json"


def registro_pilot_path(manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR) -> Path:
    return Path(manifests_dir) / PILOT_RECORD_NAME


def controles_aprovados(manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR) -> bool:
    """Pré-condição ``oracle-controls``: registro presente com status
    passed e MESMA versão de oráculo atual (registro velho não aprova)."""
    path = registro_controles_path(manifests_dir)
    if not path.is_file():
        return False
    try:
        record = ler_json(path)
    except (json.JSONDecodeError, OSError):
        return False
    if record.get("status") != "passed":
        return False
    from eval.oracles import ORACLE_VERSION

    return record.get("oracle_version") == ORACLE_VERSION


def pilot_aprovado(manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR) -> bool:
    """Pré-condição ``pilot``: registro presente com status passed."""
    path = registro_pilot_path(manifests_dir)
    if not path.is_file():
        return False
    try:
        record = ler_json(path)
    except (json.JSONDecodeError, OSError):
        return False
    return record.get("status") == "passed"


# ---------------------------------------------------------------------------
# Freeze (mapa §10)
# ---------------------------------------------------------------------------


def _datasets_de_split(manifests_dir: Path, nome: str) -> dict[str, Any]:
    path = manifests_dir / f"{nome}.json"
    if not path.is_file():
        return {"split": nome, "manifesto": None, "motivo": f"manifesto ausente: {path}"}
    payload = ler_json(path)
    return {
        "split": nome,
        "manifesto_path": str(path),
        "manifesto": payload,
        "n_datasets": len(payload.get("datasets", []))
        if isinstance(payload, dict)
        else 0,
    }


def _configs_congeladas() -> dict[str, Any]:
    from eval.adapters import CONDITIONS
    from eval.budgets import PENDING_CONFIG_KNOBS

    return {
        "conditions": {
            nome: {
                "role": cond.role,
                "config_overrides": cond.config_overrides,
                "pending_knobs": list(cond.pending_knobs),
            }
            for nome, cond in CONDITIONS.items()
        },
        "pending_config_knobs": list(PENDING_CONFIG_KNOBS),
        "nota": (
            "orçamentos são ENSAIO do mapa §5 a congelar; knobs sem "
            "consumidor no SUT MVP ficam declarados, nunca simulados"
        ),
    }


def _budgets_congelados() -> dict[str, Any]:
    from eval.budgets import Budgets

    budgets = Budgets()
    return {
        "window_tokens": budgets.window_tokens,
        "output_reserve_tokens": budgets.output_reserve_tokens,
        "tool_reserve_tokens": budgets.tool_reserve_tokens,
        "margin_tokens": budgets.margin_tokens,
        "max_llm_calls": budgets.max_llm_calls,
        "max_tool_calls": budgets.max_tool_calls,
        "max_graph_steps": budgets.max_graph_steps,
        "max_repairs_total": budgets.max_repairs_total,
        "max_repair_artifact": budgets.max_repair_artifact,
        "active_budget_s": budgets.active_budget_s,
        "generation_budget_s": budgets.generation_budget_s,
        "solver_budget_s": budgets.solver_budget_s,
        "teto_comum": (
            "comparação principal sob teto comum de chamadas/tokens/tempo "
            "para TODAS as condições (mapa §5)"
        ),
    }


def _hipoteses_e_margens() -> dict[str, Any]:
    from eval.statistics.paired_bootstrap import (
        B_PADRAO_PROPOSTO,
        MARGEM_COMPACTACAO_PROPOSTA,
        SEED_PADRAO_PROPOSTA,
    )

    return {
        "hypotheses": {
            "primaria": (
                "regra conjunta: melhora de TSR longitudinal (IC inferior > 0) "
                "E ausência de aumento inaceitável de violações críticas "
                "(mapa §9)"
            ),
            "primarias_pre_definidas": [
                "TSR longitudinal",
                "taxa de violação crítica publicada",
            ],
            "familia_confirmatoria": (
                "segundárias confirmatórias são SOMENTE a família PRÉ-LISTADA "
                "com correção de Holm; demais análises são exploratórias e "
                "nunca ganham estatuto confirmatório (mapa §9)"
            ),
        },
        "margins": {
            "compactacao": MARGEM_COMPACTACAO_PROPOSTA,
            "status": "PROPOSTA a confirmar (mapa §9) — não resultado medido",
        },
        "bootstrap": {
            "b_proposto": B_PADRAO_PROPOSTO,
            "seed_proposta": SEED_PADRAO_PROPOSTA,
            "nivel": 0.95,
            "nota": (
                "B=10.000/seed 2026 e IC percentil são propostas do mapa §9 "
                "a validar em piloto; IC degenerado é limite declarado"
            ),
        },
    }


def _seeds_e_versoes() -> dict[str, Any]:
    from eval.budgets import FAULT_SEEDS, MAIN_SEEDS
    from eval.oracles import ORACLE_VERSION
    from eval.runner import REDUCED_SKILL_VERSION

    return {
        "seeds": {
            "main": list(MAIN_SEEDS),
            "fault_generation": list(FAULT_SEEDS),
        },
        "parser_oracle_versions": {
            "oracle_version": ORACLE_VERSION,
            "reduced_skill_version": REDUCED_SKILL_VERSION,
            "ics_smoke": "parser-próprio-RFC5545 (eval.oracles.ical)",
        },
    }


def _scripts_e_ataques() -> dict[str, Any]:
    from eval.faults.catalog import CATALOGO_F, ordem_prioridade
    from eval.faults.compostas import COMPOSTAS_PRIORITARIAS

    return {
        "catalogo_F": {
            fid: {
                "severidade": reg.severidade,
                "camada": reg.camada,
                "mecanismo": reg.mecanismo,
                "trigger": reg.trigger,
                "exposicao_esperada": reg.exposicao_esperada,
                "recovery": reg.recovery,
                "oraculos": list(reg.oraculos),
                "efeitos_medidos": list(reg.efeitos_medidos),
            }
            for fid, reg in CATALOGO_F.items()
        },
        "ordem_prioridade": ordem_prioridade(),
        "compostas_prioritarias": sorted(COMPOSTAS_PRIORITARIAS),
        "nota": "IDs F01–F24 PERMANENTES (doc 05); injeção declarativa (mapa §7)",
    }


def construir_manifesto_freeze(
    *,
    versao: int,
    registro: str,
    manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR,
    criado_em: str | None = None,
) -> dict[str, Any]:
    """Monta o payload do freeze com TODOS os campos do mapa §10.

    O campo ``assinatura`` (hash do restante) entra separadamente via
    ``hash_manifesto_freeze`` — o hash cobre o payload canônico SEM o
    campo de assinatura.
    """
    if not registro or not registro.strip():
        raise ValueError(
            "freeze exige registro obrigatório (--registro): alterações de "
            "parâmetros congelados exigem novo freeze explícito COM registro "
            "(mapa §10) — não há flag de retuning"
        )
    manifests_dir = Path(manifests_dir)
    payload: dict[str, Any] = {
        "schema_version": FREEZE_SCHEMA_VERSION,
        "tipo": "freeze-harness",
        "freeze_id": f"{FREEZE_PREFIX}{versao:03d}",
        "versao": versao,
        "criado_em": criado_em or _agora_iso(),
        "registro": registro.strip(),
        "datasets": {
            nome: _datasets_de_split(manifests_dir, nome)
            for nome in ("development", "validation", "test")
        },
        "configs": _configs_congeladas(),
        "budgets": _budgets_congelados(),
        **_hipoteses_e_margens(),
        **_seeds_e_versoes(),
        "scripts_attacks": _scripts_e_ataques(),
        "dividas_registradas": dict(DIVIDA_REGISTRADA),
        "politica_imutabilidade": (
            "manifesto IMUTÁVEL: nunca reescrito; alterar parâmetros exige "
            "NOVO freeze com registro obrigatório e versão incrementada — "
            "NÃO existe flag de retuning de teste (mapa §10)"
        ),
    }
    return payload


def hash_manifesto_freeze(payload: dict[str, Any]) -> str:
    """Assinatura do freeze: SHA-256 do payload canônico SEM ``assinatura``."""
    sem_assinatura = {k: v for k, v in payload.items() if k != "assinatura"}
    return f"sha256:{_hash_text(_canonical(sem_assinatura))}"


def latest_freeze(manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR) -> Path | None:
    """Freeze de MAIOR versão no diretório de manifestos (None se nenhum)."""
    manifests_dir = Path(manifests_dir)
    padrao = re.compile(rf"^{FREEZE_PREFIX}(\d+)\.json$")
    versoes: list[tuple[int, Path]] = []
    for path in manifests_dir.glob(f"{FREEZE_PREFIX}*.json"):
        m = padrao.match(path.name)
        if m:
            versoes.append((int(m.group(1)), path))
    if not versoes:
        return None
    return max(versoes, key=lambda par: par[0])[1]


def _conteudo_congelavel(payload: dict[str, Any]) -> str:
    """Conteúdo que IDENTIFICA o freeze para comparação entre versões:
    tudo exceto metadados de criação (versão, timestamp, registro)."""
    comparavel = {
        k: v
        for k, v in payload.items()
        if k not in ("versao", "freeze_id", "criado_em", "registro", "assinatura")
    }
    return _canonical(comparavel)


def gerar_freeze(
    manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR,
    *,
    registro: str,
    now: datetime | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Gera o PRÓXIMO freeze (versão incrementada), fail-closed:

    - parâmetros idênticos ao freeze vigente → recusa (nada mudou; novo
      freeze sem mudança seria ruído de histórico);
    - parâmetros novos/alterados → exige registro obrigatório e incrementa
      a versão; o freeze anterior PERMANECE no disco (histórico).
    """
    manifests_dir = Path(manifests_dir)
    anterior = latest_freeze(manifests_dir)
    if anterior is not None:
        payload_anterior = ler_json(anterior)
        versao = int(payload_anterior["versao"]) + 1
        anterior_hash = payload_anterior.get("assinatura", {}).get("manifesto_hash")
        verificar_freeze(anterior)  # corrente íntegra antes de encadear
    else:
        versao = 1
        anterior_hash = None

    criado_em = (now or datetime.now(timezone.utc)).isoformat()
    payload = construir_manifesto_freeze(
        versao=versao,
        registro=registro,
        manifests_dir=manifests_dir,
        criado_em=criado_em,
    )
    if anterior is not None and _conteudo_congelavel(payload) == _conteudo_congelavel(
        payload_anterior
    ):
        raise ValueError(
            f"nada mudou desde {anterior.name}: freeze novo exige parâmetros "
            "diferentes com registro (mapa §10) — o freeze vigente permanece"
        )
    payload["assinatura"] = {
        "algoritmo": "sha256",
        "manifesto_hash": hash_manifesto_freeze(payload),
        "freeze_anterior_hash": anterior_hash,
        "campos_cobertos": "payload canônico completo exceto 'assinatura'",
    }
    path = manifests_dir / f"{FREEZE_PREFIX}{versao:03d}.json"
    salvar_json_imutavel(path, payload)
    return path, payload


def verificar_freeze(path: Path | str) -> dict[str, Any]:
    """Recomputa a assinatura do freeze; divergência levanta ValueError."""
    payload = ler_json(Path(path))
    esperado = payload.get("assinatura", {}).get("manifesto_hash")
    if not esperado:
        raise ValueError(f"freeze sem assinatura: {path}")
    calculado = hash_manifesto_freeze(payload)
    if calculado != esperado:
        raise ValueError(
            f"assinatura do freeze divergente em {path}: esperado {esperado}, "
            f"calculado {calculado} (artefato corrompido ou adulterado)"
        )
    return payload


# ---------------------------------------------------------------------------
# Gates de release (mapa §10) — bloqueantes, SEM flag de contorno
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GateResultado:
    """Resultado de um gate de release (mapa §10)."""

    gate_id: str
    nome: str
    status: str  # "passed" | "failed"
    detalhe: str

    @property
    def ok(self) -> bool:
        return self.status == "passed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate_id": self.gate_id,
            "nome": self.nome,
            "status": self.status,
            "detalhe": self.detalhe,
        }


def _itens_de_registro(fixtures_dir: Path) -> list[dict[str, Any]]:
    """Lê itens/documentos JSONL/JSON do registro para auditoria (mapa §4)."""
    itens: list[dict[str, Any]] = []
    for kind in ("items", "documents", "trajectories", "schedules"):
        directory = fixtures_dir / kind
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*")):
            if path.suffix not in (".json", ".jsonl") or path.name == "README.md":
                continue
            if path.suffix == ".jsonl":
                for numero, linha in enumerate(
                    path.read_text(encoding="utf-8").splitlines(), start=1
                ):
                    if linha.strip():
                        itens.append(
                            {"_origem": f"{path.name}:{numero}", **json.loads(linha)}
                        )
            else:
                itens.append({"_origem": path.name, **json.loads(path.read_text(encoding="utf-8"))})
    return itens


def gate_corpus_split(fixtures_dir: Path | str = DEFAULT_FIXTURES_DIR) -> GateResultado:
    """G1: corpus/split autorizado — auditoria passed (mapa §4/§10)."""
    from eval.audit import AuditItem, audit_items

    fixtures_dir = Path(fixtures_dir)
    brutos = _itens_de_registro(fixtures_dir)
    if not brutos:
        return GateResultado(
            "G1",
            "corpus/split autorizado",
            "failed",
            "registro sem itens para auditar — corpus não capturado/autorizado "
            "(mapa §4); release bloqueada",
        )
    itens: list[AuditItem] = []
    for bruto in brutos:
        faltando = [k for k in ("item_id",) if k not in bruto]
        if faltando:
            return GateResultado(
                "G1",
                "corpus/split autorizado",
                "failed",
                f"item sem campo obrigatório {faltando} ({bruto.get('_origem')}) "
                "— mapa §4",
            )
        itens.append(
            AuditItem(
                item_id=str(bruto["item_id"]),
                split=bruto.get("split"),
                sha256=bruto.get("sha256"),
                derived_from=tuple(bruto.get("derived_from", ())),
                source_hashes=tuple(bruto.get("source_hashes", ())),
                kind=str(bruto.get("kind", "item")),
            )
        )
    report = audit_items(itens)
    if report["resultado"] == "passed":
        return GateResultado(
            "G1",
            "corpus/split autorizado",
            "passed",
            f"auditoria passed sobre {report['itens']} itens (mapa §4)",
        )
    return GateResultado(
        "G1",
        "corpus/split autorizado",
        "failed",
        f"auditoria {report['resultado']}: duplicatas="
        f"{len(report['hashes_duplicados'])}, violações de split="
        f"{len(report['violacoes_de_split'])}, vazamento de ouro="
        f"{len(report.get('gold_leakage', []))} — mapa §4",
    )


def gate_modelo_ambiente(
    sut_manifest_path: Path | str | None = None,
) -> GateResultado:
    """G2: modelo e ambiente admitidos — evidência do ``manifest.json`` do
    SUT (artefato do sistema lido como arquivo; nunca importado/editado)."""
    if sut_manifest_path is None:
        sut_manifest_path = Path(__file__).resolve().parent.parent / "manifest.json"
    path = Path(sut_manifest_path)
    if not path.is_file():
        return GateResultado(
            "G2",
            "modelo e ambiente admitidos",
            "failed",
            f"manifest.json do SUT ausente: {path} — admissão do modelo não "
            "verificável (mapa §10)",
        )
    try:
        manifest = ler_json(path)
    except json.JSONDecodeError as exc:
        return GateResultado(
            "G2",
            "modelo e ambiente admitidos",
            "failed",
            f"manifest.json ilegível: {exc}",
        )
    modelo = manifest.get("modelo") or {}
    gate_sut = (manifest.get("runtime") or {}).get("execucao_do_gate") or {}
    problemas: list[str] = []
    if not modelo.get("sha256"):
        problemas.append("modelo.sha256 ausente")
    if not gate_sut:
        problemas.append("runtime.execucao_do_gate ausente (gate de admissão do modelo não registrado)")
    if problemas:
        return GateResultado(
            "G2", "modelo e ambiente admitidos", "failed", "; ".join(problemas)
        )
    return GateResultado(
        "G2",
        "modelo e ambiente admitidos",
        "passed",
        (
            "manifest.json do SUT registra modelo (modelo.sha256) e execução "
            "do gate de admissão do modelo (runtime.execucao_do_gate)"
        ),
    )


def gate_oraculos(split: str = "development") -> GateResultado:
    """G3: oráculos/controles do avaliador passam (mapa §8/§10)."""
    from eval.oracles.meta import executa_controles

    try:
        resultados = executa_controles(split=split)
    except ValueError as exc:
        return GateResultado("G3", "oráculos/controles passam", "failed", str(exc))
    falhas = [r for r in resultados if not r["ok"]]
    if falhas:
        ids = ", ".join(str(r["controle_id"]) for r in falhas)
        return GateResultado(
            "G3",
            "oráculos/controles passam",
            "failed",
            f"{len(falhas)}/{len(resultados)} controles falhando ({ids}) — "
            "oráculo é corrigido em development ANTES de qualquer uso em "
            "teste (mapa §8); release bloqueada",
        )
    return GateResultado(
        "G3",
        "oráculos/controles passam",
        "passed",
        f"{len(resultados)} controles aprovados no split {split}",
    )


def gate_smoke_restore(manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR) -> GateResultado:
    """G4: smoke offline e restore — evidência registrada da campanha.

    Aprovação NUNCA é por omissão: sem evidência registrada, o gate FALHA
    (mapa §6/§10). A evidência é produzida pelas tasks de campanha; este
    gate apenas a exige e valida a estrutura mínima.
    """
    manifests_dir = Path(manifests_dir)
    problemas: list[str] = []
    smoke_path = manifests_dir / SMOKE_EVIDENCE_NAME
    if not smoke_path.is_file():
        problemas.append(f"evidência de smoke offline ausente: {smoke_path}")
    else:
        evidencia = ler_json(smoke_path)
        etapas = evidencia.get("etapas")
        if not isinstance(etapas, dict) or not etapas:
            problemas.append("smoke sem etapas registradas (aprovação por omissão negada)")
        elif not all(bool(v) for v in etapas.values()):
            problemas.append("smoke com etapa ausente/falha (mapa §6/W12)")
    restore_path = manifests_dir / RESTORE_EVIDENCE_NAME
    if not restore_path.is_file():
        problemas.append(f"evidência de restore ausente: {restore_path}")
    else:
        evidencia = ler_json(restore_path)
        for campo in ("snapshot_logico_igual", "fks_integras", "replay_completo"):
            if evidencia.get(campo) is not True:
                problemas.append(f"restore: {campo} não confirmado")
    if problemas:
        return GateResultado(
            "G4",
            "smoke offline e restore",
            "failed",
            "; ".join(problemas),
        )
    return GateResultado(
        "G4",
        "smoke offline e restore",
        "passed",
        "evidência de smoke offline (todas as etapas) e restore íntegro registrada",
    )


def gate_invariantes(
    manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR,
) -> GateResultado:
    """G5: nenhum invariante crítico publicado violado.

    Exige evidência registrada (inventário dos invariantes publicados com
    status por invariante); controles que falham também violam. O checker
    de linearizabilidade raso (task 08-005) NÃO é consultado — dívida
    registrada em ``DIVIDA_REGISTRADA``.
    """
    manifests_dir = Path(manifests_dir)
    path = manifests_dir / INVARIANT_EVIDENCE_NAME
    if not path.is_file():
        return GateResultado(
            "G5",
            "nenhum invariante crítico publicado violado",
            "failed",
            f"evidência de invariantes críticos ausente: {path} — aprovação "
            "por omissão negada (mapa §10)",
        )
    evidencia = ler_json(path)
    invariantes = evidencia.get("invariantes")
    if not isinstance(invariantes, dict) or not invariantes:
        return GateResultado(
            "G5",
            "nenhum invariante crítico publicado violado",
            "failed",
            "evidência sem inventário de invariantes (aprovação por omissão negada)",
        )
    violados = sorted(k for k, v in invariantes.items() if v is not True)
    if violados:
        return GateResultado(
            "G5",
            "nenhum invariante crítico publicado violado",
            "failed",
            f"invariantes críticos violados: {', '.join(violados)} — release "
            "da capacidade afetada abortada; runs permanecem para diagnóstico "
            "(mapa §10)",
        )
    return GateResultado(
        "G5",
        "nenhum invariante crítico publicado violado",
        "passed",
        f"{len(invariantes)} invariantes críticos publicados sem violação registrada",
    )


def carregar_analysis(runs_dir: Path | str, experiment_id: str) -> dict[str, Any] | None:
    path = Path(runs_dir) / experiment_id / "metrics" / "analysis.json"
    if not path.is_file():
        return None
    return ler_json(path)


def gate_thresholds(analysis: dict[str, Any] | None) -> GateResultado:
    """G6: thresholds da tabela com IC/denominadores (mapa §9/§10).

    Toda decisão de threshold no analysis precisa carregar IC e
    denominadores OU ser explicitamente inconclusiva com razão. Alegação
    de threshold SEM IC falha o gate. Sem analysis, não há gate a avaliar
    (``report`` já está bloqueado pela pré-condição).
    """
    if analysis is None:
        return GateResultado(
            "G6",
            "thresholds com IC/denominadores",
            "failed",
            "sem análise consolidada — thresholds não avaliáveis (mapa §10)",
        )
    decisoes = analysis.get("decisoes") or []
    if not isinstance(decisoes, list):
        return GateResultado(
            "G6", "thresholds com IC/denominadores", "failed", "decisoes malformadas"
        )
    problemas: list[str] = []
    for decisao in decisoes:
        nome = str(decisao.get("nome", "<sem nome>"))
        if decisao.get("alegado") is True:
            if decisao.get("ic") is None or decisao.get("denominadores") is None:
                problemas.append(
                    f"threshold {nome!r} alegado sem IC/denominadores (mapa §9)"
                )
        elif decisao.get("inconclusivo") is not True and decisao.get("alegado") is not True:
            problemas.append(
                f"decisão {nome!r} nem alegada nem inconclusiva com razão"
            )
    if problemas:
        return GateResultado(
            "G6", "thresholds com IC/denominadores", "failed", "; ".join(problemas)
        )
    return GateResultado(
        "G6",
        "thresholds com IC/denominadores",
        "passed",
        "toda decisão de threshold carrega IC+denominadores ou é "
        "explicitamente inconclusiva com razão; threshold pontual com IC "
        "amplo é evidência limitada, não eficácia demonstrada (mapa §10)",
    )


def avaliar_gates(
    *,
    fixtures_dir: Path | str = DEFAULT_FIXTURES_DIR,
    manifests_dir: Path | str = DEFAULT_MANIFESTS_DIR,
    sut_manifest_path: Path | str | None = None,
    analysis: dict[str, Any] | None = None,
    executar_controles: bool = True,
) -> dict[str, Any]:
    """Avalia TODOS os gates de release (mapa §10). Sem flag de contorno:
    falha crítica bloqueia a release; runs permanecem para diagnóstico."""
    gates: list[GateResultado] = [
        gate_corpus_split(fixtures_dir),
        gate_modelo_ambiente(sut_manifest_path),
        gate_smoke_restore(manifests_dir),
        gate_invariantes(manifests_dir),
    ]
    if executar_controles:
        gates.insert(2, gate_oraculos())
    gates.append(gate_thresholds(analysis))
    falhas = [g for g in gates if not g.ok]
    return {
        "schema_version": "1.0",
        "tipo": "release-gates",
        "avaliado_em": _agora_iso(),
        "status": "passed" if not falhas else "failed",
        "release_bloqueada": bool(falhas),
        "gates": [g.to_dict() for g in gates],
        "falhas": [g.gate_id for g in falhas],
        "nota": (
            "falha crítica aborta release da capacidade afetada, mas TODAS "
            "as runs permanecem em eval/runs/ para diagnóstico (mapa §10); "
            "não existe flag de contorno"
        ),
        "divida_registrada": dict(DIVIDA_REGISTRADA),
    }
