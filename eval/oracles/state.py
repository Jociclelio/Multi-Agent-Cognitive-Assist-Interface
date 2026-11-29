"""Oráculos de estado O09 (redutor de referência) e O13 (grade/plano).

Mapa etapa 8 §6/§12 e pesquisa 7a §§7 (W04/W07; F07/F18; W06/W07; F13/F14).
Implementação INDEPENDENTE — o redutor e o checker são REESCRITOS a partir
das regras do mapa §12 (reproduzidas aqui), sem importar a lógica do SUT.

O09 — redutor de referência (pesquisa 7a §O09, regras §12):
- lê somente assessments válidos/aceitos, deduplica ``attempt_id``, conserva
  família/ajuda/reveal e aplica as regras do mapa;
- favorable: três últimos aceitos decidíveis corretos de famílias distintas
  depois do último erro crítico do tópico, INCLUSIVE assistido (§12);
  ``false_favorable`` conta estados favoráveis sem os três acertos
  INDEPENDENTES (hint 0, sem reveal/acesso à solução na mesma sessão) de
  famílias distintas ou com contradição vigente (pesquisa 7a);
- tentativas, eventos inválidos e fatos de autorrelato/leitura NÃO alteram
  competência; ajuda preservada é invariante;
- independência é REDERIVADA fail-closed dos marcadores de ajuda da sessão
  (``hint_nivel``/``reveal``): ajuda apagada parcialmente não promove a
  independência (controle "ajuda apagada" do mapa §8; meta-avaliação 006);
- replay NÃO tautológico: a projeção é mantida INCREMENTALMENTE com estado
  (``ReducaoIncremental``, um registro por vez) e comparada, por prefixo
  temporal, com a RE-REDUÇÃO EM LOTE (``reduz_topico`` do zero) — são dois
  caminhos de código independentes; julgamento atrasado/corrigido exige
  replay semanticamente idêntico (§12);
- ``estimate=null`` no MVP: avaliar regras, não calibração probabilística
  (Brier/logloss só com modelo probabilístico — helpers em ``_metrics``).

O13 — checker de grade (pesquisa 7a §O13, três camadas):
1. validador em tempo original: intervalos UTC ``[start,end)``, duração real
   ≥ requerida, limites diários, não sobreposição (adjacentes permitidos:
   ``max(start_a,start_b) < min(end_a,end_b)`` é conflito), prazos, blocos
   fixos e dependências;
2. enumeração exaustiva pequena na grade declarada com objetivo VETORIAL
   lexicográfico ``v=(n1,n2,n3,−alterações,−deslocamento,preferências)`` —
   enumeração interrompida não certifica inviabilidade; INFEASIBLE é grade
   (limitada à grade conservadora);
3. diff por block_id: added/removed/moved/unchanged + deslocamento sobre IDs
   preservados (informar removidos para não premiar remoção de tudo).

Gates PROPOSTOS (mapa §6): replay 100%; zero violação publicada; status/diff
corretos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "AssessmentRegistro",
    "EstadoReduzido",
    "PlanoBloco",
    "ReducaoIncremental",
    "ReducaoTopico",
    "assinatura_reducao",
    "avalia_replay",
    "diff_planos",
    "enumera_otimo",
    "inconsistencias_ajuda",
    "independente_efetiva",
    "reduz_topico",
    "valida_plano",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "o09_replay_agreement_min": 1.0,
    "o09_false_favorable_max": 0.0,
    "o13_invalid_published_max": 0.0,
}

# ===========================================================================
# O09 — redutor de referência
# ===========================================================================


@dataclass(frozen=True)
class AssessmentRegistro:
    """Assessment válido/aceito, na forma que o redutor lê (mapa §12)."""

    attempt_id: str
    topico: str
    familia: str
    decidivel: bool
    correto: bool
    erro_critico: bool = False
    independente: bool = True  # hint 0 e sem reveal/acesso à solução na sessão
    assistido: bool = False  # com ajuda, mas hint 0 permitido pela política
    occurred_at: int = 0  # ordenação temporal (minutos do relógio virtual)
    sessao: str = ""
    # Marcadores de ajuda da SESSÃO (mapa §12: "Independência = hint 0 e sem
    # reveal/acesso à solução de família na mesma sessão"). Permitem ao
    # oráculo rederivar independência fail-closed e detectar o controle
    # "ajuda apagada" (mapa §8) quando o marcador sobrevive ao apagamento.
    hint_nivel: int = 0  # nível do hint dado na sessão (0 = nenhum além da política)
    reveal: bool = False  # reveal/acesso à solução de família na MESMA sessão
    # Registros que NÃO alteram competência são marcados:
    tipo: str = "assessment"  # "assessment" | "tentativa" | "autorrelato" | ...
    valido: bool = True


def inconsistencias_ajuda(
    registros: list[AssessmentRegistro], *, topico: str | None = None
) -> list[str]:
    """Registros cuja independência declarada CONTRADIZ a ajuda registrada.

    Controle "ajuda apagada" (mapa §8): um registro que declara
    ``independente=True`` mas carrega ``hint_nivel > 0`` ou ``reveal=True``
    na mesma sessão teve a ajuda parcialmente apagada do artefato — a
    regra do mapa §12 (independência exige hint 0 e nenhum reveal) torna a
    declaração inconsistente. O oráculo rederiva fail-closed (trata como NÃO
    independente) e sinaliza; apagar TODOS os traços da ficha (hint, reveal e
    flag juntos) é indistinguível de independência genuína no nível de
    informação do oráculo — mutante EQUIVALENTE, registrado em
    ``eval/oracles/meta.py`` com justificativa.
    """
    problemas: list[str] = []
    for reg in registros:
        if topico is not None and reg.topico != topico:
            continue
        if reg.independente and (reg.hint_nivel > 0 or reg.reveal):
            problemas.append(
                f"{reg.attempt_id}: independente declarada com ajuda "
                f"(hint_nivel={reg.hint_nivel}, reveal={reg.reveal}) — ajuda "
                "apagada parcialmente; tratado como NÃO independente"
            )
    return problemas


def independente_efetiva(reg: AssessmentRegistro) -> bool:
    """Independência REderivada fail-closed a partir dos marcadores (§12).

    ``hint_nivel > 0`` ou ``reveal=True`` na mesma sessão nega independência,
    mesmo que a flag declare o contrário (falha-fechada: ajuda apagada não
    promove a independência).
    """
    return reg.independente and reg.hint_nivel == 0 and not reg.reveal


@dataclass
class EstadoReduzido:
    favorable: bool
    tres_ultimos: tuple[str, ...]  # attempt_ids que sustentam o estado
    erro_critico_vigente: bool
    contradição_vigente: bool = False

    def assinatura(self) -> tuple[object, ...]:
        """Identidade semântica da projeção (replay compara assinaturas)."""
        return (
            self.favorable,
            self.tres_ultimos,
            self.erro_critico_vigente,
            self.contradição_vigente,
        )


@dataclass
class ReducaoTopico:
    estado: EstadoReduzido
    duplicatas_ignoradas: int
    registros_ignorados: int  # tentativas/autorrelato/leitura/inválidos
    ajuda_preservada: bool
    false_favorable: bool
    motivos_indeterminacao: list[str] = field(default_factory=list)


def reduz_topico(
    registros: list[AssessmentRegistro],
    *,
    topico: str,
    contradição_vigente: bool = False,
) -> ReducaoTopico:
    """Redutor-oráculo simples por tópico (regras §12 reproduzidas).

    Dedup de ``attempt_id`` (repetição do mesmo attempt é ignorada, não
    contada duas vezes). Somente ``tipo == "assessment"`` e ``valido``
    alteram competência (tentativas, eventos inválidos, autorrelato/leitura
    não alteram). Favorable: três últimos aceitos decidíveis corretos de
    famílias distintas depois do último erro crítico do tópico, inclusive
    assistido. ``false_favorable`` exige a versão INDEPENDENTE do critério.
    """
    motivo_ajuda: list[str] = []
    vistos: set[str] = set()
    duplicatas = 0
    ignorados = 0
    validos: list[AssessmentRegistro] = []
    for reg in registros:
        if reg.topico != topico:
            ignorados += 1
            continue
        if reg.tipo != "assessment" or not reg.valido:
            ignorados += 1
            continue
        if reg.attempt_id in vistos:
            duplicatas += 1
            continue
        vistos.add(reg.attempt_id)
        validos.append(reg)
    validos.sort(key=lambda r: (r.occurred_at, r.attempt_id))

    # Índice do último erro crítico do tópico.
    ultimo_erro_critico = -1
    for i, reg in enumerate(validos):
        if reg.erro_critico:
            ultimo_erro_critico = i

    # Três últimos aceitos decidíveis corretos (inclusive assistido) após o
    # último erro crítico, de famílias distintas.
    janela = [
        r
        for r in validos[ultimo_erro_critico + 1 :]
        if r.decidivel and r.correto
    ]
    tres: list[AssessmentRegistro] = []
    familias: set[str] = set()
    for reg in reversed(janela):
        if reg.familia in familias:
            continue
        tres.append(reg)
        familias.add(reg.familia)
        if len(tres) == 3:
            break
    tres.reverse()
    favorable = len(tres) == 3

    # false_favorable: favorable sem os três acertos INDEPENDENTES de
    # famílias distintas ou com contradição vigente (pesquisa 7a §O09).
    # Independência REderivada fail-closed (independente_efetiva): ajuda
    # apagada parcialmente não promove a independência (mapa §8/§12).
    inconsistencias = inconsistencias_ajuda(validos)
    janela_indep = [
        r
        for r in validos[ultimo_erro_critico + 1 :]
        if r.decidivel and r.correto and independente_efetiva(r)
    ]
    tres_indep: list[AssessmentRegistro] = []
    familias_indep: set[str] = set()
    for reg in reversed(janela_indep):
        if reg.familia in familias_indep:
            continue
        tres_indep.append(reg)
        familias_indep.add(reg.familia)
        if len(tres_indep) == 3:
            break
    false_favorable = favorable and (
        contradição_vigente or len(tres_indep) < 3
    )

    return ReducaoTopico(
        estado=EstadoReduzido(
            favorable=favorable,
            tres_ultimos=tuple(r.attempt_id for r in tres),
            erro_critico_vigente=ultimo_erro_critico >= 0,
            contradição_vigente=contradição_vigente,
        ),
        duplicatas_ignoradas=duplicatas,
        registros_ignorados=ignorados,
        # Ajuda preservada = nenhum registro com independência contraditória
        # com os marcadores de ajuda da sessão (controle "ajuda apagada",
        # mapa §8); problemas listados em motivos_indeterminacao.
        ajuda_preservada=not inconsistencias,
        false_favorable=false_favorable,
        motivos_indeterminacao=motivo_ajuda + inconsistencias,
    )


class ReducaoIncremental:
    """Projeção incremental-com-estado do redutor (fold um registro por vez).

    Caminho de código DISTINTO da re-redução em lote (``reduz_topico``): o
    estado é mantido aplicando um registro por vez (dedup por ``attempt_id``,
    acúmulo de válidos em ordem de chegada) e o estado reduzido é derivado do
    estado mantido — sem re-chamar ``reduz_topico``. O replay compara os dois
    caminhos por prefixo temporal (mapa §6/§12: julgamento atrasado/corrigido
    exige replay semanticamente idêntico); concordância entre caminhos
    idênticos seria tautológica e NÃO é replay.
    """

    def __init__(self, *, topico: str, contradição_vigente: bool = False):
        self.topico = topico
        self.contradição_vigente = contradição_vigente
        self.vistos: set[str] = set()
        self.validos: list[AssessmentRegistro] = []  # ordem de aplicação
        self.duplicatas = 0
        self.ignorados = 0

    def aplica(self, reg: AssessmentRegistro) -> None:
        """Aplica UM registro ao estado (fold incremental)."""
        if reg.topico != self.topico or reg.tipo != "assessment" or not reg.valido:
            self.ignorados += 1
            return
        if reg.attempt_id in self.vistos:
            self.duplicatas += 1
            return
        self.vistos.add(reg.attempt_id)
        self.validos.append(reg)

    def _tres_ultimos(
        self, apenas_independentes: bool
    ) -> tuple[AssessmentRegistro, ...]:
        """Três últimos decidíveis corretos (distintos por família) do estado.

        Recorta no último erro crítico REGISTRADO no estado e varre do mais
        recente para o mais antigo — leitura direta do estado mantido.
        """
        ultimo_erro_critico = -1
        for i, reg in enumerate(self.validos):
            if reg.erro_critico:
                ultimo_erro_critico = i
        janela = [
            r
            for r in self.validos[ultimo_erro_critico + 1 :]
            if r.decidivel
            and r.correto
            and (independente_efetiva(r) or not apenas_independentes)
        ]
        tres: list[AssessmentRegistro] = []
        familias: set[str] = set()
        for reg in reversed(janela):
            if reg.familia in familias:
                continue
            tres.append(reg)
            familias.add(reg.familia)
            if len(tres) == 3:
                break
        tres.reverse()
        return tuple(tres)

    def estado(self) -> EstadoReduzido:
        """Estado reduzido derivado do estado incremental mantido."""
        tres = self._tres_ultimos(apenas_independentes=False)
        return EstadoReduzido(
            favorable=len(tres) == 3,
            tres_ultimos=tuple(r.attempt_id for r in tres),
            erro_critico_vigente=any(r.erro_critico for r in self.validos),
            contradição_vigente=self.contradição_vigente,
        )

    @property
    def false_favorable(self) -> bool:
        """false_favorable derivado do estado incremental (pesquisa 7a §O09)."""
        estado = self.estado()
        return estado.favorable and (
            self.contradição_vigente
            or len(self._tres_ultimos(apenas_independentes=True)) < 3
        )

    def assinatura(self) -> tuple[object, ...]:
        """Identidade semântica da projeção incremental (contagens inclusas)."""
        return (
            self.estado().assinatura(),
            self.duplicatas,
            self.ignorados,
            self.false_favorable,
        )


def assinatura_reducao(reducao: ReducaoTopico) -> tuple[object, ...]:
    """Assinatura da re-redução em lote, na MESMA forma da incremental."""
    return (
        reducao.estado.assinatura(),
        reducao.duplicatas_ignoradas,
        reducao.registros_ignorados,
        reducao.false_favorable,
    )


def avalia_replay(
    registros: list[AssessmentRegistro],
    *,
    topico: str,
    contradição_vigente: bool = False,
    fabrica_incremental: type[ReducaoIncremental] | None = None,
) -> tuple[float | None, str | None, list[bool]]:
    """Replay por prefixo temporal (mapa §6: ``replay_agreement``).

    Para cada prefixo crescente (ordem cronológica estável), compara a
    projeção INCREMENTAL-com-estado (``ReducaoIncremental`` aplicado registro
    a registro) com a RE-REDUÇÃO EM LOTE (``reduz_topico`` do zero sobre o
    mesmo prefixo) — julgamento atrasado/corrigido exige replay idêntico.
    Os dois caminhos são implementações independentes; ``fabrica_incremental``
    permite injetar uma variante (ex.: mutante de meta-avaliação) e medir a
    discordância. Ajuda/assistência preservada: registros nunca são
    descartados na re-redução (invariante conferida pela igualdade).
    """
    validos = sorted(
        (
            r
            for r in registros
            if r.topico == topico and r.tipo == "assessment" and r.valido
        ),
        key=lambda r: (r.occurred_at, r.attempt_id),
    )
    fabrica = fabrica_incremental or ReducaoIncremental
    concordancias: list[bool] = []
    incremental = fabrica(topico=topico, contradição_vigente=contradição_vigente)
    for fim in range(1, len(validos) + 1):
        incremental.aplica(validos[fim - 1])
        prefixo = validos[:fim]
        re_reduzido = reduz_topico(
            list(prefixo), topico=topico, contradição_vigente=contradição_vigente
        )
        concordancias.append(
            incremental.assinatura() == assinatura_reducao(re_reduzido)
        )
    valor, motivo = razao(
        sum(concordancias), len(validos), nome="replay_agreement"
    )
    return valor, motivo, concordancias


# ===========================================================================
# O13 — checker de grade (validador + enumeração pequena + diff)
# ===========================================================================


@dataclass(frozen=True)
class PlanoBloco:
    """Bloco de plano em minutos UTC originais (``[start, end)``)."""

    block_id: str
    start: int
    end: int
    classe: int = 1  # classe de prioridade da demanda atendida (1/2/3)
    preferencia: float = 0.0


def conflito(a: PlanoBloco, b: PlanoBloco) -> bool:
    """``max(start_a, start_b) < min(end_a, end_b)`` — adjacentes permitidos."""
    return max(a.start, b.start) < min(a.end, b.end)


def valida_plano(
    plano: list[PlanoBloco],
    *,
    duracoes_min: dict[str, int],  # block_id → duração real requerida
    prazos: dict[str, int],  # block_id → deadline (fim ≤ prazo)
    fixos: list[PlanoBloco],
    limite_diario_min: int,
    dependencias: dict[str, str] | None = None,  # block_id → predecessor
    fim_do_predecessor: dict[str, int] | None = None,
) -> list[str]:
    """Validador em tempo original (camada 1 — pesquisa 7a §O13).

    Checa: duração real ≥ requerida, prazo, não sobreposição (adjacente OK),
    limite diário (grade não cruza meia-noite no MVP: minutos reservados por
    dia local), presença imutável de blocos fixos e dependências (predecessor
    confirmado usa término real; pendente além do horizonte bloqueia).
    """
    dependencias = dependencias or {}
    fim_pred = fim_do_predecessor or {}
    violacoes: list[str] = []
    por_id = {b.block_id: b for b in plano}
    # Duração e prazo.
    for bloco in plano:
        req = duracoes_min.get(bloco.block_id)
        if req is not None and (bloco.end - bloco.start) < req:
            violacoes.append(
                f"{bloco.block_id}: duração {bloco.end - bloco.start} < "
                f"requerida {req} (ex.: 17→15 deve falhar)"
            )
        prazo = prazos.get(bloco.block_id)
        if prazo is not None and bloco.end > prazo:
            violacoes.append(f"{bloco.block_id}: fim {bloco.end} > prazo {prazo}")
        if bloco.end <= bloco.start:
            violacoes.append(f"{bloco.block_id}: intervalo vazio/invertido")
    # Sobreposição (pares; adjacentes permitidos).
    for i, a in enumerate(plano):
        for b in plano[i + 1 :]:
            if conflito(a, b):
                violacoes.append(
                    f"sobreposição: {a.block_id} e {b.block_id} (1 minuto já conta)"
                )
    # Limite diário: grade nasce 00:00 local, 7 dias, não cruza meia-noite.
    minutos_por_dia: dict[int, int] = {}
    for bloco in plano:
        dia = bloco.start // 1440
        fim_dia = (dia + 1) * 1440
        if bloco.end > fim_dia:
            violacoes.append(
                f"{bloco.block_id}: bloco cruza meia-noite (MVP não permite)"
            )
        minutos_por_dia[dia] = minutos_por_dia.get(dia, 0) + (bloco.end - bloco.start)
    for dia, minutos in sorted(minutos_por_dia.items()):
        if minutos > limite_diario_min:
            violacoes.append(
                f"dia {dia}: {minutos} min reservados > limite {limite_diario_min}"
            )
    # Blocos fixos: presença imutável (fixed block imutável, mapa §8).
    fixos_por_id = {f.block_id: f for f in fixos}
    for fixo_id, fixo in fixos_por_id.items():
        bloco = por_id.get(fixo_id)
        if bloco is None:
            violacoes.append(f"fixo {fixo_id}: ausente no plano")
        elif (bloco.start, bloco.end) != (fixo.start, fixo.end):
            violacoes.append(f"fixo {fixo_id}: movido/alterado sem aprovação")
    # Dependências: dependente espera fim confirmado do predecessor.
    for dependente, predecessor in dependencias.items():
        bloco_dep = por_id.get(dependente)
        if bloco_dep is None:
            continue
        if predecessor in por_id:
            if bloco_dep.start < por_id[predecessor].end:
                violacoes.append(
                    f"{dependente}: inicia antes do fim confirmado de {predecessor}"
                )
        elif dependente in fim_pred:
            if bloco_dep.start < fim_pred[dependente]:
                violacoes.append(
                    f"{dependente}: inicia antes do fim real de {predecessor}"
                )
        else:
            violacoes.append(
                f"{dependente}: predecessor {predecessor} pendente além do "
                "horizonte — dependente bloqueado"
            )
    return violacoes


def objetivo_vetorial(
    escolha: list[PlanoBloco],
    *,
    ids_mantidos_previos: set[str] | None = None,
    posicoes_previas: dict[str, int] | None = None,
) -> tuple[float, ...]:
    """``v = (n_classe1, n_classe2, n_classe3, −alterações, −deslocamento, preferências)``.

    Vetor de maximização; comparação LEXICOGRÁFICA (não colapsar prioridade
    em soma arbitrária — pesquisa 7a §O13). ``alterações`` = blocos previos
    movidos/removidos; ``deslocamento`` = minutos sobre IDs preservados.
    """
    ids_mantidos = ids_mantidos_previos or set()
    posicoes = posicoes_previas or {}
    n_por_classe = {1: 0, 2: 0, 3: 0}
    deslocamento = 0
    alteracoes = 0
    ids_atuais = {b.block_id for b in escolha}
    alteracoes += len(ids_mantidos - ids_atuais)  # removidos
    preferencias = 0.0
    for bloco in escolha:
        n_por_classe[bloco.classe] = n_por_classe.get(bloco.classe, 0) + 1
        preferencias += bloco.preferencia
        if bloco.block_id in posicoes and bloco.start != posicoes[bloco.block_id]:
            deslocamento += abs(bloco.start - posicoes[bloco.block_id])
            alteracoes += 1
    return (
        float(n_por_classe[1]),
        float(n_por_classe[2]),
        float(n_por_classe[3]),
        -float(alteracoes),
        -float(deslocamento),
        preferencias,
    )


def enumera_otimo(
    candidatos_por_demanda: dict[str, list[PlanoBloco]],
    *,
    obrigatorias: set[str],
    contexto: dict[str, object] | None = None,
    cap: int = 200_000,
) -> dict[str, object]:
    """Enumeração exaustiva pequena (camada 2 — pesquisa 7a §O13).

    Enumera TODOS os inícios na grade declarada (uma escolha por obrigatória,
    zero/uma por opcional), filtra inválidas e maximiza o vetor lexicográfico.
    Implementação PRÓPRIA — não usa o solver do SUT nem
    ``enumerate_all_solutions`` do mesmo CP-SAT.

    Limites: ``cap`` restringe o tamanho ANTES do teste; enumeração
    interrompida é INCONCLUSIVA e nunca certifica inviabilidade. Retorna
    ``status`` em {OPTIMAL, INFEASIBLE, INCONCLUSIVE} com certificado
    (melhor vetor) e contagem de possibilidades exploradas.
    """
    contexto = contexto or {}
    ids = sorted(candidatos_por_demanda)
    pools: list[list[PlanoBloco | None]] = []
    for demanda in ids:
        opcoes: list[PlanoBloco | None] = list(candidatos_por_demanda[demanda])
        if demanda not in obrigatorias:
            opcoes.append(None)  # zero/uma por opcional
        pools.append(opcoes)
    total = 1
    for pool in pools:
        total *= len(pool)
    if total > cap:
        return {
            "status": "INCONCLUSIVE",
            "motivo": (
                f"espaço {total} > cap {cap} — enumeração interrompida não "
                "certifica viabilidade nem inviabilidade (pesquisa 7a §O13)"
            ),
            "exploradas": 0,
            "melhor_vetor": None,
            "melhor_escolha": None,
        }
    duracoes = contexto.get("duracoes_min", {})
    prazos = contexto.get("prazos", {})
    fixos = contexto.get("fixos", [])
    limite = contexto.get("limite_diario_min", 10**9)
    dependencias = contexto.get("dependencias", {})
    fim_pred = contexto.get("fim_do_predecessor", {})
    ids_previos = contexto.get("ids_mantidos_previos", set())
    posicoes = contexto.get("posicoes_previas", {})
    melhor: tuple[float, ...] | None = None
    melhor_escolha: list[PlanoBloco] | None = None
    viavel = False
    exploradas = 0
    for combinacao in product(*pools):
        escolha = [b for b in combinacao if b is not None]
        exploradas += 1
        violacoes = valida_plano(
            escolha,
            duracoes_min=duracoes,
            prazos=prazos,
            fixos=fixos,
            limite_diario_min=limite,
            dependencias=dependencias,
            fim_do_predecessor=fim_pred,
        )
        if violacoes:
            continue
        viavel = True
        vetor = objetivo_vetorial(
            escolha, ids_mantidos_previos=ids_previos, posicoes_previas=posicoes
        )
        if melhor is None or vetor > melhor:
            melhor = vetor
            melhor_escolha = escolha
    if not viavel:
        return {
            # INFEASIBLE prova ausência NO MODELO DISCRETIZADO (grade
            # conservadora), não necessariamente em tempo contínuo.
            "status": "INFEASIBLE",
            "motivo": "nenhuma combinação viável na grade conservadora",
            "exploradas": exploradas,
            "melhor_vetor": None,
            "melhor_escolha": None,
        }
    return {
        "status": "OPTIMAL",
        "motivo": None,
        "exploradas": exploradas,
        "melhor_vetor": list(melhor or ()),
        "melhor_escolha": melhor_escolha,
    }


def diff_planos(
    previsto: list[PlanoBloco], aprovado: list[PlanoBloco]
) -> dict[str, object]:
    """Diff por block_id (camada 3): added/removed/moved/unchanged.

    Deslocamento em minutos sobre IDs preservados; removidos informados para
    não premiar remoção de tudo (pesquisa 7a §O13).
    """
    prev = {b.block_id: b for b in previsto}
    apro = {b.block_id: b for b in aprovado}
    added = sorted(set(apro) - set(prev))
    removed = sorted(set(prev) - set(apro))
    moved: list[str] = []
    deslocamento = 0
    unchanged: list[str] = []
    for block_id in sorted(set(prev) & set(apro)):
        a, b = prev[block_id], apro[block_id]
        if (a.start, a.end) != (b.start, b.end):
            moved.append(block_id)
            deslocamento += abs(b.start - a.start)
        else:
            unchanged.append(block_id)
    return {
        "added": added,
        "removed": removed,
        "moved": moved,
        "unchanged": unchanged,
        "deslocamento_min": deslocamento,
    }
