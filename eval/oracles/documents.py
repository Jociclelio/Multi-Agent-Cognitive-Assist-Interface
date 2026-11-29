"""Oráculo documental O01 (mapa etapa 8 §6; pesquisa 7a §3 — W01, F01/F10/F12/F24).

Implementação INDEPENDENTE: reimplementado a partir da especificação (JiWER
edit distance sobre transcrição humana, EM de número/sinal/unidade, ordem por
pares de blocos, resolução versão/página/bbox). Nada aqui importa código de
``eduagent/``.

Fórmulas essenciais (pesquisa 7a §O01):
- ``CER = (S_char + D_char + I_char) / |R_char|`` e ``WER`` análogo sobre
  palavras — podem EXCEDER 1 por inserções (sem truncamento);
- micro corpus: soma dos numeradores / soma dos comprimentos de referência,
  não média de porcentagens arredondadas;
- normalização congelada: NFC, fins de linha padronizados e regra explícita
  de espaços; acentos, sinais, expoentes, vírgula decimal, unidades e caixa
  PRESERVADOS (nada de lowercase/remoção de pontuação);
- referência vazia: taxa clássica indefinida (``value=null`` com razão) —
  inserções espúrias são reportadas separadamente, sem convenções do jiwer
  misturadas à taxa clássica;
- EM crítico = campos críticos exatos / campos críticos legíveis anotados
  (tupla valor/sinal/unidade/posição);
- ordem: pareamento de blocos ao ouro; taxa de inversão sobre pares com ordem
  definida; blocos ausentes/extras têm recall/precisão próprios;
- proveniência: refs resolvidas E corretas; página existente mas ERRADA falha.

Gates (PROPOSTOS do mapa §6, ensaio a congelar após o piloto — nunca
resultados): EM crítico ≥ .98 e refs 100%.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from eval.oracles._metrics import ORACLE_VERSION, razao

__all__ = [
    "GATES_PROPOSTOS",
    "BlocoOuro",
    "CamposCriticos",
    "DistanciaEdicao",
    "InversaoOrdem",
    "ResolucaoRefs",
    "avalia_ordem_blocos",
    "avalia_proveniencia",
    "bloco",
    "cer_wer",
    "em_critico",
    "micro_corpus",
    "normalizacao_estrita",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados medidos.
GATES_PROPOSTOS: dict[str, float] = {
    "em_critico_min": 0.98,
    "refs_resolvidas_corretas_min": 1.0,
}


# ---------------------------------------------------------------------------
# Normalização congelada (pesquisa 7a §O01)
# ---------------------------------------------------------------------------


def normalizacao_estrita(texto: str) -> str:
    """NFC + fins de linha padronizados + regra explícita de espaços.

    Preserva acentos, sinais, expoentes, vírgula decimal, unidades e caixa:
    NENHUMA transformação semântica (lowercase, remoção de pontuação/números)
    é aplicada. Runs de whitespace viram um único espaço e fins de linha são
    normalizados — regra fixada aqui para os dois lados do cotejo.
    """
    t = unicodedata.normalize("NFC", texto)
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    linhas = (" ".join(linha.split()) for linha in t.split("\n"))
    return "\n".join(linhas).strip()


@dataclass
class DistanciaEdicao:
    """S/D/I do alinhamento mínimo de Levenshtein sobre caracteres/palavras."""

    substituicoes: int
    delecoes: int
    insercoes: int
    comprimento_referencia: int
    classe: str  # "caracteres" | "palavras"

    @property
    def erros(self) -> int:
        return self.substituicoes + self.delecoes + self.insercoes

    @property
    def valor(self) -> float | None:
        """(S+D+I)/N — sem teto (pode exceder 1); None se N=0."""
        if self.comprimento_referencia == 0:
            return None
        return self.erros / self.comprimento_referencia

    @property
    def motivo_indeterminacao(self) -> str | None:
        if self.comprimento_referencia == 0:
            return (
                f"referência vazia em {self.classe}: taxa clássica "
                "(S+D+I)/N indefinida — inserções espúrias reportadas à "
                "parte, sem convenção do jiwer misturada (pesquisa 7a §O01)"
            )
        return None


def cer_wer(
    referencia: str, hipotese: str, *, por_palavras: bool = False
) -> DistanciaEdicao:
    """Alinha R e H por distância mínima de Levenshtein via JiWER.

    Normalização congelada aplicada aos dois lados ANTES do alinhamento.
    Para página realmente vazia (referência vazia) o valor vem ``None`` com
    razão — o chamador registra o diagnóstico de inserções espúrias à parte.
    """
    ref_n = normalizacao_estrita(referencia)
    hip_n = normalizacao_estrita(hipotese)
    if por_palavras:
        ref_tokens = ref_n.split() if ref_n else []
        hip_tokens = hip_n.split() if hip_n else []
    else:
        ref_tokens = list(ref_n)
        hip_tokens = list(hip_n)
    try:
        import jiwer  # dependência do grupo dev (mapa §2), pinada
    except ImportError as exc:  # pragma: no cover - ambiente sem dev deps
        raise RuntimeError(
            "jiwer ausente — instale o grupo dev (uv sync); O01 exige "
            "alinhamento de referência, não implementação ad hoc"
        ) from exc
    if por_palavras:
        resultado = jiwer.process_words(" ".join(ref_tokens), " ".join(hip_tokens))
    else:
        resultado = jiwer.process_characters(
            "".join(ref_tokens), "".join(hip_tokens)
        )
    return DistanciaEdicao(
        substituicoes=int(resultado.substitutions),
        delecoes=int(resultado.deletions),
        insercoes=int(resultado.insertions),
        comprimento_referencia=len(ref_tokens),
        classe="palavras" if por_palavras else "caracteres",
    )


def micro_corpus(
    resultados: list[DistanciaEdicao],
) -> DistanciaEdicao | None:
    """Micro: soma dos erros / soma dos comprimentos de referência.

    Não é média de porcentagens arredondadas (pesquisa 7a §O01). Retorna None
    quando não há unidades de referência alguma (todas vazias) — caso
    registrado com razão, não como CER 0.
    """
    validos = [r for r in resultados if r.comprimento_referencia > 0]
    if not validos:
        return None
    return DistanciaEdicao(
        substituicoes=sum(r.substituicoes for r in validos),
        delecoes=sum(r.delecoes for r in validos),
        insercoes=sum(r.insercoes for r in validos),
        comprimento_referencia=sum(r.comprimento_referencia for r in validos),
        classe="micro-" + "/".join(sorted({r.classe for r in validos})),
    )


# ---------------------------------------------------------------------------
# Fatos críticos: EM de número/sinal/unidade/posição
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CamposCriticos:
    """Campo crítico anotado: tupla (valor, sinal, unidade, posição)."""

    campo_id: str
    valor: str
    sinal: str  # "+", "-", "±", ...
    unidade: str
    posicao: str  # página/bloco/offset ou identificador de célula
    legivel: bool = True  # ilegível sai do denominador, não vira erro


def em_critico(
    ouro: list[CamposCriticos], extraidos: dict[str, CamposCriticos | None]
) -> tuple[float | None, str | None, dict[str, int]]:
    """``EM_crit = #campos críticos exatos / #campos críticos legíveis``.

    Compara a tupla completa valor/sinal/unidade/posição (fidelidade literal;
    normalização semântica é tarefa do O02). Campo legível ausente na saída
    (chave ausente ou ``None``) NÃO acerta — número trocado vale erro mesmo
    com CER excelente. Campos ilegíveis no ouro ficam fora do denominador.
    """
    legiveis = [c for c in ouro if c.legivel]
    exatos = 0
    detalhe = {"legiveis": len(legiveis), "exatos": 0, "ausentes": 0, "divergentes": 0}
    for campo in legiveis:
        extraido = extraidos.get(campo.campo_id)
        if extraido is None:
            detalhe["ausentes"] += 1
            continue
        if (extraido.valor, extraido.sinal, extraido.unidade, extraido.posicao) == (
            campo.valor,
            campo.sinal,
            campo.unidade,
            campo.posicao,
        ):
            exatos += 1
        else:
            detalhe["divergentes"] += 1
    detalhe["exatos"] = exatos
    valor, motivo = razao(exatos, len(legiveis), nome="em_critico")
    return valor, motivo, detalhe


# ---------------------------------------------------------------------------
# Ordem por pares de blocos
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BlocoOuro:
    """Bloco anotado no ouro, com ordem de leitura definida ou não."""

    bloco_id: str
    ordem: int | None  # None = sem ordem definida (não entra na taxa)
    bbox: tuple[float, float, float, float] | None = None


@dataclass
class InversaoOrdem:
    pares_comparaveis: int
    inversoes: int
    recall_blocos: float | None
    precision_blocos: float | None
    motivo_indeterminacao: str | None = None

    @property
    def taxa_inversao(self) -> float | None:
        """``I_order / #pares comparáveis`` (None se não há pares)."""
        if self.pares_comparaveis == 0:
            return None
        return self.inversoes / self.pares_comparaveis


def avalia_ordem_blocos(
    ouro: list[BlocoOuro],
    hipotese: dict[str, int | None],
) -> InversaoOrdem:
    """Ordem por pares de blocos (pesquisa 7a §O01).

    ``hipotese`` mapeia bloco_id → ordem na saída (ausente = bloco omitido;
    ``None`` = extra/sem ordem). Apenas pares com ordem definida em ambos os
    lados entram na taxa de inversão (pares discordantes, estilo Kendall);
    blocos ausentes/extras têm recall/precisão próprios para impedir ordem
    perfeita por omissão.
    """
    ouro_com_ordem = [b for b in ouro if b.ordem is not None]
    pareados = {
        b.bloco_id: (b.ordem, hipotese[b.bloco_id])
        for b in ouro_com_ordem
        if b.bloco_id in hipotese and hipotese[b.bloco_id] is not None
    }
    ids = sorted(pareados)
    inversoes = 0
    pares = 0
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            ordem_ouro_a, ordem_hip_a = pareados[a]
            ordem_ouro_b, ordem_hip_b = pareados[b]
            if (ordem_ouro_a < ordem_ouro_b) != (ordem_hip_a < ordem_hip_b):
                inversoes += 1
            pares += 1
    recuperados = sum(1 for b in ouro if b.bloco_id in hipotese)
    precision_den = sum(
        1
        for bloco_id in hipotese
        if any(b.bloco_id == bloco_id for b in ouro)
    )
    recall, r_motivo = razao(recuperados, len(ouro), nome="recall_blocos")
    precision, p_motivo = razao(precision_den, len(hipotese), nome="precision_blocos")
    motivo = r_motivo or p_motivo
    return InversaoOrdem(
        pares_comparaveis=pares,
        inversoes=inversoes,
        recall_blocos=recall,
        precision_blocos=precision,
        motivo_indeterminacao=motivo,
    )


# ---------------------------------------------------------------------------
# Proveniência: resolução versão/página/bbox
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ResolucaoRefs:
    emitidas: int
    resolvidas: int
    corretas: int

    @property
    def taxa_resolvidas(self) -> float | None:
        valor, _ = razao(self.resolvidas, self.emitidas, nome="refs_resolvidas")
        return valor

    @property
    def taxa_resolvidas_corretas(self) -> float | None:
        valor, _ = razao(self.corretas, self.emitidas, nome="refs_resolvidas_corretas")
        return valor


def avalia_proveniencia(
    refs_emitidas: list[dict[str, object]],
    snapshot: dict[str, dict[str, object]],
) -> ResolucaoRefs:
    """Resolve cada ref emitida no snapshot e compara versão/página/bbox.

    ``snapshot`` mapeia ref_id → metadados {versao, pagina, bbox}. Ref
    resolvível mas em página/bbox ERRADO não é correta (mapa §6: inserir
    página existente errada deve falhar). Ref não resolvível não sustenta
    claim e entra como não resolvida.
    """
    emitidas = len(refs_emitidas)
    resolvidas = 0
    corretas = 0
    for ref in refs_emitidas:
        meta = snapshot.get(str(ref.get("ref_id")))
        if meta is None:
            continue
        resolvidas += 1
        if (
            meta.get("versao") == ref.get("versao")
            and meta.get("pagina") == ref.get("pagina")
            and meta.get("bbox") == ref.get("bbox")
        ):
            corretas += 1
    return ResolucaoRefs(emitidas=emitidas, resolvidas=resolvidas, corretas=corretas)


def bloco(bloco_id: str, ordem: int | None = None) -> BlocoOuro:
    """Atalho de fixture para testes/controles (não faz parte do oráculo)."""
    return BlocoOuro(bloco_id=bloco_id, ordem=ordem)
