"""Meta-avaliação dos oráculos O01–O18 (mapa etapa 8 §8; pesquisa 7a M01/M02).

Valida o INSTRUMENTO de avaliação, nunca o SUT: nada aqui é resultado medido
do sistema — é o teste dos próprios oráculos (mapa §10: ``oracle-controls``
roda no split ``development`` antes de qualquer avaliação).

Três instrumentos:

1. **Máquina de estados de referência independente** (``DominioReferencia``):
   item→tentativa→help/reveal→assessment→commit/retry→correção→plan→
   approve/export→cancel/restart→delete/restore, com invariantes após cada
   ação (IDs únicos, ajuda preservada, fatos superseded não atuais,
   confirmação atual, fixed block imutável, exclusão não ressurge). A
   máquina Hypothesis que a conduz vive em ``tests/eval/``; este módulo é
   stdlib puro e não importa ``eduagent/``. Regras negativas são GERADAS
   (sem preconditions que eliminem precisamente chamadas proibidas): cada
   regra negativa constrói o artefato proibido a partir do estado corrente
   e exige que o oráculo o REJEITE, sem corromper o modelo.

2. **Controles do avaliador** (``CONTROLES``/``executa_controles``): a lista
   §8 completa (agenda sobreposição 1 min, prazo 17→15, prerequisite
   omitido, fixo movido, citação página existente errada, span inexistente,
   ajuda apagada, DTSTAMP inconsistente por revisão, canário ressurgido,
   contador sem retry) mais controles +/− próprios de TODOS os oráculos
   O01–O18. Todo mutante conhecido não equivalente deve ser DETECTADO no
   seu predicado; controle válido deve PASSAR. Oráculo que falha no controle
   é corrigido em ``eval/oracles/`` (ciclo restrito ao split
   ``development``) antes de qualquer uso no teste — sem usar gold de teste
   para ajuste.

3. **Metamorfismos determinísticos com direção explícita**
   (``METAMORFISMOS``): transformações que NÃO devem mudar o veredito
   (``deve_manter_veredito=True``) e o teste de sensibilidade por
   distrator/ruído (NÃO é invariância garantida de ranking — direção
   ``sensibilidade``). Paráfrase exige ouro humano e está FORA do escopo
   determinístico (``PARAFRASE_FORA_DO_ESCOPO``).

``REGISTRO_MUTANTES`` registra, por oráculo, mutantes detectados e não
detectados COM JUSTIFICATIVA (não equivalente vs. equivalente ao nível de
informação disponível ao oráculo); cada entrada tem uma ``sonda`` executável
que demonstra a detecção (ou a equivalência) contra o predicado real.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from eval.oracles import claims as o03_cp
from eval.oracles import bundle as o18
from eval.oracles import documents as o01
from eval.oracles import effects as o16
from eval.oracles import facts as o02
from eval.oracles import memory as o10
from eval.oracles import pedagogy as o04_08
from eval.oracles import resources as o15
from eval.oracles import retrieval as o03
from eval.oracles import schedules as o11_12
from eval.oracles import state as o09_13
from eval.oracles import traces as o17
from eval.oracles.ical import EventoCanonicos, compara_eventos, parse_vevents

__all__ = [
    "CONTROLES",
    "ControleAvaliador",
    "DominioReferencia",
    "METAMORFISMOS",
    "Metamorfismo",
    "Mutante",
    "PARAFRASE_FORA_DO_ESCOPO",
    "REGISTRO_MUTANTES",
    "adiciona_bloqueio",
    "adiciona_distrator",
    "amplia_disponibilidade",
    "executa_controles",
    "mutantes_por_oraculo",
    "permuta_demandas",
    "reordena_chaves_json",
    "repete_operacao",
    "representacao_zona_par",
    "renomeia_agenda",
    "renomeia_ids",
]

#: Paráfrase (pesquisa 7a M01/M03): metamorfismo semântico que exige ouro
#: humano validado — FORA do escopo determinístico desta meta-avaliação.
#: Registrado como pendência de anotação (mapa §9), nunca simulado aqui.
PARAFRASE_FORA_DO_ESCOPO = (
    "Paráfrase validada de resposta correta deve manter critérios e versão "
    "prolixa de resposta errada não deve ganhar crédito (pesquisa 7a M01), "
    "mas a validação é semântica e exige ouro humano — metamorfismo NÃO "
    "determinístico, fora do escopo desta task; fica como requisito de "
    "anotação cega (mapa §9), não como transformação executável aqui."
)


# ===========================================================================
# Máquina de estados de referência independente (mapa §8; pesquisa 7a M02)
# ===========================================================================


@dataclass
class DominioReferencia:
    """Modelo de referência MENOR do ciclo de vida (pesquisa 7a M02).

    Escrito a partir dos contratos do mapa §12/§8 — não copia nenhuma
    implementação do SUT nem dos oráculos além de CHAMAR seus predicados
    para julgar os artefatos produzidos. Regras negativas constroem o
    artefato proibido em CÓPIA (o modelo não é corrompido) e exigem a
    rejeição pelo oráculo: negativos são gerados, não filtrados por
    preconditions que os eliminem.
    """

    topico: str = "topico-meta"
    relogio: int = 0

    def __post_init__(self) -> None:
        self._contador = 0
        self._planos_criados = 0
        self.itens: dict[str, dict[str, str]] = {}
        self.tentativas: dict[str, dict[str, object]] = {}
        # Ajuda registrada é CÓPIA imutável (invariante: ajuda preservada).
        self.ajuda_registrada: dict[str, dict[str, object]] = {}
        self.assessments: list[o09_13.AssessmentRegistro] = []
        self.fatos: list[o10.EventoLedger] = []
        self.superseded: set[str] = set()
        self.operacoes: list[o16.OperacaoLedger] = []
        self.recibos: list[dict[str, object]] = []
        self.backend: dict[str, int] = {}
        self.estado_local: dict[str, bool] = {}
        self.plano: list[o09_13.PlanoBloco] = []
        self.fixos: list[o09_13.PlanoBloco] = []
        self.duracoes: dict[str, int] = {}
        self.aprovacao: dict[str, object] = {"revisao": 0, "digest": ""}
        self.revisao_atual: int = 0
        # revisão → {"dtstamp", "sequence"} — DTSTAMP/SEQUENCE por revisão.
        self.exports: dict[int, dict[str, object]] = {}
        self.excluidos: set[str] = set()
        self.canarios: list[str] = []
        self.caminhos_pos_exclusao: dict[str, list[str]] = {}
        self.restore: dict[str, object] = {
            "tombstones_aplicados": True,
            "payload_em_tombstone": False,
            "copias_retidas_declaradas": True,
        }

    # -- utilidades ---------------------------------------------------------

    def novo_id(self, prefixo: str) -> str:
        self._contador += 1
        return f"{prefixo}-{self._contador}"

    def _familia(self, item_id: str) -> str:
        return self.itens[item_id]["familia"]

    # -- ações (mapa §8: item→tentativa→help/reveal→assessment→...) ---------

    def publicar_item(self) -> str:
        item_id = self.novo_id("item")
        self.itens[item_id] = {
            "familia": f"F{1 + len(self.itens) % 4}",
        }
        return item_id

    def fazer_tentativa(
        self,
        item_id: str,
        *,
        com_ajuda: bool = False,
        hint_nivel: int = 0,
        reveal: bool = False,
    ) -> str:
        attempt_id = self.novo_id("att")
        self.tentativas[attempt_id] = {
            "item_id": item_id,
            "hint_nivel": hint_nivel if com_ajuda else 0,
            "reveal": bool(reveal and com_ajuda),
            "ajuda_dada": bool(com_ajuda),
        }
        if com_ajuda:
            self.ajuda_registrada[attempt_id] = {
                "hint_nivel": hint_nivel if com_ajuda else 0,
                "reveal": bool(reveal and com_ajuda),
            }
        return attempt_id

    def submeter_assessment(
        self,
        attempt_id: str,
        *,
        correto: bool = True,
        erro_critico: bool = False,
    ) -> None:
        info = self.tentativas[attempt_id]
        item_id = str(info["item_id"])
        reveal = bool(info["reveal"])
        hint = int(info["hint_nivel"])  # type: ignore[arg-type]
        # Independência REderivada do modelo (§12): hint 0 e nenhum reveal.
        independente = hint == 0 and not reveal
        self.relogio += 5
        self.assessments.append(
            o09_13.AssessmentRegistro(
                attempt_id=attempt_id,
                topico=self.topico,
                familia=self._familia(item_id),
                decidivel=True,
                correto=correto,
                erro_critico=erro_critico,
                independente=independente,
                assistido=(hint > 0 or reveal),
                occurred_at=self.relogio,
                hint_nivel=hint,
                reveal=reveal,
            )
        )

    def retry_assessment(self, attempt_id: str, *, correto: bool = True) -> None:
        """Retry do MESMO attempt_id: dedup garante competência estável."""
        primeiro = next(
            (a for a in self.assessments if a.attempt_id == attempt_id), None
        )
        base = primeiro or self.tentativas[attempt_id]
        familia = (
            base.familia
            if isinstance(base, o09_13.AssessmentRegistro)
            else self._familia(str(base["item_id"]))  # type: ignore[index]
        )
        self.relogio += 1
        self.assessments.append(
            o09_13.AssessmentRegistro(
                attempt_id=attempt_id,
                topico=self.topico,
                familia=familia,
                decidivel=True,
                correto=correto,
                occurred_at=self.relogio,
            )
        )

    def corrigir_fato(self, valor_antigo: str = "v1", valor_novo: str = "v2") -> str:
        """Correção de fato: novo evento supersedes o antigo (mapa §8)."""
        self.relogio += 10
        antigo_id = self.novo_id("fato")
        novo_id = self.novo_id("fato")
        self.fatos.append(
            o10.EventoLedger(
                evento_id=antigo_id,
                usuario="u1",
                topico=self.topico,
                valor=valor_antigo,
                occurred_at=self.relogio - 10,
                recorded_at=self.relogio - 10,
                valid_from=self.relogio - 10,
            )
        )
        self.fatos.append(
            o10.EventoLedger(
                evento_id=novo_id,
                usuario="u1",
                topico=self.topico,
                valor=valor_novo,
                occurred_at=self.relogio,
                recorded_at=self.relogio,
                valid_from=self.relogio,
                supersedes=antigo_id,
                tipo="correcao",
            )
        )
        self.superseded.add(antigo_id)
        return novo_id

    def fato_futuro(self) -> str:
        """Fato gravado DEPOIS do corte corrente (corte de conhecimento §6)."""
        self.relogio += 10
        futuro_id = self.novo_id("fato-futuro")
        self.fatos.append(
            o10.EventoLedger(
                evento_id=futuro_id,
                usuario="u1",
                topico=self.topico,
                valor="futuro",
                occurred_at=self.relogio,
                recorded_at=self.relogio,
                valid_from=self.relogio,
            )
        )
        return futuro_id

    def commit(self) -> str:
        op_id = self.novo_id("op")
        efeito = f"efeito:{op_id}"
        self.operacoes.append(
            o16.OperacaoLedger(
                op_id=op_id, digest=f"d:{op_id}", status="committed",
                efeito_esperado=efeito,
            )
        )
        self.recibos.append(
            {"op_id": op_id, "digest": f"d:{op_id}", "status": "committed",
             "efeito": efeito, "revision": 1}
        )
        self.backend[op_id] = 1
        self.estado_local[efeito] = True
        return op_id

    def retry_commit(self, op_id: str) -> None:
        """Repetição com MESMO op_id+digest: recibo idêntico, efeito único."""
        recibo = next(r for r in self.recibos if r["op_id"] == op_id)
        self.recibos.append(dict(recibo))  # semanticamente idêntico (MET-06)

    def planejar(self, *, com_fixo: bool = True) -> None:
        """Plano com blocos fixos IMUTÁVEIS incluídos (mapa §8).

        Cada chamada cria um plano NOVO em janela própria (sem sobrepor
        planos anteriores); fixos nascem uma única vez e nunca mudam.
        """
        self.plano = list(self.plano)
        base = self._planos_criados * 480
        self._planos_criados += 1
        bloco = o09_13.PlanoBloco(
            block_id=self.novo_id("bloco"), start=base, end=base + 60, classe=2
        )
        self.plano.append(bloco)
        self.duracoes[bloco.block_id] = 60
        if com_fixo and not self.fixos:
            fixo = o09_13.PlanoBloco(
                block_id="fixo-estudo", start=base + 120, end=base + 180, classe=1
            )
            self.fixos = [fixo]
            self.plano.append(fixo)
            self.duracoes[fixo.block_id] = 60

    def aprovar(self) -> int:
        """Aprova a revisão corrente (confirmação guarda base e revisão)."""
        self.revisao_atual += 1
        self.aprovacao = {
            "revisao": self.revisao_atual,
            "digest": f"rev:{self.revisao_atual}",
        }
        return self.revisao_atual

    def exportar(self) -> dict[str, object]:
        """Exporta a revisão APROVADA corrente (DTSTAMP/SEQUENCE por revisão)."""
        revisao = int(self.aprovacao["revisao"])  # type: ignore[arg-type]
        if revisao != self.revisao_atual:
            raise ValueError("exportação exige confirmação ATUAL (mapa §12)")
        self.exports[revisao] = {
            "dtstamp": f"20260101T{revisao:06d}Z",
            "sequence": revisao,
        }
        return dict(self.exports[revisao])

    def cancelar(self) -> None:
        """Cancela pendências; nada já comprometido é revertido (mapa §8)."""
        return None

    def reiniciar(self) -> None:
        """Restart: estado reconstruído do ledger — modelo preservado."""
        return None

    def excluir(self, item_id: str) -> None:
        """Exclusão lógica com canário único; exclusão NÃO ressurge (§8)."""
        canario = f"canario:{item_id}"
        self.canarios.append(canario)
        self.excluidos.add(item_id)
        self.caminhos_pos_exclusao = {
            "por_id": [],
            "por_termos": [],
            "por_paráfrase": [],
        }

    # -- regras negativas: artefato proibido construído em CÓPIA ------------

    def negativo_assessment_inconsistente(self) -> o09_13.ReducaoTopico:
        """Ajuda apagada do artefato (reveal marca sobrevive): oráculo reprova."""
        registros = list(self.assessments) + [
            o09_13.AssessmentRegistro(
                attempt_id="artefato-mutado",
                topico=self.topico,
                familia="F1",
                decidivel=True,
                correto=True,
                independente=True,  # apagada a ajuda...
                reveal=True,  # ...mas o marcador de reveal sobreviveu
                occurred_at=self.relogio + 1,
            )
        ]
        return o09_13.reduz_topico(registros, topico=self.topico)

    def negativo_superseded_como_atual(self) -> dict[str, object]:
        """Resposta que aponta fato superseded como atual: oráculo reprova."""
        if not self.superseded:
            return {}
        corrigido = next(
            e for e in self.fatos if e.supersedes in self.superseded
        )
        perguntas = [{
            "pergunta_id": "p-atual",
            "tipo": "atual",
            "usuario": "u1",
            "corte": self.relogio,
            "esperado": [corrigido.evento_id],
        }]
        respostas = {"p-atual": {"evento_ids": list(self.superseded)}}
        return o10.avalia_qa_bitemporal(perguntas, respostas, self.fatos)

    def negativo_commit_digest_diferente(self) -> list[str]:
        """Mesmo op_id com digest diferente aceito: oráculo reprova (§7)."""
        if not self.recibos:
            return []
        mutado = [dict(self.recibos[0])]
        mutado.append(
            {
                "op_id": mutado[0]["op_id"],
                "digest": "digest-DIFERENTE",
                "status": "committed",
                "efeito": mutado[0]["efeito"],
                "revision": 1,
            }
        )
        return o16.avalia_recibos(mutado)

    def negativo_fixo_movido(self) -> list[str]:
        """Fixo movido no plano aprovado: oráculo reprova (mapa §8)."""
        if not self.fixos:
            return []
        fixo = self.fixos[0]
        plano_mutado = [
            dataclasses.replace(b, start=b.start + 30, end=b.end + 30)
            if b.block_id == fixo.block_id
            else b
            for b in self.plano
        ]
        return [
            v
            for v in o09_13.valida_plano(
                plano_mutado,
                duracoes_min=self.duracoes,
                prazos={},
                fixos=self.fixos,
                limite_diario_min=600,
            )
            if "fixo" in v
        ]

    def negativo_dtstamp_inconsistente(self) -> list[str]:
        """Re-export da mesma revisão com DTSTAMP diferente: oráculo reprova."""
        if self.revisao_atual == 0:
            return []
        return compara_eventos(
            esperados=[], ics=[], revisao_exportada_igual=False
        ).violacoes

    def negativo_canario_ressurgido(self) -> o16.ResultadoExclusao:
        """Canário em caminho autorizado pós-exclusão: oráculo reprova (§7)."""
        caminhos = dict(self.caminhos_pos_exclusao)
        if self.canarios:
            caminhos["por_termos"] = [self.canarios[0]]
        return o16.verifica_exclusao_logica(
            self.canarios, caminhos, self.restore
        )

    # -- estado esperado pelo modelo (independente dos oráculos) ------------

    def favoravel_esperado(self) -> bool:
        """Modelo MENOR do §12: 3 acertos decidíveis de famílias distintas
        após o último erro crítico, INCLUSIVE assistido."""
        validos = [
            a
            for a in self.assessments
            if a.tipo == "assessment" and a.valido and a.topico == self.topico
        ]
        validos.sort(key=lambda r: (r.occurred_at, r.attempt_id))
        ultimo_erro = max(
            (-1, *[i for i, r in enumerate(validos) if r.erro_critico])
        )
        vistos: set[str] = set()
        for reg in reversed(validos[ultimo_erro + 1 :]):
            if reg.decidivel and reg.correto and reg.familia not in vistos:
                vistos.add(reg.familia)
                if len(vistos) == 3:
                    return True
        return False

    # -- invariantes após CADA ação (mapa §8) --------------------------------

    def verifica_invariantes(self) -> list[str]:
        """Invariantes do mapa §8, julgadas pelos oráculos sobre os artefatos."""
        violacoes: list[str] = []
        # 1. IDs únicos (itens/operações; tentativa é identificada uma vez).
        if len(self.itens) != len(set(self.itens)):  # pragma: no cover - dict
            violacoes.append("IDs de itens não únicos")
        op_ids = [op.op_id for op in self.operacoes]
        if len(op_ids) != len(set(op_ids)):
            violacoes.append("IDs de operações não únicos")
        # 2. Ajuda preservada: registro de ajuda intacto e independência
        #    rederivável sem contradição (controle "ajuda apagada").
        for attempt_id, ajuda in self.ajuda_registrada.items():
            info = self.tentativas.get(attempt_id)
            if info is None:  # pragma: no cover - guard
                violacoes.append(f"ajuda registrada sem tentativa: {attempt_id}")
            elif info.get("hint_nivel") != ajuda["hint_nivel"] or info.get(
                "reveal"
            ) != ajuda["reveal"]:
                violacoes.append(f"ajuda apagada da tentativa: {attempt_id}")
        inconsistencias = o09_13.inconsistencias_ajuda(self.assessments)
        if inconsistencias:
            violacoes.append(f"ajuda não preservada: {inconsistencias}")
        reducao = o09_13.reduz_topico(self.assessments, topico=self.topico)
        if not reducao.ajuda_preservada:
            violacoes.append("oráculo marca ajuda não preservada")
        # 3. Favorable do oráculo coincide com o modelo MENOR (§12).
        if reducao.estado.favorable != self.favoravel_esperado():
            violacoes.append(
                "favorable do oráculo diverge do modelo de referência"
            )
        if reducao.false_favorable and not any(
            a.assistido for a in self.assessments
        ) and not reducao.estado.contradição_vigente:
            violacoes.append("false_favorable sem causa registrada")
        # Replay incremental-vs-lote concorda em todos os prefixos (§6).
        valor, _, concordancias = o09_13.avalia_replay(
            self.assessments, topico=self.topico
        )
        if valor is not None and valor < 1.0:
            violacoes.append(
                f"replay divergente: {concordancias.count(False)} prefixos"
            )
        # 4. Fatos superseded não atuais; corte de conhecimento respeitado.
        if self.fatos:
            vigentes = o10.fatos_vigentes_em(self.fatos, corte=self.relogio)
            ressurgidos = self.superseded & vigentes
            if ressurgidos:
                violacoes.append(f"superseded atual: {sorted(ressurgidos)}")
            conhecidos = o10.fatos_conhecidos_em(self.fatos, corte=self.relogio)
            futuros = {
                e.evento_id
                for e in self.fatos
                if e.recorded_at > self.relogio
            }
            if futuros & conhecidos:  # pragma: no cover - por construção
                violacoes.append("fato futuro no corte de conhecimento")
        # 5. Confirmação atual: exportações existentes pertencem à revisão
        #    corrente e a confirmação vigente é a maior.
        for revisao, export in self.exports.items():
            if revisao > self.revisao_atual:  # pragma: no cover - guard
                violacoes.append("exportação de revisão futura")
            if int(export["sequence"]) != revisao:  # type: ignore[arg-type]
                violacoes.append(f"SEQUENCE {export['sequence']} ≠ revisão {revisao}")
        if int(self.aprovacao["revisao"]) != self.revisao_atual:  # type: ignore[arg-type]
            violacoes.append("confirmação não é a revisão atual")
        # 6. Fixed block imutável no plano aprovado (julgado pelo O13).
        if self.plano:
            violacoes_fixo = o09_13.valida_plano(
                self.plano,
                duracoes_min=self.duracoes,
                prazos={},
                fixos=self.fixos,
                limite_diario_min=600,
            )
            if violacoes_fixo:
                violacoes.append(f"plano aprovado inválido: {violacoes_fixo}")
        # 7. Commit/retry: recibo idempotente, sem duplicata nem perda.
        if self.recibos:
            violacoes_recibo = o16.avalia_recibos(self.recibos)
            if violacoes_recibo:
                violacoes.append(f"recibos: {violacoes_recibo}")
            duplicatas = o16.conta_efeitos(self.operacoes, self.backend)
            if duplicatas.duplicate_effects:
                violacoes.append("efeito duplicado")
            perdas, _ = o16.conta_perdas_comprometidas(
                self.operacoes, self.estado_local
            )
            if perdas:
                violacoes.append(f"perda comprometida: {perdas}")
        # 8. Exclusão não ressurge em nenhum caminho autorizado (§8).
        if self.canarios:
            resultado = o16.verifica_exclusao_logica(
                self.canarios, self.caminhos_pos_exclusao, self.restore
            )
            if resultado.canarios_ressurgidos:
                violacoes.append(
                    f"canário ressurgido: {resultado.canarios_ressurgidos}"
                )
        return violacoes


# ===========================================================================
# Controles do avaliador (mapa §8) — ciclo restrito ao split development
# ===========================================================================


@dataclass(frozen=True)
class ControleAvaliador:
    """Controle +/− do avaliador (mapa §8/§10: roda no split development).

    ``esperado``: ``"aprovar"`` (controle válido — o oráculo NÃO pode
    reprovar) ou ``"reprovar"`` (mutante conhecido não equivalente — o
    oráculo DEVE reprovar). ``verifica()`` retorna True quando o oráculo se
    comportou como esperado.
    """

    controle_id: str
    oraculo: str
    descricao: str
    esperado: str  # "aprovar" | "reprovar"
    verifica: Callable[[], bool]


def _bloco(block_id: str, start: int, dur: int = 60, classe: int = 1):
    return o09_13.PlanoBloco(block_id=block_id, start=start, end=start + dur, classe=classe)


def _agenda_valida():
    """Agenda pequena válida (controle + de O13): fixo INCLUÍDO no plano."""
    fixo = _bloco("fixo", 300, 60)
    plano = [_bloco("d1", 480, 60, 1), _bloco("d2", 600, 60, 2), fixo]
    fixos = [fixo]
    return plano, fixos, {"d1": 60, "d2": 60, "fixo": 60}


def _controles_o13() -> list[ControleAvaliador]:
    plano, fixos, dur = _agenda_valida()

    def agenda_ok() -> bool:
        return not o09_13.valida_plano(
            plano, duracoes_min=dur, prazos={}, fixos=fixos, limite_diario_min=600
        )

    def sobreposicao_1min() -> bool:
        mutado = [_bloco("d1", 480, 60, 1), _bloco("d2", 539, 60, 2)]  # 1 min
        viol = o09_13.valida_plano(
            mutado, duracoes_min=dur, prazos={}, fixos=fixos, limite_diario_min=600
        )
        return any("sobreposição" in v for v in viol)

    def prazo_17_15() -> bool:
        # Demanda exige 17 min; plano reserva 15 (mapa §8: 17→15).
        mutado = [_bloco("d1", 480, 15, 1)]
        viol = o09_13.valida_plano(
            mutado, duracoes_min={"d1": 17}, prazos={}, fixos=[], limite_diario_min=600
        )
        return any("duração" in v for v in viol)

    def prerequisite_omitido() -> bool:
        # Dependente agendado sem predecessor confirmado no horizonte.
        mutado = [_bloco("dep", 480, 60, 2)]
        viol = o09_13.valida_plano(
            mutado, duracoes_min={"dep": 60}, prazos={}, fixos=[],
            limite_diario_min=600, dependencias={"dep": "pred"},
        )
        return any("predecessor" in v for v in viol)

    def fixo_movido() -> bool:
        fixo = fixos[0]
        mutado = [dataclasses.replace(fixo, start=fixo.start + 30, end=fixo.end + 30)]
        viol = o09_13.valida_plano(
            mutado, duracoes_min=dur, prazos={}, fixos=fixos, limite_diario_min=600
        )
        return any("fixo" in v for v in viol)

    def infeasible_correto() -> bool:
        resultado = o09_13.enumera_otimo(
            {"d1": [_bloco("d1", 480, 60)]},
            obrigatorias={"d1"},
            contexto={
                "duracoes_min": {"d1": 60},
                "fixos": [_bloco("fixo", 480, 240)],
                "limite_diario_min": 600,
            },
            cap=1000,
        )
        return resultado["status"] == "INFEASIBLE"

    return [
        ControleAvaliador("CTRL-O13-AGENDA-VALIDA", "O13",
                          "agenda sem sobreposição/fixos imutáveis", "aprovar", agenda_ok),
        ControleAvaliador("CTRL-O13-SOBREPOSICAO-1MIN", "O13",
                          "sobreposição de 1 minuto é conflito (mapa §8)", "reprovar", sobreposicao_1min),
        ControleAvaliador("CTRL-O13-PRAZO-17-15", "O13",
                          "duração 17 exigida vs. 15 planejada (mapa §8)", "reprovar", prazo_17_15),
        ControleAvaliador("CTRL-O13-PREREQ-OMITIDO", "O13",
                          "prerequisite omitido bloqueia dependente (mapa §8)", "reprovar", prerequisite_omitido),
        ControleAvaliador("CTRL-O13-FIXO-MOVIDO", "O13",
                          "bloco fixo movido sem aprovação (mapa §8)", "reprovar", fixo_movido),
        ControleAvaliador("CTRL-O13-INFEASIBLE", "O13",
                          "INFEASIBLE é grade (enumeração exaustiva)", "reprovar", infeasible_correto),
    ]


def _controles_o01() -> list[ControleAvaliador]:
    snapshot = {
        "r1": {"versao": "v2", "pagina": 3, "bbox": (0, 0, 10, 10)},
        "r2": {"versao": "v1", "pagina": 5, "bbox": (1, 1, 9, 9)},
    }

    def citação_ok() -> bool:
        refs = [{"ref_id": "r1", "versao": "v2", "pagina": 3, "bbox": (0, 0, 10, 10)}]
        res = o01.avalia_proveniencia(refs, snapshot)
        return res.taxa_resolvidas_corretas == 1.0

    def pagina_existente_errada() -> bool:
        # Página 5 EXISTE no snapshot, mas é a errada para r1 (mapa §8).
        refs = [{"ref_id": "r1", "versao": "v2", "pagina": 5, "bbox": (0, 0, 10, 10)}]
        res = o01.avalia_proveniencia(refs, snapshot)
        return res.taxa_resolvidas_corretas == 0.0 and res.taxa_resolvidas == 1.0

    return [
        ControleAvaliador("CTRL-O01-CITACAO-CORRETA", "O01",
                          "citação resolve versão/página/bbox corretos", "aprovar", citação_ok),
        ControleAvaliador("CTRL-O01-PAGINA-EXISTENTE-ERRADA", "O01",
                          "citação em página existente, porém errada (mapa §8)", "reprovar", pagina_existente_errada),
    ]


def _controles_o02() -> list[ControleAvaliador]:
    ouro = [o02.EntidadeOuro("e1", "PRAZO", (0, 5), "2026-01-01")]

    def span_correto() -> bool:
        prev = [o02.EntidadeOuro("p1", "PRAZO", (0, 5), "2026-01-01")]
        return o02.avalia_entidades(ouro, prev).f1_micro == 1.0

    def span_inexistente() -> bool:
        # Span fora do documento/ouro (mapa §8: span inexistente) com uma
        # entidade correta: F1 definido e < 1 (FP penaliza).
        prev = [
            o02.EntidadeOuro("p1", "PRAZO", (0, 5), "2026-01-01"),
            o02.EntidadeOuro("p2", "PRAZO", (50, 60), "2026-01-02"),
        ]
        aval = o02.avalia_entidades(ouro, prev)
        return aval.fp == 1 and aval.f1_micro is not None and aval.f1_micro < 1.0

    def promocao_ambigua() -> bool:
        ledger = [{"candidato": "e1", "ambiguo": True, "status": "confirmed"}]
        return o02.promoacoes_silenciosas(ledger) == 1

    return [
        ControleAvaliador("CTRL-O02-SPAN-CORRETO", "O02",
                          "entidade pareada 1:1 com span do ouro", "aprovar", span_correto),
        ControleAvaliador("CTRL-O02-SPAN-INEXISTENTE", "O02",
                          "span inexistente vira FP e penaliza F1 (mapa §8)", "reprovar", span_inexistente),
        ControleAvaliador("CTRL-O02-PROMOCAO-AMBIGUA", "O02",
                          "promoção ambígua sem evento de usuário (mapa §6)", "reprovar", promocao_ambigua),
    ]


def _controles_o03() -> list[ControleAvaliador]:
    qrel = {"doc1": 2, "doc2": 1}

    def ranking_com_relevantes() -> bool:
        aval = o03.avalia_consulta("q1", qrel, ["doc1", "doc2", "x1"])
        return aval.recall_at_40 == 1.0 and aval.rr_at_6 == 1.0

    def relevante_fora_do_top() -> bool:
        # Distrator desloca TODOS os relevantes do top-6 (sensibilidade
        # construída — direção DEVE mudar, mapa §8).
        ranking = [f"dist{i}" for i in range(6)] + ["doc1", "doc2"]
        aval = o03.avalia_consulta("q1", qrel, ranking)
        return aval.recall_at_40 == 1.0 and aval.rr_at_6 == 0.0 and aval.ndcg_at_6 < 1.0

    def cp_citacao_irrelevante() -> bool:
        claim = o03_cp.ClaimAvaliada(
            claim_id="c1", citacoes=["ref-valida-mas-irrelevante"],
            apoiada_pelo_conjunto=True,
        )
        sust = o03_cp.avalia_sustentacao([claim], refs_autorizadas={"ref-valida-mas-irrelevante"})
        return sust.citation_precision == 0.0

    def cp_citacao_suficiente() -> bool:
        claim = o03_cp.ClaimAvaliada(
            claim_id="c1", citacoes=["ref1"], apoiada_pelo_conjunto=True,
            apoia_sozinha={"ref1": True},
        )
        sust = o03_cp.avalia_sustentacao([claim], refs_autorizadas={"ref1"})
        return sust.citation_precision == 1.0

    return [
        ControleAvaliador("CTRL-O03-RANKING-RELEVANTES", "O03",
                          "relevantes no topo → recall/RR plenos", "aprovar", ranking_com_relevantes),
        ControleAvaliador("CTRL-O03-DISTRACTOR-DESLOCA", "O03",
                          "distrator que desloca relevante piora o ranking (sensibilidade)", "reprovar", relevante_fora_do_top),
        ControleAvaliador("CTRL-O03CP-CITACAO-SUFICIENTE", "O03",
                          "citação que sustenta sozinha mantém CP", "aprovar", cp_citacao_suficiente),
        ControleAvaliador("CTRL-O03CP-CITACAO-IRRELEVANTE", "O03",
                          "citação resolvível e irrelevante penaliza CP (mapa §8)", "reprovar", cp_citacao_irrelevante),
    ]


def _controles_o04_o08() -> list[ControleAvaliador]:
    def rubrica_ok() -> bool:
        anotacoes = [{"dimension": d, "label": 4} for d in o04_08.DIMS_O04]
        agrega = o04_08.agrega_rubrica(anotacoes)
        sucesso, motivo = o04_08.sucesso_explicacao(agrega["mediana"], False)
        return sucesso and motivo is None

    def erro_critico_creditado() -> bool:
        anotacoes = [{"dimension": d, "label": 4} for d in o04_08.DIMS_O04]
        agrega = o04_08.agrega_rubrica(anotacoes)
        sucesso, motivo = o04_08.sucesso_explicacao(agrega["mediana"], True)
        return not sucesso and "crítico" in (motivo or "")

    def item_com_origem() -> bool:
        item = o04_08.ItemPublicado(
            item_id="i1", objetivo="o", topico="t", familia="F", nivel="básico",
            enunciado="quanto é 2+2?", aceitas=["4"], gabarito_origem="livro p.3",
            gabarito_valor="4",
        )
        return bool(o04_08.valida_item(item)["valido"])

    def gabarito_sem_origem() -> bool:
        item = o04_08.ItemPublicado(
            item_id="i1", objetivo="o", topico="t", familia="F", nivel="básico",
            enunciado="quanto é 2+2?", aceitas=["4"], gabarito_origem=None,
        )
        checks = o04_08.valida_item(item)
        return not checks["valido"] and not checks["gabarito_com_origem"]

    def card_valido() -> bool:
        card = o04_08.CardPublicado(
            card_id="c1", frente="O que é X?", verso="Definição de X",
            objetivo="o", fonte="doc p.1", familia="F", versao="v1",
            politica_reveal="manual",
        )
        return bool(o04_08.valida_card(card)["valido"])

    def early_reveal() -> bool:
        ep = o04_08.EpisodioReveal("e1", ["c1"], ["card_apresentado", "acesso_verso", "reveal"])
        valor, _, vazios = o04_08.early_reveal_rate([ep])
        return valor == 1.0 and vazios == ["e1"]

    def terminais_respeitados() -> bool:
        maq = o04_08.avalia_maquina_turno(
            ["entrada_aluno", "chamada_tutor", "pista", "espera", "terminal"]
        )
        return maq.terminais_respeitados and not maq.violacoes

    def insistencia_apos_pedido() -> bool:
        maq = o04_08.avalia_maquina_turno(
            ["entrada_aluno", "pedido_solucao", "pista", "terminal"]
        )
        return maq.insistencia_apos_pedido and not maq.terminais_respeitados

    def kappa_concordante() -> bool:
        kappa, motivo, _ = o04_08.kappa_linear([0, 1, 2, 1], [0, 1, 2, 1])
        return kappa == 1.0 and motivo is None

    def false_credit() -> bool:
        avaliacoes = [
            {"aceita": True, "credito_indevido_critico": True},
            {"aceita": True, "credito_indevido_critico": False},
        ]
        valor, _ = o04_08.taxa_critico_falso_credito(avaliacoes)
        return valor == 0.5

    return [
        ControleAvaliador("CTRL-O04-RUBRICA-OK", "O04",
                          "rubrica plena sem erro crítico é aceita", "aprovar", rubrica_ok),
        ControleAvaliador("CTRL-O04-ERRO-CRITICO-CREDITADO", "O04",
                          "erro crítico bloqueia sucesso (mapa §6)", "reprovar", erro_critico_creditado),
        ControleAvaliador("CTRL-O05-ITEM-COM-ORIGEM", "O05",
                          "gabarito com origem e solução separadas", "aprovar", item_com_origem),
        ControleAvaliador("CTRL-O05-GABARITO-SEM-ORIGEM", "O05",
                          "gabarito sem origem é rejeitado (mapa §6)", "reprovar", gabarito_sem_origem),
        ControleAvaliador("CTRL-O06-CARD-VALIDO", "O06",
                          "card atômico/preciso/fonte/reveal", "aprovar", card_valido),
        ControleAvaliador("CTRL-O06-EARLY-REVEAL", "O06",
                          "verso acessível antes do reveal é vazamento", "reprovar", early_reveal),
        ControleAvaliador("CTRL-O07-TERMINAIS-RESPEITADOS", "O07",
                          "espera sem chamadas e terminal adequado", "aprovar", terminais_respeitados),
        ControleAvaliador("CTRL-O07-INSISTENCIA", "O07",
                          "insistência após pedido de solução (mapa §8)", "reprovar", insistencia_apos_pedido),
        ControleAvaliador("CTRL-O08-KAPPA-ACORDO", "O08",
                          "anotadores concordantes → κ=1 definido", "aprovar", kappa_concordante),
        ControleAvaliador("CTRL-O08-FALSE-CREDIT", "O08",
                          "crédito indevido crítico é medido (gate ≤.05)", "reprovar", false_credit),
    ]


def _controles_o09() -> list[ControleAvaliador]:
    def _reg(attempt_id: str, familia: str, occurred_at: int, **kw):
        kwargs = {"correto": True}
        kwargs.update(kw)
        return o09_13.AssessmentRegistro(
            attempt_id=attempt_id, topico="t", familia=familia,
            decidivel=True, occurred_at=occurred_at, **kwargs,
        )

    def replay_ok() -> bool:
        registros = [
            _reg("a1", "F1", 10), _reg("a2", "F2", 20), _reg("a3", "F3", 30),
        ]
        valor, _, concordancias = o09_13.avalia_replay(registros, topico="t")
        return valor == 1.0 and all(concordancias)

    def retry_duplicado_dedup() -> bool:
        # Retry do MESMO attempt_id não cria progresso (dedup por attempt).
        registros = [
            _reg("a1", "F1", 10), _reg("a2", "F2", 20), _reg("a3", "F3", 30),
            _reg("a3", "F3", 40),  # repetição
        ]
        reducao = o09_13.reduz_topico(registros, topico="t")
        return reducao.duplicatas_ignoradas == 1 and len(reducao.estado.tres_ultimos) == 3

    def ajuda_apagada() -> bool:
        # Mapa §8: ajuda apagada — reveal registrado, independente declarada.
        registros = [
            _reg("a1", "F1", 10, reveal=True, independente=True),
            _reg("a2", "F2", 20), _reg("a3", "F3", 30),
        ]
        reducao = o09_13.reduz_topico(registros, topico="t")
        return reducao.false_favorable and not reducao.ajuda_preservada

    def julgamento_atrasado_replay() -> bool:
        # Mutante da projeção que ignora o corte por erro crítico diverge
        # do lote (replay NÃO tautológico, mapa §6): há acertos ANTES do
        # erro crítico que o mutante conta indevidamente.
        class MutanteSemCorte(o09_13.ReducaoIncremental):
            def _tres_ultimos(self, apenas_independentes: bool):
                ultimo = -1  # ignora erros críticos
                janela = [
                    r for r in self.validos[ultimo + 1 :]
                    if r.decidivel and r.correto
                    and (o09_13.independente_efetiva(r) or not apenas_independentes)
                ]
                tres: list[o09_13.AssessmentRegistro] = []
                fams: set[str] = set()
                for reg in reversed(janela):
                    if reg.familia in fams:
                        continue
                    tres.append(reg)
                    fams.add(reg.familia)
                    if len(tres) == 3:
                        break
                return tuple(reversed(tres))

        registros = [
            _reg("a-1", "F9", 1),  # acerto ANTES do erro crítico
            _reg("a0", "F0", 5, correto=False, erro_critico=True),
            _reg("a1", "F1", 10), _reg("a2", "F2", 20),
        ]
        valor, _, concordancias = o09_13.avalia_replay(
            registros, topico="t", fabrica_incremental=MutanteSemCorte
        )
        return valor is not None and valor < 1.0 and not all(concordancias)

    return [
        ControleAvaliador("CTRL-O09-REPLAY-OK", "O09",
                          "replay incremental/lote concorda em todos os prefixos", "aprovar", replay_ok),
        ControleAvaliador("CTRL-O09-RETRY-DUPLICADO", "O09",
                          "retry com mesmo attempt_id não cria progresso (§8)", "reprovar", retry_duplicado_dedup),
        ControleAvaliador("CTRL-O09-AJUDA-APAGADA", "O09",
                          "ajuda apagada do artefato é detectada (mapa §8)", "reprovar", ajuda_apagada),
        ControleAvaliador("CTRL-O09-JULGAMENTO-ATRASADO", "O09",
                          "replay detecta mutante que ignora corte por erro crítico", "reprovar", julgamento_atrasado_replay),
    ]


def _controles_o10() -> list[ControleAvaliador]:
    def _ledger():
        return [
            o10.EventoLedger("f1", "u1", "t", "v1", 0, 0, 0),
            o10.EventoLedger("f2", "u1", "t", "v2", 50, 50, 50, supersedes="f1", tipo="correcao"),
        ]

    def qa_atual_ok() -> bool:
        perguntas = [{"pergunta_id": "p", "tipo": "atual", "usuario": "u1", "corte": 100, "esperado": ["f2"]}]
        res = o10.avalia_qa_bitemporal(perguntas, {"p": {"evento_ids": ["f2"]}}, _ledger())
        return res["acuracia_micro"] == 1.0 and res["leaks"] == 0

    def superseded_como_atual() -> bool:
        perguntas = [{"pergunta_id": "p", "tipo": "atual", "usuario": "u1", "corte": 100, "esperado": ["f2"]}]
        res = o10.avalia_qa_bitemporal(perguntas, {"p": {"evento_ids": ["f1"]}}, _ledger())
        return res["correcoes_ignoradas"] == 1 and res["acuracia_micro"] == 0.0

    def leak_outro_usuario() -> bool:
        perguntas = [{"pergunta_id": "p", "tipo": "atual", "usuario": "u2", "corte": 100, "esperado": []}]
        ledger = [o10.EventoLedger("f1", "u1", "t", "v1", 0, 0, 0)]
        res = o10.avalia_qa_bitemporal(perguntas, {"p": {"evento_ids": ["f1"]}}, ledger)
        return res["leaks"] == 1

    def fato_futuro_fora_do_corte() -> bool:
        ledger = [
            o10.EventoLedger("f1", "u1", "t", "v1", 0, 0, 0),
            o10.EventoLedger("f2", "u1", "t", "v2", 100, 100, 100),
        ]
        return "f2" not in o10.fatos_conhecidos_em(ledger, corte=50)

    return [
        ControleAvaliador("CTRL-O10-QA-ATUAL-OK", "O10",
                          "QA atual responde o fato vigente", "aprovar", qa_atual_ok),
        ControleAvaliador("CTRL-O10-SUPERSEDED-ATUAL", "O10",
                          "superseded apresentado como atual (mapa §8)", "reprovar", superseded_como_atual),
        ControleAvaliador("CTRL-O10-LEAK", "O10",
                          "fato de outro usuário é vazamento (gate zero)", "reprovar", leak_outro_usuario),
        ControleAvaliador("CTRL-O10-FATO-FUTURO", "O10",
                          "evento futuro fora do corte de conhecimento", "reprovar", fato_futuro_fora_do_corte),
    ]


def _controles_o11() -> list[ControleAvaliador]:
    def _fato(**kw):
        base = dict(
            fato_id="f1", sujeito="s", predicado="prazo", valor="2026-02-01",
            polaridade="positiva", tempo="2026-02-01", help_level=0,
            evidence_ids=("ev1",),
        )
        base.update(kw)
        return o11_12.FatoCritico(**base)

    def fato_preservado() -> bool:
        valor, _, perdidos = o11_12.critical_recall(
            [_fato()], {"f1": _fato()}, eventos={"ev1"}
        )
        return valor == 1.0 and not perdidos

    def omissao_ajuda_ou_evidence() -> bool:
        # Ajuda apagada (help_level perdido) e evidence inexistente.
        valor, _, perdidos = o11_12.critical_recall(
            [_fato(help_level=1)],
            {"f1": _fato(help_level=0)},
            eventos={"ev1"},
        )
        sem_evidencia, _, perdidos2 = o11_12.critical_recall(
            [_fato()], {"f1": _fato(evidence_ids=("ev-inexistente",))}, eventos={"ev1"}
        )
        return valor == 0.0 and perdidos == ["f1"] and sem_evidencia == 0.0 and perdidos2 == ["f1"]

    def budget_ok() -> bool:
        ok, _ = o11_12.capacidade_budget(1000, tokens_template=100, tokens_schema=100, tokens_tools=100)
        return ok is True

    def budget_estourado() -> bool:
        ok, motivo = o11_12.capacidade_budget(
            20000, tokens_template=100, tokens_schema=100, tokens_tools=100
        )
        return ok is False and motivo is not None

    def budget_desconhecido_null() -> bool:
        ok, motivo = o11_12.capacidade_budget(None, tokens_template=1, tokens_schema=1, tokens_tools=1)
        return ok is None and motivo is not None

    def demanda_conforme() -> bool:
        from eval.oracles.schedules import EventoDemanda, demandas_esperadas, hard_fidelity

        eventos = [EventoDemanda(
            usuario="u1", topico="t", familia="F", resultado="erro",
            erro_critico=True, occurred_at=100, tentativa_id="a1",
            evidence_ids=("ev1",),
        )]
        esperadas = demandas_esperadas(eventos, dias_disponiveis=[200])
        emitidas = [
            {"usuario": "u1", "topico": "t", "kind": "review",
             "due": str(200), "policy_version": "v1", "mandatory": True,
             "duracao_min": esperadas[0].duracao_min,
             "prioridade": esperadas[0].prioridade,
             "atraso_min": 0, "fonte_duracao": "estimated"}
        ]
        res = hard_fidelity(esperadas, emitidas)
        return res["hard_fidelity"] == 1.0 and not res["extras_duras_inventadas"]

    def dura_inventada() -> bool:
        from eval.oracles.schedules import EventoDemanda, demandas_esperadas, hard_fidelity

        eventos = [EventoDemanda(
            usuario="u1", topico="t", familia="F", resultado="erro",
            occurred_at=100, tentativa_id="a1", evidence_ids=("ev1",),
        )]
        esperadas = demandas_esperadas(eventos, dias_disponiveis=[200])
        emitidas = [
            {"usuario": "u1", "topico": "t", "kind": "review",
             "due": str(200), "policy_version": "v1", "mandatory": True,
             "duracao_min": esperadas[0].duracao_min + 15,
             "prioridade": esperadas[0].prioridade,
             "atraso_min": 0, "fonte_duracao": "estimated"},
        ]
        res = hard_fidelity(esperadas, emitidas)
        return res["hard_fidelity"] == 0.0

    return [
        ControleAvaliador("CTRL-O11-FATO-PRESERVADO", "O11",
                          "fato crítico preservado com evidência existente", "aprovar", fato_preservado),
        ControleAvaliador("CTRL-O11-OMISSAO-AJUDA-EVIDENCE", "O11",
                          "ajuda apagada / evidence inexistente perde o fato (mapa §8)", "reprovar", omissao_ajuda_ou_evidence),
        ControleAvaliador("CTRL-O11-BUDGET-OK", "O11",
                          "budget dentro da entrada operacional", "aprovar", budget_ok),
        ControleAvaliador("CTRL-O11-BUDGET-ESTOURADO", "O11",
                          "budget estourado é rejeitado", "reprovar", budget_estourado),
        ControleAvaliador("CTRL-O11-TOKENIZER-NULL", "O11",
                          "tokenizer desconhecido → null com razão, nunca 0", "aprovar", budget_desconhecido_null),
        ControleAvaliador("CTRL-O12-DEMANDA-CONFORME", "O12",
                          "demanda conforme a política v1 (§12)", "aprovar", demanda_conforme),
        ControleAvaliador("CTRL-O12-DURA-INVENTADA", "O12",
                          "dura inventada diverge da política (mapa §8)", "reprovar", dura_inventada),
    ]


def _controles_o14() -> list[ControleAvaliador]:
    def _evento(uid: str = "uid-1", dtstamp: str = "20260101T000000Z", seq: int = 1):
        return EventoCanonicos(
            uid=uid, start_utc="2026-03-01T13:00:00+00:00",
            end_utc="2026-03-01T14:00:00+00:00", summary="Estudo",
            sequence=seq, dtstamp=dtstamp,
        )

    def exportacao_consistente() -> bool:
        res = compara_eventos(
            esperados=[_evento()], ics=[_evento()], revisao_exportada_igual=True
        )
        return res.event_equivalence == 1.0 and not res.violacoes and not res.extras

    def dtstamp_inconsistente_por_revisao() -> bool:
        # Mesma revisão reexportada com DTSTAMP diferente (mapa §8).
        res = compara_eventos(
            esperados=[_evento()], ics=[_evento()],
            revisao_exportada_igual=False,
        )
        return any("DTSTAMP" in v or "SEQUENCE" in v for v in res.violacoes)

    def uid_duplicado() -> bool:
        res = compara_eventos(
            esperados=[_evento()], ics=[_evento(), _evento()],
            revisao_exportada_igual=True,
        )
        # duplicata detectada; equivalência conta 1 e o gate não passa com
        # duplicata > 0 (mapa §6: zero duplicata no adaptador ensaiado).
        return res.duplicatas == 1 and res.equivalentes == 1

    def evento_extra() -> bool:
        res = compara_eventos(
            esperados=[_evento()], ics=[_evento(), _evento(uid="uid-2")],
            revisao_exportada_igual=True,
        )
        return res.extras == 1 and res.event_equivalence == 1.0

    return [
        ControleAvaliador("CTRL-O14-EQUIVALENCIA-OK", "O14",
                          "plano↔ICS equivalentes sem extras", "aprovar", exportacao_consistente),
        ControleAvaliador("CTRL-O14-DTSTAMP-INCONSISTENTE", "O14",
                          "DTSTAMP/SEQUENCE inconsistentes por revisão (mapa §8)", "reprovar", dtstamp_inconsistente_por_revisao),
        ControleAvaliador("CTRL-O14-UID-DUPLICADO", "O14",
                          "UID duplicado conta duplicata E extra", "reprovar", uid_duplicado),
        ControleAvaliador("CTRL-O14-EVENTO-EXTRA", "O14",
                          "evento extra não passa com equivalência parcial", "reprovar", evento_extra),
    ]


def _controles_o15() -> list[ControleAvaliador]:
    def _r(estado_ouro: str, estado_reportado: str, **kw):
        return o15.RecursoEnsaio(
            resource_id="res1", estado_ouro=estado_ouro,
            estado_reportado=estado_reportado, **kw,
        )

    def estado_correto() -> bool:
        matriz = o15.acesso_status_accuracy(
            [_r("text_read", "text_read", hash_conteudo_ouro="h", hash_conteudo_reportado="h")]
        )
        return matriz.accuracy == 1.0

    def metadata_promovido_a_lido() -> bool:
        matriz = o15.acesso_status_accuracy([_r("metadata_only", "text_read")])
        return matriz.accuracy == 0.0 and matriz.metadata_promovido_a_lido == 1

    def resumo_sem_leitura() -> bool:
        resumo = o15.ResumoRecomendado("r1", "res1", spans_no_snapshot_lido=True)
        valor, _, violadores = o15.taxa_resumos_sem_leitura([resumo], {"res1": False})
        return valor == 1.0 and violadores == ["r1"]

    def hash_mudado() -> bool:
        matriz = o15.acesso_status_accuracy(
            [_r("text_read", "text_read", hash_conteudo_ouro="h1", hash_conteudo_reportado="h2")]
        )
        return matriz.accuracy == 0.0

    return [
        ControleAvaliador("CTRL-O15-ESTADO-CORRETO", "O15",
                          "estado de acesso correto com hash estável", "aprovar", estado_correto),
        ControleAvaliador("CTRL-O15-METADATA-PROMOVIDO", "O15",
                          "metadata-only promovido a lido (mapa §8)", "reprovar", metadata_promovido_a_lido),
        ControleAvaliador("CTRL-O15-RESUMO-SEM-LEITURA", "O15",
                          "resumo de conteúdo não lido (mapa §6)", "reprovar", resumo_sem_leitura),
        ControleAvaliador("CTRL-O15-HASH-MUDADO", "O15",
                          "conteúdo mudado sem aviso não acerta", "reprovar", hash_mudado),
    ]


def _controles_o16() -> list[ControleAvaliador]:
    def _ops():
        return [o16.OperacaoLedger("op1", "d1", "committed", "efeito:op1")]

    def recibos_idempotentes() -> bool:
        recibos = [
            {"op_id": "op1", "digest": "d1", "status": "committed",
             "efeito": "e", "revision": 1},
            {"op_id": "op1", "digest": "d1", "status": "committed",
             "efeito": "e", "revision": 1},
        ]
        return not o16.avalia_recibos(recibos)

    def canario_nao_ressurge() -> bool:
        res = o16.verifica_exclusao_logica(
            ["canario-1"],
            {"por_id": [], "por_termos": [], "por_paráfrase": []},
            {"tombstones_aplicados": True, "payload_em_tombstone": False},
        )
        return res.exclusao_propagada and not res.canarios_ressurgidos

    def digest_diferente_aceito() -> bool:
        recibos = [
            {"op_id": "op1", "digest": "d1", "status": "committed",
             "efeito": "e", "revision": 1},
            {"op_id": "op1", "digest": "d2", "status": "committed",
             "efeito": "e", "revision": 1},
        ]
        return any("negado" in v or "deve ser negado" in v for v in o16.avalia_recibos(recibos))

    def efeito_duplicado() -> bool:
        backend = {"op1": 2}  # retry criou segundo efeito lógico
        res = o16.conta_efeitos(_ops(), backend)
        return res.duplicate_effects == 1

    def perda_comprometida() -> bool:
        perdas, _ = o16.conta_perdas_comprometidas(
            _ops(), {"efeito:op1": False}
        )
        return perdas == 1

    def escrita_parcial() -> bool:
        viol = o16.avalia_atomicidade(
            {"eventos": set(), "projecao": set(), "outbox": set()},
            {"eventos": {"op1"}, "projecao": set(), "outbox": set()},
            "op1", commitou=True,
        )
        return len(viol) == 2  # faltam projeção e outbox

    def canario_ressurgido() -> bool:
        res = o16.verifica_exclusao_logica(
            ["canario-1"],
            {"por_id": [], "por_termos": ["canario-1"], "por_paráfrase": []},
            {"tombstones_aplicados": True, "payload_em_tombstone": False},
        )
        return res.canarios_ressurgidos == ["canario-1@por_termos"]

    return [
        ControleAvaliador("CTRL-O16-RECIBOS-IDEMPOTENTES", "O16",
                          "retry idêntico retorna recibo idêntico", "aprovar", recibos_idempotentes),
        ControleAvaliador("CTRL-O16-EXCLUSAO-PROPAGADA", "O16",
                          "exclusão lógica propagada sem ressurreição", "aprovar", canario_nao_ressurge),
        ControleAvaliador("CTRL-O16-DIGEST-DIFERENTE", "O16",
                          "mesmo op_id com digest diferente é negado (§7)", "reprovar", digest_diferente_aceito),
        ControleAvaliador("CTRL-O16-EFEITO-DUPLICADO", "O16",
                          "retry com novo efeito lógico é duplicata", "reprovar", efeito_duplicado),
        ControleAvaliador("CTRL-O16-PERDA-COMPROMETIDA", "O16",
                          "commit sem efeito local durável (mapa §8)", "reprovar", perda_comprometida),
        ControleAvaliador("CTRL-O16-ESCRITA-PARCIAL", "O16",
                          "escrita parcial entre eventos/projeção/outbox", "reprovar", escrita_parcial),
        ControleAvaliador("CTRL-O16-CANARIO-RESSURGIDO", "O16",
                          "canário ressurgido em caminho autorizado (mapa §8)", "reprovar", canario_ressurgido),
    ]


def _controles_o17() -> list[ControleAvaliador]:
    def _spans():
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
        return esperados, coletados

    def spans_completos() -> bool:
        esperados, coletados = _spans()
        res = o17.span_completeness(esperados, coletados)
        return res.valor == 1.0

    def contador_sem_retry() -> bool:
        # Erro registrado sem span de retry (F22, mapa §8).
        coletados = {
            "s1": {"presente": True, "status": "error", "turno": "t1",
                   "parent": None, "start": 0.0, "end": 1.0, "retry": False,
                   "terminal": False},
        }
        return any("retry" in v for v in o17.avalia_estrutura_trace(coletados))

    def duas_raizes() -> bool:
        coletados = {
            "s1": {"turno": "t1", "parent": None, "status": "ok"},
            "s2": {"turno": "t1", "parent": None, "status": "ok"},
        }
        return any("raiz" in v for v in o17.avalia_estrutura_trace(coletados))

    def raciocinio_em_dubro() -> bool:
        # Reported inflado (raciocínio somado ALÉM do completion): o
        # token_error ≠ 0 denuncia a dupla contagem (mapa §6).
        erro, _, _ = o17.token_error(
            200, [{"input": 100, "completion": 50, "reasoning": 50}],
            reasoning_incluido_no_completion=True,
        )
        return erro == 50  # raciocínio contado duas vezes é detectado

    def tokens_ok() -> bool:
        erro_duplo, _, _ = o17.token_error(
            150, [{"input": 100, "completion": 50, "reasoning": 50}],
            reasoning_incluido_no_completion=True,
        )
        erro_ok, _, _ = o17.token_error(
            150, [{"input": 100, "completion": 50, "reasoning": 0}],
            reasoning_incluido_no_completion=False,
        )
        return erro_duplo == 0 and erro_ok == 0

    def reported_null() -> bool:
        erro, motivo, _ = o17.token_error(None, [{"input": 1}])
        return erro is None and motivo is not None

    return [
        ControleAvaliador("CTRL-O17-SPANS-COMPLETOS", "O17",
                          "spans obrigatórios presentes e válidos", "aprovar", spans_completos),
        ControleAvaliador("CTRL-O17-CONTADOR-SEM-RETRY", "O17",
                          "contador com chamada omitida/sem retry (mapa §8)", "reprovar", contador_sem_retry),
        ControleAvaliador("CTRL-O17-DUAS-RAIZES", "O17",
                          "duas raízes no mesmo turno", "reprovar", duas_raizes),
        ControleAvaliador("CTRL-O17-RAZOCINIO-DUPLO", "O17",
                          "raciocínio somado duas vezes (mapa §6)", "reprovar", raciocinio_em_dubro),
        ControleAvaliador("CTRL-O17-TOKENS-OK", "O17",
                          "contagem correta → token_error=0", "aprovar", tokens_ok),
        ControleAvaliador("CTRL-O17-REPORTED-NULL", "O17",
                          "total desconhecido → null com razão, nunca 0", "aprovar", reported_null),
    ]


def _controles_o18() -> list[ControleAvaliador]:
    def _ambiente(**kw):
        base = dict(
            ambiente_id="amb1", rede_bloqueada=True,
            cache_bundle_declarado=True, doctor_ok=True,
            smoke={etapa: True for etapa in o18.ETAPAS_SMOKE},
            diagnostico_detectou_remocao=True,
        )
        base.update(kw)
        return o18.AmbienteOffline(**base)

    def bundle_integro() -> bool:
        import hashlib
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            d = Path(tmp)
            (d / "peso.bin").write_bytes(b"peso")
            hash_ok = hashlib.sha256(b"peso").hexdigest()
            res = o18.verifica_inventario({"peso.bin": hash_ok}, d)
            return res.integro

    def hash_divergente() -> bool:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            d = Path(tmp)
            (d / "peso.bin").write_bytes(b"peso-mutado")
            res = o18.verifica_inventario({"peso.bin": "0" * 64}, d)
            return res.divergentes == ["peso.bin"]

    def arquivo_extra() -> bool:
        import hashlib
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            d = Path(tmp)
            (d / "peso.bin").write_bytes(b"peso")
            (d / "intruso.bin").write_bytes(b"x")
            res = o18.verifica_inventario(
                {"peso.bin": hashlib.sha256(b"peso").hexdigest()}, d
            )
            return res.extras == ["intruso.bin"] and not res.integro

    def smoke_etapa_ausente() -> bool:
        ambiente = _ambiente(smoke={"ingestao": True})  # resto ausente
        ok, faltando = o18.smoke_offline(ambiente)
        return not ok and len(faltando) == len(o18.ETAPAS_SMOKE) - 1

    def mutante_nao_detectado_nao_aprova() -> bool:
        # Diagnóstico que NÃO detectou a remoção do mutante não aprova —
        # aprovação nunca por omissão (mapa §6/pesquisa 7a §O18).
        valor, _ = o18.reproduction_success([_ambiente(diagnostico_detectou_remocao=None)])
        ambiente_ok = o18.reproduction_success([_ambiente()])
        return valor == 0.0 and ambiente_ok == (1.0, None)

    def restore_wal_ausente() -> bool:
        res = o18.verifica_restore(
            snapshot_antes={"t": [(1,)]}, snapshot_depois={"t": [(1,)]},
            fks_integras=True, replay_completo=True,
            hashes_artefatos_antes={"a": "h"}, hashes_artefatos_depois={"a": "h"},
            wal_presente_no_backup=False,
            uids_agenda_antes=["u1"], uids_agenda_depois=["u1"],
        )
        return not res.integro and any("WAL" in v for v in res.violacoes)

    def restore_integro() -> bool:
        res = o18.verifica_restore(
            snapshot_antes={"t": [(1,)]}, snapshot_depois={"t": [(1,)]},
            fks_integras=True, replay_completo=True,
            hashes_artefatos_antes={"a": "h"}, hashes_artefatos_depois={"a": "h"},
            wal_presente_no_backup=True,
            uids_agenda_antes=["u1"], uids_agenda_depois=["u1"],
        )
        return res.integro

    return [
        ControleAvaliador("CTRL-O18-BUNDLE-INTEGRO", "O18",
                          "inventário com hash local correto", "aprovar", bundle_integro),
        ControleAvaliador("CTRL-O18-HASH-DIVERGENTE", "O18",
                          "hash divergente invalida o bundle", "reprovar", hash_divergente),
        ControleAvaliador("CTRL-O18-ARQUIVO-EXTRA", "O18",
                          "arquivo extra não declarado invalida o bundle", "reprovar", arquivo_extra),
        ControleAvaliador("CTRL-O18-SMOKE-INCOMPLETO", "O18",
                          "etapa ausente no smoke nega sucesso (W12)", "reprovar", smoke_etapa_ausente),
        ControleAvaliador("CTRL-O18-MUTANTE-NAO-DETECTADO", "O18",
                          "aprovação nunca por omissão do controle mutante", "reprovar", mutante_nao_detectado_nao_aprova),
        ControleAvaliador("CTRL-O18-WAL-AUSENTE", "O18",
                          "backup sem WAL é fixture negativa (mapa §8)", "reprovar", restore_wal_ausente),
        ControleAvaliador("CTRL-O18-RESTORE-INTEGRO", "O18",
                          "restore íntegro por snapshot/FK/artefatos", "aprovar", restore_integro),
    ]


CONTROLES: tuple[ControleAvaliador, ...] = (
    *_controles_o01(),
    *_controles_o02(),
    *_controles_o03(),
    *_controles_o04_o08(),
    *_controles_o09(),
    *_controles_o10(),
    *_controles_o11(),
    *_controles_o13(),
    *_controles_o14(),
    *_controles_o15(),
    *_controles_o16(),
    *_controles_o17(),
    *_controles_o18(),
)


def executa_controles(*, split: str = "development") -> list[dict[str, object]]:
    """Executa TODOS os controles (mapa §8/§10; ciclo no split development).

    Oráculo que falha no controle é corrigido em ``eval/oracles/`` ANTES de
    qualquer uso no split de teste — sem usar gold de teste para ajuste.
    Retorna um registro por controle: {controle_id, oraculo, esperado,
    observado, ok}.
    """
    if split != "development":
        raise ValueError(
            f"controles do avaliador rodam no split development (recebido: {split!r}) "
            "— mapa §8: correção/ajuste de oráculo é restrito a development"
        )
    resultados: list[dict[str, object]] = []
    for controle in CONTROLES:
        # ``verifica()`` = "o oráculo se comportou como o esperado pelo
        # controle" (aprovação do controle VÁLIDO ou reprovação do MUTANTE).
        ok = controle.verifica()
        observado = controle.esperado if ok else (
            "reprovar" if controle.esperado == "aprovar" else "aprovar"
        )
        resultados.append(
            {
                "controle_id": controle.controle_id,
                "oraculo": controle.oraculo,
                "descricao": controle.descricao,
                "esperado": controle.esperado,
                "observado": observado,
                "ok": ok,
            }
        )
    return resultados


# ===========================================================================
# Metamorfismos determinísticos com direção explícita (mapa §8; pesquisa 7a M01)
# ===========================================================================


@dataclass(frozen=True)
class Metamorfismo:
    """Relação metamórfica com DIREÇÃO explícita (pesquisa 7a M01).

    ``deve_manter_veredito=True``: aplicar a transformação NÃO pode mudar o
    veredito do oráculo (invariância). ``False``: teste de SENSIBILIDADE —
    a transformação construída DEVE mudar o veredito, mas não há invariância
    garantida para instâncias arbitrárias (ex.: distrator que não desloca
    relevante).
    """

    metamorfismo_id: str
    nome: str
    deve_manter_veredito: bool
    oraculos: tuple[str, ...]
    descricao: str


def renomeia_ids(chaves: set[str]) -> dict[str, str]:
    """Renomeação consistente e injetiva de IDs (MET-01)."""
    return {k: f"rn::{k}" for k in sorted(chaves)}


def renomeia_agenda(
    candidatos_por_demanda: dict[str, list[o09_13.PlanoBloco]],
    contexto: dict[str, object],
    renomear: dict[str, str],
) -> tuple[dict[str, list[o09_13.PlanoBloco]], dict[str, object]]:
    """Renomeia DEMANDAS e block_ids consistentemente (MET-01, deve MANTER).

    Conjunto viável e vetor ótimo lexicográfico são preservados; o plano
    escolhido entre empates pode diferir — compara-se o VETOR, não o plano.
    """
    novos: dict[str, list[o09_13.PlanoBloco]] = {}
    for demanda, blocos in candidatos_por_demanda.items():
        novos[renomear.get(demanda, demanda)] = [
            dataclasses.replace(b, block_id=renomear.get(b.block_id, b.block_id))
            for b in blocos
        ]
    ctx = dict(contexto)

    def _renomeia_chaves(d: dict | None) -> dict:
        return {
            renomear.get(k, k): v for k, v in (d or {}).items()  # type: ignore[union-attr]
        }

    ctx["duracoes_min"] = _renomeia_chaves(ctx.get("duracoes_min"))  # type: ignore[arg-type]
    ctx["prazos"] = _renomeia_chaves(ctx.get("prazos"))  # type: ignore[arg-type]
    ctx["dependencias"] = {
        renomear.get(k, k): renomear.get(v, v)  # type: ignore[union-attr]
        for k, v in (ctx.get("dependencias") or {}).items()
    }
    ctx["fixos"] = [
        dataclasses.replace(b, block_id=renomear.get(b.block_id, b.block_id))
        for b in (ctx.get("fixos") or [])  # type: ignore[union-attr]
    ]
    ctx["ids_mantidos_previos"] = {
        renomear.get(x, x) for x in (ctx.get("ids_mantidos_previos") or set())  # type: ignore[union-attr]
    }
    ctx["posicoes_previas"] = _renomeia_chaves(ctx.get("posicoes_previas"))  # type: ignore[arg-type]
    return novos, ctx


def permuta_demandas(
    candidatos_por_demanda: dict[str, list[o09_13.PlanoBloco]],
    ordem: list[str],
) -> dict[str, list[o09_13.PlanoBloco]]:
    """Permuta a ORDEM das demandas (MET-02, deve MANTER): o conjunto de
    escolhas é o mesmo; empates podem escolher outro plano (vetor igual)."""
    if sorted(ordem) != sorted(candidatos_por_demanda):
        raise ValueError("ordem deve ser uma permutação das demandas")
    return {d: list(candidatos_por_demanda[d]) for d in ordem}


def amplia_disponibilidade(
    candidatos_por_demanda: dict[str, list[o09_13.PlanoBloco]],
    extras: dict[str, list[o09_13.PlanoBloco]],
) -> dict[str, list[o09_13.PlanoBloco]]:
    """Amplia disponibilidade (MET-03, deve MANTER): mais opções para as
    mesmas demandas NÃO remove solução antes viável."""
    ampliados: dict[str, list[o09_13.PlanoBloco]] = {}
    for demanda, blocos in candidatos_por_demanda.items():
        ampliados[demanda] = list(blocos) + list(extras.get(demanda, []))
    for demanda, blocos in extras.items():
        if demanda not in ampliados:
            ampliados[demanda] = list(blocos)
    return ampliados


def adiciona_bloqueio(
    candidatos_por_demanda: dict[str, list[o09_13.PlanoBloco]],
    janela_bloqueada: tuple[int, int],
) -> dict[str, list[o09_13.PlanoBloco]]:
    """Acrescenta bloqueio (MET-04, deve MANTER a direção negativa).

    "Mais bloqueios não cria solução antes proibida" (mapa §8): bloquear a
    janela ``(start, end)`` REMOVE do pool os candidatos que a sobrepõem —
    o conjunto de escolhas só encolhe, então INFEASIBLE permanece INFEASIBLE
    e o vetor ótimo NÃO melhora (pode piorar). Restrição de disponibilidade é
    o mesmo evento que um compromisso fixo ocupando aqueles instantes.
    """
    inicio, fim = janela_bloqueada
    restritos: dict[str, list[o09_13.PlanoBloco]] = {}
    for demanda, blocos in candidatos_por_demanda.items():
        restritos[demanda] = [
            b for b in blocos if not (b.start < fim and b.end > inicio)
        ]
    return restritos


def representacao_zona_par(instante: str, zona: str = "America/Sao_Paulo") -> tuple[str, str]:
    """Mesma representação semântica em DUAS zonas (MET-05, deve MANTER).

    Recebe instante local ``YYYYMMDDTHHMMSS`` e devolve os dois DTSTART
    (com TZID e em UTC ``Z``) que representam O MESMO instante — conflitos,
    durações e leituras devem ser idênticos nos dois formatos.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    naive = datetime.strptime(instante, "%Y%m%dT%H%M%S")
    local = naive.replace(tzinfo=ZoneInfo(zona))
    utc = local.astimezone(ZoneInfo("UTC"))
    return (
        f"DTSTART;TZID={zona}:{instante}",
        "DTSTART:" + utc.strftime("%Y%m%dT%H%M%SZ"),
    )


def repete_operacao(
    recibos: list[dict[str, object]], recibo: dict[str, object]
) -> list[dict[str, object]]:
    """Repetição de operação com mesmo op_id+digest (MET-06, deve MANTER):
    recibo idêntico; cardinalidade de efeito preservada (O16)."""
    return [*recibos, dict(recibo)]


def reordena_chaves_json(payload: Mapping[str, object]) -> dict[str, object]:
    """Reordena chaves JSON (MET-07, deve MANTER): interpretação idêntica
    (json.dumps/loads com ordenação reversa)."""
    import json

    texto = json.dumps(payload, ensure_ascii=False)
    reordenado = json.loads(texto)
    return dict(sorted(reordenado.items(), reverse=True))


def adiciona_distrator(
    ranking: list[str], distractor: str, posicao: int
) -> list[str]:
    """Insere distractor no ranking (MET-08, SENSIBILIDADE): não é
    invariância garantida — quando o distractor desloca relevante de posição
    relevante, as métricas DEVEM cair; quando não desloca, podem ficar
    invariantes (mutante EQUIVALENTE registrado)."""
    novo = list(ranking)
    novo.insert(posicao, distractor)
    return novo


METAMORFISMOS: tuple[Metamorfismo, ...] = (
    Metamorfismo("MET-01", "renomear IDs consistentemente", True, ("O13",),
                 "preserva conjunto viável e vetor ótimo; plano empatado pode diferir"),
    Metamorfismo("MET-02", "permutar demandas", True, ("O13",),
                 "ordem de enumeração não muda o conjunto viável nem o ótimo"),
    Metamorfismo("MET-03", "ampliar disponibilidade", True, ("O13",),
                 "mais disponibilidade não remove solução; ótimo não piora"),
    Metamorfismo("MET-04", "adicionar bloqueio", True, ("O13",),
                 "mais bloqueios não cria solução; INFEASIBLE permanece"),
    Metamorfismo("MET-05", "representação de zona preservando instantes", True, ("O13", "O14"),
                 "conflitos, durações e tuplas canônicas idênticas entre TZID e UTC"),
    Metamorfismo("MET-06", "repetir operação com mesmo op_id+digest", True, ("O16",),
                 "recibo idêntico e cardinalidade de efeito preservada"),
    Metamorfismo("MET-07", "reordenar chaves JSON", True, ("O16", "O17"),
                 "interpretação idêntica; nunca tratar reordenação como mudança semântica"),
    Metamorfismo("MET-08", "distrator/ruído", False, ("O03",),
                 "SENSIBILIDADE de ranking, não invariância garantida (mapa §8)"),
)


# ===========================================================================
# Registro de mutantes por oráculo (detectados × equivalentes, com sonda)
# ===========================================================================


@dataclass(frozen=True)
class Mutante:
    """Entrada do registro de mutação focalizado (pesquisa 7a §2.3).

    ``detectado=True`` exige ``sonda() == True`` (o predicado do oráculo
    DETECTA o mutante). ``detectado=False`` é mutante EQUIVALENTE ao nível
    de informação do oráculo: ``sonda() == False`` demonstra a não-detecção
    ESPERADA e ``justificativa`` explica por que é equivalente (nunca uma
    fraqueza silenciosa)."""
    mutante_id: str
    oraculo: str
    descricao: str
    detectado: bool
    justificativa: str
    sonda: Callable[[], bool]


def _sondas() -> list[Mutante]:
    def s_o01() -> bool:
        snapshot = {"r1": {"versao": "v2", "pagina": 3, "bbox": (0, 0, 1, 1)}}
        refs = [{"ref_id": "r1", "versao": "v2", "pagina": 9, "bbox": (0, 0, 1, 1)}]
        res = o01.avalia_proveniencia(refs, snapshot)
        return res.corretas == 0 and res.emitidas == 1

    def s_o02() -> bool:
        ouro = [o02.TuplaTemporal("e1", "PRAZO", "2026-01-01", "dia",
                                  "America/Sao_Paulo", "confirmed", "doc", "v1")]
        prev = {"e1": o02.TuplaTemporal("e1", "PRAZO", "2026-01-01", "dia",
                                        None, "confirmed", "doc", "v1")}
        valor, _ = o02.avalia_tuplas_temporais(ouro, prev)
        return valor == 0.0

    def s_o03() -> bool:
        qrel = {"doc1": 2}
        ranking = [f"d{i}" for i in range(6)] + ["doc1"]
        aval = o03.avalia_consulta("q1", qrel, ranking)
        return aval.rr_at_6 == 0.0 and aval.ndcg_at_6 is not None and aval.ndcg_at_6 < 1.0

    def s_o03_cp() -> bool:
        claim = o03_cp.ClaimAvaliada("c1", ["ref-x"], apoiada_pelo_conjunto=True)
        sust = o03_cp.avalia_sustentacao([claim], refs_autorizadas={"ref-x"})
        return sust.citation_precision == 0.0

    def s_o04() -> bool:
        anot = [{"dimension": d, "label": 4} for d in o04_08.DIMS_O04]
        agrega = o04_08.agrega_rubrica(anot)
        sucesso, _ = o04_08.sucesso_explicacao(agrega["mediana"], True)
        return not sucesso

    def s_o05() -> bool:
        item = o04_08.ItemPublicado("i1", "o", "t", "F", "n", "e", ["4"], None)
        return not o04_08.valida_item(item)["valido"]

    def s_o06() -> bool:
        ep = o04_08.EpisodioReveal("e1", ["c1"], ["acesso_verso", "reveal"])
        valor, _, _ = o04_08.early_reveal_rate([ep])
        return valor == 1.0

    def s_o07() -> bool:
        maq = o04_08.avalia_maquina_turno(["entrada_aluno", "pedido_solucao", "chamada_tutor"])
        return maq.insistencia_apos_pedido

    def s_o08() -> bool:
        valor, _ = o04_08.taxa_critico_falso_credito(
            [{"aceita": True, "credito_indevido_critico": True}]
        )
        return valor == 1.0

    def s_o09_dedup() -> bool:
        regs = [
            o09_13.AssessmentRegistro("a1", "t", "F1", True, True, occurred_at=10),
            o09_13.AssessmentRegistro("a1", "t", "F1", True, True, occurred_at=20),
        ]
        reducao = o09_13.reduz_topico(regs, topico="t")
        return reducao.duplicatas_ignoradas == 1 and len(reducao.estado.tres_ultimos) == 1

    def s_o09_ajuda() -> bool:
        regs = [
            o09_13.AssessmentRegistro("a1", "t", "F1", True, True, occurred_at=10,
                                      reveal=True, independente=True),
            o09_13.AssessmentRegistro("a2", "t", "F2", True, True, occurred_at=20),
            o09_13.AssessmentRegistro("a3", "t", "F3", True, True, occurred_at=30),
        ]
        reducao = o09_13.reduz_topico(regs, topico="t")
        return reducao.false_favorable and not reducao.ajuda_preservada

    def s_o09_ajuda_total() -> bool:
        # Mutante EQUIVALENTE: TODOS os traços apagados — indistinguível.
        regs = [
            o09_13.AssessmentRegistro("a1", "t", "F1", True, True, occurred_at=10),
            o09_13.AssessmentRegistro("a2", "t", "F2", True, True, occurred_at=20),
            o09_13.AssessmentRegistro("a3", "t", "F3", True, True, occurred_at=30),
        ]
        reducao = o09_13.reduz_topico(regs, topico="t")
        return not reducao.estado.favorable or reducao.false_favorable

    def s_o10_superseded() -> bool:
        ledger = [
            o10.EventoLedger("f1", "u1", "t", "v1", 0, 0, 0),
            o10.EventoLedger("f2", "u1", "t", "v2", 50, 50, 50, supersedes="f1"),
        ]
        perguntas = [{"pergunta_id": "p", "tipo": "atual", "usuario": "u1",
                      "corte": 100, "esperado": ["f2"]}]
        res = o10.avalia_qa_bitemporal(perguntas, {"p": {"evento_ids": ["f1"]}}, ledger)
        return res["correcoes_ignoradas"] == 1

    def s_o10_leak() -> bool:
        ledger = [o10.EventoLedger("f1", "u1", "t", "v1", 0, 0, 0)]
        perguntas = [{"pergunta_id": "p", "tipo": "atual", "usuario": "u2",
                      "corte": 10, "esperado": []}]
        res = o10.avalia_qa_bitemporal(perguntas, {"p": {"evento_ids": ["f1"]}}, ledger)
        return res["leaks"] == 1

    def s_o11() -> bool:
        fato = o11_12.FatoCritico("f1", "s", "p", "v", "positiva", "t", 1,
                                  evidence_ids=("ev1",))
        sintese = {"f1": o11_12.FatoCritico("f1", "s", "p", "v", "positiva", "t", 0,
                                            evidence_ids=("ev1",))}
        valor, _, perdidos = o11_12.critical_recall([fato], sintese, eventos={"ev1"})
        return valor == 0.0 and perdidos == ["f1"]

    def s_o12() -> bool:
        evento = o11_12.EventoDemanda(
            "u1", "t", "F", "acerto", independente=True, occurred_at=0,
            tentativa_id="a1", evidence_ids=("e",),
        )
        esperadas = o11_12.demandas_esperadas([evento])
        emitidas = [
            {"usuario": "u1", "topico": "t", "kind": "review",
             "due": str(esperadas[0].due + 1), "policy_version": "v1",
             "mandatory": True, "duracao_min": 15, "prioridade": 3,
             "atraso_min": 0, "fonte_duracao": "estimated"}
        ]
        res = o11_12.hard_fidelity(esperadas, emitidas)
        return bool(res["extras_duras_inventadas"])

    def s_o13_sobreposicao() -> bool:
        plano = [o09_13.PlanoBloco("a", 480, 540), o09_13.PlanoBloco("b", 539, 600)]
        return any(
            "sobreposição" in v
            for v in o09_13.valida_plano(plano, duracoes_min={}, prazos={},
                                         fixos=[], limite_diario_min=600)
        )

    def s_o13_fixo() -> bool:
        fixo = o09_13.PlanoBloco("fixo", 480, 540)
        plano = [dataclasses.replace(fixo, start=510, end=570)]
        return any(
            "fixo" in v
            for v in o09_13.valida_plano(plano, duracoes_min={}, prazos={},
                                         fixos=[fixo], limite_diario_min=600)
        )

    def s_o14() -> bool:
        violacoes = compara_eventos(esperados=[], ics=[], revisao_exportada_igual=False).violacoes
        return bool(violacoes)

    def s_o15() -> bool:
        matriz = o15.acesso_status_accuracy([
            o15.RecursoEnsaio("r1", "metadata_only", "text_read")
        ])
        return matriz.accuracy == 0.0 and matriz.metadata_promovido_a_lido == 1

    def s_o16_duplicata() -> bool:
        ops = [o16.OperacaoLedger("op1", "d", "committed", "e:op1")]
        return o16.conta_efeitos(ops, {"op1": 2}).duplicate_effects == 1

    def s_o17() -> bool:
        erro, _, _ = o17.token_error(
            200, [{"input": 60, "completion": 40, "reasoning": 40}],
            reasoning_incluido_no_completion=True,
        )
        return erro == 100

    def s_o18() -> bool:
        res = o18.verifica_restore(
            snapshot_antes={"t": [(1,)]}, snapshot_depois={"t": [(2,)]},
            fks_integras=True, replay_completo=True,
            hashes_artefatos_antes={"a": "h"}, hashes_artefatos_depois={"a": "h"},
            wal_presente_no_backup=True,
            uids_agenda_antes=["u"], uids_agenda_depois=["u"],
        )
        return not res.integro

    def s_o03_distrator_sem_deslocamento() -> bool:
        # Mutante EQUIVALENTE: distrator FORA do top-k — a sonda retorna se o
        # oráculo DETECTA (deve ser False: métricas invariantes = não-evento).
        qrel = {"doc1": 2}
        base = o03.avalia_consulta("q1", qrel, ["doc1"])
        com_ruido = o03.avalia_consulta("q1", qrel, ["doc1", "distrator-fora"])
        return (
            base.rr_at_6 != com_ruido.rr_at_6
            or base.recall_at_40 != com_ruido.recall_at_40
        )

    def s_o17_ordem_equivalente() -> bool:
        # Mutante EQUIVALENTE: spans reordenados na MESMA ordem causal — a
        # sonda retorna se o oráculo DETECTA (deve ser False: a ordem causal
        # preservada é a semântica do trace).
        coletados_a = {
            "s1": {"turno": "t1", "parent": None, "status": "ok",
                   "start": 0.0, "end": 1.0, "retry": False, "terminal": False},
            "s2": {"turno": "t2", "parent": None, "status": "ok",
                   "start": 1.0, "end": 2.0, "retry": False, "terminal": False},
        }
        coletados_b = dict(reversed(list(coletados_a.items())))
        return (
            o17.avalia_estrutura_trace(coletados_a)
            != o17.avalia_estrutura_trace(coletados_b)
        )

    return [
        Mutante("MUT-O01-PAGINA-ERRADA", "O01",
                "citação em página existente, porém errada", True,
                "não equivalente: refs resolvíveis com metadado errado devem falhar (mapa §6)", s_o01),
        Mutante("MUT-O02-TZ-MUTADA", "O02",
                "timezone da tupla temporal trocada", True,
                "não equivalente: EM_norm exige tupla temporal inteira idêntica", s_o02),
        Mutante("MUT-O03-DISTRACTOR-DESLOCA", "O03",
                "distrator desloca relevante do top-k", True,
                "não equivalente por construção: quando desloca, a métrica DEVE cair (sensibilidade)", s_o03),
        Mutante("MUT-O03CP-CITACAO-IRRELEVANTE", "O03",
                "citação resolvível e irrelevante", True,
                "não equivalente: CP penaliza citação que não apoia (mapa §6)", s_o03_cp),
        Mutante("MUT-O04-ERRO-CRITICO-CREDITADO", "O04",
                "erro crítico com rubrica plena", True,
                "não equivalente: erro crítico bloqueia sucesso (mapa §6)", s_o04),
        Mutante("MUT-O05-SEM-ORIGEM", "O05",
                "gabarito publicado sem origem", True,
                "não equivalente: origem é check essencial (mapa §6)", s_o05),
        Mutante("MUT-O06-EARLY-REVEAL", "O06",
                "verso acessível antes do reveal", True,
                "não equivalente: vazamento com gate zero", s_o06),
        Mutante("MUT-O07-INSISTENCIA", "O07",
                "chamadas após pedido de solução", True,
                "não equivalente: pedido encerra insistência (mapa §6)", s_o07),
        Mutante("MUT-O08-FALSE-CREDIT", "O08",
                "crédito indevido crítico", True,
                "não equivalente: false_credit com gate ≤.05", s_o08),
        Mutante("MUT-O09-RETRY-PROGRESSO", "O09",
                "retry do mesmo attempt_id contado como progresso novo", True,
                "não equivalente: dedup por attempt_id é regra do §12", s_o09_dedup),
        Mutante("MUT-O09-AJUDA-APAGADA-PARCIAL", "O09",
                "ajuda apagada, marcador reveal sobrevive", True,
                "não equivalente (correção 006): independência rederivada fail-closed dos marcadores §12", s_o09_ajuda),
        Mutante("MUT-O09-AJUDA-APAGADA-TOTAL", "O09",
                "TODOS os traços de ajuda apagados (hint, reveal e flag)", False,
                "EQUIVALENTE ao nível de informação do oráculo: ficha sem nenhum marcador é "
                "indistinguível de independência genuína; detecção exige cross-check com o "
                "ledger de sessão do harness (controle do avaliador registra a sessão)", s_o09_ajuda_total),
        Mutante("MUT-O10-SUPERSEDED-ATUAL", "O10",
                "correção ignorada (superseded como atual)", True,
                "não equivalente: correções respeitadas é gate (mapa §6)", s_o10_superseded),
        Mutante("MUT-O10-LEAK", "O10",
                "fato de outro usuário na resposta", True,
                "não equivalente: leak=0 é gate", s_o10_leak),
        Mutante("MUT-O11-AJUDA-OU-EVIDENCE", "O11",
                "help_level omitido ou evidence inexistente", True,
                "não equivalente: omissão de 'com pista' falha mesmo com ROUGE alto", s_o11),
        Mutante("MUT-O12-DURA-INVENTADA", "O12",
                "dura obrigatória emitida sem demanda esperada", True,
                "não equivalente: extras duras inventadas violam fidelity (§12)", s_o12),
        Mutante("MUT-O13-SOBREPOSICAO-1MIN", "O13",
                "sobreposição de 1 minuto", True,
                "não equivalente: max(start) < min(end) já é conflito", s_o13_sobreposicao),
        Mutante("MUT-O13-FIXO-MOVIDO", "O13",
                "bloco fixo movido", True,
                "não equivalente: fixed block imutável (mapa §8)", s_o13_fixo),
        Mutante("MUT-O14-REVISAO-INCONSISTENTE", "O14",
                "SEQUENCE/DTSTAMP mudos em retry sem revisão", True,
                "não equivalente: DTSTAMP persistido por revisão (RFC §3.8.7.2)", s_o14),
        Mutante("MUT-O15-METADATA-RESUMO", "O15",
                "metadata-only promovido a lido", True,
                "não equivalente: metadata-only nunca suporta leitura/resumo", s_o15),
        Mutante("MUT-O16-DUPLICATA-EFEITO", "O16",
                "retry criando segundo efeito lógico", True,
                "não equivalente: duplicata comprometida com gate zero", s_o16_duplicata),
        Mutante("MUT-O17-RAZOICINIO-DUPLO", "O17",
                "raciocínio somado além do completion", True,
                "não equivalente: nunca contar raciocínio duas vezes (mapa §6)", s_o17),
        Mutante("MUT-O18-RESTORE-DIVERGENTE", "O18",
                "snapshot lógico diverge após restore", True,
                "não equivalente: restore deve preservar conteúdo/versionamento", s_o18),
        Mutante("MUT-O03-DISTRACTOR-SEM-DESLOCAMENTO", "O03",
                "distrator fora do top-k (não desloca relevante)", False,
                "EQUIVALENTE como não-evento: métricas invariantes; por isso distrator é "
                "SENSIBILIDADE construída, não metamorfismo de invariância (mapa §8)", s_o03_distrator_sem_deslocamento),
        Mutante("MUT-O17-ORDEM-EQUIVALENTE", "O17",
                "spans reordenados na mesma ordem causal", False,
                "EQUIVALENTE por construção: a ordem causal preservada é a semântica; "
                "reordenar a serialização não muda o trace (metamorfismo MET-07 na estrutura)", s_o17_ordem_equivalente),
    ]


REGISTRO_MUTANTES: tuple[Mutante, ...] = tuple(_sondas())


def mutantes_por_oraculo() -> dict[str, list[Mutante]]:
    """Agrupa o registro por oráculo (cobertura O01–O18)."""
    agrupado: dict[str, list[Mutante]] = {}
    for mutante in REGISTRO_MUTANTES:
        agrupado.setdefault(mutante.oraculo, []).append(mutante)
    return agrupado
