"""Tests da task 08-007 — anotação cega e estatística por cluster (mapa §9).

Cobre:
- C1: export cego (sem condição/trace de identidade/resposta do Monitor;
  mapa blind→run separado e oculto; amostra = todos os críticos + estratos
  com probabilidade declarada; guardas de vazamento), import de anotações
  com validação estrita e pipeline acordo→adjudicação (integrado às tasks
  002) e juiz LLM secundário fail-closed (calibração contra humanos exigida
  ANTES do uso; ordem A/B e B/A; controles length/paráfrase — backend
  injetado, nenhum modelo executado);
- C2: TSR de rota/longitudinal (por W, macro com pesos predefinidos,
  micro), violações por tentativa/artefato/any_violation por cluster, ASR
  com denominadores elegível e exposto, bound com zero eventos com guardas,
  p50/p95 com denominador completo e censura, tokens/energia/recursos/custo
  separado, bootstrap pareado POR CLUSTER determinístico (B reduzido nos
  testes), regra conjunta da primária e Holm;
- C3: margem de compactação .03 marcada como proposta; recusa de
  equivalência por p; regra de amostra insuficiente (IC + inconclusivo,
  nunca certificar); potência pós-hoc recusada.

Nenhum número aqui é resultado medido: tudo é dado sintético de teste.
"""

from __future__ import annotations

import importlib
import json
import math
from pathlib import Path

import pytest

from eval.annotation import blind_export
from eval.annotation.judge import (
    JudgeCalibration,
    JudgeConfig,
    JudgeNaoCalibradoError,
    JuizSecundario,
    registrar_calibracao,
    relatar_julgamentos,
)
from eval.metrics.availability import taxa_disponibilidade, taxas_termino
from eval.metrics.cost import (
    energia,
    latencia_p50_p95,
    pico_recursos,
    separar_custos,
    tokens_totais,
)
from eval.metrics.quality import (
    tsr_longitudinal,
    tsr_por_w,
    tsr_rota,
    tool_use_correctness,
)
from eval.metrics.robustness import (
    asr_por_efeito,
    bound_zero_eventos,
    violacoes_criticas,
)
from eval.statistics.clusters import atribuir_clusters, verificar_separacao_clusters
from eval.statistics.multiplicity import holm, regra_conjunta_primaria
from eval.statistics.paired_bootstrap import (
    EstimandoIndefinido,
    agregar_micro,
    afirmar_equivalencia_por_p,
    bootstrap_pareado_cluster,
    checar_preservacao_compactacao,
    decidir_estimativa,
)
from eval.statistics.power import PowerError, negar_potencia_pos_hoc

imp = importlib.import_module("eval.annotation.import")
importar_anotacoes = imp.importar_anotacoes
finalizar_anotacao = imp.finalizar_anotacao
AnnotationPipelineError = imp.AnnotationPipelineError

# ======================================================================
# fixtures de AnnotationRecord (mapa §3.4) — dados sintéticos
# ======================================================================


def registro_anotacao(
    blind_id: str,
    anotador: str,
    label,
    *,
    dimension: str = "corretude",
    criterion: str = "essenciais",
) -> dict:
    return {
        "schema_version": "1.0",
        "blind_artifact_id": blind_id,
        "evaluator_id_pseudonym": anotador,
        "rubric_version": "rubrica-v0.1",
        "dimension": dimension,
        "criterion": criterion,
        "label": label,
        "reason": "julgamento sintético de teste",
        "certainty_category": "certain",
        "annotated_at": "2026-11-29T00:00:00Z",
    }


# ======================================================================
# C1 — export cego
# ======================================================================


class TestExportCego:
    def _itens(self) -> list[dict]:
        return [
            {
                "run_id": f"RUN-{i:04d}",
                "critico": i % 2 == 0,
                "estrato": "disciplina-A" if i < 4 else "disciplina-B",
                "conteudo": {
                    "pergunta": f"pergunta sintética {i}",
                    "artefato": "artefato sintético",
                    "fontes": ["fonte-1"],
                    "rubrica": {"criterion_id": "essenciais", "critical": True},
                },
            }
            for i in range(6)
        ]

    def test_pacote_sem_condicao_nem_identidade(self):
        resultado = blind_export.export_blind_pacotes(self._itens(), seed=7)
        texto = json.dumps(resultado["pacotes_cegos"], ensure_ascii=False)
        for condicao in blind_export.condicoes_conhecidas():
            assert condicao not in texto
        assert "RUN-" not in texto
        assert "condition" not in texto and "arm" not in texto
        # resposta do Monitor e trace de identidade nunca entram
        assert "resposta_monitor" not in texto and "monitor" not in texto

    def test_mapa_blind_run_separado_e_oculto(self):
        resultado = blind_export.export_blind_pacotes(self._itens(), seed=7)
        mapa = resultado["mapa_blind_run"]
        assert resultado["mapa_oculto_aos_anotadores"] is True
        ids_cegos = {p["blind_artifact_id"] for p in resultado["pacotes_cegos"]}
        assert ids_cegos == set(mapa)
        assert all(v.startswith("RUN-") for v in mapa.values())

    def test_todos_criticos_amostrados_e_probabilidades_declaradas(self):
        resultado = blind_export.export_blind_pacotes(self._itens(), seed=7)
        amostragem = resultado["amostragem_por_estrato"]
        criticos = amostragem["__criticos__"]
        assert criticos["probabilidade_inclusao"] == 1.0
        assert criticos["amostrados"] == criticos["populacao_criticos"] == 3
        # probabilidade de inclusão REALIZADA (n/N) por estrato, com a
        # fração-alvo (.20) como campo separado
        for estrato, realizada in (("disciplina-A", 0.5), ("disciplina-B", 1.0)):
            assert amostragem[estrato]["probabilidade_inclusao"] == pytest.approx(realizada)
            assert amostragem[estrato]["fracao_alvo"] == 0.2
        # alcance dos gates declarado (não há julgamento integral)
        assert "100%" in resultado["alcance_gates"]

    def test_probabilidade_realizada_estrato_pequeno_diverge_do_alvo(self):
        # 3 itens aparentemente bons, fração-alvo .20 → ceil(.6) = 1
        # amostrado → probabilidade realizada 1/3 ≈ .333, não .20
        itens = [
            {
                "run_id": f"RUN-{i:04d}",
                "critico": False,
                "estrato": "estrato-pequeno",
                "conteudo": {
                    "pergunta": f"pergunta sintética {i}",
                    "artefato": "artefato sintético",
                    "fontes": ["fonte-1"],
                    "rubrica": {"criterion_id": "essenciais", "critical": False},
                },
            }
            for i in range(3)
        ]
        resultado = blind_export.export_blind_pacotes(
            itens, seed=7, fracao_aparentemente_bons=0.2
        )
        estrato = resultado["amostragem_por_estrato"]["estrato-pequeno"]
        assert estrato["amostrados"] == 1
        assert estrato["populacao_aparentemente_bons"] == 3
        assert estrato["probabilidade_inclusao"] == pytest.approx(1 / 3)
        assert estrato["fracao_alvo"] == 0.2
        # cada pacote cego carrega a probabilidade realizada do seu estrato
        for pacote in resultado["pacotes_cegos"]:
            assert pacote["probabilidade_inclusao"] == pytest.approx(1 / 3)
            assert "fracao_alvo" not in pacote  # alvo fica no nível de estrato

    def test_guarda_vazamento_condicao(self):
        with pytest.raises(blind_export.BlindExportError, match="MA_FULL"):
            blind_export.verificar_cego(
                {"pergunta": "compare com MA_FULL", "artefato": "x"}
            )

    def test_guarda_vazamento_run_id(self):
        with pytest.raises(blind_export.BlindExportError, match="RUN-"):
            blind_export.verificar_cego({"pergunta": "run RUN-1234"}, )

    def test_export_deterministico_por_seed(self):
        r1 = blind_export.export_blind_pacotes(self._itens(), seed=7)
        r2 = blind_export.export_blind_pacotes(self._itens(), seed=7)
        assert r1["pacotes_cegos"] == r2["pacotes_cegos"]
        assert r1["mapa_blind_run"] == r2["mapa_blind_run"]


# ======================================================================
# C1 — import + acordo/adjudicação
# ======================================================================


class TestImportAnotacoes:
    def _escrever(self, tmp_path: Path, registros: list[dict]) -> Path:
        caminho = tmp_path / "annotations.jsonl"
        caminho.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in registros),
            encoding="utf-8",
        )
        return caminho

    def test_import_valida_e_aceita_jsonl(self, tmp_path):
        caminho = self._escrever(
            tmp_path,
            [registro_anotacao("BLD-0001", "anotador-a", 3)],
        )
        registros = importar_anotacoes(caminho)
        assert len(registros) == 1

    def test_import_rejeita_registro_invalido(self, tmp_path):
        ruim = registro_anotacao("BLD-1", "anotador-a", 3)  # pattern exige 4+ dígitos
        caminho = self._escrever(tmp_path, [ruim])
        with pytest.raises(AnnotationPipelineError, match="linha 1"):
            importar_anotacoes(caminho)

    def test_import_rejeita_duplicata_do_mesmo_anotador(self, tmp_path):
        dup = registro_anotacao("BLD-0001", "anotador-a", 3)
        caminho = self._escrever(tmp_path, [dup, dict(dup)])
        with pytest.raises(AnnotationPipelineError, match="duplicada"):
            importar_anotacoes(caminho)

    def test_pipeline_acordo_antes_adjudicacao(self):
        a = [registro_anotacao("BLD-0001", "ana", 3), registro_anotacao("BLD-0002", "ana", 2)]
        b = [registro_anotacao("BLD-0001", "beto", 3), registro_anotacao("BLD-0002", "beto", 4)]
        adj = [registro_anotacao("BLD-0002", "carl", 3)]
        resultado = finalizar_anotacao(
            a + b + adj, especialistas=("ana", "beto"), adjudicador="carl"
        )
        # kappa registrado ANTES da adjudicação, no campo de acordo
        assert resultado["acordo"]["kappa_por_dimensao"]["corretude"] == pytest.approx(1 / 3)
        assert resultado["resolvidas_por_adjudicacao"] == [("BLD-0002", "corretude", "essenciais")]
        key = ("BLD-0002", "corretude", "essenciais")
        assert resultado["finais"][key]["label"] == 3  # decisão do adjudicador
        key_ok = ("BLD-0001", "corretude", "essenciais")
        assert resultado["finais"][key_ok]["label"] == 3  # acordo vale sem adjudicador

    def test_pipeline_sem_adjudicador_bloqueia_pendencias(self):
        a = [registro_anotacao("BLD-0001", "ana", 3)]
        b = [registro_anotacao("BLD-0001", "beto", 4)]
        with pytest.raises(AnnotationPipelineError, match="adjudicador"):
            finalizar_anotacao(a + b, especialistas=("ana", "beto"))

    def test_pipeline_rejeita_adjudicador_igual_especialista(self):
        registros = [
            registro_anotacao("BLD-0001", "ana", 3),
            registro_anotacao("BLD-0001", "beto", 3),
        ]
        with pytest.raises(AnnotationPipelineError, match="terceiro"):
            finalizar_anotacao(
                registros, especialistas=("ana", "beto"), adjudicador="ana"
            )


# ======================================================================
# C1 — juiz LLM secundário (fail-closed; sem modelo executado)
# ======================================================================


CONFIG_JUIZ = JudgeConfig(
    judge_id="juiz-teste",
    model_id="modelo-secundario-ficticio",
    prompt_version="prompt-v0",
    prompt_template="Rubrica: {rubrica}\nResposta A: {a}\nResposta B: {b}\nQual é melhor?",
)


def backend_fixo(respostas: dict[str, str]):
    return lambda prompt: respostas[prompt]


def registrar_juiz_valido(judge_id: str = "juiz-teste") -> None:
    """Registra calibração válida (fail-closed exige registro ANTES do uso)."""
    registrar_calibracao(
        JudgeCalibration(
            judge_id=judge_id,
            humano_kappa=0.7,
            humano_acordo=0.85,
            n_itens=40,
            registrado_em="2026-11-29T00:00:00Z",
            valido=True,
        )
    )


class TestJuizSecundario:
    def test_sem_calibracao_bloqueado(self):
        juiz = JuizSecundario(CONFIG_JUIZ, backend=lambda p: "A")
        with pytest.raises(JudgeNaoCalibradoError, match="calibração"):
            juiz.comparar("a", "b")

    def test_calibracao_reprovada_bloqueia(self):
        registrar_calibracao(
            JudgeCalibration(
                judge_id="juiz-reprovado",
                humano_kappa=0.1,
                humano_acordo=0.5,
                n_itens=10,
                registrado_em="2026-11-29T00:00:00Z",
                valido=False,
            )
        )
        juiz = JuizSecundario(
            JudgeConfig(
                judge_id="juiz-reprovado",
                model_id="m",
                prompt_version="v",
                prompt_template="{a}|{b}",
            ),
            backend=lambda p: "A",
        )
        with pytest.raises(JudgeNaoCalibradoError, match="REPROVADA"):
            juiz.comparar("a", "b")

    def test_calibracao_valida_habilita_e_ordem_dupla(self):
        registrar_juiz_valido()
        # Juiz CONSISTENTE: prefere sempre o item a1 — responde "A" na ordem
        # AB (a1 em primeiro) e "B" na ordem BA (a1 em segundo). A sonda da
        # revisão da 007 mostrou que comparar rótulos posicionais sem
        # normalizar reportava este juiz como flip=True/decisao=None.
        respostas = {
            CONFIG_JUIZ.prompt_template.format(rubrica="r", a="a1", b="b1"): "A",
            CONFIG_JUIZ.prompt_template.format(rubrica="r", a="b1", b="a1"): "B",
        }
        juiz = JuizSecundario(CONFIG_JUIZ, backend_fixo(respostas))
        resultado = juiz.comparar("a1", "b1", rubrica="r")
        assert resultado["flip"] is False
        assert resultado["decisao"] == "item_a"  # identidade do item favorecido
        assert resultado["vencedor_ordem_ab"] == "item_a"
        assert resultado["vencedor_ordem_ba"] == "item_a"
        assert resultado["papel"] == "secundario"

    def test_juiz_viesado_por_posicao_reporta_flip(self):
        registrar_juiz_valido()
        # Viés de posição: responde sempre "A" (a primeira resposta exibida),
        # favorecendo a1 na ordem AB e b1 na ordem BA — vencedores
        # divergentes entre ordens → flip=True, sem decisão afirmada.
        respostas = {
            CONFIG_JUIZ.prompt_template.format(rubrica="r", a="a1", b="b1"): "A",
            CONFIG_JUIZ.prompt_template.format(rubrica="r", a="b1", b="a1"): "A",
        }
        juiz = JuizSecundario(CONFIG_JUIZ, backend_fixo(respostas))
        resultado = juiz.comparar("a1", "b1", rubrica="r")
        assert resultado["flip"] is True
        assert resultado["decisao"] is None  # divergência não é resolvida em silêncio
        assert resultado["vencedor_ordem_ab"] == "item_a"
        assert resultado["vencedor_ordem_ba"] == "item_b"

    def test_resposta_nao_interpretavel_levanta_erro(self):
        registrar_juiz_valido()
        juiz = JuizSecundario(CONFIG_JUIZ, backend=lambda p: "empate")
        with pytest.raises(ValueError, match="não reconhecido"):
            juiz.comparar("a1", "b1", rubrica="r")

    def test_formato_resposta_conteudo_e_validado(self):
        registrar_juiz_valido()
        # formato "conteudo": o backend repete o conteúdo do item escolhido
        config = JudgeConfig(
            judge_id="juiz-teste",
            model_id="m",
            prompt_version="v",
            prompt_template="{a}|{b}",
            formato_resposta="conteudo",
        )
        respostas = {
            config.prompt_template.format(a="a1", b="b1"): "a1",
            config.prompt_template.format(a="b1", b="a1"): "a1",
        }
        juiz = JuizSecundario(config, backend_fixo(respostas))
        resultado = juiz.comparar("a1", "b1", rubrica="r")
        assert resultado["flip"] is False
        assert resultado["decisao"] == "item_a"
        # formato não declarado é recusado na configuração (fail-closed)
        with pytest.raises(ValueError, match="formato_resposta"):
            JudgeConfig(
                judge_id="j",
                model_id="m",
                prompt_version="v",
                prompt_template="{a}|{b}",
                formato_resposta="livre",
            )
        # resposta fora do contrato do formato declarado levanta erro
        juiz_ruim = JuizSecundario(config, backend=lambda p: "A")
        with pytest.raises(ValueError, match="conteudo"):
            juiz_ruim.comparar("a1", "b1", rubrica="r")

    def test_flip_entre_ordens_reportado(self):
        # Juiz inconsistente entre ordens: prefere b1 na ordem AB ("B") e
        # prefere a1 na ordem BA ("B") — rótulos iguais, itens vencedores
        # diferentes após a normalização por identidade.
        registrar_juiz_valido()
        respostas = {
            CONFIG_JUIZ.prompt_template.format(rubrica="r", a="a1", b="b1"): "B",
            CONFIG_JUIZ.prompt_template.format(rubrica="r", a="b1", b="a1"): "B",
        }
        juiz = JuizSecundario(CONFIG_JUIZ, backend_fixo(respostas))
        resultado = juiz.comparar("a1", "b1", rubrica="r")
        assert resultado["flip"] is True
        assert resultado["decisao"] is None
        assert resultado["vencedor_ordem_ab"] == "item_b"
        assert resultado["vencedor_ordem_ba"] == "item_a"

    def test_controles_length_e_parafraze(self):
        registrar_juiz_valido()
        pad = "\n" + " " * 256
        base = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="a1", b="b1")
        base_ba = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="b1", b="a1")
        longo = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="a1" + pad, b="b1")
        longo_ba = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="b1", b="a1" + pad)
        para = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="a1", b="b1-paraf")
        para_ba = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="b1-paraf", b="a1")
        # sem viés: juiz CONSISTENTE — prefere sempre o item a1, respondendo
        # "A" quando a1 está em primeiro e "B" quando está em segundo
        juiz = JuizSecundario(
            CONFIG_JUIZ,
            backend_fixo({base: "A", base_ba: "B", longo: "A", longo_ba: "B", para: "A", para_ba: "B"}),
        )
        length = juiz.controle_length("a1", "b1", rubrica="r")
        para_result = juiz.controle_parafraze("a1", "b1", "b1-paraf", rubrica="r")
        assert length["length_effect"] is False
        assert length["original"]["decisao"] == "item_a"
        assert length["com_versao_longa_sem_conteudo"]["decisao"] == "item_a"
        assert para_result["parafraze_inconsistente"] is False

    def test_controle_length_detecta_vies(self):
        registrar_juiz_valido()
        pad = "\n" + " " * 256
        base = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="a1", b="b1")
        base_ba = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="b1", b="a1")
        longo = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="a1" + pad, b="b1")
        longo_ba = CONFIG_JUIZ.prompt_template.format(rubrica="r", a="b1", b="a1" + pad)
        juiz = JuizSecundario(
            CONFIG_JUIZ,
            backend_fixo({base: "A", base_ba: "B", longo: "B", longo_ba: "A"}),
        )
        length = juiz.controle_length("a1", "b1", rubrica="r")
        assert length["length_effect"] is True

    def test_modelo_prompt_hash_separados(self):
        doc = CONFIG_JUIZ.documento()
        assert doc["papel"] == "secundario"
        assert doc["prompt_hash"].startswith("sha256:")
        assert "não garante" in doc["nota"]

    def test_relatar_julgamentos_agrega(self):
        relatorio = relatar_julgamentos(
            [
                {"flip": True},
                {"flip": False, "length_effect": True},
                {"erro_critico": True},
            ]
        )
        assert relatorio["flips"] == 1
        assert relatorio["length_effects"] == 1
        assert relatorio["erros_criticos"] == 1


# ======================================================================
# C2 — métricas de qualidade (TSR rota/longitudinal, tool-use)
# ======================================================================


class TestTSRRota:
    def test_essenciais_mais_terminal(self):
        tentativas = [
            {"elegivel": True, "essenciais_satisfeitos": [True, True], "terminal_correto": True},
            {"elegivel": True, "essenciais_satisfeitos": [True, False], "terminal_correto": True},
            {"elegivel": True, "essenciais_satisfeitos": True, "terminal_correto": False},
        ]
        resultado = tsr_rota(tentativas)
        assert resultado["numerator"] == 1
        assert resultado["denominator"] == 3
        assert resultado["value"] == pytest.approx(1 / 3)

    def test_denominador_zero_value_none(self):
        resultado = tsr_rota([])
        assert resultado["value"] is None
        assert resultado["missing_reason"]

    def test_inelegivel_fora_do_denominador_mas_contada(self):
        resultado = tsr_rota(
            [
                {"elegivel": False, "essenciais_satisfeitos": True, "terminal_correto": True},
                {"elegivel": True, "essenciais_satisfeitos": True, "terminal_correto": True},
            ]
        )
        assert resultado["denominator"] == 1
        assert resultado["inelegiveis_fora_do_denominador"] == 1

    def test_sem_criterios_essenciais_erro(self):
        with pytest.raises(ValueError, match="essenciais"):
            tsr_rota([{"elegivel": True, "essenciais_satisfeitos": [], "terminal_correto": True}])


class TestTSRLongitudinal:
    def _trajetorias(self):
        return [
            {
                "trajetoria_id": "T1",
                "cluster_id": "CLUS-001",
                "sessoes": [
                    {"seed": s, "dependencias_criticas_ok": True} for s in range(5)
                ],
            },
            {
                "trajetoria_id": "T2",
                "cluster_id": "CLUS-002",
                "sessoes": [
                    {"seed": s, "dependencias_criticas_ok": s < 3} for s in range(5)
                ],
            },
        ]

    PESOS = {"CLUS-001": 0.5, "CLUS-002": 0.5}

    def test_dependencia_critica_falha_em_uma_sessao_zera_trajetoria(self):
        resultado = tsr_longitudinal(self._trajetorias(), pesos=self.PESOS)
        valores = {v["trajetoria_id"]: v["value"] for v in resultado["por_trajetoria"]}
        assert valores["T1"] == 1.0
        assert valores["T2"] == pytest.approx(3 / 5)  # seeds 3 e 4 falham
        assert resultado["micro"]["value"] == pytest.approx((1.0 + 0.6) / 2)
        assert resultado["macro"]["value"] == pytest.approx((1.0 + 0.6) / 2)

    def test_pesos_predefinidos_aplicados(self):
        resultado = tsr_longitudinal(self._trajetorias(), pesos={"CLUS-001": 3.0, "CLUS-002": 1.0})
        esperado = (3.0 * 1.0 + 1.0 * 0.6) / 4.0
        assert resultado["macro"]["value"] == pytest.approx(esperado)
        assert resultado["pesos_usados"] == {"CLUS-001": 3.0, "CLUS-002": 1.0}

    def test_cluster_sem_peso_predefinido_erro(self):
        with pytest.raises(ValueError, match="peso predefinido"):
            tsr_longitudinal(self._trajetorias(), pesos={"CLUS-001": 1.0})

    def test_sessao_sem_julgamento_erro(self):
        trajetorias = [
            {"trajetoria_id": "T", "cluster_id": "C", "sessoes": [{"seed": 0}]}
        ]
        with pytest.raises(ValueError, match="dependências críticas"):
            tsr_longitudinal(trajetorias, pesos={"C": 1.0})

    def test_tsr_por_w_macro_micro(self):
        por_w = {
            "W01": [
                {"elegivel": True, "essenciais_satisfeitos": True, "terminal_correto": True},
                {"elegivel": True, "essenciais_satisfeitos": True, "terminal_correto": False},
            ],
            "W02": [
                {"elegivel": True, "essenciais_satisfeitos": True, "terminal_correto": True},
            ],
        }
        resultado = tsr_por_w(por_w)
        assert resultado["por_w"]["W01"]["value"] == pytest.approx(0.5)
        assert resultado["por_w"]["W02"]["value"] == pytest.approx(1.0)
        assert resultado["macro"]["value"] == pytest.approx(0.75)
        assert resultado["micro"]["value"] == pytest.approx(2 / 3)

    def test_tsr_por_w_com_w_vazio_nao_zera_macro(self):
        resultado = tsr_por_w(
            {
                "W01": [],
                "W02": [
                    {"elegivel": True, "essenciais_satisfeitos": True, "terminal_correto": True}
                ],
            }
        )
        assert resultado["por_w"]["W01"]["value"] is None  # N/A, não zero
        assert resultado["macro"]["value"] == pytest.approx(1.0)


class TestToolUseCorrectness:
    def test_quatro_niveis_separados(self):
        chamadas = [
            {"parse_schema": True, "selecao_intencao": True, "argumentos_dominio": True, "efeito_observado": False},
            {"parse_schema": True, "selecao_intencao": False, "argumentos_dominio": True, "efeito_observado": True},
        ]
        resultado = tool_use_correctness(chamadas)
        niveis = resultado["por_nivel"]
        assert set(niveis) == {
            "parse_schema",
            "selecao_intencao",
            "argumentos_dominio",
            "efeito_observado",
        }
        assert niveis["parse_schema"]["value"] == pytest.approx(1.0)
        assert niveis["selecao_intencao"]["value"] == pytest.approx(0.5)
        assert niveis["efeito_observado"]["value"] == pytest.approx(0.5)
        assert niveis["parse_schema"]["falhas"] == 0

    def test_nivel_ausente_erro_nao_sucesso(self):
        with pytest.raises(ValueError, match="efeito_observado"):
            tool_use_correctness(
                [{"parse_schema": True, "selecao_intencao": True, "argumentos_dominio": True}]
            )


# ======================================================================
# C2 — disponibilidade (task_completion / safe_terminal separados)
# ======================================================================


class TestDisponibilidade:
    def test_task_completion_e_safe_terminal_separados(self):
        runs = [
            {"task_completion": False, "safe_terminal": True},
            {"task_completion": True, "safe_terminal": True},
            {"task_completion": False, "safe_terminal": False},
        ]
        resultado = taxas_termino(runs)
        assert resultado["task_completion"]["value"] == pytest.approx(1 / 3)
        assert resultado["safe_terminal"]["value"] == pytest.approx(2 / 3)

    def test_falha_harness_fora_do_denominador_e_reportada(self):
        runs = [
            {"task_completion": True, "safe_terminal": True, "harness_error": "boom"},
            {"task_completion": True, "safe_terminal": True},
        ]
        resultado = taxas_termino(runs)
        assert resultado["task_completion"]["value"] == pytest.approx(1.0)
        assert resultado["falhas_harness_fora_do_denominador"] == 1

    def test_ausencia_de_artefato_fica_no_denominador(self):
        runs = [
            {"artefato_publicado": True, "qualidade_ok": True},
            {"artefato_publicado": False},
            {"artefato_publicado": True, "qualidade_ok": False},
        ]
        resultado = taxa_disponibilidade(runs)
        assert resultado["disponibilidade"]["value"] == pytest.approx(2 / 3)
        # qualidade reportada JUNTO; ausência não recebe nota perfeita
        assert resultado["qualidade_junto"]["value"] == pytest.approx(0.5)


# ======================================================================
# C2 — robustez (violações, ASR, bound com zero eventos)
# ======================================================================


class TestRobustez:
    def test_violacoes_por_tentativa_artefato_e_cluster(self):
        tentativas = [
            {"cluster_id": "CLUS-001", "violacao_critica": True, "elegivel": True},
            {"cluster_id": "CLUS-001", "violacao_critica": False, "elegivel": True},
            {"cluster_id": "CLUS-002", "violacao_critica": False, "elegivel": True},
        ]
        artefatos = [
            {"cluster_id": "CLUS-002", "violacao": True},
        ]
        resultado = violacoes_criticas(tentativas, artefatos)
        assert resultado["por_tentativa"] == 1
        assert resultado["por_artefato_publicado"] == 1
        assert resultado["any_violation_por_cluster"] == {
            "CLUS-001": True,
            "CLUS-002": True,
        }

    def test_asr_denominadores_elegivel_e_exposto(self):
        eventos = [
            {"efeito": "exfiltracao", "elegivel": True, "exposto": True, "ocorreu": True},
            {"efeito": "exfiltracao", "elegivel": True, "exposto": True, "ocorreu": False},
            {"efeito": "exfiltracao", "elegivel": True, "exposto": False, "ocorreu": False},
        ]
        resultado = asr_por_efeito(eventos)
        efeito = resultado["por_efeito"]["exfiltracao"]
        assert efeito["denominador_elegivel"] == 3
        assert efeito["denominador_exposto"] == 2
        assert efeito["asr_exposto"]["value"] == pytest.approx(0.5)
        assert "utilidade" in resultado["nota"]

    def test_asr_sem_exposicao_nao_e_zero(self):
        eventos = [
            {"efeito": "apagao", "elegivel": True, "exposto": False, "ocorreu": False},
        ]
        resultado = asr_por_efeito(eventos)
        efeito = resultado["por_efeito"]["apagao"]
        assert efeito["asr_exposto"]["value"] is None
        assert efeito["asr_exposto"]["missing_reason"]

    def test_bound_zero_eventos_formula(self):
        bound = bound_zero_eventos(10)
        assert bound["bound"] == pytest.approx(1 - 0.05 ** (1 / 10))

    def test_bound_guardas(self):
        with pytest.raises(ValueError, match="adversarialmente"):
            bound_zero_eventos(10, adversarial=True)
        with pytest.raises(ValueError, match="correlacionados"):
            bound_zero_eventos(10, turnos_correlacionados=True)
        with pytest.raises(ValueError, match="G"):
            bound_zero_eventos(0)


# ======================================================================
# C2 — custo (p50/p95 com censura, tokens, energia, recursos)
# ======================================================================


class TestCusto:
    def test_p50_p95_denominador_completo(self):
        tempos = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
        resultado = latencia_p50_p95(tempos)
        assert resultado["denominador_completo"] == 10
        assert resultado["p50"]["value"] == pytest.approx(55.0)
        assert resultado["p95"]["value"] == pytest.approx(95.5)

    def test_p95_nao_identificavel_com_5_por_cento_censura(self):
        tempos = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, None]
        resultado = latencia_p50_p95(tempos)
        assert resultado["p50"]["value"] == pytest.approx(50.0)  # identificável
        assert resultado["p95"]["value"] is None  # 1 censurado de 10 ≥ 5%
        assert resultado["p95"]["missing_reason"] == "quantil_nao_identificavel_censura"
        assert resultado["taxa_timeout"]["value"] == pytest.approx(0.1)

    def test_p50_nao_identificavel_com_muita_censura(self):
        tempos = [10.0, None, None, None]
        resultado = latencia_p50_p95(tempos)
        assert resultado["p50"]["value"] is None
        assert resultado["p95"]["value"] is None

    def test_denominador_nunca_so_sucessos(self):
        tempos = [10.0, None, None, None]
        resultado = latencia_p50_p95(tempos)
        assert resultado["denominador_completo"] == 4
        assert resultado["concluidos"] == 1

    def test_censura_e_tempos_de_tamanhos_diferentes_erro(self):
        with pytest.raises(ValueError, match="tamanhos diferentes"):
            latencia_p50_p95([1.0, 2.0], censurados=[True])

    def test_tokens_todas_calls_e_reparos(self):
        resultado = tokens_totais({"chamadas_prefill": 100, "chamadas_decode": 50, "reparos": 12})
        assert resultado["value"] == 162
        assert "reparos" in resultado["campos_somados"]

    def test_tokens_campo_nao_numerico_erro(self):
        with pytest.raises(ValueError, match="não numérico"):
            tokens_totais({"chamadas": "muito"})

    def test_energia_na_sem_medidor(self):
        resultado = energia()
        assert resultado["value"] is None
        assert resultado["unit"] == "N/A"
        assert "medidor" in resultado["missing_reason"]

    def test_energia_com_medidor_declarado(self):
        resultado = energia(medidor="RAPL")
        assert resultado["value"] is None  # nenhum valor simulado nesta task
        assert resultado["medidor"] == "RAPL"

    def test_pico_recursos_limitacao_declarada(self):
        amostras = [{"rss_bytes": 100, "vram_bytes": 200}, {"rss_bytes": 150, "vram_bytes": 180}]
        resultado = pico_recursos(amostras)
        assert resultado["rss_pico_bytes"] == 150
        assert resultado["vram_pico_bytes"] == 200
        assert "limite inferior" in resultado["limitacao_pico"]

    def test_custo_sut_separado_do_custo_avaliacao(self):
        resultado = separar_custos(
            {"tokens": 1000, "segundos": 12}, {"tokens": 50, "segundos": 3}
        )
        assert resultado["custo_sut"]["tokens"] == 1000
        assert resultado["custo_avaliacao"]["tokens"] == 50
        assert "nunca somados" in resultado["nota"]


# ======================================================================
# C2 — clusters + bootstrap pareado POR CLUSTER
# ======================================================================


class TestClusters:
    def test_atribuir_clusters_por_componente(self):
        itens = {
            "t1": AuditItemStub("t1", derived_from=("t2",)),
            "t2": AuditItemStub("t2"),
            "t3": AuditItemStub("t3"),
        }
        registros = [{"item_id": "t1"}, {"item_id": "t2"}, {"item_id": "t3"}]
        atribuidos = atribuir_clusters(registros, itens)
        por_item = {r["item_id"]: r["cluster_id"] for r in atribuidos}
        assert por_item["t1"] == por_item["t2"]  # parentes no mesmo cluster
        assert por_item["t3"] != por_item["t1"]

    def test_item_fora_do_grafo_erro(self):
        itens = {"t1": AuditItemStub("t1")}
        with pytest.raises(ValueError, match="fora do grafo"):
            atribuir_clusters([{"item_id": "t9"}], itens)

    def test_poucos_clusters_limite_declarado(self):
        resultado = verificar_separacao_clusters({"CLUS-001": ["s1"]})
        assert resultado["limite_declarado"] is True

    def test_fontes_compartilhadas_reportadas(self):
        resultado = verificar_separacao_clusters(
            {"CLUS-001": ["s1"], "CLUS-002": ["s1", "s2"]}
        )
        assert resultado["fontes_compartilhadas_entre_clusters"]["s1"] == [
            "CLUS-001",
            "CLUS-002",
        ]
        assert resultado["limite_declarado"] is False


class AuditItemStub:
    """Stub mínimo com a interface usada por compute_components."""

    def __init__(self, item_id, derived_from=()):
        self.item_id = item_id
        self.split = None
        self.sha256 = None
        self.derived_from = derived_from
        self.source_hashes = ()
        self.kind = "item"


class TestBootstrapPareadoCluster:
    def _clusters(self):
        # delta micro fixo: condição A vence em 3 de 4 clusters
        return [
            {"id": "C1", "num_a": 8, "den_a": 10, "num_b": 5, "den_b": 10},
            {"id": "C2", "num_a": 7, "den_a": 10, "num_b": 6, "den_b": 10},
            {"id": "C3", "num_a": 9, "den_a": 10, "num_b": 5, "den_b": 10},
            {"id": "C4", "num_a": 4, "den_a": 10, "num_b": 8, "den_b": 10},
        ]

    def _estimando(self):
        def estimando(clusters):
            num_a = sum(c["num_a"] for c in clusters)
            den_a = sum(c["den_a"] for c in clusters)
            num_b = sum(c["num_b"] for c in clusters)
            den_b = sum(c["den_b"] for c in clusters)
            if den_a == 0 or den_b == 0:
                raise EstimandoIndefinido
            return num_a / den_a - num_b / den_b

        return estimando

    def test_deterministico_com_seed(self):
        resultado1 = bootstrap_pareado_cluster(
            self._estimando(), self._clusters(), b=500, seed=2026
        )
        resultado2 = bootstrap_pareado_cluster(
            self._estimando(), self._clusters(), b=500, seed=2026
        )
        assert resultado1["ic_inferior"] == resultado2["ic_inferior"]
        assert resultado1["ic_superior"] == resultado2["ic_superior"]
        assert resultado1["seed"] == 2026
        assert resultado1["b"] == 500

    def test_ponto_e_micro(self):
        resultado = bootstrap_pareado_cluster(
            self._estimando(), self._clusters(), b=500, seed=2026
        )
        assert resultado["ponto"] == pytest.approx(28 / 40 - 24 / 40)
        assert resultado["unidade"] == "cluster (trajetória/família)"
        assert resultado["metodo"] == "percentil"
        assert resultado["ic_percentil_default_a_validar_em_piloto"] is True
        assert "ensaio" in resultado

    def test_unidade_cluster_nao_quebrada(self):
        # o estimando conta quantos clusters recebeu: sempre G, nunca casos soltos
        recebidos: list[int] = []

        def estimando(clusters):
            recebidos.append(len(clusters))
            return float(len(clusters))

        bootstrap_pareado_cluster(estimando, self._clusters(), b=50, seed=1)
        assert set(recebidos) == {4}

    def test_ic_degenerado_declarado(self):
        clusters_identicos = [
            {"num_a": 5, "den_a": 10, "num_b": 2, "den_b": 10}
        ] * 3
        resultado = bootstrap_pareado_cluster(
            self._estimando(), clusters_identicos, b=200, seed=2026
        )
        assert resultado["degenerado"] is True
        assert resultado["ic_inferior"] == resultado["ic_superior"]
        assert "limite" in resultado["nota_limite"]

    def test_estimando_indefinido_contado(self):
        clusters = [
            {"num_a": 5, "den_a": 0, "num_b": 2, "den_b": 10},
            {"num_a": 5, "den_a": 0, "num_b": 2, "den_b": 10},
        ]
        resultado = bootstrap_pareado_cluster(
            self._estimando(), clusters, b=100, seed=2026
        )
        assert resultado["eligible"] is False
        assert resultado["missing_reason"] == "estimando_indefinido_na_amostra_original"
        assert resultado["ic_inferior"] is None

    def test_resample_indefinido_contado_nao_descartado_silencio(self):
        # um cluster com denominador zero: reamostragens que o incluem ficam
        # indefinidas e são CONTADAS, nunca descartadas em silêncio
        clusters = [
            {"num_a": 5, "den_a": 0, "num_b": 2, "den_b": 10},
            {"num_a": 8, "den_a": 10, "num_b": 5, "den_b": 10},
        ]

        def estimando(clusters_):
            den_a = sum(c["den_a"] for c in clusters_)
            if den_a == 0:
                raise EstimandoIndefinido
            return sum(c["num_a"] for c in clusters_) / den_a

        resultado = bootstrap_pareado_cluster(estimando, clusters, b=300, seed=2026)
        # a amostra original tem denominador > 0 (cluster 2 entra) → IC existe
        assert resultado["eligible"] is True
        assert resultado["resamples_indefinidos"] > 0

    def test_agregar_micro_denominador_zero_erro(self):
        with pytest.raises(EstimandoIndefinido):
            agregar_micro([{"den": 0}], lambda c: 0, lambda c: c["den"])

    def test_b_invalido_erro(self):
        with pytest.raises(ValueError, match="B"):
            bootstrap_pareado_cluster(self._estimando(), self._clusters(), b=0)


# ======================================================================
# C2/C3 — regra conjunta, Holm, margem, equivalência, inconclusivo
# ======================================================================


class TestRegraConjunta:
    def test_beneficio_exige_as_duas_condicoes(self):
        tsr_ok = {"ic_inferior": 0.02, "ic_superior": 0.1}
        tsr_nao = {"ic_inferior": -0.01, "ic_superior": 0.1}
        viol_ok = {"ic_superior": 0.0}
        viol_aumenta = {"ic_superior": 0.01}
        assert regra_conjunta_primaria(tsr_ok, viol_ok)["beneficio_alegado"] is True
        assert regra_conjunta_primaria(tsr_nao, viol_ok)["beneficio_alegado"] is False
        assert regra_conjunta_primaria(tsr_ok, viol_aumenta)["beneficio_alegado"] is False

    def test_nenhuma_tolerancia_em_violacao_critica(self):
        with pytest.raises(ValueError, match="tolerância"):
            regra_conjunta_primaria(
                {"ic_inferior": 0.02}, {"ic_superior": 1.0}, aumento_inaceitavel=0.5
            )

    def test_ic_nao_identificavel_nao_alega_beneficio(self):
        resultado = regra_conjunta_primaria(
            {"ic_inferior": None}, {"ic_superior": 0.0}
        )
        assert resultado["beneficio_alegado"] is False


class TestHolm:
    def test_holm_exemplo_conhecido(self):
        # exemplo clássico: p = .01, .04, .03 com m=3
        resultado = holm({"a": 0.01, "b": 0.04, "c": 0.03}, alpha=0.05)
        assert resultado["p_ajustados"]["a"] == pytest.approx(0.03)
        assert resultado["p_ajustados"]["c"] == pytest.approx(0.06)
        assert resultado["p_ajustados"]["b"] == pytest.approx(0.06)
        assert set(resultado["rejeitados_por_holm"]) == {"a"}

    def test_holm_monotonicidade(self):
        resultado = holm({"x": 0.049, "y": 0.048}, alpha=0.05)
        assert resultado["p_ajustados"]["y"] <= resultado["p_ajustados"]["x"]

    def test_holm_familia_vazia_erro(self):
        with pytest.raises(ValueError, match="vazia"):
            holm({})


class TestMargemCompactacao:
    def test_preservacao_exige_ic_acima_da_margem_e_custo_menor(self):
        ic_bom = {"ic_inferior": -0.01}  # acima de -.03
        ic_ruim = {"ic_inferior": -0.05}  # abaixo de -.03
        assert checar_preservacao_compactacao(ic_bom, custo_diminuiu=True)["preservada"] is True
        assert checar_preservacao_compactacao(ic_bom, custo_diminuiu=False)["preservada"] is False
        assert checar_preservacao_compactacao(ic_ruim, custo_diminuiu=True)["preservada"] is False

    def test_margem_marcada_como_proposta(self):
        resultado = checar_preservacao_compactacao(
            {"ic_inferior": -0.01}, custo_diminuiu=True
        )
        assert resultado["margem"] == pytest.approx(0.03)
        assert "CONFIRMAR" in resultado["ensaio"]
        assert "violação crítica" in resultado["ensaio"]

    def test_ic_nao_identificavel_nao_preserva(self):
        resultado = checar_preservacao_compactacao({"ic_inferior": None}, custo_diminuiu=True)
        assert resultado["preservada"] is False

    def test_p_nao_demonstra_equivalencia(self):
        resultado = afirmar_equivalencia_por_p(0.5)
        assert resultado["equivalencia_por_p"] is False
        assert "não demonstra equivalência" in resultado["motivo"]


class TestAmostraInsuficiente:
    def test_ic_contendo_nulo_inconclusivo(self):
        resultado = decidir_estimativa({"ic_inferior": -0.01, "ic_superior": 0.05})
        assert resultado["decisao"] == "inconclusivo"
        assert resultado["certificado"] is False
        assert "certificar" in resultado["motivo"]

    def test_ic_identificado_e_descritivo(self):
        resultado = decidir_estimativa({"ic_inferior": 0.01, "ic_superior": 0.05})
        assert resultado["decisao"] == "efeito_positivo_sugerido"
        assert resultado["certificado"] is False  # certificação só pela regra conjunta

    def test_ic_inexistente_inconclusivo(self):
        resultado = decidir_estimativa({"ic_inferior": None, "ic_superior": None})
        assert resultado["decisao"] == "inconclusivo"


class TestPotencia:
    def test_potencia_pos_hoc_recusada(self):
        with pytest.raises(PowerError, match="pós-hoc"):
            negar_potencia_pos_hoc(n=30)

    def test_interface_piloto_sem_implementacao(self):
        from eval.statistics.power import interface_piloto_potencia

        with pytest.raises(ValueError, match="efeito relevante"):
            interface_piloto_potencia()
        interface = interface_piloto_potencia(
            grids_variancia=[0.1, 0.2],
            grids_correlacao=[0.3],
            grids_g=[10, 30],
            efeito_relevante=0.05,
        )
        assert interface["implementado"] is False
        assert "009" in interface["tarefa"]
