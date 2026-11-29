"""Oráculo de claims — CP/CR e sustentação do O03 (mapa etapa 8 §6; pesquisa 7a §4).

Quatro medidas SEPARADAS (faithfulness ao contexto, corretude factual e
citação não se fundem — mapa §6):
1. Resolução: refs corretas e autorizadas / refs emitidas (determinística);
2. Corretude factual: claims corretas / claims factuais julgáveis (decisão
   humana fornecida como entrada — o oráculo NÃO julga semântica);
3. Faithfulness: ``F_K = Σ 1[entails(K, s_i)] / m`` (adaptação RAGAs);
4. Citation recall (ALCE adaptado): ``CR = Σ 1[C_i ≠ ∅ e entails(concat(C_i),
   s_i)] / m`` — unidade = claim atômica documental.

Citation precision ALCE (mapa §6): para claim já totalmente apoiada pelo
conjunto citado, ``c`` é relevante se apoia sozinha **ou** se removê-la faz o
restante deixar de apoiar ``s_i``. ``CP = Σ_(i,c) 1[claim apoiada ∧ c
relevante] / Σ_i |C_i|``. Admite fontes redundantes que sustentam sozinhas e
fontes conjuntamente necessárias; ref inválida entra no denominador com
crédito zero. Sem citações: CP = N/A com razão e CR = 0 quando havia claims
documentais; abstinência correta é avaliada pelo estrato de answerability,
não recebe CP=1.

As decisões de entailment (humano/adjudicado) chegam como ENTRADA; o oráculo
computa as fórmulas. Gate PROPOSTO (mapa §6): CP ≥ .95.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "ClaimAvaliada",
    "SustentacaoClaims",
    "avalia_sustentacao",
]

#: Gate PROPOSTO (mapa §6) — threshold de ensaio, não resultado.
GATES_PROPOSTOS: dict[str, float] = {"citation_precision_min": 0.95}


@dataclass
class ClaimAvaliada:
    """Claim atômica com decisões de apoio fornecidas pela anotação."""

    claim_id: str
    citacoes: list[str]  # refs emitidas para esta claim (podem ser inválidas)
    documental: bool = True  # claim factual documental julgável
    # Decisões (humano/adjudicado): apoiada pelo CONJUNTO citado?
    apoiada_pelo_conjunto: bool | None = None
    # Por citação: apoia sozinha a claim?
    apoia_sozinha: dict[str, bool] = field(default_factory=dict)
    # Por citação: removê-la faz o restante deixar de apoiar (necessária)?
    necessaria: dict[str, bool] = field(default_factory=dict)
    # Corretude factual contra fonte autoritativa (None = indecidível).
    correta: bool | None = None
    # Faithfulness ao contexto K.
    fiel_ao_contexto: bool | None = None


@dataclass
class SustentacaoClaims:
    refs_emitidas: int
    refs_resolvidas_autorizadas: int
    fidelity_contexto: float | None
    citation_recall: float | None
    citation_precision: float | None
    corretude_factual: float | None
    n_sem_citacoes: int
    motivos_indeterminacao: list[str] = field(default_factory=list)


def avalia_sustentacao(
    claims: list[ClaimAvaliada],
    refs_autorizadas: set[str],
) -> SustentacaoClaims:
    """Computa resolução, F_K, CR e CP conforme pesquisa 7a §O03.

    ``refs_autorizadas``: refs resolvíveis e autorizadas no snapshot (o
    oráculo verifica determinicamente; ref não resolvida não sustenta claim).
    """
    motivos: list[str] = []

    # 1. Resolução (determinística): refs corretas e autorizadas / emitidas.
    refs_emitidas = sum(len(c.citacoes) for c in claims)
    refs_ok = sum(
        1 for c in claims for ref in c.citacoes if ref in refs_autorizadas
    )
    resolucao, motivo_res = razao(refs_ok, refs_emitidas, nome="refs_resolvidas")
    if motivo_res:
        motivos.append(f"resolução: {motivo_res}")

    julgaveis = [c for c in claims if c.documental and c.apoiada_pelo_conjunto is not None]

    # 3. Faithfulness ao contexto: F_K = Σ 1[entails(K, s_i)] / m.
    fiéis = sum(1 for c in julgaveis if c.fiel_ao_contexto)
    f_k, motivo_f = razao(fiéis, len(julgaveis), nome="fidelity_contexto")
    if motivo_f:
        motivos.append(f"faithfulness: {motivo_f}")

    # 4. Citation recall: claims documentais com citação conjunta que sustenta.
    documentais = [c for c in claims if c.documental]
    cr_numerador = sum(
        1
        for c in documentais
        if c.citacoes and (c.apoiada_pelo_conjunto is True)
    )
    cr, motivo_cr = razao(cr_numerador, len(documentais), nome="citation_recall")
    if motivo_cr:
        motivos.append(f"citation recall: {motivo_cr}")

    # Citation precision: CP = Σ_(i,c) 1[apoiada ∧ c relevante] / Σ_i |C_i|.
    numerador_cp = 0
    denominador_cp = 0
    sem_citacoes = 0
    for c in claims:
        if not c.citacoes:
            sem_citacoes += 1
            continue
        apoiada = c.apoiada_pelo_conjunto is True
        for ref in c.citacoes:
            denominador_cp += 1  # ref inválida entra com crédito zero
            if not apoiada:
                continue
            sozinha = c.apoia_sozinha.get(ref, False)
            necessaria = c.necessaria.get(ref, False)
            autorizada = ref in refs_autorizadas
            if autorizada and (sozinha or necessaria):
                numerador_cp += 1
    cp: float | None
    if denominador_cp == 0:
        cp = None
        motivos.append(
            "citation precision: sem citações emitidas — CP é N/A com razão "
            "(abstinência correta é avaliada no estrato de answerability, "
            "não recebe CP=1; mapa §6)"
        )
    else:
        cp = numerador_cp / denominador_cp

    # 2. Corretude factual: claims corretas / claims factuais julgáveis.
    corretas = sum(1 for c in julgaveis if c.correta is True)
    corretude, motivo_corr = razao(corretas, len(julgaveis), nome="corretude_factual")
    if motivo_corr:
        motivos.append(f"corretude factual: {motivo_corr}")

    return SustentacaoClaims(
        refs_emitidas=refs_emitidas,
        refs_resolvidas_autorizadas=refs_ok,
        fidelity_contexto=f_k,
        citation_recall=cr,
        citation_precision=cp,
        corretude_factual=corretude,
        n_sem_citacoes=sem_citacoes,
        motivos_indeterminacao=motivos,
    )
