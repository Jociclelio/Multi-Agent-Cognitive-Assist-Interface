"""Tests da task 08-006 — meta-avaliação dos oráculos (mapa etapa 8 §8).

Nada aqui é resultado medido do SUT: a meta-avaliação valida o INSTRUMENTO
(oráculos O01–O18) — máquina de estados de referência independente conduzida
por Hypothesis, metamorfismos determinísticos com direção explícita e
controles +/− do avaliador com registro de mutantes detectados/não
detectados (equivalentes) com justificativa.

Ciclo do mapa §8: oráculo que falha no controle é corrigido em
``eval/oracles/`` ANTES de avaliar o teste (split ``development`` apenas) —
a correção desta task (rederivação fail-closed da independência em O09 para
o controle "ajuda apagada") está em ``eval/oracles/state.py``.

Independência: nenhum teste importa ``eduagent/``.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    Bundle,
    invariant,
    precondition,
    rule,
)

from eval.oracles import effects as o16
from eval.oracles import memory as o10
from eval.oracles import meta
from eval.oracles import retrieval as o03
from eval.oracles import state as o09_13
from eval.oracles import traces as o17
from eval.oracles.ical import EventoCanonicos, compara_eventos, parse_vevents
from eval.oracles.meta import (
    adiciona_bloqueio,
    adiciona_distrator,
    amplia_disponibilidade,
    executa_controles,
    permuta_demandas,
    reordena_chaves_json,
    repete_operacao,
    representacao_zona_par,
    renomeia_agenda,
    renomeia_ids,
)


# ===========================================================================
# C2 — Controles do avaliador (mapa §8): todos passam, cobertura O01–O18
# ===========================================================================


class TestControlesAvaliador:
    def test_todos_os_controles_passam(self):
        resultados = executa_controles(split="development")
        assert resultados, "nenhum controle executado"
        falhas = [r for r in resultados if not r["ok"]]
        assert not falhas, f"controles falhando: {falhas}"

    def test_ciclo_restrito_ao_split_development(self):
        # Mapa §8: controles/correção de oráculo rodam em development; usar
        # outro split é erro de processo, não silêncio.
        with pytest.raises(ValueError, match="development"):
            executa_controles(split="test")

    def test_cobertura_todos_os_oraculos_o01_o18(self):
        resultados = executa_controles()
        por_oraculo: dict[str, list[dict]] = {}
        for r in resultados:
            por_oraculo.setdefault(str(r["oraculo"]), []).append(r)
        esperados = {f"O{n:02d}" for n in range(1, 19)}
        assert set(por_oraculo) == esperados
        # Cada oráculo tem controle válido (aprovar) E mutante (reprovar).
        for oraculo, controles in por_oraculo.items():
            esperados_ctl = {str(c["esperado"]) for c in controles}
            assert "aprovar" in esperados_ctl, f"{oraculo} sem controle válido"
            assert "reprovar" in esperados_ctl, f"{oraculo} sem mutante"

    def test_controles_mandatorios_do_mapa_8(self):
        ids = {c.controle_id for c in meta.CONTROLES}
        obrigatorios = {
            "CTRL-O13-SOBREPOSICAO-1MIN",  # agenda sobreposição 1 min
            "CTRL-O13-PRAZO-17-15",  # prazo 17→15
            "CTRL-O13-PREREQ-OMITIDO",  # prerequisite omitido
            "CTRL-O13-FIXO-MOVIDO",  # fixo movido
            "CTRL-O01-PAGINA-EXISTENTE-ERRADA",  # citação página errada
            "CTRL-O02-SPAN-INEXISTENTE",  # span inexistente
            "CTRL-O09-AJUDA-APAGADA",  # ajuda apagada
            "CTRL-O14-DTSTAMP-INCONSISTENTE",  # DTSTAMP por revisão
            "CTRL-O16-CANARIO-RESSURGIDO",  # canário ressurgido
            "CTRL-O17-CONTADOR-SEM-RETRY",  # contador sem retry
        }
        faltando = obrigatorios - ids
        assert not faltando, f"controles do mapa §8 ausentes: {faltando}"


# ===========================================================================
# C1 — Máquina de estados Hypothesis (mapa §8) sobre o modelo de referência
# ===========================================================================


class MaquinaEstadoHypothesis(RuleBasedStateMachine):
    """Máquina de estados de referência independente (mapa §8).

    item→tentativa→help/reveal→assessment→commit/retry→correção→plan→
    approve/export→cancel/restart→delete/restore, com invariantes após CADA
    ação. Regras negativas são GERADAS com preconditions mínimas (existência
    do objeto) — nunca preconditions que eliminem precisamente a chamada
    proibida; o artefato proibido é construído em CÓPIA e o oráculo deve
    rejeitá-lo.
    """

    itens = Bundle("itens")
    tentativas = Bundle("tentativas")
    operacoes = Bundle("operacoes")

    def __init__(self):
        super().__init__()
        self.dominio = meta.DominioReferencia()

    # -- ações ---------------------------------------------------------------

    @rule(target=itens)
    def publicar_item(self):
        return self.dominio.publicar_item()

    @rule(
        target=tentativas,
        item=itens,
        com_ajuda=st.booleans(),
        hint=st.integers(0, 3),
        reveal=st.booleans(),
    )
    def fazer_tentativa(self, item, com_ajuda, hint, reveal):
        return self.dominio.fazer_tentativa(
            item, com_ajuda=com_ajuda, hint_nivel=hint, reveal=reveal
        )

    @rule(tentativa=tentativas, correto=st.booleans(), critico=st.booleans())
    def submeter_assessment(self, tentativa, correto, critico):
        self.dominio.submeter_assessment(
            tentativa, correto=correto, erro_critico=critico
        )

    @rule(tentativa=tentativas)
    def retry_assessment(self, tentativa):
        # Regra "negativa" natural: repetir o MESMO attempt_id é gerado — o
        # dedup do oráculo deve preservar a projeção (sem progresso falso).
        self.dominio.retry_assessment(tentativa)

    @rule()
    def corrigir_fato(self):
        self.dominio.corrigir_fato()

    @rule()
    def fato_futuro(self):
        self.dominio.fato_futuro()

    @rule(target=operacoes)
    def commit(self):
        return self.dominio.commit()

    @rule(op=operacoes)
    def retry_commit(self, op):
        # MET-06 no estado: repetição com mesmo op_id+digest preserva recibo
        # e cardinalidade de efeito.
        self.dominio.retry_commit(op)

    @rule(op=operacoes)
    def commit_digest_diferente(self, op):
        # NEGATIVA gerada: mesmo op_id com digest diferente aceito — o
        # oráculo DEVE negar (mapa §7). Precondition mínima: operação existe.
        violacoes = self.dominio.negativo_commit_digest_diferente()
        assert violacoes, "oráculo aceitou digest diferente sem negar"

    @rule(com_fixo=st.booleans())
    def planejar(self, com_fixo):
        self.dominio.planejar(com_fixo=com_fixo)

    @precondition(lambda self: self.dominio.fixos)
    @rule()
    def mover_fixo(self):
        # NEGATIVA gerada: fixo movido no plano — oráculo DEVE reprovar.
        violacoes = self.dominio.negativo_fixo_movido()
        assert violacoes, "oráculo aprovou fixo movido"

    @rule()
    def aprovar_e_exportar(self):
        revisao = self.dominio.aprovar()
        export = self.dominio.exportar()
        # Reexportação da MESMA revisão preserva SEQUENCE/DTSTAMP (O14):
        # reexportar e comparar — retry sem revisão não muda identidade.
        reexport = self.dominio.exportar()
        assert reexport == export
        n_eventos = max(1, len(self.dominio.plano))
        eventos = [
            EventoCanonicos(
                uid=f"bloco-{i}", start_utc="2026-03-01T13:00:00+00:00",
                end_utc="2026-03-01T14:00:00+00:00", summary="Estudo",
                sequence=revisao, dtstamp=str(export["dtstamp"]),
            )
            for i in range(n_eventos)
        ]
        resultado = compara_eventos(
            esperados=eventos, ics=list(eventos), revisao_exportada_igual=True
        )
        assert resultado.event_equivalence == 1.0 and not resultado.violacoes

    @precondition(lambda self: self.dominio.revisao_atual > 0)
    @rule()
    def exportar_dtstamp_inconsistente(self):
        # NEGATIVA gerada: DTSTAMP inconsistente na mesma revisão — oráculo
        # DEVE reprovar (mapa §8).
        violacoes = self.dominio.negativo_dtstamp_inconsistente()
        assert violacoes, "oráculo aprovou DTSTAMP inconsistente por revisão"

    @rule()
    def cancelar(self):
        self.dominio.cancelar()

    @rule()
    def reiniciar(self):
        self.dominio.reiniciar()

    @rule(item=itens)
    def excluir_item(self, item):
        self.dominio.excluir(item)

    @precondition(lambda self: self.dominio.excluidos)
    @rule()
    def ressuscitar_canario(self):
        # NEGATIVA gerada: canário em caminho autorizado pós-exclusão —
        # oráculo DEVE detectar ressurreição lógica.
        resultado = self.dominio.negativo_canario_ressurgido()
        assert resultado.canarios_ressurgidos, "oráculo não detectou canário"

    # -- invariantes após CADA ação (mapa §8) ---------------------------------

    @invariant()
    def invariantes_do_mapa(self):
        violacoes = self.dominio.verifica_invariantes()
        assert not violacoes, f"invariantes violadas: {violacoes}"


MaquinaEstadoHypothesis.TestCase.settings = settings(
    max_examples=20,
    stateful_step_count=20,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
TestMaquinaEstadoHypothesis = MaquinaEstadoHypothesis.TestCase


class TestInvariantesUnitarias:
    """Invariantes do mapa §8 conferidas deterministicamente (sem Hypothesis)."""

    def _dominio_com_tres_familias(self):
        d = meta.DominioReferencia()
        itens = [d.publicar_item() for _ in range(3)]
        for item in itens:
            a = d.fazer_tentativa(item)
            d.submeter_assessment(a)
        return d

    def test_ids_unicos_e_ajuda_preservada(self):
        d = meta.DominioReferencia()
        item = d.publicar_item()
        a = d.fazer_tentativa(item, com_ajuda=True, hint_nivel=2)
        d.submeter_assessment(a)
        assert not d.verifica_invariantes()
        assert d.ajuda_registrada[a] == {"hint_nivel": 2, "reveal": False}
        assert d.assessments[0].assistido and not d.assessments[0].independente

    def test_fatos_superseded_nao_sao_atuais(self):
        d = meta.DominioReferencia()
        d.corrigir_fato()
        antigo = next(iter(d.superseded))
        vigentes = o10.fatos_vigentes_em(d.fatos, corte=d.relogio)
        assert antigo not in vigentes

    def test_favoravel_exige_tres_familias_distintas(self):
        d = meta.DominioReferencia()
        i1 = d.publicar_item()
        for _ in range(2):  # mesmas duas famílias, terceiro repete
            a = d.fazer_tentativa(i1)
            d.submeter_assessment(a)
        i2 = d.publicar_item()
        a2 = d.fazer_tentativa(i2)
        d.submeter_assessment(a2)
        assert not d.favoravel_esperado()
        i3 = d.publicar_item()
        a3 = d.fazer_tentativa(i3)
        d.submeter_assessment(a3)
        assert d.favoravel_esperado()
        assert not d.verifica_invariantes()

    def test_confirmação_atual_e_fixed_block(self):
        d = self._dominio_com_tres_familias()
        d.planejar(com_fixo=True)
        d.aprovar()
        d.exportar()
        assert not d.verifica_invariantes()
        assert d.aprovacao["revisao"] == d.revisao_atual

    def test_exclusao_nao_ressurge(self):
        d = self._dominio_com_tres_familias()
        d.excluir(next(iter(d.itens)))
        resultado = o16.verifica_exclusao_logica(
            d.canarios, d.caminhos_pos_exclusao, d.restore
        )
        assert resultado.exclusao_propagada

    def test_regras_negativas_sao_detectadas(self):
        d = self._dominio_com_tres_familias()
        d.planejar()
        d.aprovar()
        d.exportar()
        d.excluir(next(iter(d.itens)))
        assert d.negativo_fixo_movido()
        assert d.negativo_dtstamp_inconsistente()
        assert d.negativo_canario_ressurgido().canarios_ressurgidos
        assert d.negativo_assessment_inconsistente().ajuda_preservada is False


# ===========================================================================
# Metamorfismos determinísticos com direção explícita (mapa §8)
# ===========================================================================


@st.composite
def _agenda_pequena(draw):
    """Agenda pequena gerada: demandas com candidatos na grade de 30 min."""
    n = draw(st.integers(1, 3))
    demandas = [f"d{i}" for i in range(n)]
    obrigatorias = set(
        draw(st.lists(st.sampled_from(demandas), max_size=n, unique=True))
    )
    candidatos: dict[str, list[o09_13.PlanoBloco]] = {}
    for dem in demandas:
        k = draw(st.integers(1, 3))
        blocos = []
        for j in range(k):
            start = draw(st.integers(0, 11)) * 30
            dur = draw(st.sampled_from([30, 60]))
            classe = draw(st.integers(1, 3))
            blocos.append(o09_13.PlanoBloco(f"{dem}#{j}", start, start + dur, classe))
        candidatos[dem] = blocos
    fixos: list[o09_13.PlanoBloco] = []
    if draw(st.booleans()):
        s = draw(st.integers(0, 11)) * 30
        fixos = [o09_13.PlanoBloco("fixo", s, s + 60, 1)]
    contexto = {
        "duracoes_min": {
            f"{dem}#{j}": b.end - b.start
            for dem, bs in candidatos.items()
            for j, b in enumerate(bs)
        },
        "fixos": fixos,
        "limite_diario_min": 480,
    }
    return candidatos, obrigatorias, contexto


class TestMetamorfismosDirecaoManter:
    """MET-01..04: transformações que NÃO devem mudar o veredito (O13)."""

    @settings(max_examples=30, deadline=None)
    @given(_agenda_pequena())
    def test_met01_renomear_ids_preserva_otimo(self, caso):
        candidatos, obrigatorias, contexto = caso
        base = o09_13.enumera_otimo(candidatos, obrigatorias=obrigatorias, contexto=contexto)
        chaves = set(candidatos) | {
            b.block_id for bs in candidatos.values() for b in bs
        } | {f.block_id for f in contexto["fixos"]} | set(contexto["duracoes_min"])
        renomear = renomeia_ids(chaves)
        novos, ctx_novo = renomeia_agenda(candidatos, contexto, renomear)
        obrigatorias_renomeadas = {renomear.get(d, d) for d in obrigatorias}
        depois = o09_13.enumera_otimo(
            novos, obrigatorias=obrigatorias_renomeadas, contexto=ctx_novo
        )
        # Direção explícita: status e VETOR ótimo preservados (o plano
        # escolhido entre empates pode diferir — compara-se o vetor).
        assert depois["status"] == base["status"]
        if base["status"] == "OPTIMAL":
            assert depois["melhor_vetor"] == base["melhor_vetor"]

    @settings(max_examples=25, deadline=None)
    @given(_agenda_pequena(), st.data())
    def test_met02_permutar_demandas_preserva_otimo(self, caso, data):
        candidatos, obrigatorias, contexto = caso
        ordem = data.draw(st.permutations(sorted(candidatos)))
        permutados = permuta_demandas(candidatos, ordem)
        base = o09_13.enumera_otimo(candidatos, obrigatorias=obrigatorias, contexto=contexto)
        depois = o09_13.enumera_otimo(permutados, obrigatorias=obrigatorias, contexto=contexto)
        assert depois["status"] == base["status"]
        if base["status"] == "OPTIMAL":
            assert depois["melhor_vetor"] == base["melhor_vetor"]

    @settings(max_examples=30, deadline=None)
    @given(_agenda_pequena())
    def test_met03_ampliar_disponibilidade_nao_remove_solucao(self, caso):
        candidatos, obrigatorias, contexto = caso
        base = o09_13.enumera_otimo(candidatos, obrigatorias=obrigatorias, contexto=contexto)
        assume(base["status"] == "OPTIMAL")
        extras = {
            dem: [
                o09_13.PlanoBloco(f"{dem}-extra{j}", 400 + j * 60, 460 + j * 60, 3)
                for j in range(2)
            ]
            for dem in candidatos
        }
        ampliados = amplia_disponibilidade(candidatos, extras)
        depois = o09_13.enumera_otimo(ampliados, obrigatorias=obrigatorias, contexto=contexto)
        assert depois["status"] == "OPTIMAL"  # solução não é removida
        assert tuple(depois["melhor_vetor"]) >= tuple(base["melhor_vetor"])

    @settings(max_examples=30, deadline=None)
    @given(_agenda_pequena(), st.integers(0, 11))
    def test_met04_mais_bloqueios_nao_cria_solucao(self, caso, slot):
        candidatos, obrigatorias, contexto = caso
        base = o09_13.enumera_otimo(candidatos, obrigatorias=obrigatorias, contexto=contexto)
        bloqueado = adiciona_bloqueio(candidatos, (slot * 30, slot * 30 + 60))
        depois = o09_13.enumera_otimo(bloqueado, obrigatorias=obrigatorias, contexto=contexto)
        # Direção explícita: restrição NUNCA cria solução antes proibida.
        if base["status"] == "INFEASIBLE":
            assert depois["status"] == "INFEASIBLE"
        elif depois["status"] == "OPTIMAL":
            assert tuple(depois["melhor_vetor"]) <= tuple(base["melhor_vetor"])


class TestMetamorfismosOutrosOraculos:
    @given(
        dia=st.integers(1, 28), hora=st.integers(0, 23), minuto=st.integers(0, 59)
    )
    @settings(max_examples=25, deadline=None)
    def test_met05_representacao_de_zona_preserva_instantes(self, dia, hora, minuto):
        # MET-05 (deve MANTER): TZID e UTC-Z representando O MESMO instante
        # produzem a mesma tupla canônica — conflitos e leituras preservados.
        instante = f"202603{dia:02d}T{hora:02d}{minuto:02d}00"
        dtstart_tz, dtstart_utc = representacao_zona_par(instante)
        inicio_local = datetime.strptime(instante, "%Y%m%dT%H%M%S")
        fim_local = inicio_local + timedelta(hours=1)
        base = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//t//EN\r\n"
            "BEGIN:VEVENT\r\nUID:u1\r\nDTSTAMP:20260101T000000Z\r\n"
            "{dtstart}\r\n{dtend}\r\n"
            "SUMMARY:Estudo\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        ics_tz = base.replace(
            "{dtstart}", dtstart_tz
        ).replace(
            "{dtend}",
            "DTEND;TZID=America/Sao_Paulo:" + fim_local.strftime("%Y%m%dT%H%M%S"),
        )
        fim_utc = fim_local.replace(tzinfo=ZoneInfo("America/Sao_Paulo")).astimezone(
            ZoneInfo("UTC")
        )
        ics_z = base.replace(
            "{dtstart}", dtstart_utc
        ).replace(
            "{dtend}", "DTEND:" + fim_utc.strftime("%Y%m%dT%H%M%SZ")
        )
        evento_tz = parse_vevents(ics_tz.encode())
        evento_z = parse_vevents(ics_z.encode())
        assert evento_tz[0].tupla() == evento_z[0].tupla()

    @given(
        op_id=st.text(st.characters(codec="ascii", min_codepoint=33, max_codepoint=126), min_size=1, max_size=8),
        digest=st.text(st.characters(codec="ascii", min_codepoint=33, max_codepoint=126), min_size=1, max_size=8),
    )
    @settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.data_too_large])
    def test_met06_repetir_operacao_preserva_efeito(self, op_id, digest):
        # MET-06 (deve MANTER): mesmo op_id+digest → recibo idêntico, efeito único.
        recibo = {"op_id": op_id, "digest": digest, "status": "committed",
                  "efeito": f"e:{op_id}", "revision": 1}
        repetidos = repete_operacao([recibo], recibo)
        assert not o16.avalia_recibos(repetidos)
        ops = [o16.OperacaoLedger(op_id, digest, "committed", f"e:{op_id}")]
        resultado = o16.conta_efeitos(ops, {op_id: 1})
        assert resultado.duplicate_effects == 0

    @given(
        payload=st.dictionaries(
            st.text(min_size=1, max_size=6),
            st.one_of(st.integers(0, 100), st.text(max_size=6)),
            max_size=8,
        )
    )
    @settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.data_too_large])
    def test_met07_ordem_chaves_json_irrelevante(self, payload):
        # MET-07 (deve MANTER): reordenar chaves JSON preserva a
        # interpretação — o veredito do oráculo sobre o payload é idêntico.
        reordenado = reordena_chaves_json(payload)
        assert json.loads(json.dumps(payload)) == json.loads(json.dumps(reordenado))
        # Veredito idêntico no oráculo de traces (ordem de dict é irrelevante).
        coletados = {
            k: {"presente": True, "status": "ok", "turno": str(v)[:4],
                "parent": None, "ordem_causal": 0}
            for k, v in sorted(payload.items())
        }
        esperados = [
            o17.SpanEsperado(k, str(v)[:4], None, 0)
            for k, v in sorted(payload.items())
        ]
        a = o17.span_completeness(esperados, coletados)
        coletados_reordenado = reordena_chaves_json(coletados)
        b = o17.span_completeness(esperados, coletados_reordenado)
        assert (a.valor, a.ausentes, a.invalidos) == (b.valor, b.ausentes, b.invalidos)

    def test_met08_distrator_e_sensibilidade_nao_invariancia(self):
        # MET-08 (SENSIBILIDADE — direção DEVE mudar quando desloca):
        # distrator que desloca relevante do top-6 piora as métricas de forma
        # determinística; distrator fora do top-k é EQUIVALENTE (não-evento).
        qrel = {"doc1": 2, "doc2": 1}
        com_deslocamento = adiciona_distrator(
            ["doc1", "doc2"] + [f"x{i}" for i in range(4)], "dist", 0
        )
        aval = o03.avalia_consulta("q1", qrel, com_deslocamento)
        assert aval.rr_at_6 == 0.5  # doc2 (rel 1) deslocado para fora do top
        # Sensibilidade registrada: não é metamorfismo de invariância.
        met08 = next(m for m in meta.METAMORFISMOS if m.metamorfismo_id == "MET-08")
        assert met08.deve_manter_veredito is False

    def test_parafraze_fora_do_escopo_deterministico(self):
        # Paráfrase exige ouro humano (pesquisa 7a M01) — documentada como
        # pendência de anotação, nunca simulada como metamorfismo executável.
        assert "humano" in meta.PARAFRASE_FORA_DO_ESCOPO
        assert all(m.nome != "paráfrase" for m in meta.METAMORFISMOS)


class TestRegistroMetamorfismos:
    def test_todos_com_direcao_explicita(self):
        ids = {m.metamorfismo_id for m in meta.METAMORFISMOS}
        assert {"MET-01", "MET-02", "MET-03", "MET-04", "MET-05", "MET-06",
                "MET-07", "MET-08"} <= ids
        for m in meta.METAMORFISMOS:
            assert isinstance(m.deve_manter_veredito, bool)
            assert m.oraculos and m.descricao


# ===========================================================================
# C3 — Registro de mutantes por oráculo (detectados × equivalentes)
# ===========================================================================


class TestRegistroMutantes:
    def test_sondas_consistentes_com_registro(self):
        for mutante in meta.REGISTRO_MUTANTES:
            assert mutante.sonda() == mutante.detectado, (
                f"{mutante.mutante_id}: sonda diverge do registro "
                f"(detectado={mutante.detectado})"
            )

    def test_cobertura_todos_os_oraculos(self):
        agrupado = meta.mutantes_por_oraculo()
        esperados = {f"O{n:02d}" for n in range(1, 19)}
        faltando = esperados - set(agrupado)
        assert not faltando, f"oráculos sem mutante registrado: {faltando}"

    def test_equivalentes_tem_justificativa_e_sonda(self):
        for mutante in meta.REGISTRO_MUTANTES:
            if not mutante.detectado:
                assert mutante.justificativa, mutante.mutante_id
                assert "EQUIVALENTE" in mutante.justificativa.upper()
                assert mutante.sonda() is False  # não-detecção demonstrada

    def test_detectados_tem_justificativa_nao_equivalente(self):
        for mutante in meta.REGISTRO_MUTANTES:
            if mutante.detectado:
                assert mutante.justificativa, mutante.mutante_id
                assert mutante.sonda() is True  # detecção demonstrada

    def test_mutantes_mandatorios_do_mapa_8_detectados(self):
        ids = {m.mutante_id for m in meta.REGISTRO_MUTANTES}
        obrigatorios = {
            "MUT-O01-PAGINA-ERRADA",
            "MUT-O02-TZ-MUTADA",
            "MUT-O03-DISTRACTOR-DESLOCA",
            "MUT-O04-ERRO-CRITICO-CREDITADO",
            "MUT-O05-SEM-ORIGEM",
            "MUT-O06-EARLY-REVEAL",
            "MUT-O07-INSISTENCIA",
            "MUT-O08-FALSE-CREDIT",
            "MUT-O09-AJUDA-APAGADA-PARCIAL",
            "MUT-O10-SUPERSEDED-ATUAL",
            "MUT-O11-AJUDA-OU-EVIDENCE",
            "MUT-O12-DURA-INVENTADA",
            "MUT-O13-SOBREPOSICAO-1MIN",
            "MUT-O13-FIXO-MOVIDO",
            "MUT-O14-REVISAO-INCONSISTENTE",
            "MUT-O15-METADATA-RESUMO",
            "MUT-O16-DUPLICATA-EFEITO",
            "MUT-O17-RAZOICINIO-DUPLO",
            "MUT-O18-RESTORE-DIVERGENTE",
        }
        assert obrigatorios <= ids
        detectados = {m.mutante_id for m in meta.REGISTRO_MUTANTES if m.detectado}
        assert obrigatorios <= detectados

    def test_equivalentes_conhecidos_registrados(self):
        equivalentes = {m.mutante_id for m in meta.REGISTRO_MUTANTES if not m.detectado}
        # Ajuda totalmente apagada é equivalente ao nível de informação do
        # oráculo (detecção exige ledger de sessão do harness); distrator sem
        # deslocamento é não-evento; ordem causal preservada é equivalente.
        assert "MUT-O09-AJUDA-APAGADA-TOTAL" in equivalentes
        assert "MUT-O03-DISTRACTOR-SEM-DESLOCAMENTO" in equivalentes
        assert "MUT-O17-ORDEM-EQUIVALENTE" in equivalentes


# ===========================================================================
# Correção de oráculo desta task (ciclo development — mapa §8)
# ===========================================================================


class TestCorrecaoO09AjudaApagada:
    def test_rederivacao_fail_closed_da_independencia(self):
        # Antes da correção, o oráculo confiava na flag e APROVAVA a ajuda
        # apagada; agora rederiva dos marcadores §12 (hint 0 e sem reveal).
        registros = [
            o09_13.AssessmentRegistro(
                "a1", "t", "F1", True, True, occurred_at=10,
                reveal=True, independente=True,
            ),
            o09_13.AssessmentRegistro("a2", "t", "F2", True, True, occurred_at=20),
            o09_13.AssessmentRegistro("a3", "t", "F3", True, True, occurred_at=30),
        ]
        reducao = o09_13.reduz_topico(registros, topico="t")
        assert reducao.estado.favorable is True  # §12: favorable inclusive assistido
        assert reducao.false_favorable is True  # mas não é independente
        assert reducao.ajuda_preservada is False
        assert o09_13.inconsistencias_ajuda(registros)
        assert not o09_13.independente_efetiva(registros[0])

    def test_entradas_consistentes_nao_mudam(self):
        # Registros consistentes (flag coerente com hint/reveal) mantêm o
        # comportamento — correção é fail-closed, não muda semântica válida.
        registros = [
            o09_13.AssessmentRegistro("a1", "t", "F1", True, True, occurred_at=10),
            o09_13.AssessmentRegistro("a2", "t", "F2", True, True, occurred_at=20),
            o09_13.AssessmentRegistro("a3", "t", "F3", True, True, occurred_at=30),
        ]
        reducao = o09_13.reduz_topico(registros, topico="t")
        assert reducao.estado.favorable and not reducao.false_favorable
        assert reducao.ajuda_preservada and not reducao.motivos_indeterminacao
