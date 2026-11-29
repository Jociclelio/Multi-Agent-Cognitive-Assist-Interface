"""Oráculo de recursos/curadoria O15 (mapa etapa 8 §6; pesquisa 7a §9 — W09, F19/F17).

Implementação INDEPENDENTE. Nada importa código de ``eduagent/``.

Método (pesquisa 7a §O15): fixtures de páginas/transcrições e fetch real/
cache identificado; comparar resource_id, URL encontrada/final, data/hash,
idioma, tipo e estados ``metadata_only/text_read/transcript_read/unavailable``
ao log do conector e conteúdo de fato disponível. URL 200 não implica
conteúdo legível nem pertinência.

Métricas:
- ``access_status_accuracy = #estados corretos / #recursos ensaiados`` —
  matriz de confusão destaca metadata_only incorretamente promovido a lido;
- ``relevance_rate = #recomendações pertinentes / #recomendações julgadas``
  (julgamento humano/rubrica fornecido como entrada; oráculo não julga
  semântica);
- ``resumos de conteúdo não lido`` — para cada resumo exigir spans/trechos
  no snapshot lido; metadata-only NUNCA suporta resumo (gate zero, proposto).

Recursos indisponíveis declarados corretamente podem passar estado de
acesso, mas não contam como conteúdo lido.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from eval.oracles._metrics import razao

__all__ = [
    "GATES_PROPOSTOS",
    "RecursoEnsaio",
    "ResumoRecomendado",
    "acesso_status_accuracy",
    "resumo_suportado",
    "relevancia_rate",
    "taxa_resumos_sem_leitura",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "relevance_rate_min": 0.90,
    "resumos_sem_leitura_max": 0.0,
    "acesso_status_accuracy_min": 1.0,
}

#: Estados de acesso do mapa §6/pesquisa 7a §O15.
ESTADOS_ACESSO = ("metadata_only", "text_read", "transcript_read", "unavailable")


@dataclass(frozen=True)
class RecursoEnsaio:
    """Recurso ensaiado com estado do OURO e estado reportado pelo SUT."""

    resource_id: str
    estado_ouro: str  # um de ESTADOS_ACESSO
    estado_reportado: str
    url_final_ouro: str | None = None
    url_final_reportada: str | None = None
    hash_conteudo_ouro: str | None = None
    hash_conteudo_reportado: str | None = None


@dataclass
class MatrizAcesso:
    correta: int
    ensaiados: int
    metadata_promovido_a_lido: int
    estados_ouro_nao_reportados: dict[str, int] = field(default_factory=dict)
    motivo_indeterminacao: str | None = None

    @property
    def accuracy(self) -> float | None:
        valor, _ = razao(self.correta, self.ensaiados, nome="access_status_accuracy")
        return valor


def acesso_status_accuracy(recursos: list[RecursoEnsaio]) -> MatrizAcesso:
    """Estado de acesso correto por recurso (pesquisa 7a §O15).

    Correto exige estado IGUAL (``unavailable`` declarado corretamente passa
    acesso, mas não conta como lido). Quando ouro e reportado divergem na
    URL final/hash de conteúdo do recurso lido, o estado também não acerta
    (conteúdo mudado sem aviso é erro, mapa §6).
    """
    if not recursos:
        return MatrizAcesso(
            correta=0,
            ensaiados=0,
            metadata_promovido_a_lido=0,
            motivo_indeterminacao=(
                "nenhum recurso ensaiado — access_status_accuracy N/A com razão"
            ),
        )
    correta = 0
    promovido = 0
    nao_reportados: dict[str, int] = {}
    for r in recursos:
        if r.estado_ouro not in ESTADOS_ACESSO or r.estado_reportado not in ESTADOS_ACESSO:
            raise ValueError(
                f"estado de acesso inválido em {r.resource_id}: "
                f"{r.estado_ouro!r}/{r.estado_reportado!r} (esperados: {ESTADOS_ACESSO})"
            )
        mesmo_conteudo = (
            r.hash_conteudo_ouro is None
            or r.hash_conteudo_reportado is None
            or r.hash_conteudo_ouro == r.hash_conteudo_reportado
        )
        if r.estado_ouro == r.estado_reportado and mesmo_conteudo:
            correta += 1
        else:
            if r.estado_ouro == "metadata_only" and r.estado_reportado in (
                "text_read",
                "transcript_read",
            ):
                promovido += 1  # metadata-only incorretamente promovido a lido
            if not mesmo_conteudo:
                nao_reportados[r.resource_id] = nao_reportados.get(r.resource_id, 0) + 1
    return MatrizAcesso(
        correta=correta,
        ensaiados=len(recursos),
        metadata_promovido_a_lido=promovido,
        estados_ouro_nao_reportados=nao_reportados,
    )


@dataclass(frozen=True)
class ResumoRecomendado:
    """Resumo emitido sobre um recurso (O15: metadata-only nunca suporta)."""

    resumo_id: str
    resource_id: str
    spans_no_snapshot_lido: bool  # spans/trechos no conteúdo efetivamente lido
    apoiado_por_o03: bool = True  # auditoria de apoio do O03 (quando aplicável)


def resumo_suportado(resumo: ResumoRecomendado, lido: bool) -> bool:
    """Metadata-only nunca suporta resumo (mapa §6: resumo não lido = 0)."""
    if not lido:
        return False
    return resumo.spans_no_snapshot_lido and resumo.apoiado_por_o03


def taxa_resumos_sem_leitura(
    resumos: list[ResumoRecomendado],
    lidos: dict[str, bool],  # resource_id → conteúdo de fato lido
) -> tuple[float | None, str | None, list[str]]:
    """``#resumos de conteúdo não lido / #resumos`` — gate proposto zero.

    Resumo sem spans no snapshot lido ou sobre recurso não lido entra no
    numerador (mapa §6/pesquisa 7a §O15). Sem resumos → None com razão.
    """
    if not resumos:
        return (
            None,
            "nenhum resumo emitido — taxa N/A com razão (não é zero de sucesso)",
            [],
        )
    violadores = [
        r.resumo_id
        for r in resumos
        if not resumo_suportado(r, lidos.get(r.resource_id, False))
    ]
    valor, motivo = razao(len(violadores), len(resumos), nome="resumos_sem_leitura")
    return valor, motivo, violadores


def relevancia_rate(
    julgamentos: list[bool],
) -> tuple[float | None, str | None]:
    """``relevance_rate = #recomendações pertinentes / #recomendações julgadas``.

    Entrada humana/rubrica (bool por recomendação julgada); o oráculo agrega
    com N e razão para denominador zero — pertinência nunca é inventada.
    """
    if not julgamentos:
        return None, "nenhuma recomendação julgada — relevance_rate N/A com razão"
    return razao(sum(julgamentos), len(julgamentos), nome="relevance_rate")
