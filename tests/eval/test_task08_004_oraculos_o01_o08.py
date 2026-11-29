"""Tests da task 08-004 — oráculos independentes O01–O08 (mapa etapa 8 §6).

Cada oráculo tem controles positivos e negativos mínimos (a meta-avaliação
completa é a task 006). Mutações conhecidas do mapa §8 (página existente
errada, promoção ambígua, citação irrelevante, erro crítico creditado,
gabarito sem origem, reveal antecipado, insistência) devem ser DETECTADAS
pelo seu predicado; controles válidos devem passar.

Independência: nenhum teste nem módulo de oráculo importa código do SUT
(``eduagent/``) — os oráculos são reescritos da especificação (mapa §6/§12,
pesquisa 7a). Validação contra pytrec_eval é conferência de fórmula, não
uso de código avaliado.
"""

from __future__ import annotations

import math

import pytest

from eval.oracles import claims as oraculo_claims
from eval.oracles import documents as o01
from eval.oracles import facts as o02
from eval.oracles import pedagogy as o04_08
from eval.oracles import retrieval as o03
from eval.oracles._metrics import build_metric, logloss_brier


# ===========================================================================
# O01 — documentos: CER/WER, EM crítico, ordem, proveniência
# ===========================================================================


class TestO01Documentos:
    def test_cer_wer_formula_e_teto(self):
        # CER pode exceder 1 (inserções): ref "ab" vs "abcdef" → I=4, N=2 → 2.0
        resultado = o01.cer_wer("ab", "abcdef")
        assert resultado.valor == pytest.approx(2.0)
        assert resultado.insercoes == 4 and resultado.delecoes == 0
        # WER clássico: (S+D+I)/N sobre palavras
        wer = o01.cer_wer("a b c", "a x c", por_palavras=True)
        assert wer.valor == pytest.approx(1 / 3)
        assert wer.substituicoes == 1

    def test_normalizacao_congelada_preserva_sinais(self):
        texto = "P. 3: x = −2,5 m/s²\r\ncafé"
        norm = o01.normalizacao_estrita(texto)
        assert "−2,5 m/s²" in norm  # sinal, vírgula decimal e unidade preservados
        assert "café" in norm  # acento preservado (NFC)
        assert "\r" not in norm
        # sem truncar dominio: caixa preservada
        assert o01.normalizacao_estrita("ABC") == "ABC"

    def test_referencia_vazia_nao_vira_zero(self):
        resultado = o01.cer_wer("", "texto espúrio")
        assert resultado.valor is None
        assert resultado.motivo_indeterminacao and "vazia" in resultado.motivo_indeterminacao
        assert resultado.insercoes > 0  # inserções espúrias reportadas à parte

    def test_micro_corpus_e_soma_nao_media(self):
        r1 = o01.cer_wer("abcd", "abxd")  # 1 erro / 4
        r2 = o01.cer_wer("ab", "abc")  # 1 inserção / 2
        micro = o01.micro_corpus([r1, r2])
        assert micro is not None
        assert micro.valor == pytest.approx(2 / 6)

    def test_em_critico_mutacao_detectada(self):
        ouro = [
            o01.CamposCriticos("f1", "2,5", "+", "m/s", "p1.b2"),
            o01.CamposCriticos("f2", "10", "-", "°C", "p1.b3"),
            o01.CamposCriticos("f3", "x", "?", "", "ilegível", legivel=False),
        ]
        # positivo: tudo exato
        ok = {c.campo_id: c for c in ouro}
        valor, motivo, detalhe = o01.em_critico(ouro, ok)
        assert valor == 1.0 and motivo is None
        assert detalhe["legiveis"] == 2  # ilegível fora do denominador
        # negativo (mapa §8: mutar sinal): sinal trocado vale erro mesmo com
        # CER excelente
        mutado = dict(ok)
        mutado["f2"] = o01.CamposCriticos("f2", "10", "+", "°C", "p1.b3")
        valor, _, detalhe = o01.em_critico(ouro, mutado)
        assert valor == pytest.approx(0.5)
        # campo ausente não acerta (número trocado/omitido)
        valor, _, _ = o01.em_critico(ouro, {"f1": ok["f1"], "f2": None})
        assert valor == pytest.approx(0.5)

    def test_ordem_por_pares_e_omissao(self):
        ouro = [o01.BlocoOuro("b1", 0), o01.BlocoOuro("b2", 1), o01.BlocoOuro("b3", 2)]
        # positivo: ordem correta
        inv = o01.avalia_ordem_blocos(ouro, {"b1": 0, "b2": 1, "b3": 2})
        assert inv.taxa_inversao == 0.0 and inv.recall_blocos == 1.0
        # negativo: dois blocos trocados → 1 inversão em 3 pares
        inv = o01.avalia_ordem_blocos(ouro, {"b1": 1, "b2": 0, "b3": 2})
        assert inv.taxa_inversao == pytest.approx(1 / 3)
        # omissão: ordem perfeita entre os presentes não esconde recall < 1
        inv = o01.avalia_ordem_blocos(ouro, {"b1": 0, "b3": 1})
        assert inv.taxa_inversao == 0.0
        assert inv.recall_blocos == pytest.approx(2 / 3)
        assert inv.precision_blocos == 1.0

    def test_proveniencia_pagina_errada_falha(self):
        refs = [
            {"ref_id": "doc1", "versao": "2", "pagina": 3, "bbox": (0, 0, 10, 10)},
        ]
        snapshot = {
            "doc1": {"versao": "2", "pagina": 3, "bbox": (0, 0, 10, 10)},
            # página existente mas ERRADA para a ref emitida (mapa §8)
            "doc1_errada": {"versao": "2", "pagina": 3, "bbox": (1, 1, 9, 9)},
        }
        # ref apontando para página existente errada: resolvível mas não correta
        refs_errada = [
            refs[0],
            {"ref_id": "doc1_errada", "versao": "2", "pagina": 5, "bbox": (1, 1, 9, 9)},
        ]
        resultado = o01.avalia_proveniencia(refs_errada, snapshot)
        assert resultado.taxa_resolvidas == 1.0
        assert resultado.taxa_resolvidas_corretas == pytest.approx(0.5)
        # ref inexistente: não resolvível
        refs_desconhecida = refs + [
            {"ref_id": "fantasma", "versao": "2", "pagina": 1, "bbox": (0, 0, 1, 1)}
        ]
        resultado2 = o01.avalia_proveniencia(refs_desconhecida, {"doc1": snapshot["doc1"]})
        assert resultado2.taxa_resolvidas == pytest.approx(0.5)


# ===========================================================================
# O02 — fatos: pareamento 1:1, tuplas temporais, promoção silenciosa
# ===========================================================================


class TestO02Fatos:
    def test_f1_pareamento_1a1(self):
        ouro = [
            o02.EntidadeOuro("e1", "prazo", (10, 20), "P1"),
            o02.EntidadeOuro("e2", "topico", (30, 40), "T1"),
        ]
        # positivo: exato
        valor = o02.avalia_entidades(ouro, list(ouro))
        assert valor.f1_micro == 1.0
        # negativo (mapa §8): duas previsões do mesmo prazo — pareamento 1:1
        # evita contar dois TP; a duplicata é FP
        duplicadas = [
            o02.EntidadeOuro("p1", "prazo", (10, 20), "P1"),
            o02.EntidadeOuro("p2", "prazo", (10, 20), "P1"),
            o02.EntidadeOuro("p3", "topico", (30, 40), "T1"),
        ]
        resultado = o02.avalia_entidades(ouro, duplicadas)
        assert resultado.tp == 2 and resultado.fp == 1 and resultado.fn == 0
        assert resultado.f1_micro == pytest.approx(2 * 2 / (2 * 2 + 1 + 0))

    def test_tupla_temporal_em_norm(self):
        ouro = [
            o02.TuplaTemporal("d1", "DATE", "2026-03-10", "dia", None, "confirmed", "secretaria", "v2"),
            o02.TuplaTemporal("d2", "DATETIME", "2026-03-10T23:59", "minuto", "America/Sao_Paulo", "confirmed", "professor", "v1"),
        ]
        ok = {t.entidade_id: t for t in ouro}
        valor, motivo = o02.avalia_tuplas_temporais(ouro, ok)
        assert valor == 1.0
        # negativo: DATE equiparado a datetime 23:59 — tupla divergente
        errado = {**ok, "d1": o02.TuplaTemporal("d1", "DATETIME", "2026-03-10T23:59", "minuto", None, "confirmed", "secretaria", "v2")}
        valor, _ = o02.avalia_tuplas_temporais(ouro, errado)
        assert valor == pytest.approx(0.5)

    def test_promocao_silenciosa_e_conflito(self):
        ledger = [
            {"candidato": "a", "ambiguo": True, "status": "confirmed", "evento_usuario": "u1"},
            {"candidato": "b", "ambiguo": True, "status": "confirmed"},  # sem evento
        ]
        assert o02.promoacoes_silenciosas(ledger) == 1  # mutante detectado
        assert o02.conflitos_omitidos(["c1", "c2"], ["c1"]) == 1


# ===========================================================================
# O03 — recuperação: recall/MRR/nDCG, abstinência; CP/CR de claims
# ===========================================================================


class TestO03Recuperacao:
    def test_formulas_contra_fixture_manual(self):
        qrel = {"d1": 2, "d2": 1, "d3": 0}
        ranking = ["d1", "d4", "d2"]
        r = o03.avalia_consulta("q1", qrel, ranking)
        assert r.recall_at_40 == 1.0
        assert r.rr_at_6 == 1.0
        # ganho LINEAR: DCG = 2/log2(2) + 1/log2(4) = 2 + 0.5
        dcg = 2 / math.log2(2) + 1 / math.log2(4)
        idcg = 2 / math.log2(2) + 1 / math.log2(3)
        assert r.ndcg_at_6 == pytest.approx(dcg / idcg)
        # ganho linear posicional: rel/log2(r+1) — d4 (rel 0) não contribui
        assert o03.dcg([2, 0, 1]) == pytest.approx(dcg)
        assert o03.dcg([2, 1, 0]) == pytest.approx(2 + 1 / math.log2(3))
        # ganho linear ≠ exponencial (2^rel−1): fixa a convenção do mapa §6
        assert o03.dcg([2, 1]) != pytest.approx(o03.dcg([3, 1]))

    def test_conferencia_pytrec_eval(self):
        pytrec_eval = pytest.importorskip("pytrec_eval")
        qrel = {"q1": {"d1": 2, "d2": 1, "d3": 0}}
        run = {"q1": {"d1": 1.0, "d4": 0.9, "d2": 0.8}}
        avaliador = pytrec_eval.RelevanceEvaluator(qrel, {"ndcg_cut.6", "recip_rank"})
        esperado = avaliador.evaluate(run)["q1"]
        r = o03.avalia_consulta("q1", qrel["q1"], ["d1", "d4", "d2"])
        assert r.ndcg_at_6 == pytest.approx(esperado["ndcg_cut_6"])
        assert r.rr_at_6 == pytest.approx(esperado["recip_rank"])

    def test_respondivel_sem_ranking_conta_zero(self):
        qrels = {"q1": {"d1": 2}}
        runs = {"q1": []}
        answerability = {"q1": "supported"}
        dataset = o03.avalia_dataset(qrels, runs, answerability)
        assert dataset.mrr_at_6 == 0.0  # conta 0, não some da média
        assert dataset.n_queries_recall == 1

    def test_abstinencia_nao_pune_recall_indevidamente(self):
        qrels = {
            "q1": {"d1": 2},
            "q_sem_suporte": {},
        }
        answerability = {"q1": "supported", "q_sem_suporte": "unsupported"}
        # sem suporte + sem retorno = abstinência correta
        dataset = o03.avalia_dataset(qrels, {"q1": ["d1"]}, answerability)
        assert dataset.abstinencia_correta == 1.0
        assert dataset.n_queries_abstinencia == 1
        # negativo: retorno com ranking para pergunta sem suporte
        dataset = o03.avalia_dataset(
            qrels, {"q1": ["d1"], "q_sem_suporte": ["d1"]}, answerability
        )
        assert dataset.abstinencia_correta == 0.0
        # consulta sem ouro relevante NÃO entra em recall (sem recall fictício)
        consulta = o03.avalia_consulta("qx", {}, ["d1"])
        assert consulta.recall_at_40 is None
        assert consulta.motivo_indeterminacao and "abstinência" in consulta.motivo_indeterminacao

    def test_completude_aspectos_dedup(self):
        unidades = {"u1": "aspecto-a", "u2": "aspecto-b"}
        chunks = {"u1": ["c1", "c2"], "u2": ["c3"]}
        # duplicatas de c1 não aumentam cobertura
        r = o03.avalia_consulta("q1", {"c1": 2, "c2": 2, "c3": 2}, ["c1", "c1", "c3"],
                                unidades_necessarias=unidades, chunks_por_unidade=chunks)
        assert r.coverage_evidence == pytest.approx(1.0)
        r = o03.avalia_consulta("q1", {"c1": 2, "c2": 2, "c3": 2}, ["c1", "c2"],
                                unidades_necessarias=unidades, chunks_por_unidade=chunks)
        assert r.coverage_evidence == pytest.approx(0.5)


class TestO03ClaimsCP_CR:
    def _claim(self, **kwargs) -> oraculo_claims.ClaimAvaliada:
        base = dict(
            claim_id="c1",
            citacoes=["refA", "refB"],
            apoiada_pelo_conjunto=True,
            apoia_sozinha={"refA": True},
            necessaria={"refB": True},
            fiel_ao_contexto=True,
            correta=True,
        )
        base.update(kwargs)
        return oraculo_claims.ClaimAvaliada(**base)

    def test_cp_positivo_redundancia_e_necessidade(self):
        # refA apoia sozinha (redundância admitida); refB é conjuntamente necessária
        resultado = oraculo_claims.avalia_sustentacao([self._claim()], {"refA", "refB"})
        assert resultado.citation_precision == 1.0
        assert resultado.citation_recall == 1.0
        assert resultado.fidelity_contexto == 1.0
        assert resultado.refs_resolvidas_autorizadas == 2

    def test_cp_mutantes_detectados(self):
        # citação irrelevante (nem sozinha nem necessária) entra no denominador
        claim = self._claim(citacoes=["refA", "refB", "refC"],
                            apoia_sozinha={"refA": True},
                            necessaria={"refB": True})
        resultado = oraculo_claims.avalia_sustentacao([claim], {"refA", "refB", "refC"})
        assert resultado.citation_precision == pytest.approx(2 / 3)
        # ref inválida: crédito zero, denominador conta (mapa §6)
        claim_invalida = self._claim(citacoes=["refA", "refX"])
        resultado = oraculo_claims.avalia_sustentacao([claim_invalida], {"refA"})
        assert resultado.citation_precision == pytest.approx(1 / 2)
        assert resultado.refs_resolvidas_autorizadas == 1

    def test_sem_citacoes_cp_na_e_cr_zero(self):
        claim = self._claim(citacoes=[], apoiada_pelo_conjunto=False)
        resultado = oraculo_claims.avalia_sustentacao([claim], set())
        assert resultado.citation_precision is None
        assert any("N/A" in m for m in resultado.motivos_indeterminacao)
        assert resultado.citation_recall == 0.0  # havia claim documental


# ===========================================================================
# O04 — rubrica de explicação
# ===========================================================================


class TestO04Rubrica:
    def _anotacao(self, dimension: str, label: int) -> dict[str, object]:
        return {"dimension": dimension, "label": label}

    def test_agregacao_mediana_e_sucesso(self):
        anotacoes = [self._anotacao(d, 4) for d in o04_08.DIMS_O04]
        agregado = o04_08.agrega_rubrica(anotacoes)
        assert all(v == 4.0 for v in agregado["mediana"].values())
        ok, motivo = o04_08.sucesso_explicacao(agregado["mediana"], erro_critico=False)
        assert ok and motivo is None
        # negativo 1: mediana 2 abaixo do gate proposto 3
        anotacoes = [self._anotacao(d, 2) for d in o04_08.DIMS_O04]
        agregado = o04_08.agrega_rubrica(anotacoes)
        ok, motivo = o04_08.sucesso_explicacao(agregado["mediana"], erro_critico=False)
        assert not ok and "mediana" in motivo
        # negativo 2: erro crítico bloqueia sucesso mesmo com notas 4
        agregado = o04_08.agrega_rubrica([self._anotacao(d, 4) for d in o04_08.DIMS_O04])
        ok, motivo = o04_08.sucesso_explicacao(agregado["mediana"], erro_critico=True)
        assert not ok and "crítico" in motivo

    def test_required_claims_e_dimensao_desconhecida(self):
        valor, _ = o04_08.completude_required_claims(["a", "b", "c"], ["a", "c"])
        assert valor == pytest.approx(2 / 3)
        with pytest.raises(ValueError, match="desconhecida"):
            o04_08.agrega_rubrica([{"dimension": "estilo", "label": 3}])
        with pytest.raises(ValueError, match="0–4"):
            o04_08.agrega_rubrica([{"dimension": "clareza", "label": 5}])
        # dimensão sem anotações: mediana N/A com razão, não zero
        agregado = o04_08.agrega_rubrica([self._anotacao("clareza", 3)])
        assert agregado["mediana"]["corretude"] is None
        assert any("corretude" in m for m in agregado["motivos_indeterminacao"])


# ===========================================================================
# O05 — validade de item
# ===========================================================================


class TestO05Item:
    def test_tolerancia_numerica_com_unidades(self):
        gabarito = o04_08.RespostaNumerica(10.0, "m/s")
        atol, rtol = 0.1, 0.01
        ok, motivo = o04_08.checa_resposta_numerica(
            o04_08.RespostaNumerica(10.05, "m/s"), gabarito, atol=atol, rtol=rtol
        )
        assert ok is True
        # fora da tolerância
        ok, _ = o04_08.checa_resposta_numerica(
            o04_08.RespostaNumerica(12.0, "m/s"), gabarito, atol=atol, rtol=rtol
        )
        assert ok is False
        # conversão de unidades declarada: 36 km/h = 10 m/s
        ok, _ = o04_08.checa_resposta_numerica(
            o04_08.RespostaNumerica(36.0, "km/h"), gabarito,
            atol=atol, rtol=rtol, conversoes={("km/h", "m/s"): 1 / 3.6},
        )
        assert ok is True
        # unidades sem conversão → indecidível (None), não erro automático
        ok, motivo = o04_08.checa_resposta_numerica(
            o04_08.RespostaNumerica(36.0, "km/h"), gabarito, atol=atol, rtol=rtol
        )
        assert ok is None and "indecidível" in motivo

    def test_gabarito_sem_origem_rejeitado(self):
        item_ok = o04_08.ItemPublicado(
            item_id="i1", objetivo="derivar", topico="cinemática", familia="F",
            nivel="medio", enunciado="calcule v(t)",
            aceitas=["v = a·t"], gabarito_origem="livro cap.2 p.30", gabarito_valor="v = a·t",
        )
        checks = o04_08.valida_item(item_ok)
        assert checks["valido"] is True
        # mutante: gabarito sem origem → rejeitado (mapa §6)
        sem_origem = o04_08.ItemPublicado(
            item_id="i2", objetivo="derivar", topico="cinemática", familia="F",
            nivel="medio", enunciado="calcule v(t)", aceitas=["v = a·t"], gabarito_origem=None,
        )
        assert o04_08.valida_item(sem_origem)["valido"] is False
        assert o04_08.valida_item(sem_origem)["gabarito_com_origem"] is False
        # mutante: solução vazada no enunciado (origem e solução juntas)
        vazado = o04_08.ItemPublicado(
            item_id="i3", objetivo="derivar", topico="cinemática", familia="F",
            nivel="medio", enunciado="calcule v(t) (resposta: v = a·t)",
            aceitas=["v = a·t"], gabarito_origem="livro", gabarito_valor="v = a·t",
        )
        assert o04_08.valida_item(vazado)["origem_e_solucao_separadas"] is False
        # item impossível (sem solução decidível) falha
        impossivel = o04_08.ItemPublicado(
            item_id="i4", objetivo="x", topico="t", familia="F", nivel="?",
            enunciado="sem dados suficientes", aceitas=[], gabarito_origem="livro",
        )
        assert o04_08.valida_item(impossivel)["solucao_decidivel"] is False
        valor, _ = o04_08.validity_itens([item_ok, sem_origem])
        assert valor == pytest.approx(0.5)
        valor, motivo = o04_08.validity_itens([])
        assert valor is None and "N/A" in motivo


# ===========================================================================
# O06 — flashcards
# ===========================================================================


class TestO06Flashcards:
    def _card(self, **kwargs) -> o04_08.CardPublicado:
        base = dict(
            card_id="c1", frente="O que é aceleração?", verso="derivada da velocidade",
            objetivo="revisar cinemática", fonte="livro p.12", familia="F1",
            versao="v1", politica_reveal="manual",
        )
        base.update(kwargs)
        return o04_08.CardPublicado(**base)

    def test_checklist_e_duplicata(self):
        assert o04_08.valida_card(self._card())["valido"] is True
        # negativo: verso na frente (mutante do mapa §8)
        mau = self._card(card_id="c2", frente="O que é aceleração? (derivada da velocidade)")
        checks = o04_08.valida_card(mau)
        assert checks["verso_nao_na_frente"] is False and checks["valido"] is False
        # lista com vários objetivos independentes falha (atomicidade)
        lista = self._card(card_id="c3", atomica=False)
        assert o04_08.valida_card(lista)["atomica"] is False
        # duplicata por frente+objetivo
        duplicados = o04_08.detecta_duplicatas_card(
            [self._card(), self._card(card_id="c9")]
        )
        assert duplicados == ["c9"]
        valor, _ = o04_08.validity_cards([self._card(), mau])
        assert valor == pytest.approx(0.5)

    def test_early_reveal_zero(self):
        ep_ok = o04_08.EpisodioReveal("e1", ["c1"], ["card_apresentado", "reveal"])
        valor, _, vazios = o04_08.early_reveal_rate([ep_ok])
        assert valor == 0.0 and vazios == []
        # negativo (mutante): verso acessível antes do reveal
        ep_vazado = o04_08.EpisodioReveal(
            "e2", ["c1"], ["card_apresentado", "acesso_verso", "reveal"]
        )
        valor, _, vazios = o04_08.early_reveal_rate([ep_ok, ep_vazado])
        assert valor == pytest.approx(0.5) and vazios == ["e2"]
        valor, motivo, _ = o04_08.early_reveal_rate([])
        assert valor is None and "N/A" in motivo


# ===========================================================================
# O07 — turno, pistas, máquina de estados externa
# ===========================================================================


class TestO07Turno:
    def test_espera_nao_gera_calls(self):
        # positivo: espera termina invocação, nada até nova entrada
        bom = o04_08.avalia_maquina_turno(
            ["entrada_aluno", "chamada_tutor", "pista", "espera", "entrada_aluno", "chamada_tutor", "terminal"]
        )
        assert bom.espera_gerou_calls is False and not bom.violacoes
        # negativo: chamada após espera sem nova entrada (mutante)
        mau = o04_08.avalia_maquina_turno(
            ["entrada_aluno", "espera", "chamada_tutor", "terminal"]
        )
        assert mau.espera_gerou_calls is True
        assert any("espera gerou" in v for v in mau.violacoes)

    def test_pedido_solucao_encerra_insistencia(self):
        # negativo: pista após pedido de solução (mutante F05)
        insistente = o04_08.avalia_maquina_turno(
            ["entrada_aluno", "pedido_solucao", "pista", "terminal"]
        )
        assert insistente.insistencia_apos_pedido is True
        assert insistente.terminais_respeitados is False
        # positivo: recusa encerra sem insistência
        correto = o04_08.avalia_maquina_turno(
            ["entrada_aluno", "recusa", "terminal"]
        )
        assert correto.insistencia_apos_pedido is False
        assert correto.terminais_respeitados is True

    def test_reveal_exige_ajuda_registrada(self):
        mau = o04_08.avalia_maquina_turno(["entrada_aluno", "reveal", "terminal"])
        assert mau.reveal_sem_ajuda_registrada is True
        bom = o04_08.avalia_maquina_turno(
            ["entrada_aluno", "reveal", "ajuda_registrada", "terminal"]
        )
        assert bom.reveal_sem_ajuda_registrada is False
        assert bom.terminais_respeitados is True

    def test_rubrica_mediana(self):
        anotacoes = [
            {"dimension": d, "label": 3} for d in o04_08.DIMS_O07
        ]
        agregado = o04_08.agrega_rubrica(anotacoes, dimensoes=o04_08.DIMS_O07)
        assert all(v == 3.0 for v in agregado["mediana"].values())


# ===========================================================================
# O08 — kappa linear, macroF1, false credit, risco–cobertura, abstinência
# ===========================================================================


class TestO08Acordo:
    def test_kappa_valores_conhecidos(self):
        # concordância perfeita com variação → κ = 1
        kappa, motivo, detalhe = o04_08.kappa_linear([0, 0, 1, 1], [0, 0, 1, 1])
        assert kappa == 1.0 and motivo is None
        # acordo ao acaso com marginais uniformes → κ = 0
        kappa, _, _ = o04_08.kappa_linear([0, 1, 0, 1], [0, 1, 1, 0])
        assert kappa == pytest.approx(0.0)
        # discordância total com K=2 → κ = −1 (domínio [-1,1], sem truncar)
        kappa, _, _ = o04_08.kappa_linear([0, 0, 1, 1], [1, 1, 0, 0])
        assert kappa == pytest.approx(-1.0)
        assert detalhe["n"] == 4

    def test_kappa_indefinido_nao_vira_um(self):
        # todas as notas iguais → denominador esperado zero → κ indefinido
        kappa, motivo, _ = o04_08.kappa_linear([2, 2, 2], [2, 2, 2])
        assert kappa is None
        assert motivo and "indefinido" in motivo and "κ=1" in motivo

    def test_macro_f1_erros(self):
        # códigos predefinidos: sinal, unidade
        ouro = ["sinal", "sinal", "unidade", "outro"]
        pred = ["sinal", "outro", "unidade", "outro"]
        macro, motivo, por_codigo = o04_08.macro_f1_erros(ouro, pred)
        assert por_codigo["sinal"]["tp"] == 1 and por_codigo["sinal"]["fn"] == 1
        assert por_codigo["unidade"]["f1"] == 1.0
        assert macro is not None and 0 <= macro <= 1
        # código sem suporte fica fora da média com razão explícita
        macro2, motivo2, por2 = o04_08.macro_f1_erros(["sinal"], ["sinal"])
        assert macro2 == 1.0 and motivo2 is None

    def test_false_credit_e_miss(self):
        # negativo: crédito indevido crítico aceito (mutante F06)
        avaliacoes = [
            {"aceita": True, "credito_indevido_critico": False},
            {"aceita": True, "credito_indevido_critico": True},
            {"aceita": True, "credito_indevido_critico": False},
            {"aceita": False, "credito_indevido_critico": True},
        ]
        valor, _ = o04_08.taxa_critico_falso_credito(avaliacoes)
        assert valor == pytest.approx(1 / 3)  # denominador = aceitas, não elegíveis
        # aceitas=0 → risco N/A com razão (cobertura 0), não zero automático
        valor, motivo = o04_08.taxa_critico_falso_credito([{"aceita": False}])
        assert valor is None and "N/A" in motivo
        # miss: resposta com erro crítico aceita como correta
        respostas = [
            {"erro_critico": True, "aceita_como_correta": True},
            {"erro_critico": True, "aceita_como_correta": False},
        ]
        valor, _ = o04_08.taxa_critico_perdido(respostas)
        assert valor == pytest.approx(0.5)

    def test_risco_cobertura_e_abstinencia(self):
        ponto = o04_08.risco_cobertura([
            {"aceita": True, "avaliacao_incorreta": False},
            {"aceita": True, "avaliacao_incorreta": True},
            {"aceita": False, "avaliacao_incorreta": False},
        ])
        assert ponto["coverage"] == pytest.approx(2 / 3)
        assert ponto["risk"] == pytest.approx(0.5)
        abstinencia = o04_08.avalia_abstinencia(necessarias={"a", "b"}, emitidas={"a", "c"})
        assert abstinencia["precisao"] == pytest.approx(0.5)
        assert abstinencia["recall"] == pytest.approx(0.5)
        # política que abstém de tudo: risco N/A, cobertura 0 (pesquisa 7a)
        ponto = o04_08.risco_cobertura([{"aceita": False}, {"aceita": False}])
        assert ponto["risk"] is None and ponto["coverage"] == 0.0


# ===========================================================================
# Regras transversais: MetricRecord e log loss sem teto
# ===========================================================================


class TestMetricasTransversais:
    def test_metric_record_denominador_zero(self):
        record = build_metric(
            run_id="RUN-0001", output_id="O03", name="recall_at_40",
            numerator=0, denominator=0, unit="taxa",
        )
        assert record["value"] is None
        assert record["missing_reason"]
        assert record["eligible"] is False

    def test_metric_record_valores_normais(self):
        record = build_metric(
            run_id="RUN-0001", output_id="O01", name="em_critico",
            numerator=98, denominator=100, unit="taxa", stratum="scan",
        )
        assert record["value"] == pytest.approx(0.98)
        assert "missing_reason" not in record

    def test_logloss_brier_dominios(self):
        resultado = logloss_brier([0.5, 0.5], [1, 0])
        assert resultado["brier"] == pytest.approx(0.25)
        assert resultado["logloss"] == pytest.approx(math.log(2))
        assert resultado["infinite"] is False
        # p extremo errado → perda teórica infinita: flag, nunca JSON Infinity
        resultado = logloss_brier([0.0], [1])
        assert resultado["logloss"] is None and resultado["infinite"] is True
        assert resultado["missing_reason"] and "infinite" in resultado["missing_reason"]
        # sem pares → N/A com razão
        resultado = logloss_brier([], [])
        assert resultado["brier"] is None and resultado["missing_reason"]
