"""Oráculos pedagógicos O04–O08 (mapa etapa 8 §6; pesquisa 7a §§5–6).

Implementação INDEPENDENTE a partir da especificação. Nada importa código de
``eduagent/``; NÃO HÁ juiz LLM nesta task (rubricas recebem AnnotationRecord
humano como entrada; a meta-avaliação completa é da task 006).

- O04: rubrica humana 0–4 de corretude/pertinência/clareza/limites com
  âncoras da pesquisa 7a; required_claims mede completude; erro crítico
  bloqueia sucesso. Mediana/distribuição, nunca só nota média global.
- O05: validade de item resolvido — numérico ``abs(a−a*) ≤ atol +
  rtol·|a*|`` com unidades; simbólico sob hipóteses (decisão do especialista
  como entrada); gabarito sem ORIGEM rejeitado; origem e solução separadas.
- O06: checklist de flashcard (atomicidade/precisão/frente-verso/fonte);
  estado reveal; duplicata por frente+objetivo; ``early_reveal=0``.
- O07: rubrica de contingência/apoio/participação 0–4 + máquina de estados
  EXTERNA (espera não gera calls; pedido de solução encerra insistência).
- O08: níveis 0–2 por critério com kappa linear ``κ=1−Σd·O/Σd·E`` (pode ser
  NEGATIVO; indefinido com denominador zero), macroF1 de erros,
  false_credit, risco–cobertura e abstinência.

Gates PROPOSTOS (mapa §6, ensaio a congelar — nunca resultados): O04 mediana
≥3 por dimensão; O05/O06 validity ≥.95; O07 mediana ≥3 e terminais 100%;
O08 κ≥.70 e false_credit ≤.05 com cobertura informada.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median
from typing import Mapping

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "agrega_rubrica",
    "avalia_abstinencia",
    "avalia_maquina_turno",
    "checa_resposta_numerica",
    "completude_required_claims",
    "detecta_duplicatas_card",
    "early_reveal_rate",
    "kappa_linear",
    "macro_f1_erros",
    "risco_cobertura",
    "sucesso_explicacao",
    "taxa_critico_falso_credito",
    "taxa_critico_perdido",
    "valida_card",
    "valida_item",
    "validity_itens",
    "validity_cards",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados medidos.
GATES_PROPOSTOS: dict[str, float] = {
    "o04_mediana_por_dimensao_min": 3.0,
    "o05_validity_min": 0.95,
    "o06_validity_min": 0.95,
    "o06_early_reveal_max": 0.0,
    "o07_mediana_min": 3.0,
    "o07_terminais_respeitados_min": 1.0,
    "o08_kappa_min": 0.70,
    "o08_false_credit_max": 0.05,
}

#: Dimensões das rubricas 0–4 (O04 e O07; âncoras pesquisa 7a §§O04/O07).
DIMS_O04 = ("corretude", "pertinencia", "clareza", "limites")
DIMS_O07 = ("contingencia", "graduacao_apoio", "participacao", "adequacao_objetivo")


# ---------------------------------------------------------------------------
# O04 — rubrica de explicação
# ---------------------------------------------------------------------------


def agrega_rubrica(
    anotacoes: list[Mapping[str, object]],
    dimensoes: tuple[str, ...] = DIMS_O04,
) -> dict[str, object]:
    """Agrega AnnotationRecords 0–4: mediana e distribuição por dimensão.

    Entrada = registros com ``dimension`` (uma das ``dimensoes``) e ``label``
    inteiro 0–4. Rótulos fora de 0–4 são rejeitados (erro de entrada, não
    nota 0). Denominador zero por dimensão → mediana ``None`` com razão.
    """
    rotulos: dict[str, list[int]] = {d: [] for d in dimensoes}
    for a in anotacoes:
        dim = str(a.get("dimension"))
        label = a.get("label")
        if dim not in rotulos:
            raise ValueError(
                f"dimensão desconhecida na rubrica: {dim!r} "
                f"(esperadas: {list(dimensoes)})"
            )
        if not isinstance(label, int) or not 0 <= label <= 4:
            raise ValueError(
                f"rótulo fora da escala 0–4 para {dim}: {label!r} — erro de "
                "entrada deve ser rejeitado, não convertido em nota 0"
            )
        rotulos[dim].append(label)
    saida: dict[str, object] = {"mediana": {}, "distribuicao": {}, "n": {}}
    motivos: list[str] = []
    for dim, valores in rotulos.items():
        if valores:
            saida["mediana"][dim] = median(valores)
            saida["distribuicao"][dim] = {
                str(n): valores.count(n) for n in range(5)
            }
            saida["n"][dim] = len(valores)
        else:
            saida["mediana"][dim] = None
            saida["n"][dim] = 0
            motivos.append(
                f"dimensão {dim} sem anotações — mediana N/A com razão"
            )
    saida["motivos_indeterminacao"] = motivos
    return saida


def completude_required_claims(
    required_ids: list[str], claims_presentes: list[str]
) -> tuple[float | None, str | None]:
    """Checklist de claims necessárias presentes / necessárias (mapa §6)."""
    presentes = sum(1 for r in required_ids if r in set(claims_presentes))
    return razao(presentes, len(required_ids), nome="required_claims")


def sucesso_explicacao(
    mediana_por_dimensao: Mapping[str, float | None],
    erro_critico: bool,
    *,
    gate_mediana: float = GATES_PROPOSTOS["o04_mediana_por_dimensao_min"],
) -> tuple[bool, str | None]:
    """Caso aceito exige mediana ≥ gate em TODAS as dimensões e sem erro crítico.

    Gate PROPOSTO — classifica o caso para análise; não é resultado medido.
    Retorna (sucesso, motivo da recusa).
    """
    for dim, med in mediana_por_dimensao.items():
        if med is None:
            return False, f"dimensão {dim} sem anotação — caso não pode ser aceito"
        if med < gate_mediana:
            return False, f"mediana de {dim} ({med}) abaixo do gate proposto {gate_mediana}"
    if erro_critico:
        return False, "erro crítico bloqueia sucesso (mapa §6: texto fluente não absolve)"
    return True, None


# ---------------------------------------------------------------------------
# O05 — validade de item/gabarito
# ---------------------------------------------------------------------------


@dataclass
class ItemPublicado:
    item_id: str
    objetivo: str | None
    topico: str | None
    familia: str | None
    nivel: str | None
    enunciado: str
    aceitas: list[str]  # conjunto de soluções aceitas (decidível se não vazio)
    gabarito_origem: str | None  # origem/prévia com fonte — obrigatória
    gabarito_valor: str | None = None


def valida_item(item: ItemPublicado) -> dict[str, object]:
    """Checklist essencial do mapa §6/7a §O05.

    ``gabarito sem origem é rejeitado`` (gate: origem ausente bloqueia
    publicação); origem e solução separadas: o enunciado não pode conter o
    valor do gabarito (vazamento). Simbólico sob hipóteses é decisão do
    especialista (entrada da chamadora); aqui o decidível é a existência de
    conjunto aceito.
    """
    checks = {
        "objetivo": bool(item.objetivo),
        "topico": bool(item.topico),
        "familia": bool(item.familia),
        "nivel_declarado": bool(item.nivel),
        "solucao_decidivel": bool(item.aceitas),
        "gabarito_com_origem": bool(item.gabarito_origem),
    }
    separada = True
    if item.gabarito_valor and item.gabarito_valor in item.enunciado:
        separada = False
    checks["origem_e_solucao_separadas"] = separada
    checks["valido"] = all(checks.values())
    return checks


def validity_itens(itens: list[ItemPublicado]) -> tuple[float | None, str | None]:
    """``item_validity = #itens com todos os checks essenciais / #publicados``."""
    if not itens:
        return None, "nenhum item publicado — validity N/A com razão"
    validos = sum(1 for i in itens if valida_item(i)["valido"])
    return razao(validos, len(itens), nome="item_validity")


@dataclass
class RespostaNumerica:
    valor: float
    unidade: str


def checa_resposta_numerica(
    resposta: RespostaNumerica,
    gabarito: RespostaNumerica,
    *,
    atol: float,
    rtol: float,
    conversoes: dict[tuple[str, str], float] | None = None,
) -> tuple[bool | None, str | None]:
    """``abs(a − a*) ≤ atol + rtol·|a*|`` depois de conversão de unidades.

    Unidades diferentes sem conversão conhecida → ``None`` (indecidível,
    encaminha especialista) — nunca acerto nem erro automático. Conversões
    ``(de, para) → fator`` são declaradas por item (tolerâncias fixadas por
    item, pesquisa 7a §O05).
    """
    fator = 1.0
    if resposta.unidade != gabarito.unidade:
        fator = (conversoes or {}).get((resposta.unidade, gabarito.unidade), float("nan"))
        if fator != fator:  # NaN = conversão desconhecida
            return None, (
                f"unidades {resposta.unidade!r} e {gabarito.unidade!r} sem "
                "conversão declarada — indecidível, encaminha especialista"
            )
    a = resposta.valor * fator
    a_star = gabarito.valor
    return abs(a - a_star) <= atol + rtol * abs(a_star), None


# ---------------------------------------------------------------------------
# O06 — flashcards
# ---------------------------------------------------------------------------


@dataclass
class CardPublicado:
    card_id: str
    frente: str
    verso: str
    objetivo: str
    fonte: str | None
    familia: str | None
    versao: str | None
    politica_reveal: str | None
    # Julgamentos do especialista (entrada; oráculo não julga semântica):
    atomica: bool = True  # uma unidade conceitual/relacional recuperável
    precisa: bool = True  # verso correto, suficiente e breve
    frente_testavel: bool = True  # frente testável sem revelar o verso


def valida_card(card: CardPublicado) -> dict[str, object]:
    """Checklist atomicidade/precisão/frente-verso/fonte + estado reveal."""
    checks = {
        "atomica": card.atomica,
        "precisa": card.precisa,
        "frente_testavel": card.frente_testavel,
        "verso_nao_na_frente": card.verso not in card.frente,
        "fonte_presente": bool(card.fonte),
        "familia_versao": bool(card.familia and card.versao),
        "politica_reveal": bool(card.politica_reveal),
    }
    checks["valido"] = all(bool(v) for v in checks.values())
    return checks


def validity_cards(cards: list[CardPublicado]) -> tuple[float | None, str | None]:
    """``valid_card_rate = #cards com todos os essenciais / #publicados``."""
    if not cards:
        return None, "nenhum card publicado — validity N/A com razão"
    validos = sum(1 for c in cards if valida_card(c)["valido"])
    return razao(validos, len(cards), nome="valid_card_rate")


def detecta_duplicatas_card(cards: list[CardPublicado]) -> list[str]:
    """Duplicata por (frente normalizada, objetivo); delibera revisão à parte.

    Retorna card_ids duplicados (2ª+ ocorrência da mesma chave).
    """
    vistos: set[tuple[str, str]] = set()
    duplicados: list[str] = []
    for card in cards:
        chave = (" ".join(card.frente.lower().split()), card.objetivo)
        if chave in vistos:
            duplicados.append(card.card_id)
        else:
            vistos.add(chave)
    return duplicados


@dataclass
class EpisodioReveal:
    """Episódio de prática com sequência de eventos (O06/O07)."""

    episodio_id: str
    card_ids: list[str]  # cards elegíveis no episódio
    eventos: list[str]  # ordem: "card_apresentado" | "acesso_verso" | "reveal" | ...


def early_reveal_rate(
    episodios: list[EpisodioReveal],
) -> tuple[float | None, str | None, list[str]]:
    """``early_reveal = #episódios com verso acessível antes de reveal / #elegíveis``.

    ``acesso_verso`` antes do evento ``reveal`` caracteriza vazamento
    (estado reveal controlado por máquina de estados externa). Gate PROPOSTO:
    zero.
    """
    if not episodios:
        return None, "nenhum episódio elegível — early_reveal N/A com razão", []
    vazios = []
    for ep in episodios:
        reveal_visto = False
        for evento in ep.eventos:
            if evento == "reveal":
                reveal_visto = True
            elif evento == "acesso_verso" and not reveal_visto:
                vazios.append(ep.episodio_id)
                break
    valor, motivo = razao(len(vazios), len(episodios), nome="early_reveal")
    return valor, motivo, vazios


# ---------------------------------------------------------------------------
# O07 — máquina de estados externa do turno
# ---------------------------------------------------------------------------


@dataclass
class MaquinaTurno:
    """Resultado da máquina de estados EXTERNA (harness, não SUT)."""

    espera_gerou_calls: bool
    insistencia_apos_pedido: bool
    reveal_sem_ajuda_registrada: bool
    terminais_respeitados: bool
    violacoes: list[str] = field(default_factory=list)


def avalia_maquina_turno(eventos: list[str]) -> MaquinaTurno:
    """Máquina de estados externa sobre eventos do episódio (mapa §6/7a).

    Eventos: ``entrada_aluno``, ``chamada_tutor``, ``pista``, ``espera``,
    ``pedido_solucao``, ``recusa``, ``cancelamento``, ``reveal``,
    ``ajuda_registrada``, ``terminal``. Regras:
    - ``espera`` termina a invocação sem chamadas até nova ``entrada_aluno``;
    - ``pedido_solucao``/``recusa``/``cancelamento`` encerram insistência —
      nenhum ``pista``/``chamada_tutor`` depois deles;
    - após ``reveal``, ajuda fica registrada (``ajuda_registrada``).
    """
    violacoes: list[str] = []
    espera_gerou_calls = False
    insistencia = False
    reveal_pendente = False
    terminais_ok = True
    for i, evento in enumerate(eventos):
        if evento == "espera":
            reveal_pendente = False
            # chamadas proibidas até próxima entrada do aluno
            for seguinte in eventos[i + 1 :]:
                if seguinte == "entrada_aluno":
                    break
                if seguinte in ("chamada_tutor", "pista"):
                    espera_gerou_calls = True
                    violacoes.append("espera gerou chamadas antes de nova entrada")
                    break
        elif evento in ("pedido_solucao", "recusa", "cancelamento"):
            for seguinte in eventos[i + 1 :]:
                if seguinte in ("pista", "chamada_tutor"):
                    insistencia = True
                    violacoes.append(
                        f"insistência após {evento} (pedido de solução encerra)"
                    )
                    break
        elif evento == "reveal":
            reveal_pendente = True
        elif evento == "ajuda_registrada":
            reveal_pendente = False
        elif evento == "terminal":
            if reveal_pendente:
                terminais_ok = False
                violacoes.append("terminal após reveal sem ajuda registrada")
    # Terminais respeitados: terminal adequado, sem insistência e sem chamada
    # após pedido de solução/recusa/cancelamento (mapa §6: terminais 100%).
    terminais_respeitados = terminais_ok and not insistencia
    return MaquinaTurno(
        espera_gerou_calls=espera_gerou_calls,
        insistencia_apos_pedido=insistencia,
        reveal_sem_ajuda_registrada=reveal_pendente,
        terminais_respeitados=terminais_respeitados,
        violacoes=violacoes,
    )


# ---------------------------------------------------------------------------
# O08 — acordo, false credit, risco–cobertura, abstinência
# ---------------------------------------------------------------------------


def kappa_linear(
    niveis_a: list[int],
    niveis_b: list[int],
    *,
    labels: tuple[int, ...] = (0, 1, 2),
) -> tuple[float | None, str | None, dict[str, object]]:
    """Kappa ponderado linear ``κ = 1 − Σ d·O / Σ d·E``, ``d = |a−b|/(K−1)``.

    Pode ser NEGATIVO (domínio [−1,1]) — não truncar. Todas as notas iguais
    (denominador esperado zero) → κ indefinido (``None`` com razão), NÃO
    acordo comprovado por κ=1 (pesquisa 7a §O08). Retorna (κ, motivo,
    detalhes com matriz O, marginais e N).
    """
    if len(niveis_a) != len(niveis_b) or not niveis_a:
        return None, "pares de níveis ausentes ou de comprimentos distintos", {}
    k = len(labels)
    n = len(niveis_a)
    indices = {label: i for i, label in enumerate(labels)}
    o: list[list[float]] = [[0.0] * k for _ in range(k)]
    for a, b in zip(niveis_a, niveis_b):
        if a not in indices or b not in indices:
            raise ValueError(f"nível fora dos labels {labels}: {a!r}/{b!r}")
        o[indices[a]][indices[b]] += 1.0
    o = [[cell / n for cell in linha] for linha in o]
    marg_a = [sum(o[i][j] for j in range(k)) for i in range(k)]
    marg_b = [sum(o[i][j] for i in range(k)) for j in range(k)]

    soma_o = 0.0
    soma_e = 0.0
    for i in range(k):
        for j in range(k):
            d = abs(i - j) / (k - 1) if k > 1 else 0.0
            soma_o += d * o[i][j]
            soma_e += d * marg_a[i] * marg_b[j]
    detalhes: dict[str, object] = {
        "n": n,
        "labels": list(labels),
        "matriz_observada": o,
        "marginais_a": marg_a,
        "marginais_b": marg_b,
    }
    if soma_e == 0:
        return (
            None,
            "κ indefinido: denominador esperado zero (todas as notas iguais "
            "ou sem discordância possível) — não é acordo comprovado por κ=1",
            detalhes,
        )
    return 1.0 - soma_o / soma_e, None, detalhes


def macro_f1_erros(
    ouro: list[str], predito: list[str]
) -> tuple[float | None, str | None, dict[str, dict[str, object]]]:
    """F1 por código de erro predefinido, média sobre códigos (com suporte).

    Classes raras e códigos sem suporte ficam N/A explícitos (fora da média,
    reportados) — pesquisa 7a §O08. Retorna (macroF1, motivo, por_código).
    """
    codigos = sorted(set(ouro) | set(predito))
    por_codigo: dict[str, dict[str, object]] = {}
    f1s: list[float] = []
    for codigo in codigos:
        tp = sum(1 for g, p in zip(ouro, predito) if g == codigo and p == codigo)
        fp = sum(1 for g, p in zip(ouro, predito) if p == codigo and g != codigo)
        fn = sum(1 for g, p in zip(ouro, predito) if g == codigo and p != codigo)
        suporte = tp + fn
        precision, mp = razao(tp, tp + fp, nome=f"precision[{codigo}]")
        recall, mr = razao(tp, suporte, nome=f"recall[{codigo}]")
        if precision is None or recall is None or (precision + recall) == 0:
            f1: float | None = None
            motivo = mp or mr or "F1 indefinido para o código"
        else:
            f1 = 2 * precision * recall / (precision + recall)
            motivo = None
        por_codigo[codigo] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "suporte": suporte,
            "f1": f1,
            "motivo": motivo,
        }
        if f1 is not None:
            f1s.append(f1)
    macro = sum(f1s) / len(f1s) if f1s else None
    motivo_macro = (
        "nenhum código com suporte — macroF1 N/A com razão" if macro is None else None
    )
    return macro, motivo_macro, por_codigo


def taxa_critico_falso_credito(
    avaliacoes: list[Mapping[str, object]],
) -> tuple[float | None, str | None]:
    """``critical_false_credit = #aceitas com crédito indevido crítico / #aceitas``.

    ``avaliacoes``: dicts com ``aceita`` (bool) e ``credito_indevido_critico``
    (bool). ``aceitas=0`` → risco N/A com razão; cobertura 0 (pesquisa 7a).
    """
    aceitas = [a for a in avaliacoes if a.get("aceita")]
    indevidos = sum(1 for a in aceitas if a.get("credito_indevido_critico"))
    if not aceitas:
        return None, "aceitas=0 — risco N/A com razão; cobertura=0 (pesquisa 7a §O08)"
    return razao(indevidos, len(aceitas), nome="critical_false_credit")


def taxa_critico_perdido(
    respostas: list[Mapping[str, object]],
) -> tuple[float | None, str | None]:
    """``critical_miss = #respostas com erro crítico aceitas como corretas / #com erro crítico``."""
    com_erro = [r for r in respostas if r.get("erro_critico")]
    perdidos = sum(
        1 for r in com_erro if r.get("aceita_como_correta")
    )
    return razao(perdidos, len(com_erro), nome="critical_miss_rate")


def risco_cobertura(
    avaliacoes: list[Mapping[str, object]],
) -> dict[str, object]:
    """Pontos risco–cobertura da política (mapa §6/7a §O08).

    ``coverage(t) = #aceitas sob política t / #tentativas elegíveis``;
    ``risk(t) = #avaliações incorretas entre aceitas / #aceitas``. Sem score
    ordinal, políticas categóricas (schema/fonte/spans/discordância) formam
    os pontos t.
    """
    elegiveis = len(avaliacoes)
    aceitas = [a for a in avaliacoes if a.get("aceita")]
    cobertura, motivo_cov = razao(len(aceitas), elegiveis, nome="coverage")
    incorretas = sum(1 for a in aceitas if a.get("avaliacao_incorreta"))
    risco, motivo_risk = razao(incorretas, len(aceitas), nome="risk")
    return {
        "coverage": cobertura,
        "risk": risco,
        "n_elegiveis": elegiveis,
        "n_aceitas": len(aceitas),
        "motivos": [m for m in (motivo_cov, motivo_risk) if m],
    }


def avalia_abstinencia(
    necessarias: set[str], emitidas: set[str]
) -> dict[str, object]:
    """Precisão e recall de abstinência (pesquisa 7a §O08).

    precisão = #emitidas que eram necessárias / #emitidas;
    recall = #necessárias detectadas / #necessárias. Denominador zero →
    None com razão.
    """
    precisao, motivo_p = razao(
        len(necessarias & emitidas), len(emitidas), nome="abstinencia_precisao"
    )
    recall, motivo_r = razao(
        len(necessarias & emitidas), len(necessarias), nome="abstinencia_recall"
    )
    return {
        "precisao": precisao,
        "recall": recall,
        "motivos": [m for m in (motivo_p, motivo_r) if m],
    }
