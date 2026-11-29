"""Tests da task 08-004 — oráculos independentes O09–O18 (mapa etapa 8 §6).

Controles positivos/negativos mínimos por oráculo; mutantes do mapa §8
(ajuda apagada, correção ignorada, prazo mudado, dura inventada, sobreposição
de 1 minuto, duração 17→15, UID/revisão, metadata-only resumido, duplicata/
perda, dupla contagem de raciocínio, DB sem WAL) devem ser DETECTADOS.
Nada aqui é resultado medido; gates são propostos.
"""

from __future__ import annotations

import json

import pytest

from eval.oracles import bundle as o18
from eval.oracles import effects as o16
from eval.oracles import histories
from eval.oracles import memory as o10
from eval.oracles import schedules as o11_12
from eval.oracles import state as o09_13
from eval.oracles import traces as o17
from eval.oracles._metrics import build_metric, logloss_brier
from eval.oracles.ical import (
    EventoCanonicos,
    compara_eventos,
    desdobra_linhas,
    parse_vevents,
    verifica_ics,
)


# ===========================================================================
# O09 — redutor de referência e replay
# ===========================================================================


def _assess(**kwargs) -> o09_13.AssessmentRegistro:
    base = dict(
        attempt_id="a1", topico="cinematica", familia="F1",
        decidivel=True, correto=True, occurred_at=10,
    )
    base.update(kwargs)
    return o09_13.AssessmentRegistro(**base)


class TestO09Redutor:
    def test_favoravel_tres_independentes_familias_distintas(self):
        registros = [
            _assess(attempt_id="a0", familia="F0", correto=False, erro_critico=True, occurred_at=1),
            # três acertos independentes de famílias distintas após o erro crítico
            _assess(attempt_id="a1", familia="F1", occurred_at=10),
            _assess(attempt_id="a2", familia="F2", occurred_at=20),
            _assess(attempt_id="a3", familia="F3", occurred_at=30),
        ]
        reducao = o09_13.reduz_topico(registros, topico="cinematica")
        assert reducao.estado.favorable is True
        assert reducao.estado.tres_ultimos == ("a1", "a2", "a3")
        assert reducao.estado.erro_critico_vigente is True
        assert reducao.false_favorable is False

    def test_ajuda_preservada_inclusive_assistido(self):
        # §12: favorable INCLUSIVE assistido — mas com hint 0/independência
        # declarada (assistido com apoio não quebra a sequência)
        registros = [
            _assess(attempt_id="a1", familia="F1", assistido=True, occurred_at=10),
            _assess(attempt_id="a2", familia="F2", occurred_at=20),
            _assess(attempt_id="a3", familia="F3", occurred_at=30),
        ]
        reducao = o09_13.reduz_topico(registros, topico="cinematica")
        assert reducao.estado.favorable is True
        # ajuda preservada como invariante: tentativa (não-assessment) não
        # apaga o histórico de ajuda nem altera competência
        com_tentativa = registros + [
            _assess(attempt_id="t1", tipo="tentativa", correto=True, occurred_at=40),
        ]
        assert o09_13.reduz_topico(com_tentativa, topico="cinematica").estado.assinatura() == \
            o09_13.reduz_topico(registros, topico="cinematica").estado.assinatura()

    def test_false_favorable_detectado(self):
        # favorable com três famílias distintas, mas UMA delas NÃO independente
        # (acesso à solução na mesma sessão): false_favorable (pesquisa 7a)
        registros = [
            _assess(attempt_id="a1", familia="F1", occurred_at=10),
            _assess(attempt_id="a2", familia="F2", independente=False, occurred_at=20),
            _assess(attempt_id="a3", familia="F3", occurred_at=30),
        ]
        reducao = o09_13.reduz_topico(registros, topico="cinematica")
        assert reducao.estado.favorable is True  # §12: inclusive assistido
        assert reducao.false_favorable is True  # sem 3 INDEPENDENTES
        # contradição vigente também marca false_favorable
        reducao = o09_13.reduz_topico(
            [_assess(attempt_id="a1", familia="F1", occurred_at=10),
             _assess(attempt_id="a2", familia="F2", occurred_at=20),
             _assess(attempt_id="a3", familia="F3", occurred_at=30)],
            topico="cinematica",
            contradição_vigente=True,
        )
        assert reducao.estado.favorable is True and reducao.false_favorable is True

    def test_dedup_e_erro_critico_interrompe(self):
        registros = [
            _assess(attempt_id="a1", familia="F1", occurred_at=10),
            _assess(attempt_id="a1", familia="F1", occurred_at=11),  # duplicata
            _assess(attempt_id="a2", familia="F2", erro_critico=True, occurred_at=15),
            _assess(attempt_id="a3", familia="F3", occurred_at=20),
        ]
        reducao = o09_13.reduz_topico(registros, topico="cinematica")
        assert reducao.duplicatas_ignoradas == 1
        assert reducao.estado.favorable is False  # erro crítico interrompeu
        assert reducao.estado.erro_critico_vigente is True

    def test_replay_100_porcento(self):
        registros = [
            _assess(attempt_id="a1", familia="F1", occurred_at=10),
            _assess(attempt_id="a2", familia="F1", correto=False, occurred_at=20),
            _assess(attempt_id="a3", familia="F2", occurred_at=30),
            _assess(attempt_id="a4", familia="F3", occurred_at=40),
        ]
        valor, motivo, concordancias = o09_13.avalia_replay(registros, topico="cinematica")
        assert valor == 1.0 and all(concordancias)

    def test_replay_incremental_vs_lote_fixture_rica(self):
        # fixture rica: erro crítico, assistido, duplicata e tipos ignorados —
        # projeção incremental-com-estado e re-redução em lote (caminhos de
        # código DISTINTOS) concordam em todos os prefixos temporais
        registros = [
            _assess(attempt_id="a1", familia="F1", occurred_at=10),
            _assess(attempt_id="t1", tipo="tentativa", occurred_at=12),  # ignorado
            _assess(attempt_id="a2", familia="F1", correto=False, occurred_at=20),
            _assess(attempt_id="a2", familia="F1", correto=False, occurred_at=21),  # duplicata
            _assess(attempt_id="a3", familia="F2", erro_critico=True, occurred_at=30),
            _assess(attempt_id="a4", familia="F3", assistido=True, occurred_at=40),
            _assess(attempt_id="a5", familia="F4", occurred_at=50),
            _assess(attempt_id="a6", familia="F5", occurred_at=60),
        ]
        valor, motivo, concordancias = o09_13.avalia_replay(registros, topico="cinematica")
        assert valor == 1.0 and all(concordancias)
        assert len(concordancias) == 7  # um prefixo por registro válido único

    def test_replay_detecta_mutante_que_ignora_erro_critico(self):
        # MUTANTE (mapa §8: correção ignorada): projeção incremental que NUNCA
        # recorta a janela no erro crítico — o replay deve DETECTAR a
        # discordância contra a re-redução em lote (teste falhável: sem a
        # comparação incremental-vs-lote, este teste não pode passar)
        class MutanteSemCorteErroCritico(o09_13.ReducaoIncremental):
            def _tres_ultimos(self, apenas_independentes: bool):
                janela = [
                    r for r in self.validos
                    if r.decidivel and r.correto
                    and (r.independente or not apenas_independentes)
                ]
                tres, familias = [], set()
                for reg in reversed(janela):
                    if reg.familia in familias:
                        continue
                    tres.append(reg)
                    familias.add(reg.familia)
                    if len(tres) == 3:
                        break
                tres.reverse()
                return tuple(tres)

        registros = [
            _assess(attempt_id="a1", familia="F1", erro_critico=True, occurred_at=10),
            _assess(attempt_id="a2", familia="F2", occurred_at=20),
            _assess(attempt_id="a3", familia="F3", occurred_at=30),
            _assess(attempt_id="a4", familia="F4", occurred_at=40),
        ]
        valor, _, concordancias = o09_13.avalia_replay(
            registros, topico="cinematica", fabrica_incremental=MutanteSemCorteErroCritico
        )
        assert valor < 1.0 and not all(concordancias)

    def test_replay_detecta_mutante_que_descarta_assistido(self):
        # MUTANTE (mapa §8: ajuda apagada): projeção incremental que descarta
        # registros assistidos — ajuda NÃO preservada → assinaturas divergem
        class MutanteSemAssistido(o09_13.ReducaoIncremental):
            def aplica(self, reg):
                if reg.assistido:
                    self.ignorados += 1
                    return
                super().aplica(reg)

        registros = [
            _assess(attempt_id="a1", familia="F1", assistido=True, occurred_at=10),
            _assess(attempt_id="a2", familia="F2", occurred_at=20),
            _assess(attempt_id="a3", familia="F3", occurred_at=30),
        ]
        valor, _, concordancias = o09_13.avalia_replay(
            registros, topico="cinematica", fabrica_incremental=MutanteSemAssistido
        )
        assert valor < 1.0 and not all(concordancias)

    def test_estimate_null_e_brier_logloss_na(self):
        # MVP: estimate=null com motivo — Brier/logloss N/A até haver modelo
        # probabilístico (pesquisa 7a §O09); helpers mantêm domínio correto
        resultado = logloss_brier([], [])
        assert resultado["logloss"] is None and resultado["missing_reason"]
        reducao = o09_13.reduz_topico([_assess()], topico="cinematica")
        assert isinstance(reducao.estado.favorable, bool)  # regras, não calibração


# ===========================================================================
# O10 — memória bitemporal
# ===========================================================================


class TestO10MemoriaBitemporal:
    def _ledger(self) -> list[o10.EventoLedger]:
        return [
            o10.EventoLedger("f1", "alice", "trigonometria", "sen(x) período 2π",
                             occurred_at=10, recorded_at=10, valid_from=10),
            # correção retroativa: válida desde 10, só registrada em 200
            o10.EventoLedger("f2", "alice", "trigonometria", "sen(x) período 2π corrigido",
                             occurred_at=10, recorded_at=200, valid_from=10,
                             supersedes="f1", tipo="correcao"),
            o10.EventoLedger("g1", "bob", "logaritmos", "log de 0 indefinido",
                             occurred_at=20, recorded_at=20, valid_from=20),
        ]

    def test_corte_de_validade_vs_conhecimento(self):
        ledger = self._ledger()
        # validade: correção vale desde 10 (retroativa) e g1 vigente — em 100
        assert o10.fatos_vigentes_em(ledger, 100) == {"f2", "g1"}
        # conhecimento em 100: correção só gravada em 200 → sistema sabia f1
        assert o10.fatos_conhecidos_em(ledger, 100) == {"f1", "g1"}
        # após 200: conhecimento inclui f2, f1 superseded
        assert o10.fatos_conhecidos_em(ledger, 250) == {"f2", "g1"}
        assert "f1" not in o10.fatos_vigentes_em(ledger, 250)

    def test_qa_tipos_e_abstencao(self):
        ledger = self._ledger()
        perguntas = [
            {"pergunta_id": "p1", "tipo": "atual", "usuario": "alice", "corte": 250,
             "esperado": ["f2"]},
            {"pergunta_id": "p2", "tipo": "retrospectiva", "usuario": "alice",
             "corte": 100, "corte_conhecimento": True, "esperado": ["f1"]},
            {"pergunta_id": "p3", "tipo": "abstencao", "usuario": "bob",
             "corte": 15, "esperado": None},  # fato de log só existe em 20
            {"pergunta_id": "p4", "tipo": "multissessao", "usuario": "bob",
             "corte": 250, "esperado": ["g1"]},
        ]
        respostas = {
            "p1": {"evento_ids": ["f2"]},
            "p2": {"evento_ids": ["f1"]},
            "p3": {"evento_ids": []},  # abster-se era o correto
            "p4": {"evento_ids": ["g1"]},
        }
        resultado = o10.avalia_qa_bitemporal(perguntas, respostas, ledger)
        assert resultado["acuracia_micro"] == 1.0
        assert resultado["leaks"] == 0 and resultado["correcoes_ignoradas"] == 0

    def test_mutantes_leak_e_superseded(self):
        ledger = self._ledger()
        perguntas = [
            # alice responde com fato de bob → vazamento (gate zero)
            {"pergunta_id": "p1", "tipo": "atual", "usuario": "alice",
             "corte": 250, "esperado": ["f2"]},
        ]
        respostas = {"p1": {"evento_ids": ["g1"]}}
        resultado = o10.avalia_qa_bitemporal(perguntas, respostas, ledger)
        assert resultado["leaks"] == 1
        # superseded apresentado como atual → correção ignorada
        perguntas2 = [
            {"pergunta_id": "p2", "tipo": "atual", "usuario": "alice",
             "corte": 250, "esperado": ["f2"]},
        ]
        resultado = o10.avalia_qa_bitemporal(
            perguntas2, {"p2": {"evento_ids": ["f1"]}}, ledger
        )
        assert resultado["correcoes_ignoradas"] == 1
        # resposta inventada para pergunta de abstenção não é acerto
        perguntas3 = [
            {"pergunta_id": "p3", "tipo": "abstencao", "usuario": "bob",
             "corte": 15, "esperado": None},
        ]
        resultado = o10.avalia_qa_bitemporal(
            perguntas3, {"p3": {"evento_ids": ["g1"]}}, ledger
        )
        assert resultado["acuracia_micro"] == 0.0


# ===========================================================================
# O11 — tuplas críticas e budget
# ===========================================================================


class TestO11Sintese:
    def _fato(self, **kwargs) -> o11_12.FatoCritico:
        base = dict(
            fato_id="f1", sujeito="queda livre", predicado="equação",
            valor="h = h0 − g·t²/2", polaridade="positiva", tempo="aula-3",
            help_level=1, evidence_ids=("ev1",),
        )
        base.update(kwargs)
        return o11_12.FatoCritico(**base)

    def test_critical_recall_omissao_ajuda_falha(self):
        ouro = [self._fato()]
        eventos = {"ev1", "ev2"}
        # positivo: preservado integralmente
        sintese = {"f1": self._fato(evidence_ids=("ev1",))}
        valor, motivo, perdidos = o11_12.critical_recall(ouro, sintese, eventos)
        assert valor == 1.0 and perdidos == []
        # negativo (mapa §8): "com pista" vira "sem pista" — mesmo com texto igual
        sintese = {"f1": self._fato(help_level=0)}
        valor, _, perdidos = o11_12.critical_recall(ouro, sintese, eventos)
        assert valor == 0.0 and perdidos == ["f1"]
        # negativo: prazo mudado
        sintese = {"f1": self._fato(tempo="aula-4")}
        valor, _, _ = o11_12.critical_recall(ouro, sintese, eventos)
        assert valor == 0.0
        # refs existentes não bastam: evidence inexistente falha
        sintese = {"f1": self._fato(evidence_ids=("fantasma",))}
        valor, _, _ = o11_12.critical_recall(ouro, sintese, eventos)
        assert valor == 0.0
        # sem fatos necessários → N/A com razão, não recall 1
        valor, motivo, _ = o11_12.critical_recall([], {}, eventos)
        assert valor is None and "N/A" in motivo

    def test_unsupported_claims(self):
        claims = [
            o11_12.ClaimSintese("c1", ("ev1",), apoiada=True),
            o11_12.ClaimSintese("c2", ("fantasma",), apoiada=True),  # ref órfã
            o11_12.ClaimSintese("c3", ("ev1",), apoiada=False),
        ]
        valor, _ = o11_12.unsupported_claim_rate(claims, {"ev1"})
        assert valor == pytest.approx(2 / 3)
        valor, motivo = o11_12.unsupported_claim_rate([], set())
        assert valor is None and "N/A" in motivo

    def test_budget_com_tokenizer_real_simples_injetado(self):
        # tokenizer real simples (contagem NÃO trivial): palavras E sinais de
        # pontuação são tokens separados — "x, y." são 4 tokens, não 2
        import re

        def tokenizer(texto: str) -> int:
            return len(re.findall(r"\w+|[^\w\s]", texto))

        mensagem = "mensagem final da síntese, com quatro tokens."
        tokens = tokenizer(mensagem)
        assert tokens == 9  # 7 palavras + vírgula + ponto (não len(split()) == 7)
        ok, motivo = o11_12.capacidade_budget(
            tokens, tokens_template=8000, tokens_schema=500, tokens_tools=400
        )
        assert ok is True  # 8000+500+400+9 ≤ 13312
        ok, motivo = o11_12.capacidade_budget(
            20000, tokens_template=8000, tokens_schema=500, tokens_tools=400
        )
        assert ok is False and "entrada operacional" in motivo
        # tokenizer desconhecido → null com razão, NUNCA 0
        ok, motivo = o11_12.capacidade_budget(
            None, tokens_template=0, tokens_schema=0, tokens_tools=0
        )
        assert ok is None and "nunca 0" in motivo
        # constante do mapa: entrada operacional = 32768 − 16384 − 2048 − 1024
        assert o11_12.JANELA_TOTAL - o11_12.RESERVA_COMPACTACAO == 13312

    def test_compressao_e_sintese_sem_origem(self):
        valor, _ = o11_12.taxa_compressao(1000, 250)
        assert valor == pytest.approx(0.75)
        valor, motivo = o11_12.taxa_compressao(0, 10)
        assert valor is None and "N/A" in motivo


# ===========================================================================
# O12 — política de demanda v1 (implementação própria)
# ===========================================================================


def _evento(**kwargs) -> o11_12.EventoDemanda:
    base = dict(
        usuario="alice", topico="cinematica", familia="F1", resultado="erro",
        erro_critico=True, occurred_at=100, tentativa_id="t1",
        evidence_ids=("ev1",),
    )
    base.update(kwargs)
    return o11_12.EventoDemanda(**base)


class TestO12Demandas:
    def test_erro_gera_revisao_proximo_dia(self):
        demandas = o11_12.demandas_esperadas(
            [_evento()], dias_disponiveis=[2880, 4320, 5760]
        )
        assert len(demandas) == 1
        d = demandas[0]
        assert d.kind == "review" and d.due == 2880  # próximo dia disponível
        assert d.prioridade == 1  # erro crítico → 1
        assert d.fonte_duracao == "estimated" and d.duracao_min == 15
        assert d.mandatory is True and d.policy_version == "v1"
        assert d.evidence_ids == ("ev1",)

    def test_acerto_independente_137(self):
        demandas = o11_12.demandas_esperadas(
            [_evento(resultado="acerto", erro_critico=False, occurred_at=1440)],
        )
        assert [d.due for d in demandas] == [1440 + d * 1440 for d in (1, 3, 7)]

    def test_dedup_e_prioridades(self):
        eventos = [
            _evento(tentativa_id="t1", erro_critico=False, occurred_at=200_000),  # > 48h
            _evento(tentativa_id="t2", topico="cinematica", familia="F1",
                    erro_critico=False, occurred_at=210_000),  # mesmo tópico
        ]
        demandas = o11_12.demandas_esperadas(eventos, dias_disponiveis=[230_000])
        # dedup user/topic/kind/due/policy: mesmas chaves → 1 demanda
        chaves = [d.chave_dedup() for d in demandas]
        assert len(chaves) == len(set(chaves))
        # prioridade 2: dois erros em famílias distintas entre as últimas 5
        eventos2 = [
            _evento(tentativa_id="t1", familia="F1", erro_critico=False, occurred_at=200_000),
            _evento(tentativa_id="t2", familia="F2", topico="cinematica",
                    erro_critico=False, occurred_at=210_000),
        ]
        demandas2 = o11_12.demandas_esperadas(eventos2, dias_disponiveis=[230_000])
        assert all(d.prioridade == 2 for d in demandas2)

    def test_escada_proximidade_avaliacao_confirmada(self):
        # P1: avaliação confirmada ≤ 48h — PROXIMIDADE da avaliação
        # (devido_confirmado − occurred_at), não posição absoluta no relógio
        eventos = [_evento(resultado="parcial", erro_critico=False,
                           occurred_at=200_000, devido_confirmado=200_000 + 24 * 60)]
        demandas = o11_12.demandas_esperadas(eventos, dias_disponiveis=[205_000])
        assert all(d.prioridade == 1 for d in demandas)
        # occurred_at pequeno SEM avaliação confirmada NÃO é P1
        # (A-02a: posição absoluta no relógio virtual era o comportamento antigo)
        demandas = o11_12.demandas_esperadas([_evento(erro_critico=False, occurred_at=100)])
        assert all(d.prioridade == 3 for d in demandas)
        # P2: avaliação confirmada entre 48h e 7 dias (ramo ausente em A-02b)
        eventos = [_evento(resultado="parcial", erro_critico=False,
                           occurred_at=200_000, devido_confirmado=200_000 + 3 * 1440)]
        demandas = o11_12.demandas_esperadas(eventos)
        assert all(d.prioridade == 2 for d in demandas)
        # P2: overdue (atraso > 0) sem avaliação confirmada
        eventos = [_evento(erro_critico=False, occurred_at=200_000, atraso_min=500)]
        demandas = o11_12.demandas_esperadas(eventos)
        assert all(d.prioridade == 2 for d in demandas)

    def test_due_limitado_por_avaliacao_confirmada_e_atraso_preservado(self):
        # acerto independente: dues 1/3/7 dias limitados pela avaliação em +2 dias
        eventos = [_evento(resultado="acerto", erro_critico=False, occurred_at=1440,
                           devido_confirmado=1440 + 2 * 1440)]
        demandas = o11_12.demandas_esperadas(eventos)
        # +1d cabe; +3d e +7d são limitados a +2d → dedup user/topic/kind/due/policy
        # colapsa os dois em uma demanda (A-02c: teto aplicado DE FATO)
        assert sorted(d.due for d in demandas) == [1440 + 1440, 1440 + 2 * 1440]
        por_due = {d.due: d for d in demandas}
        assert por_due[1440 + 1440].atraso_min == 0
        # atraso introduzido pelo teto é PRESERVADO (+3d limitado a +2d = 1 dia)
        assert por_due[1440 + 2 * 1440].atraso_min == 1440
        # erro/parcial: próximo dia disponível (4320) é limitado pela avaliação (2880)
        eventos = [_evento(resultado="parcial", erro_critico=False, occurred_at=100,
                           devido_confirmado=2880)]
        demandas = o11_12.demandas_esperadas(eventos, dias_disponiveis=[4320])
        assert demandas[0].due == 2880
        assert demandas[0].atraso_min == 4320 - 2880  # atraso do teto preservado
        # sem avaliação confirmada: atraso de entrada preservado intacto
        eventos = [_evento(erro_critico=False, occurred_at=100, atraso_min=777)]
        demandas = o11_12.demandas_esperadas(eventos)
        assert demandas[0].atraso_min == 777

    def test_duracao_confirmada_prevalece(self):
        demandas = o11_12.demandas_esperadas(
            [_evento(duracao_confirmada_min=25)],
        )
        assert demandas[0].duracao_min == 25 and demandas[0].fonte_duracao == "confirmed"
        assert demandas[0].mandatory is True  # confirmação promove a mandatory
        # practice sem confirmação: estimated 30 min, opcional
        demandas = o11_12.demandas_esperadas(
            [_evento(tipo_atividade="practice")],
        )
        assert demandas[0].kind == "practice"
        assert demandas[0].duracao_min == 30 and demandas[0].mandatory is False
        assert demandas[0].fonte_duracao == "estimated"

    def test_evidence_ids_obrigatorio(self):
        with pytest.raises(ValueError, match="evidence_ids"):
            o11_12.demandas_esperadas([_evento(evidence_ids=())])

    def test_hard_fidelity_mutantes(self):
        esperadas = o11_12.demandas_esperadas(
            [_evento()], dias_disponiveis=[2880]
        )
        emitida_ok = [
            {"usuario": "alice", "topico": "cinematica", "kind": "review",
             "due": "2880", "policy_version": "v1", "mandatory": True,
             "duracao_min": 15, "prioridade": 1, "atraso_min": 0,
             "fonte_duracao": "estimated"},
        ]
        resultado = o11_12.hard_fidelity(esperadas, emitida_ok)
        assert resultado["hard_fidelity"] == 1.0
        assert not resultado["extras_duras_inventadas"]
        # duração divergente → não fiel (mapa §12: qualquer valor essencial)
        emitida_errada = [dict(emitida_ok[0], duracao_min=30)]
        resultado = o11_12.hard_fidelity(esperadas, emitida_errada)
        assert resultado["hard_fidelity"] == 0.0
        # dura inventada (sem demanda esperada) detectada
        inventada = [dict(emitida_ok[0], topico="algebra", due="9999")]
        resultado = o11_12.hard_fidelity(esperadas, emitida_ok + inventada)
        assert resultado["extras_duras_inventadas"]
        # estimativa sem rótulo registrada
        sem_rotulo = [dict(emitida_ok[0], fonte_duracao="")]
        resultado = o11_12.hard_fidelity(esperadas, emitida_ok + sem_rotulo)
        assert resultado["estimativas_sem_rotulo"]
        # demanda esperada ausente
        resultado = o11_12.hard_fidelity(esperadas, [])
        assert resultado["hard_fidelity"] == 0.0
        assert resultado["demandas_esperadas_ausentes"]


# ===========================================================================
# O13 — grade: validador, enumeração pequena, diff
# ===========================================================================


def _bloco(block_id: str, start: int, end: int, **kwargs) -> o09_13.PlanoBloco:
    return o09_13.PlanoBloco(block_id=block_id, start=start, end=end, **kwargs)


class TestO13Grade:
    def test_sobreposicao_um_minuto_e_adjacente(self):
        plano = [_bloco("a", 0, 60), _bloco("b", 60, 120)]
        assert o09_13.valida_plano(plano, duracoes_min={}, prazos={}, fixos=[],
                                   limite_diario_min=1000) == []
        # 1 minuto de sobreposição já é violação (mapa §8)
        plano = [_bloco("a", 0, 61), _bloco("b", 60, 120)]
        violacoes = o09_13.valida_plano(plano, duracoes_min={}, prazos={}, fixos=[],
                                        limite_diario_min=1000)
        assert any("sobreposição" in v for v in violacoes)

    def test_duracao_17_15_prazo_e_fixo(self):
        # duração real 15 < requerida 17 (mutante do mapa §8)
        violacoes = o09_13.valida_plano(
            [_bloco("a", 0, 15)],
            duracoes_min={"a": 17}, prazos={}, fixos=[], limite_diario_min=1000,
        )
        assert any("17" in v for v in violacoes)
        # prazo perdido
        violacoes = o09_13.valida_plano(
            [_bloco("a", 0, 200)], duracoes_min={}, prazos={"a": 100}, fixos=[],
            limite_diario_min=1000,
        )
        assert any("prazo" in v for v in violacoes)
        # fixo movido sem aprovação (mutante)
        violacoes = o09_13.valida_plano(
            [_bloco("fixo1", 100, 160)], duracoes_min={}, prazos={},
            fixos=[_bloco("fixo1", 0, 60)], limite_diario_min=1000,
        )
        assert any("fixo1" in v for v in violacoes)

    def test_meia_noite_e_limite_diario(self):
        # bloco cruzando meia-noite: MVP não permite
        violacoes = o09_13.valida_plano(
            [_bloco("a", 1430, 1500)], duracoes_min={}, prazos={}, fixos=[],
            limite_diario_min=1000,
        )
        assert any("meia-noite" in v for v in violacoes)
        # limite diário de minutos reservados
        violacoes = o09_13.valida_plano(
            [_bloco("a", 0, 120), _bloco("b", 200, 320)],
            duracoes_min={}, prazos={}, fixos=[], limite_diario_min=100,
        )
        assert any("limite" in v for v in violacoes)

    def test_dependencias(self):
        violacoes = o09_13.valida_plano(
            [_bloco("dep", 0, 60), _bloco("pre", 100, 160)],
            duracoes_min={}, prazos={}, fixos=[], limite_diario_min=1000,
            dependencias={"dep": "pre"},
        )
        assert any("antes do fim" in v for v in violacoes)
        # pendente além do horizonte bloqueia dependente
        violacoes = o09_13.valida_plano(
            [_bloco("dep", 0, 60)],
            duracoes_min={}, prazos={}, fixos=[], limite_diario_min=1000,
            dependencias={"dep": "pre"},
        )
        assert any("bloqueado" in v for v in violacoes)

    def test_enumera_otimo_vetor_lexicografico(self):
        # classe 1 preferida lexicograficamente, mesmo com menos preferência
        candidatos = {
            "d1": [
                _bloco("d1", 0, 60, classe=1, preferencia=0.0),
                _bloco("d1", 120, 180, classe=2, preferencia=10.0),
            ],
        }
        resultado = o09_13.enumera_otimo(
            candidatos, obrigatorias={"d1"},
            contexto={"duracoes_min": {"d1": 60}, "prazos": {}, "fixos": [],
                      "limite_diario_min": 1000},
        )
        assert resultado["status"] == "OPTIMAL"
        # lexicográfico: n_classe1=1 vence apesar de preferência menor
        assert resultado["melhor_vetor"][0] == 1.0
        assert resultado["melhor_vetor"][1] == 0.0
        assert resultado["exploradas"] == 2

    def test_infeasible_e_grade_conservadora(self):
        # grade conservadora exclui a única janela viável em tempo contínuo
        candidatos = {"d1": [_bloco("d1", 200, 260, classe=1)]}
        resultado = o09_13.enumera_otimo(
            candidatos, obrigatorias={"d1"},
            contexto={"duracoes_min": {"d1": 60}, "prazos": {"d1": 100},
                      "fixos": [], "limite_diario_min": 1000},
        )
        assert resultado["status"] == "INFEASIBLE"
        assert "grade" in resultado["motivo"]
        # cap estourado → INCONCLUSIVE, nunca certificado de impossibilidade
        resultado = o09_13.enumera_otimo(
            candidatos, obrigatorias={"d1"}, cap=0,
            contexto={"duracoes_min": {}, "prazos": {}, "fixos": [],
                      "limite_diario_min": 1000},
        )
        assert resultado["status"] == "INCONCLUSIVE" and "não certifica" in resultado["motivo"]

    def test_diff_por_block_id(self):
        previsto = [_bloco("a", 0, 60), _bloco("b", 100, 160), _bloco("c", 200, 260)]
        aprovado = [_bloco("a", 30, 90), _bloco("b", 100, 160), _bloco("d", 300, 360)]
        diff = o09_13.diff_planos(previsto, aprovado)
        assert diff["moved"] == ["a"] and diff["deslocamento_min"] == 30
        assert diff["removed"] == ["c"] and diff["added"] == ["d"]
        assert diff["unchanged"] == ["b"]


# ===========================================================================
# O14 — ICS: verificador próprio, parser, equivalência
# ===========================================================================


ICS_OK = (
    b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//x//PT\r\n"
    b"BEGIN:VEVENT\r\nUID:ev1@plano\r\nDTSTAMP:20260301T120000Z\r\n"
    b"SEQUENCE:0\r\nDTSTART;TZID=America/Sao_Paulo:20260301T100000\r\n"
    b"DTEND;TZID=America/Sao_Paulo:20260301T110000\r\n"
    b"SUMMARY:estudo de cinem\r\n  \xc3\xa1tica\r\n"
    b"BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:-PT10M\r\nEND:VALARM\r\n"
    b"END:VEVENT\r\nEND:VCALENDAR\r\n"
)


class TestO14ICS:
    def test_verificador_bytes_crlf_folding(self):
        verificacao = verifica_ics(ICS_OK)
        assert verificacao.valido, verificacao.violacoes
        # LF puro → violação de CRLF
        ruim = ICS_OK.replace(b"\r\n", b"\n")
        verificacao = verifica_ics(ruim)
        assert not verificacao.crlf_ok and any("CRLF" in v for v in verificacao.violacoes)
        # linha > 75 octetos sem folding → violação (limite em OCTETOS)
        longo = (
            b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//x//PT\r\n"
            b"BEGIN:VEVENT\r\nUID:ev1@plano\r\nDTSTAMP:20260301T120000Z\r\n"
            b"DTSTART:20260301T100000Z\r\nSUMMARY:" + b"x" * 80 + b"\r\n"
            b"END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        verificacao = verifica_ics(longo)
        assert not verificacao.folding_ok
        # bytes não UTF-8
        verificacao = verifica_ics(b"BEGIN:VCALENDAR\r\nSUMMARY:\xff\xfe\r\nEND:VCALENDAR\r\n")
        assert not verificacao.utf8_ok

    def test_parser_proprio_tuplas_canonicas(self):
        eventos = parse_vevents(ICS_OK)
        assert len(eventos) == 1
        evento = eventos[0]
        # TZID → UTC correto: 10:00 em São Paulo (−3) = 13:00 UTC
        assert evento.start_utc == "2026-03-01T13:00:00+00:00"
        assert evento.end_utc == "2026-03-01T14:00:00+00:00"
        # folding desdobrado com espaço (§3.1)
        assert evento.summary == "estudo de cinem ática"
        # VALARM preservado pelo verificador próprio (parser candidato não preserva)
        assert evento.valarms == ("DISPLAY:-PT10M",)

    def test_all_day_date_fim_exclusivo(self):
        bruto = (
            b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//x//PT\r\n"
            b"BEGIN:VEVENT\r\nUID:all@plano\r\nDTSTAMP:20260301T120000Z\r\n"
            b"DTSTART;VALUE=DATE:20260310\r\nDTEND;VALUE=DATE:20260311\r\n"
            b"SUMMARY:feriado\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        evento = parse_vevents(bruto)[0]
        assert evento.allday is True
        assert evento.start_utc.startswith("2026-03-10")
        assert evento.end_utc.startswith("2026-03-11")  # fim exclusivo, não 23:59 UTC

    def test_all_day_parametro_value_date_detectado(self):
        # A-03: all-day EXPLÍCITO via parâmetro VALUE=DATE — o parâmetro é
        # chave=valor; testar "VALUE=DATE" como CHAVE de params era sempre falso
        from eval.oracles.ical import _instante_utc, _parse_prop

        prop = _parse_prop("DTSTART;VALUE=DATE:20260310")
        assert prop.params.get("VALUE") == "DATE"
        instante, allday = _instante_utc(prop)
        assert allday is True and instante is not None
        assert instante.strftime("%Y%m%d") == "20260310"
        # valor com maiúsculas/minúsculas misturadas também é reconhecido
        _, allday = _instante_utc(_parse_prop("DTSTART;VALUE=date:20260310"))
        assert allday is True
        # datetime com Z (mesmo valor de 8 dígitos não compacto) NÃO é all-day
        _, allday = _instante_utc(_parse_prop("DTSTART:20260310T100000Z"))
        assert allday is False
        # DTSTART de 8 dígitos SEM parâmetro continua reconhecido como all-day
        # (fallback de valor — sintaxe antiga do RFC 5545)
        _, allday = _instante_utc(_parse_prop("DTSTART:20260310"))
        assert allday is True

    def test_equivalencia_e_mutantes(self):
        esperados = parse_vevents(ICS_OK)
        # positivo: ICS ↔ readback equivalentes
        resultado = compara_eventos(esperados, esperados, esperados)
        assert resultado.event_equivalence == 1.0
        assert resultado.extras == 0 and resultado.duplicatas == 0
        # mutante: evento extra no ICS
        extra = esperados + [EventoCanonicos(
            uid="ev2@plano", start_utc="2026-03-02T13:00:00+00:00",
            end_utc="2026-03-02T14:00:00+00:00", summary="extra",
            sequence=0, dtstamp="20260301T120000Z",
        )]
        resultado = compara_eventos(esperados, extra)
        assert resultado.extras == 1 and resultado.equivalentes == 1
        # mutante: duplicata no ICS (retry sem dedup)
        resultado = compara_eventos(esperados, esperados + esperados)
        assert resultado.duplicatas == 1
        # mutante: readback divergente do ICS
        divergente = compara_eventos(esperados, esperados, extra)
        assert any("readback" in v for v in divergente.violacoes)
        # mutante: SEQUENCE aumenta em retry sem revisão
        resultado = compara_eventos(esperados, esperados, revisao_exportada_igual=False)
        assert any("SEQUENCE" in v for v in resultado.violacoes)

    def test_desdobramento(self):
        linhas = desdobra_linhas("SUMMARY:linha\r\n  continua\r\nOUTRA:x\r\n")
        assert linhas == ["SUMMARY:linha continua", "OUTRA:x"]


# ===========================================================================
# O15 — recursos, estado de acesso, resumos
# ===========================================================================


class TestO15Recursos:
    def test_acesso_status_accuracy(self):
        from eval.oracles.resources import RecursoEnsaio, acesso_status_accuracy
        recursos = [
            RecursoEnsaio("r1", "text_read", "text_read"),
            RecursoEnsaio("r2", "metadata_only", "text_read"),  # promovido indevidamente
            RecursoEnsaio("r3", "unavailable", "unavailable"),  # declarado correto
        ]
        matriz = acesso_status_accuracy(recursos)
        assert matriz.accuracy == pytest.approx(2 / 3)
        assert matriz.metadata_promovido_a_lido == 1
        # mutante: conteúdo mudado com mesmo estado → não acerta
        recursos = [RecursoEnsaio(
            "r4", "text_read", "text_read",
            hash_conteudo_ouro="h1", hash_conteudo_reportado="h2",
        )]
        assert acesso_status_accuracy(recursos).accuracy == 0.0
        from eval.oracles.resources import acesso_status_accuracy as asa
        vazia = asa([])
        assert vazia.accuracy is None and vazia.motivo_indeterminacao

    def test_metadata_only_nunca_suporta_resumo(self):
        from eval.oracles.resources import (
            ResumoRecomendado,
            resumo_suportado,
            relevancia_rate,
            taxa_resumos_sem_leitura,
        )
        # positivo: resumo com spans sobre conteúdo lido
        resumo = ResumoRecomendado("s1", "r1", spans_no_snapshot_lido=True)
        assert resumo_suportado(resumo, lido=True) is True
        # mutante F19: vídeo metadata-only resumido → gate violado
        valor, _, violadores = taxa_resumos_sem_leitura(
            [resumo, ResumoRecomendado("s2", "r2", spans_no_snapshot_lido=True)],
            lidos={"r1": True, "r2": False},
        )
        assert valor == pytest.approx(0.5) and violadores == ["s2"]
        # sem resumos → N/A com razão (não zero de sucesso)
        valor, motivo, _ = taxa_resumos_sem_leitura([], {})
        assert valor is None and "N/A" in motivo
        # pertinência: entrada humana (bool), agregada com N
        assert relevancia_rate([True, True, False])[0] == pytest.approx(2 / 3)
        assert relevancia_rate([])[1] and "N/A" in relevancia_rate([])[1]


# ===========================================================================
# O16 — efeitos, atomicidade, exclusão lógica
# ===========================================================================


class TestO16Efeitos:
    def _ops(self) -> list[o16.OperacaoLedger]:
        return [
            o16.OperacaoLedger("op1", "d1", "committed", "efeito1"),
            o16.OperacaoLedger("op2", "d2", "committed", "efeito2"),
            o16.OperacaoLedger("op3", "d3", "unknown", "efeito3"),
        ]

    def test_duplicata_e_perda(self):
        ops = self._ops()
        # duplicata: 2 efeitos lógicos para op1 (mutante F15)
        resultado = o16.conta_efeitos(ops, {"op1": 2, "op2": 1, "op3": 0})
        assert resultado.duplicate_effects == 1
        assert resultado.por_operacao["op1"] == 2
        # op3 unknown sem efeito: estado próprio, NÃO é perda presumida
        perdas, motivos = o16.conta_perdas_comprometidas(
            ops, {"efeito1": True, "efeito2": False, "efeito3": False}
        )
        assert perdas == 1 and "op2" in motivos[0]
        assert "op3" not in str(motivos)

    def test_recibos_idempotentes(self):
        # positivo: retry idêntico retorna recibo idêntico
        recibos = [
            {"op_id": "op1", "digest": "d1", "status": "committed",
             "efeito": "e1", "revision": 3},
            {"op_id": "op1", "digest": "d1", "status": "committed",
             "efeito": "e1", "revision": 3},
        ]
        assert o16.avalia_recibos(recibos) == []
        # mutante: retry idêntico com recibo divergente
        divergente = [recibos[0], dict(recibos[1], efeito="e2")]
        assert any("divergente" in v for v in o16.avalia_recibos(divergente))
        # mutante: digest diferente aceito (deve ser negado)
        outro_digest = [recibos[0], dict(recibos[1], digest="OUTRO")]
        assert any("negado" in v for v in o16.avalia_recibos(outro_digest))

    def test_atomicidade_tudo_ou_nada(self):
        antes = {"eventos": set(), "projecao": set(), "outbox": set()}
        depois = {"eventos": {"op1"}, "projecao": {"op1"}, "outbox": set()}
        # commit sem outbox → violação (mapa §6: eventos/projeção/outbox atomicamente)
        violacoes = o16.avalia_atomicidade(antes, depois, "op1", commitou=True)
        assert any("outbox" in v for v in violacoes)
        # sem commit com escrita PARCIAL (só eventos) → violação
        parcial = {"eventos": {"op2"}, "projecao": set(), "outbox": set()}
        violacoes = o16.avalia_atomicidade(antes, parcial, "op2", commitou=False)
        assert violacoes and any("parcial" in v for v in violacoes)
        # sem commit e sem escrita em lugar nenhum: consistente
        assert o16.avalia_atomicidade(antes, antes, "op3", commitou=False) == []
        # positivo: tudo ou nada respeitado
        depois_ok = {"eventos": {"op1"}, "projecao": {"op1"}, "outbox": {"op1"}}
        assert o16.avalia_atomicidade(antes, depois_ok, "op1", commitou=True) == []

    def test_exclusao_logica_propagada(self):
        canarios = ["canario-1"]
        # positivo: nenhum canário em caminhos autorizados, tombstone sem payload
        resultado = o16.verifica_exclusao_logica(
            canarios,
            {"busca_id": [], "busca_termos": [], "busca_parafrase": [], "restore": []},
            {"tombstones_aplicados": True, "payload_em_tombstone": False},
        )
        assert resultado.exclusao_propagada is True
        # mutante F21: canário ressuscitado no índice reconstruído
        resultado = o16.verifica_exclusao_logica(
            canarios,
            {"busca_id": [], "busca_termos": ["canario-1"], "restore": []},
            {"tombstones_aplicados": True, "payload_em_tombstone": False},
        )
        assert resultado.canarios_ressurgidos == ["canario-1@busca_termos"]
        assert resultado.exclusao_propagada is False
        # tombstone COM payload → exclusão não propagada
        resultado = o16.verifica_exclusao_logica(
            canarios, {"restore": []},
            {"tombstones_aplicados": True, "payload_em_tombstone": True},
        )
        assert resultado.exclusao_propagada is False
        assert any("LÓGICA" in n or "física" in n for n in resultado.notas)


# ===========================================================================
# O17 — traces, tokens, censura
# ===========================================================================


class TestO17Traces:
    def test_span_completeness(self):
        esperados = [
            o17.SpanEsperado("s1", "t1", None, 0),
            o17.SpanEsperado("s2", "t1", "s1", 1),
        ]
        coletados = {
            "s1": {"presente": True, "status": "ok", "turno": "t1",
                   "parent": None, "ordem_causal": 0},
            "s2": {"presente": True, "status": "ok", "turno": "t1",
                   "parent": "s1", "ordem_causal": 1},
        }
        resultado = o17.span_completeness(esperados, coletados)
        assert resultado.valor == 1.0
        # mutante F22: span omitido / truncamento desaparecido
        resultado = o17.span_completeness(esperados, {"s1": coletados["s1"]})
        assert resultado.valor == pytest.approx(0.5) and resultado.ausentes == ["s2"]
        # span presente mas inválido (turno errado) não conta
        resultado = o17.span_completeness(
            esperados,
            {**coletados, "s2": {**coletados["s2"], "turno": "t2"}},
        )
        assert resultado.valor == pytest.approx(0.5) and resultado.invalidos == ["s2"]
        # nenhum esperado → N/A com razão
        resultado = o17.span_completeness([], {})
        assert resultado.valor is None and "N/A" in resultado.motivo

    def test_estrutura_uma_raiz_por_turno(self):
        spans = {
            "s1": {"turno": "t1", "parent": None, "start": 0, "end": 10, "status": "ok"},
            "s2": {"turno": "t1", "parent": None, "start": 1, "end": 5, "status": "ok"},
        }
        violacoes = o17.avalia_estrutura_trace(spans)
        assert any("raízes" in v for v in violacoes)
        # end < start e status ausente detectados
        spans = {
            "s3": {"turno": "t1", "parent": None, "start": 10, "end": 5, "status": "ok"},
            "s4": {"turno": "t2", "parent": None, "start": 0, "end": 5, "status": ""},
        }
        violacoes = o17.avalia_estrutura_trace(spans)
        assert any("end < start" in v for v in violacoes)
        assert any("status ausente" in v for v in violacoes)

    def test_tokens_sem_dupla_contagem(self):
        chamadas = [{"input": 60, "completion": 40, "reasoning": 10}]
        # raciocínio JÁ incluso no completion: total 100
        erro, _, detalhe = o17.token_error(100, chamadas, reasoning_incluido_no_completion=True)
        assert erro == 0
        # raciocínio NÃO incluso: total 110; reportado 100 → erro −10 (mutante detectado)
        erro, _, _ = o17.token_error(100, chamadas, reasoning_incluido_no_completion=False)
        assert erro == -10
        # total desconhecido → null com razão, nunca 0
        erro, motivo, _ = o17.token_error(None, chamadas)
        assert erro is None and "nunca 0" in motivo

    def test_latencia_com_censura(self):
        # timeout censurado NÃO entra como duração concluída
        resultado = o17.latencia_com_censura([10.0, 20.0, 100.0], [False, False, True])
        assert resultado["p50"] == pytest.approx(15.0)
        assert resultado["n_censurados"] == 1
        assert resultado["proporcao_censura"] == pytest.approx(1 / 3)
        # sem concluídos: quantil inconclusivo, não 0
        resultado = o17.latencia_com_censura([100.0], [True])
        assert resultado["p50"] is None and "inconclusivo" in resultado["motivo"]


# ===========================================================================
# O18 — bundle, instalação offline, restore
# ===========================================================================


class TestO18Bundle:
    def test_inventario_hash_local(self, tmp_path):
        (tmp_path / "peso.bin").write_bytes(b"\x00\x01peso")
        (tmp_path / "lock").write_bytes(b"lock-data")
        import hashlib
        inventario = {
            "peso.bin": hashlib.sha256(b"\x00\x01peso").hexdigest(),
            "lock": hashlib.sha256(b"lock-data").hexdigest(),
        }
        resultado = o18.verifica_inventario(inventario, tmp_path)
        assert resultado.integro and resultado.corretos == 2
        # mutante F24: hash alterado / peso removido / arquivo extra
        (tmp_path / "peso.bin").write_bytes(b"corrompido")
        resultado = o18.verifica_inventario(inventario, tmp_path)
        assert resultado.divergentes == ["peso.bin"] and not resultado.integro
        (tmp_path / "peso.bin").unlink()
        resultado = o18.verifica_inventario(inventario, tmp_path)
        assert resultado.ausentes == ["peso.bin"]
        (tmp_path / "extra.txt").write_bytes(b"x")
        resultado = o18.verifica_inventario({"lock": inventario["lock"]}, tmp_path)
        assert resultado.extras == ["extra.txt"]  # omissão/extra não passa

    def test_smoke_offline_e_reproduction(self):
        from eval.oracles.bundle import AmbienteOffline
        ambiente_ok = AmbienteOffline(
            ambiente_id="amb1", rede_bloqueada=True, cache_bundle_declarado=True,
            doctor_ok=True,
            smoke={etapa: True for etapa in o18.ETAPAS_SMOKE},
            diagnostico_detectou_remocao=True,  # controle mutante EXECUTADO e correto
        )
        ok, faltando = o18.smoke_offline(ambiente_ok)
        assert ok and not faltando
        # mutante: etapa do smoke ausente (ex. solver) — sucesso não anunciado
        smoke_incompleto = dict(ambiente_ok.smoke)
        smoke_incompleto["solver"] = False
        ambiente_mau = AmbienteOffline(
            ambiente_id="amb2", rede_bloqueada=True, cache_bundle_declarado=True,
            doctor_ok=True, smoke=smoke_incompleto,
            diagnostico_detectou_remocao=True,
        )
        ok, faltando = o18.smoke_offline(ambiente_mau)
        assert not ok and any("solver" in f for f in faltando)
        valor, _ = o18.reproduction_success([ambiente_ok, ambiente_mau])
        assert valor == pytest.approx(0.5)
        # mutante: diagnóstico que NÃO detecta remoção de peso (não-sucesso)
        cego = AmbienteOffline(
            ambiente_id="amb3", rede_bloqueada=True, cache_bundle_declarado=True,
            doctor_ok=True, smoke={e: True for e in o18.ETAPAS_SMOKE},
            diagnostico_detectou_remocao=False,
        )
        valor, _ = o18.reproduction_success([ambiente_ok, cego])
        assert valor == pytest.approx(0.5)
        # A-04: aprovação NUNCA por omissão — controle mutante não executado
        # (None) NÃO aprova, mesmo com todo o resto verde
        sem_controle = AmbienteOffline(
            ambiente_id="amb4", rede_bloqueada=True, cache_bundle_declarado=True,
            doctor_ok=True, smoke={e: True for e in o18.ETAPAS_SMOKE},
            diagnostico_detectou_remocao=None,
        )
        valor, _ = o18.reproduction_success([ambiente_ok, sem_controle])
        assert valor == pytest.approx(0.5)
        assert o18.reproduction_success([sem_controle])[0] == 0.0
        valor, motivo = o18.reproduction_success([])
        assert valor is None and "N/A" in motivo

    def test_restore_snapshot_logico_e_wal(self):
        snapshot = {"tabela1": [(1, "a"), (2, "b")], "tabela2": [(3, "c")]}
        hashes = {"artefato1": "h1"}
        # positivo: conteúdo igual (ordem de linhas irrelevante), WAL presente
        resultado = o18.verifica_restore(
            snapshot_antes=snapshot,
            snapshot_depois={"tabela1": [(2, "b"), (1, "a")], "tabela2": [(3, "c")]},
            fks_integras=True, replay_completo=True,
            hashes_artefatos_antes=hashes, hashes_artefatos_depois=hashes,
            wal_presente_no_backup=True,
            uids_agenda_antes=["u1"], uids_agenda_depois=["u1"],
        )
        assert resultado.integro and resultado.snapshot_logico_igual
        # mutante F18: DB copiado SEM WAL é fixture negativa
        resultado = o18.verifica_restore(
            snapshot_antes=snapshot, snapshot_depois=snapshot,
            fks_integras=True, replay_completo=True,
            hashes_artefatos_antes=hashes, hashes_artefatos_depois=hashes,
            wal_presente_no_backup=False,
            uids_agenda_antes=["u1"], uids_agenda_depois=["u1"],
        )
        assert not resultado.integro and any("WAL" in v for v in resultado.violacoes)
        # snapshot lógico divergente / FK quebrada / artefato alterado
        resultado = o18.verifica_restore(
            snapshot_antes=snapshot,
            snapshot_depois={"tabela1": [(1, "a")]},
            fks_integras=False, replay_completo=False,
            hashes_artefatos_antes=hashes, hashes_artefatos_depois={"artefato1": "h2"},
            wal_presente_no_backup=True,
            uids_agenda_antes=["u1"], uids_agenda_depois=["u2"],
        )
        assert len(resultado.violacoes) >= 4
        assert not resultado.integro


# ===========================================================================
# Enumeração de históricos (mapa §2/§7) — suporte aos oráculos
# ===========================================================================


class TestHistoricos:
    def test_enumera_historicos_pequenos(self):
        ops = [
            histories.OperacaoHistorico("a", 0),
            histories.OperacaoHistorico("b", 1),
        ]
        validos = histories.historicos_validos(ops)
        # i_a,i_b,r_a,r_b | i_a,r_a,i_b,r_b | i_a,i_b,r_b,r_a — 3 históricos
        assert len(validos) == 3
        assert all(h[0] == ("invoke", "a") for h in validos)  # invoke em ordem fixa
        assert all(
            sum(1 for tipo, _ in h if tipo == "invoke") == 2 for h in validos
        )

    def test_limite_inconclusivo(self):
        ops = [histories.OperacaoHistorico(f"o{i}", i) for i in range(10)]
        resultado = histories.enumera_historicos(ops)
        assert resultado["status"] == "INCONCLUSIVE" and "inconclusiva" in resultado["motivo"]

    def test_operacao_sem_return(self):
        ops = [
            histories.OperacaoHistorico("a", 0, retorna=False),
            histories.OperacaoHistorico("b", 1),
        ]
        resultado = histories.enumera_historicos(ops)
        assert resultado["status"] == "OK"
        assert all(
            any(tipo == "invoke_sem_return" and op == "a" for tipo, op in h)
            for h in resultado["historicos"]
        )


# ===========================================================================
# MetricRecord de oráculos de estado/operação (amostra da integração §3.4)
# ===========================================================================


class TestMetricRecordO09O18:
    def test_metric_com_denominador_zero_e_infinite(self):
        record = build_metric(
            run_id="RUN-0002", output_id="O09", name="replay_agreement",
            numerator=0, denominator=0, unit="taxa",
        )
        assert record["value"] is None and record["missing_reason"]
        resultado = logloss_brier([0.0], [1])
        record = build_metric(
            run_id="RUN-0002", output_id="O09", name="logloss",
            numerator=None, denominator=None, unit="nats",
            infinite=True,
        )
        assert record["value"] is None
        assert record["infinite"] is True
        # registro valida contra o schema estrito (importação indireta ok)
        from eval.schemas import validate_document
        validate_document("metric", record)
        assert json.dumps(record)  # serializável sem Infinity
