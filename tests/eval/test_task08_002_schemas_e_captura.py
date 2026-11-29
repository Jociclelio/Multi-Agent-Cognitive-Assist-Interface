"""Tests da task 08-002 — schemas de registro e captura de dataset (mapa §3/§4/§12.1).

Cobre:
- C1: cinco schemas estritos (CaseRecord/GoldRecord/RunRecord/MetricRecord/
  AnnotationRecord) com fixtures positivas e negativas; documento inválido
  rejeitado com erro claro (caminho JSON + causa); regras semânticas do §3.4
  (value=null com missing_reason, denominador zero, flag infinite);
- C2: captura do dataset reutilizando os conjuntos do plano 06, auditor de
  parentesco/duplicatas (grafo de componentes = clusters), splits que nunca
  repartem parentes e relatório de contagens versus metas com desvios
  justificados e ausências declaradas;
- C3: formato de anotação compatível com o protocolo da etapa 6 (dois
  especialistas + adjudicação) e classificação "falha de harness ≠ falha SUT".
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval.audit import AuditItem, audit_items, compute_components
from eval.capture import SPLIT_MAP, capture_dataset
from eval.cli import main as cli_main
from eval.registry import RECORD_TYPES, classify_run, validate_record
from eval.schemas import (
    RECORD_SCHEMAS,
    RecordValidationError,
    SCHEMA_DIR,
    validate_document,
    validate_record_fixtures,
)
from eval.annotation.agreement import (
    annotation_key,
    cohen_kappa,
    compare_evaluators,
)
from eval.annotation.adjudication import (
    adjudication_ref,
    aplicar_adjudicacao,
    pendencias_de_adjudicacao,
)

REPO = Path(__file__).resolve().parents[2]
SCHEMAS = REPO / "eval" / "schemas"
RECORDS = REPO / "eval" / "fixtures" / "records"

# hashes sintéticos (nenhum conteúdo de corpus restrito)
H_A = "sha256:" + "a1" * 32
H_B = "sha256:" + "b2" * 32
H_C = "sha256:" + "c3" * 32


# ---------------------------------------------------------------------------
# C1 — schemas estritos com fixtures positivas e negativas
# ---------------------------------------------------------------------------


class TestC1Schemas:
    def test_cinco_schemas_presentes_e_registrados(self):
        arquivos = {p.name for p in SCHEMAS.glob("*.schema.json")}
        assert arquivos == set(RECORD_SCHEMAS.values())
        assert sorted(RECORD_TYPES) == sorted(RECORD_SCHEMAS)
        for filename in RECORD_SCHEMAS.values():
            schema = json.loads((SCHEMAS / filename).read_text(encoding="utf-8"))
            assert schema["additionalProperties"] is False
            assert schema["$schema"].startswith("https://json-schema.org/draft/")

    def test_fixtures_positivas_passam(self):
        positivas = list((RECORDS / "positivos").glob("*.json"))
        assert len(positivas) == 5  # um por schema
        problems = [
            p for p in validate_record_fixtures(RECORDS) if "positiva" in p
        ]
        assert problems == []

    def test_fixtures_negativas_rejeitadas_com_erro_claro(self):
        negativas = list((RECORDS / "negativos").glob("*.json"))
        assert len(negativas) >= 10  # ao menos uma regra violada por schema
        problems = [p for p in validate_record_fixtures(RECORDS) if "negativa" in p]
        assert problems == []

    @pytest.mark.parametrize(
        ("record_type", "field"),
        [
            ("case", "case_id"),
            ("gold", "gold_id"),
            ("run", "run_id"),
            ("metric", "run_id"),
            ("annotation", "blind_artifact_id"),
        ],
    )
    def test_documento_vazio_rejeitado_com_caminho_claro(self, record_type, field):
        with pytest.raises(RecordValidationError) as exc:
            validate_document(record_type, {"schema_version": "1.0"})
        mensagem = str(exc.value)
        assert record_type in mensagem and "required property" in mensagem

    def test_campos_solto_rejeitado_em_todos_os_schemas(self):
        validos = {
            "case": json.loads((RECORDS / "positivos/case-positivo.json").read_text()),
            "gold": json.loads((RECORDS / "positivos/gold-positivo.json").read_text()),
            "run": json.loads((RECORDS / "positivos/run-positivo.json").read_text()),
            "metric": json.loads((RECORDS / "positivos/metric-positivo.json").read_text()),
            "annotation": json.loads(
                (RECORDS / "positivos/annotation-positivo.json").read_text()
            ),
        }
        for record_type, document in validos.items():
            extra = {**document, "campo_solto": 1}
            with pytest.raises(RecordValidationError) as exc:
                validate_document(record_type, extra)
            assert "campo_solto" in str(exc.value)

    def test_metric_value_nulo_exige_missing_reason(self):
        base = json.loads((RECORDS / "negativos/metric-negativo-value-nulo-sem-razao.json").read_text())
        with pytest.raises(RecordValidationError, match="missing_reason"):
            validate_document("metric", base)
        # com razão, passa (indefinida declarada, nunca zero automático)
        ok = {**base, "missing_reason": "denominador zero: sem tentativas elegíveis"}
        validate_document("metric", ok)

    def test_metric_eligible_false_exige_missing_reason(self):
        base = json.loads(
            (RECORDS / "negativos/metric-negativo-eligible-falso-sem-razao.json").read_text()
        )
        assert base["eligible"] is False and base["value"] is not None
        with pytest.raises(RecordValidationError, match="eligible=false"):
            validate_document("metric", base)
        ok = {**base, "missing_reason": "denominador abaixo do mínimo elegível"}
        validate_document("metric", ok)

    def test_metric_denominador_zero_nunca_zero_automatico(self):
        base = json.loads(
            (RECORDS / "negativos/metric-negativo-denominador-zero-com-valor.json").read_text()
        )
        with pytest.raises(RecordValidationError, match="denominator=0"):
            validate_document("metric", base)

    def test_metric_infinite_flag_em_vez_de_json_infinity(self):
        base = json.loads((RECORDS / "negativos/metric-negativo-infinite-com-valor.json").read_text())
        with pytest.raises(RecordValidationError, match="infinite=true"):
            validate_document("metric", base)
        ok = {**base, "value": None, "missing_reason": "log loss infinita (flag serializada)"}
        validate_document("metric", ok)

    def test_metric_exatamente_um_de_output_ou_failure(self):
        base = json.loads((RECORDS / "positivos/metric-positivo.json").read_text())
        dois = {**base, "failure_id": "FLW-001"}
        with pytest.raises(RecordValidationError, match="exatamente um"):
            validate_document("metric", dois)

    def test_gold_rejeita_arrays_vazios_que_parecem_ouro_negativo(self):
        base = json.loads((RECORDS / "negativos/gold-negativo-arrays-vazios.json").read_text())
        with pytest.raises(RecordValidationError, match="should be non-empty"):
            validate_document("gold", base)

    def test_gold_temporal_ledger_distingue_dia_e_datetime(self):
        ok = json.loads((RECORDS / "positivos/gold-positivo.json").read_text())
        ok["temporal_ledger"].append(
            {
                "event_id": "TMP-002",
                "date_kind": "datetime",
                "semantics": "registration",
                "value": "2026-11-29T12:00:00Z",
            }
        )
        validate_document("gold", ok)
        ruim = json.loads((RECORDS / "positivos/gold-positivo.json").read_text())
        ruim["temporal_ledger"][0]["value"] = "10/12/2026"  # dia fora do formato ISO
        with pytest.raises(RecordValidationError, match="temporal_ledger"):
            validate_document("gold", ruim)

    def test_run_condition_enum_alinhado_ao_adapter(self):
        from eval.adapters import CONDITIONS

        schema = json.loads((SCHEMAS / "run-record.schema.json").read_text())
        assert set(schema["properties"]["condition"]["enum"]) == set(CONDITIONS)

    def test_annotation_spans_start_end(self):
        base = json.loads(
            (RECORDS / "negativos/annotation-negativo-span-invertido.json").read_text()
        )
        with pytest.raises(RecordValidationError, match="start > end"):
            validate_document("annotation", base)

    def test_validate_record_via_registry(self):
        document = json.loads((RECORDS / "positivos/case-positivo.json").read_text())
        validate_record("case", document)
        with pytest.raises(RecordValidationError):
            validate_record("case", {})
        with pytest.raises(RecordValidationError, match="desconhecido"):
            validate_record("bogus", {})

    def test_cli_validate_inclui_schemas_de_registro(self):
        assert cli_main(["validate"]) == 0


# ---------------------------------------------------------------------------
# C2 — auditor de parentesco/duplicatas, clusters e splits
# ---------------------------------------------------------------------------


class TestC2Auditor:
    def test_componentes_de_parentesco_sao_os_clusters(self):
        items = [
            AuditItem("doc-base", split="test", sha256=H_A, kind="familia_documental"),
            AuditItem("query-1", split="test", derived_from=("doc-base",), source_hashes=(H_A,)),
            AuditItem("query-2", split="test", derived_from=("query-1",), source_hashes=(H_A,)),
            AuditItem("outro-doc", split="development", sha256=H_B, kind="familia_documental"),
        ]
        clusters = compute_components(items)
        assert sorted(clusters.values(), key=lambda m: m[0]) == [
            ("doc-base", "query-1", "query-2"),
            ("outro-doc",),
        ]
        assert list(clusters) == ["CLUS-001", "CLUS-002"]

    def test_hash_duplicado_e_detectado_e_reprova(self):
        report = audit_items(
            [
                AuditItem("item-1", split="test", sha256=H_A),
                AuditItem("item-2", split="test", sha256=H_A),
            ]
        )
        assert report["resultado"] == "failed"
        assert H_A in report["hashes_duplicados"]

    def test_split_nunca_reparte_parentes(self):
        report = audit_items(
            [
                AuditItem("doc-base", split="test", sha256=H_A),
                AuditItem("derivado", split="development", derived_from=("doc-base",)),
            ]
        )
        assert report["resultado"] == "failed"
        assert len(report["violacoes_de_split"]) == 1
        violacao = report["violacoes_de_split"][0]
        assert set(violacao["splits"]) == {"development", "test"}

    def test_item_sem_split_e_pendencia_nao_violacao(self):
        report = audit_items(
            [
                AuditItem("doc-base", split="test", sha256=H_A),
                AuditItem("derivado", split=None, derived_from=("doc-base",)),
            ]
        )
        assert report["resultado"] == "passed"
        assert report["itens_sem_split"] == ["derivado"]

    def test_aresta_com_pai_ausente_e_violacao(self):
        report = audit_items(
            [
                AuditItem("doc-base", split="test", sha256=H_A),
                AuditItem("derivado", split="test", derived_from=("fantasma",)),
            ]
        )
        assert report["resultado"] == "failed"
        pendentes = report["arestas_com_pai_ausente"]
        assert len(pendentes) == 1
        assert pendentes[0]["de"] == "derivado"
        assert pendentes[0]["pai_ausente"] == "fantasma"
        # mensagem clara apontando os IDs (na aresta e no registro de violação)
        assert "derivado" in pendentes[0]["regra"] or "fantasma" in pendentes[0]["regra"]
        aresta = next(
            e for e in report["arestas"] if e["kind"] == "derived_from_sem_no"
        )
        assert aresta["de"] == "derivado" and aresta["para"] == "fantasma"

    def test_aresta_com_pai_presente_nao_viola(self):
        report = audit_items(
            [
                AuditItem("doc-base", split="test", sha256=H_A),
                AuditItem("derivado", split="test", derived_from=("doc-base",)),
            ]
        )
        assert report["resultado"] == "passed"
        assert report["arestas_com_pai_ausente"] == []
        assert not [e for e in report["arestas"] if e["kind"] == "derived_from_sem_no"]

    def test_vazamento_de_ouro_no_corpus(self):
        report = audit_items(
            [AuditItem("doc-corpus", split="test", sha256=H_A)],
            gold_source_hashes=[H_A],
            corpus_hashes={H_A: "mat-001"},
        )
        assert report["resultado"] == "failed"
        assert report["gold_no_corpus"][0]["material"] == "mat-001"

    def test_ouro_ausente_nao_produz_falso_positivo(self):
        report = audit_items(
            [AuditItem("doc-corpus", split="test", sha256=H_A)],
            gold_source_hashes=[],
            corpus_hashes={H_A: "mat-001"},
        )
        assert report["resultado"] == "passed"
        assert report["gold_no_corpus"] == []

    def test_fonte_compartilhada_forma_parentesco(self):
        report = audit_items(
            [
                AuditItem("q-1", split="test", source_hashes=(H_C,)),
                AuditItem("q-2", split="test", source_hashes=(H_C,)),
            ]
        )
        kinds = {e["kind"] for e in report["arestas"]}
        assert "fonte_compartilhada" in kinds
        assert len(report["clusters"]) == 1


class TestC2Captura:
    @pytest.fixture(scope="class")
    def report(self) -> dict:
        return capture_dataset()

    def test_fontes_utilizadas_registradas_com_hash(self, report):
        caminhos = {f["path"] for f in report["captura"]["fontes_utilizadas"]}
        assert "eval/datasets/familias/registro-familias.json" in caminhos
        assert "eval/datasets/splits.json" in caminhos
        assert "eval/datasets/agenda/pequenas.jsonl" in caminhos
        assert "eval/corpus/registro-materiais.json" in caminhos
        for fonte in report["captura"]["fontes_utilizadas"]:
            assert len(fonte["sha256"]) == 64

    def test_inventario_conferindo_com_plano06(self, report):
        inv = report["inventario"]
        assert inv["familias_documentais"]["total"] == 19
        assert inv["familias_documentais"]["por_split"] == {
            "development": 6,
            "validation": 3,
            "test": 10,
            "sem_split": 0,
        }
        assert inv["familias_documentais"]["por_disciplina"] == {
            "redes-de-computadores": 9,
            "aprendizado-nao-supervisionado": 10,
            "sem_split": 0,
        }
        # agenda pequenas 40/20/40 exato por família inteira (plano 06)
        assert inv["agenda"]["pequenas"]["por_split"] == {
            "development": 40,
            "validation": 20,
            "test": 40,
            "sem_split": 0,
        }
        assert inv["agenda"]["bordas"]["por_split"] == {
            "development": 2,
            "validation": 2,
            "test": 2,
            "sem_split": 0,
        }

    def test_ausencias_declaradas_como_ausencias(self, report):
        inv = report["inventario"]
        for conjunto in ("consultas", "tentativas", "trajetorias", "casos_de_falha"):
            assert inv[conjunto]["total"] == 0
        assert inv["agenda"]["realistas"]["total"] == 0
        ausentes = {m["conjunto"] for m in report["metas_e_desvios"] if m["ausencia"]}
        assert {"consultas por split", "tentativas por split"} <= ausentes

    def test_metas_sao_rotuladas_como_alvos_de_planejamento(self, report):
        for item in report["metas_e_desvios"]:
            assert item["desvio"]  # desvio justificado item a item
        assert report["limites"]["nada_medido"]

    def test_auditoria_da_captura_passa_sem_violacao_de_split(self, report):
        assert report["auditoria"]["resultado"] == "passed"
        assert report["auditoria"]["hashes_duplicados"] == {}
        assert report["auditoria"]["violacoes_de_split"] == []
        # clusters = componentes de parentesco (19 famílias + famílias de
        # parâmetros de agenda + bordas independentes)
        assert len(report["auditoria"]["clusters"]) >= 19

    def test_captura_nao_emite_aresta_sem_pai_existente(self, report):
        auditoria = report["auditoria"]
        assert auditoria["arestas_com_pai_ausente"] == []
        assert not [
            e for e in auditoria["arestas"] if e["kind"] == "derived_from_sem_no"
        ]
        # os 6 casos de borda (sem familia_parametros) são intencionalmente
        # independentes: cada um é cluster próprio, sem aresta pendente
        membros_borda = {
            "agenda-borda-dev-01",
            "agenda-borda-dev-02",
            "agenda-borda-val-01",
            "agenda-borda-val-02",
            "agenda-borda-test-01",
            "agenda-borda-test-02",
        }
        clusters_borda = [
            c for c in auditoria["clusters"].values() if set(c["membros"]) & membros_borda
        ]
        assert len(clusters_borda) == 6
        for cluster in clusters_borda:
            assert len(cluster["membros"]) == 1

    def test_corpus_restrito_por_referencia_nao_por_conteudo(self, report):
        corpus = report["corpus_restrito"]
        assert "fora do Git" in corpus["conteudo"]
        assert corpus["materiais"] == 19
        bruto = json.dumps(report, ensure_ascii=False)
        # nenhum conteúdo do registro de materiais vaza para a captura (só
        # hashes/IDs/caminho do registro): sem descrição de conteúdo, sem
        # fonte, sem referência de acesso por material
        for campo in ("conteudo_relevante", "referencia_de_acesso", '"fonte"'):
            assert campo not in bruto, campo

    def test_manifesto_e_relatorio_gerados_e_coerentes(self, tmp_path):
        from eval.capture import write_capture

        json_path, md_path = write_capture(output_dir=tmp_path)
        saved = json.loads(json_path.read_text(encoding="utf-8"))
        reference = capture_dataset()
        # determinística: relatório idêntico entre execuções
        assert saved["inventario"] == reference["inventario"]
        md = md_path.read_text(encoding="utf-8")
        assert "alvos de planejamento" in md
        assert "19" in md and "40/20/40" in md

    def test_split_map_cobre_vocabulario_do_plano06(self):
        assert SPLIT_MAP == {
            "desenvolvimento": "development",
            "validacao": "validation",
            "teste": "test",
        }


# ---------------------------------------------------------------------------
# C3 — anotação (dois especialistas + adjudicação) e regra harness ≠ SUT
# ---------------------------------------------------------------------------


def _annotation(bld: str, evaluator: str, label, dimension="corretude", criterion="citations_resolve"):
    return {
        "schema_version": "1.0",
        "blind_artifact_id": bld,
        "evaluator_id_pseudonym": evaluator,
        "rubric_version": "v0.1-rascunho",
        "dimension": dimension,
        "criterion": criterion,
        "label": label,
        "reason": "julgamento sintético de teste",
        "certainty_category": "certain",
        "annotated_at": "2026-11-29T12:00:00Z",
    }


class TestC3Anotacao:
    def test_dois_especialistas_concordam_sem_adjudicador(self):
        a = [_annotation("BLD-0001", "avaliador-a", "aceito")]
        b = [_annotation("BLD-0001", "avaliador-b", "aceito")]
        comparison = compare_evaluators(a, b)
        assert comparison["concordantes"] == [annotation_key(a[0])]
        assert comparison["discordantes"] == []
        resultado = aplicar_adjudicacao(a, b, [])
        assert resultado["nao_resolvidas"] == []
        assert resultado["resolvidas_por_adjudicacao"] == []
        assert annotation_key(resultado["finais"][annotation_key(a[0])]) == annotation_key(a[0])

    def test_discordancia_vai_para_adjudicador(self):
        a = [_annotation("BLD-0002", "avaliador-a", "aceito")]
        b = [_annotation("BLD-0002", "avaliador-b", "rejeitado")]
        adj = [_annotation("BLD-0002", "adjudicador-c", "rejeitado")]
        comparison = compare_evaluators(a, b)
        assert comparison["discordantes"] == [annotation_key(a[0])]
        assert pendencias_de_adjudicacao(comparison) == [annotation_key(a[0])]
        resultado = aplicar_adjudicacao(a, b, adj)
        assert resultado["nao_resolvidas"] == []
        final = resultado["finais"][annotation_key(a[0])]
        assert final["evaluator_id_pseudonym"] == "adjudicador-c"
        assert resultado["adjudicacao_ref"].startswith("sha256:")

    def test_adjudicacao_em_falta_nao_e_silenciada(self):
        a = [_annotation("BLD-0003", "avaliador-a", "aceito")]
        b = [_annotation("BLD-0003", "avaliador-b", "rejeitado")]
        resultado = aplicar_adjudicacao(a, b, [])
        assert resultado["nao_resolvidas"] == [annotation_key(a[0])]
        assert annotation_key(a[0]) not in resultado["finais"]

    def test_adjudicador_nao_re_julga_acordos(self):
        a = [_annotation("BLD-0004", "avaliador-a", "aceito")]
        b = [_annotation("BLD-0004", "avaliador-b", "aceito")]
        adj = [_annotation("BLD-0004", "adjudicador-c", "rejeitado")]
        with pytest.raises(RecordValidationError, match="acordo"):
            aplicar_adjudicacao(a, b, adj)

    def test_ausencia_de_um_especialista_exige_adjudicacao(self):
        a = [_annotation("BLD-0005", "avaliador-a", "aceito")]
        b: list = []
        comparison = compare_evaluators(a, b)
        assert comparison["ausentes"] == [annotation_key(a[0])]
        resultado = aplicar_adjudicacao(a, b, [_annotation("BLD-0005", "adjudicador-c", "aceito")])
        assert resultado["nao_resolvidas"] == []

    def test_kappa_pode_ser_menor_que_um(self):
        kappa = cohen_kappa(
            ["aceito", "rejeitado", "aceito", "rejeitado"],
            ["aceito", "aceito", "aceito", "rejeitado"],
        )
        assert kappa < 1.0
        assert cohen_kappa(["a", "b"], ["a", "b"]) == 1.0
        with pytest.raises(ValueError):
            cohen_kappa([], [])

    def test_adjudicacao_ref_deterministica(self):
        adj = [_annotation("BLD-0006", "adjudicador-c", "aceito")]
        assert adjudication_ref(adj) == adjudication_ref(list(adj))

    def test_registro_de_anotacao_invalido_rejeitado_no_fluxo(self):
        a = [_annotation("BLD-0007", "avaliador-a", "aceito")]
        b = [{**_annotation("BLD-0007", "avaliador-b", "aceito"), "campo_solto": 1}]
        with pytest.raises(RecordValidationError, match="campo_solto"):
            aplicar_adjudicacao(a, b, [])


class TestC3HarnessNaoEhSUT:
    def test_falha_de_harness_classificada_distinta(self):
        clean = json.loads((RECORDS / "positivos/run-positivo.json").read_text())
        assert classify_run(clean) == "sut"
        com_erro = {**clean, "harness_error": {"code": "SANDBOX_CRASH", "message": "boom"}}
        assert classify_run(com_erro) == "harness_error"

    def test_run_sem_campo_harness_error_e_invalida_para_classificacao(self):
        with pytest.raises(ValueError, match="harness_error"):
            classify_run({"run_id": "RUN-1"})
