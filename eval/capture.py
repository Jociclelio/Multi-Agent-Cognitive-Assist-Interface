"""Captura do dataset conforme metas/targets do mapa (etapa 8, §4 e §12.1).

Consolida em um manifesto de captura os conjuntos **já preparados no plano 06**
(e reutilizados, não reconstruídos — nenhum deles precisou ser refeito porque
todos estão materializados em formato consumível: JSON/JSONL commitados e
originais registrados fora do Git):

- ``eval/datasets/familias/registro-familias.json`` — 19 famílias documentais
  derivadas (task 003 do plano 06) com auditoria de parentesco da época;
- ``eval/datasets/splits.json`` — regra de split e atribuição por família;
- ``eval/datasets/agenda/{pequenas,borda}.jsonl`` — instâncias sintéticas de
  agenda (gerador determinístico, seed mestre 0);
- ``eval/corpus/registro-materiais.json`` — registro por material do corpus
  restrito (fora do Git; a captura usa apenas hashes/IDs/referências de acesso,
  nunca conteúdo).

O relatório compara contagens reais com as metas **propostas** do mapa §4 e
dos targets §12.1, declara ausências como ausências (consultas, tentativas,
trajetórias e casos de falha estão em zero, pendentes de anotadores humanos —
plano 06) e executa o auditor de parentesco/duplicatas de ``eval/audit.py``
sobre o inventário capturado.

As metas são alvos de planejamento, NÃO dados coletados e NUNCA resultados
medidos do EduAgent-OS.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from eval.audit import AuditItem, audit_items
from eval.schemas import RECORD_SCHEMAS, validate_document

__all__ = [
    "TARGETS_MAPA4",
    "TARGETS_MAPA121",
    "SPLIT_MAP",
    "capture_dataset",
    "render_markdown",
    "write_capture",
]

EVAL_DIR = Path(__file__).resolve().parent
DEFAULT_DATASETS_DIR = EVAL_DIR / "datasets"
DEFAULT_OUTPUT_DIR = DEFAULT_DATASETS_DIR / "captura"

#: Metas do mapa §4 (alvos de planejamento, não dados coletados).
TARGETS_MAPA4: dict[str, Any] = {
    "familias_documentais": {"total": 24, "por_split": {"development": 8, "validation": 4, "test": 12}},
    "consultas_por_split": 120,
    "tentativas_por_split": 120,
    "trajetorias_teste": 30,
    "sessoes_por_trajetoria": 8,
    "agenda_pequenas": 100,
    "agenda_realistas": 100,
    "agenda_split_por_familia": {"development": 0.4, "validation": 0.2, "test": 0.4},
    "casos_por_falha": {"minimo": 10, "falhas": [f"F{i:02d}" for i in range(1, 25)]},
}

#: Targets por disciplina do mapa §12.1 (revisão de planejamento, não dados).
TARGETS_MAPA121: dict[str, Any] = {
    "familias_por_disciplina": {
        "total": 12,
        "por_split": {"development": 4, "validation": 2, "test": 6},
    },
    "scans_no_corpus": 2,
    "tabelas_no_corpus": 2,
    "queries_supported_por_split": 80,
    "queries_sem_suporte_por_split": 40,
    "tentativas_por_disciplina_por_split": 60,
    "trajetorias_dev": 6,
    "trajetorias_val": 4,
    "sessoes_por_trajetoria": 8,
}

#: Nomenclatura do plano 06 -> splits canônicos do harness (mapa §3.1).
SPLIT_MAP: dict[str, str] = {
    "desenvolvimento": "development",
    "validacao": "validation",
    "teste": "test",
}

_SPLITS_CANONICOS = ("development", "validation", "test")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _count_by(items: list[dict[str, Any]], key: str, splits: tuple[str, ...]) -> dict[str, int]:
    counts = {split: 0 for split in splits}
    counts["sem_split"] = 0
    for item in items:
        split = item.get(key)
        counts[split if split in counts else "sem_split"] += 1
    return counts


def _load_familias(datasets_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    path = datasets_dir / "familias" / "registro-familias.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload["familias"], payload


def _load_agenda(datasets_dir: Path) -> dict[str, list[dict[str, Any]]]:
    agenda: dict[str, list[dict[str, Any]]] = {}
    for name in ("pequenas", "borda"):
        path = datasets_dir / "agenda" / f"{name}.jsonl"
        agenda[name] = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    return agenda


def capture_dataset(
    datasets_dir: Path | None = None,
    *,
    corpus_registro_path: Path | None = None,
) -> dict[str, Any]:
    """Consolida o inventário de captura com auditoria e metas vs. reais."""
    datasets_dir = datasets_dir if datasets_dir is not None else DEFAULT_DATASETS_DIR
    corpus_registro_path = (
        corpus_registro_path
        if corpus_registro_path is not None
        else datasets_dir.parent / "corpus" / "registro-materiais.json"
    )

    fontes: list[dict[str, str]] = []
    for rel, papel in [
        ("familias/registro-familias.json", "famílias documentais derivadas (plano 06, task 003)"),
        ("splits.json", "regra e atribuição de splits (plano 06)"),
        ("agenda/pequenas.jsonl", "instâncias sintéticas de agenda pequenas (plano 06, task 002)"),
        ("agenda/borda.jsonl", "casos de borda estruturais de agenda (plano 06, task 002/002-1)"),
    ]:
        path = datasets_dir / rel
        fontes.append(
            {
                "path": f"eval/datasets/{rel}",
                "sha256": _sha256_file(path),
                "papel": papel,
            }
        )
    registro_corpus = json.loads(corpus_registro_path.read_text(encoding="utf-8"))
    fontes.append(
        {
            "path": "eval/corpus/registro-materiais.json",
            "sha256": _sha256_file(corpus_registro_path),
            "papel": "registro por material do corpus restrito (hashes/IDs/acesso; conteúdo fora do Git)",
        }
    )

    familias, registro_familias = _load_familias(datasets_dir)
    agenda = _load_agenda(datasets_dir)
    materiais = registro_corpus["materiais"]
    corpus_hashes = {m["sha256"]: m["id"] for m in materiais}

    # ---- inventário -------------------------------------------------------
    fam_items = [
        {
            "item_id": f["familia_id"],
            "split": SPLIT_MAP[f["split"]],
            "disciplina": f["disciplina"],
            "sha256": f["sha256"],
            "derivados": f.get("membros_derivados", []),
        }
        for f in familias
    ]
    agenda_items = []
    for name in ("pequenas", "borda"):
        for inst in agenda[name]:
            agenda_items.append(
                {
                    "item_id": inst["id"],
                    "split": SPLIT_MAP[inst["split"]],
                    "split_original": inst["split"],
                    "familia_parametros": inst.get("familia_parametros"),
                    "categoria": inst.get("categoria"),
                }
            )
        # contagem usa o split original das linhas JSONL mapeado para o
        # vocabulário canônico do harness (desenvolvimento -> development etc.)
        for inst in agenda[name]:
            inst["split"] = SPLIT_MAP[inst["split"]]

    inventario = {
        "familias_documentais": {
            "total": len(fam_items),
            "por_split": _count_by(fam_items, "split", _SPLITS_CANONICOS),
            "por_disciplina": _count_by(fam_items, "disciplina", (
                "redes-de-computadores",
                "aprendizado-nao-supervisionado",
            )),
            "membros_derivados": sum(len(f["derivados"]) for f in fam_items),
        },
        "consultas": {"total": 0, "por_split": {s: 0 for s in _SPLITS_CANONICOS}},
        "tentativas": {"total": 0, "por_split": {s: 0 for s in _SPLITS_CANONICOS}},
        "trajetorias": {
            "total": 0,
            "por_split": {s: 0 for s in _SPLITS_CANONICOS},
            "sessoes_por_trajetoria_meta": TARGETS_MAPA4["sessoes_por_trajetoria"],
        },
        "agenda": {
            "pequenas": {
                "total": len(agenda["pequenas"]),
                "por_split": _count_by(agenda["pequenas"], "split", _SPLITS_CANONICOS),
                "origem": "sintético (gerador determinístico, seed mestre 0)",
            },
            "bordas": {
                "total": len(agenda["borda"]),
                "por_split": _count_by(agenda["borda"], "split", _SPLITS_CANONICOS),
                "origem": "estrutural (gerador determinístico)",
            },
            "realistas": {"total": 0},
        },
        "casos_de_falha": {
            "total": 0,
            "por_falha": {fid: 0 for fid in TARGETS_MAPA4["casos_por_falha"]["falhas"]},
        },
    }

    # ---- auditor de parentesco/duplicatas (mapa §4) -----------------------
    audit_entries = [
        AuditItem(
            item_id=f["familia_id"],
            split=SPLIT_MAP[f["split"]],
            sha256=f["sha256"],
            derived_from=tuple(f.get("membros_derivados", [])),
            source_hashes=(f["sha256"],),
            kind="familia_documental",
        )
        for f in familias
    ]
    for inst in agenda_items:
        # aresta de derivação SOMENTE quando o pai existe de fato no grafo
        # (nó "agenda-parametros:<família>" é criado abaixo); os casos de
        # borda sem familia_parametros são intencionalmente independentes e
        # ficam sem aresta — nunca apontando para o próprio ID.
        parent = inst.get("familia_parametros")
        audit_entries.append(
            AuditItem(
                item_id=inst["item_id"],
                split=inst["split"],
                sha256=None,
                derived_from=(f"agenda-parametros:{parent}",) if parent else (),
                kind="agenda",
            )
        )
    # nós de família de parâmetros de agenda (agrupam instâncias; sem split)
    param_families = sorted(
        {
            inst["familia_parametros"]
            for inst in agenda_items
            if inst.get("familia_parametros")
        }
    )
    for fam in param_families:
        audit_entries.append(
            AuditItem(item_id=f"agenda-parametros:{fam}", split=None, kind="familia_parametros")
        )

    # ouro: nenhum produzido (plano 06 — anotação pendente de avaliadores);
    # o campo existe para a auditoria de vazamento quando o ouro existir.
    gold_source_hashes: list[str] = []
    auditoria = audit_items(
        audit_entries,
        gold_source_hashes=gold_source_hashes,
        corpus_hashes=corpus_hashes,
    )

    # ---- metas vs. reais, com desvios justificados ------------------------
    metas_e_desvios = _metas_e_desvios(inventario, registro_familias, registro_corpus)

    return {
        "schema_version": "1.0",
        "captura": {
            "tarefa": ".agents/tasks/08-mapa-completo-da-testagem/002-schemas-de-registro-e-captura-de-dataset.md",
            "referencia_normativa": "fase2/documentos/08_mapa_completo_da_testagem.md, seções 3, 4 e 12.1",
            "fontes_utilizadas": fontes,
            "reutilizacao": "conjuntos preparados no plano 06 reutilizados em formato consumível; nada foi reconstruído e nenhum corpus foi fabricado",
        },
        "schemas": {
            "registros": sorted(RECORD_SCHEMAS),
            "local": "eval/schemas/ (JSON Schema draft 2020-12, additionalProperties: false)",
            "fixtures": "eval/fixtures/records/{positivos,negativos}",
        },
        "inventario": inventario,
        "auditoria": auditoria,
        "metas_e_desvios": metas_e_desvios,
        "corpus_restrito": {
            "conteudo": "fora do Git (regra .gitignore; eval/corpus/originais/)",
            "publicavel": "hashes, IDs, manifestos e referências de acesso em eval/corpus/registro-materiais.json (modelo D2: uso privado, sem redistribuição)",
            "materiais": len(materiais),
        },
        "limites": {
            "nada_medido": "contagens são insumo de disponibilidade de dados; nenhuma execução do EduAgent-OS e nenhum resultado experimental está nesta captura",
            "ouro": "nenhum GoldRecord existe (anotação pendente de dois avaliadores humanos independentes — plano 06); auditoria de vazamento de ouro preparada e sem dados a auditar",
        },
    }


def _metas_e_desvios(
    inventario: dict[str, Any],
    registro_familias: dict[str, Any],
    registro_corpus: dict[str, Any],
) -> list[dict[str, Any]]:
    """Contagens reais versus metas §4/§12.1, com desvios justificados."""
    fams = inventario["familias_documentais"]
    scans = sum(
        1
        for m in registro_corpus["materiais"]
        if "scan" in m.get("variedade_coberta", [])
    )
    tabelas = sum(
        1
        for m in registro_corpus["materiais"]
        if "tabela_como_material" in m.get("variedade_coberta", [])
    )
    return [
        {
            "conjunto": "famílias documentais",
            "meta_mapa4": TARGETS_MAPA4["familias_documentais"],
            "meta_mapa121": {
                **TARGETS_MAPA121["familias_por_disciplina"],
                "por_disciplina_alvo": ["redes-de-computadores", "aprendizado-nao-supervisionado"],
            },
            "contagem_real": fams["total"],
            "por_split_real": fams["por_split"],
            "desvio": "meta 24 não alcançada (19); mínimos da decisão D4 do plano 06 (com emenda E1) atendidos: 19 ≥ 18; dev 6 ≥ 6; val 3 ≥ 3; test 10 ≥ 9; ≥5 por disciplina",
            "ausencia": False,
        },
        {
            "conjunto": "scans e tabelas no corpus",
            "meta_mapa121": {
                "scans": TARGETS_MAPA121["scans_no_corpus"],
                "tabelas": TARGETS_MAPA121["tabelas_no_corpus"],
            },
            "contagem_real": {"scans": scans, "tabelas": tabelas},
            "desvio": "suplementos opcionais pela emenda E1 da D4 (professores não costumam fornecer; o sistema não depende deles) — ausência registrada como ausência, sem bloqueio",
            "ausencia": scans == 0 or tabelas == 0,
        },
        {
            "conjunto": "consultas por split",
            "meta_mapa4": {"por_split": TARGETS_MAPA4["consultas_por_split"]},
            "meta_mapa121": {
                "supported": TARGETS_MAPA121["queries_supported_por_split"],
                "sem_suporte": TARGETS_MAPA121["queries_sem_suporte_por_split"],
            },
            "contagem_real": inventario["consultas"],
            "desvio": "coleta pendente de anotação com dois avaliadores humanos independentes (plano 06): redigir consultas sem ouro humano produziria itens sem referencial de julgamento — ausência registrada como ausência",
            "ausencia": True,
        },
        {
            "conjunto": "tentativas por split",
            "meta_mapa4": {"por_split": TARGETS_MAPA4["tentativas_por_split"]},
            "meta_mapa121": {
                "por_disciplina_por_split": TARGETS_MAPA121["tentativas_por_disciplina_por_split"]
            },
            "contagem_real": inventario["tentativas"],
            "desvio": "dependem de itens válidos (O05) e de rubricas pilotadas; rubricas seguem em rascunho não pilotado por indisponibilidade de avaliadores (plano 06) — ausência registrada como ausência",
            "ausencia": True,
        },
        {
            "conjunto": "trajetórias longitudinais (8 sessões)",
            "meta_mapa4": {
                "teste": TARGETS_MAPA4["trajetorias_teste"],
                "sessoes": TARGETS_MAPA4["sessoes_por_trajetoria"],
            },
            "meta_mapa121": {
                "dev": TARGETS_MAPA121["trajetorias_dev"],
                "val": TARGETS_MAPA121["trajetorias_val"],
                "sessoes": TARGETS_MAPA121["sessoes_por_trajetoria"],
            },
            "contagem_real": inventario["trajetorias"],
            "desvio": "roteiros de 8 sessões ancoram em itens com ouro humano, ainda não produzidos (plano 06) — ausência registrada como ausência",
            "ausencia": True,
        },
        {
            "conjunto": "agenda pequenas",
            "meta_mapa4": {"total": TARGETS_MAPA4["agenda_pequenas"]},
            "contagem_real": inventario["agenda"]["pequenas"],
            "desvio": "meta numérica atingida com dados sintéticos publicáveis (decisão D2); não são dados coletados nem execuções do sistema",
            "ausencia": False,
        },
        {
            "conjunto": "agenda realistas",
            "meta_mapa4": {"total": TARGETS_MAPA4["agenda_realistas"]},
            "contagem_real": inventario["agenda"]["realistas"],
            "desvio": "derivam de restrições reais das disciplinas, pendentes de coleta com corpus completo — ausência registrada como ausência",
            "ausencia": True,
        },
        {
            "conjunto": "casos de falha F01–F24",
            "meta_mapa4": TARGETS_MAPA4["casos_por_falha"],
            "contagem_real": inventario["casos_de_falha"],
            "desvio": "autoria dos casos base depende de ouro humano (famílias-fonte já derivadas) e dos controladores de falha da etapa 8; nenhuma falha declarada N/A nesta captura — ausência registrada como ausência",
            "ausencia": True,
        },
    ]


def render_markdown(report: dict[str, Any]) -> str:
    """Renderiza o relatório de captura em Markdown (português)."""
    inv = report["inventario"]
    fams = inv["familias_documentais"]
    audit = report["auditoria"]
    lines = [
        "# Captura do dataset — metas do mapa §4/§12.1 versus contagens reais",
        "",
        "Gerada por `eval/capture.py` (task 002 do plano 08). As metas são",
        "**alvos de planejamento** — não dados coletados e nunca resultados",
        "medidos. Ausências são declaradas como ausências; nada foi fabricado.",
        "",
        "## Fontes utilizadas (reutilização dos conjuntos do plano 06)",
        "",
    ]
    for fonte in report["captura"]["fontes_utilizadas"]:
        lines.append(
            f"- `{fonte['path']}` (sha256 `{fonte['sha256'][:16]}…`) — {fonte['papel']}"
        )
    lines += [
        "",
        f"{report['captura']['reutilizacao']}.",
        "",
        "## Inventário capturado",
        "",
        f"- **Famílias documentais:** {fams['total']} "
        f"(development {fams['por_split']['development']}, validation {fams['por_split']['validation']}, "
        f"test {fams['por_split']['test']}; membros derivados: {fams['membros_derivados']})",
        f"- **Consultas:** 0 por split (ausência — anotação humana pendente)",
        f"- **Tentativas:** 0 por split (ausência — rubricas não pilotadas)",
        f"- **Trajetórias:** 0 (ausência — itens com ouro humano pendentes)",
        f"- **Agenda:** {inv['agenda']['pequenas']['total']} pequenas sintéticas "
        f"({inv['agenda']['pequenas']['por_split']['development']}/"
        f"{inv['agenda']['pequenas']['por_split']['validation']}/"
        f"{inv['agenda']['pequenas']['por_split']['test']}), "
        f"{inv['agenda']['bordas']['total']} bordas estruturais, 0 realistas (ausência)",
        f"- **Casos de falha F01–F24:** 0 por falha (ausência)",
        "",
        "## Auditoria de parentesco/duplicatas (mapa §4)",
        "",
        f"- Resultado: **{audit['resultado']}** sobre {audit['itens']} itens "
        f"({len(audit['clusters'])} clusters = componentes de parentesco).",
        f"- Hashes duplicados: {len(audit['hashes_duplicados'])}.",
        f"- Arestas `derived_from` com pai ausente (violação): "
        f"{len(audit['arestas_com_pai_ausente'])}.",
        f"- Violações de split (parentes repartidos): {len(audit['violacoes_de_split'])}.",
        f"- Fontes de ouro presentes no corpus: {len(audit['gold_no_corpus'])} "
        "(nenhum ouro existe ainda; verificação preparada).",
        f"- {audit['revisao_humana']}",
        "",
        "## Contagens versus metas (alvos de planejamento, não resultados)",
        "",
        "| Conjunto | Meta (mapa §4 / §12.1) | Real | Desvio e justificativa |",
        "|---|---|---|---|",
    ]
    for item in report["metas_e_desvios"]:
        real = item["contagem_real"]
        if isinstance(real, dict) and "por_split" in real:
            total = real.get("total", "?")
        elif isinstance(real, dict) and "total" in real:
            total = real["total"]
        elif isinstance(real, dict):
            total = ", ".join(f"{k} {v}" for k, v in real.items())
        else:
            total = real
        meta = json.dumps(item.get("meta_mapa4", item.get("meta_mapa121")), ensure_ascii=False)
        meta_short = meta if len(meta) <= 80 else meta[:77] + "..."
        flag = " (**ausência**)" if item.get("ausencia") else ""
        lines.append(f"| {item['conjunto']} | `{meta_short}` | {total}{flag} | {item['desvio']} |")
    lines += [
        "",
        "## Corpus restrito",
        "",
        f"- {report['corpus_restrito']['conteudo']}.",
        f"- Publicável: {report['corpus_restrito']['publicavel']}.",
        f"- Materiais registrados: {report['corpus_restrito']['materiais']}.",
        "",
        "## Limites",
        "",
        f"- {report['limites']['nada_medido']}.",
        f"- {report['limites']['ouro']}.",
        "",
    ]
    return "\n".join(lines)


def write_capture(
    output_dir: Path | None = None,
    datasets_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Executa a captura e grava manifesto JSON + relatório Markdown."""
    output_dir = output_dir if output_dir is not None else DEFAULT_OUTPUT_DIR
    report = capture_dataset(datasets_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "manifesto-captura.json"
    md_path = output_dir / "relatorio-captura.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path
