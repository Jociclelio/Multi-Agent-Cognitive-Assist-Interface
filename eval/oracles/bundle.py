"""Oráculo de bundle/entrega O18 (mapa etapa 8 §6/§12; pesquisa 7a §9 — W12).

Implementação INDEPENDENTE. Nada importa código de ``eduagent/``; a
verificação de instalação é LÓGICA por status declarados — NÃO apaga
arquivos nem executa instalação real aqui (a execução smoke em ambiente
limpo é orquestrada pela camada de runner/campanha, tasks 005/009+).

Método (pesquisa 7a §O18):
- Inventário: compara arquivos/hashes esperados com o bundle — recomputar
  SHA-256 local sobre BYTES; manifesto autodeclarado não substitui a
  inspeção. Lock sozinho não inclui pesos/binários/OCR nem prova bundle
  offline.
- Instalação offline limpa: ambiente com rede bloqueada + cache/bundle
  declarado; ``reproduction_success = #ambientes que passam todos os checks
  / #ambientes elegíveis ensaiados``; remover peso/OCR/lock ou alterar hash
  deve falhar o diagnóstico (não-sucesso), nunca passar por omissão.
- Smoke: ingestão→RAG→prática/pausa/restart→assessment/estado→solver→ICS→
  trace; step ausente não é sucesso.
- Backup/restore: com escritores fechados/conjunto consistente, comparar
  snapshots lógicos e originais antes/após restore em diretório novo,
  integridade/FKs, replay, fontes/citações, projeções, agenda/UIDs e
  recibos. DB aberto copiado SEM WAL é fixture negativa, não backup aceito
  (``sqlitewal``); não exigir arquivo SQLite byte a byte igual após
  checkpoint — exigir conteúdo/versionamento e hashes de artefatos
  imutáveis.

Gate PROPOSTO (mapa §6): todos requeridos e restore/smoke íntegros.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "GATES_PROPOSTOS",
    "AmbienteOffline",
    "ResultadoInventario",
    "ResultadoRestore",
    "reproduction_success",
    "smoke_offline",
    "verifica_inventario",
    "verifica_restore",
]

#: Gates PROPOSTOS (mapa §6) — thresholds de ensaio, não resultados.
GATES_PROPOSTOS: dict[str, float] = {
    "reproduction_success_min": 1.0,
    "restore_integro_min": 1.0,
}

#: Etapas do smoke offline do mapa §6 (todas exigidas — W12).
ETAPAS_SMOKE = (
    "ingestao",
    "rag",
    "pratica_pausa_restart",
    "assessment_estado",
    "solver",
    "ics",
    "trace",
)


@dataclass
class ResultadoInventario:
    esperados: int
    corretos: int
    ausentes: list[str] = field(default_factory=list)
    divergentes: list[str] = field(default_factory=list)
    extras: list[str] = field(default_factory=list)

    @property
    def integro(self) -> bool:
        return not (self.ausentes or self.divergentes or self.extras)


def _sha256_arquivo(caminho: Path) -> str:
    digest = hashlib.sha256()
    with caminho.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verifica_inventario(
    inventario: dict[str, str], diretorio: Path | str
) -> ResultadoInventario:
    """Recomputa SHA-256 local sobre bytes e compara ao inventário esperado.

    ``inventario``: relpath → sha256 publicado (mapa §6: hash publicado é
    ESPERADO; recomputar localmente). Hash divergente, arquivo ausente ou
    EXTRA (não declarado) invalida o bundle — checksum/integridade não
    revela omissão sem inventário.
    """
    diretorio = Path(diretorio)
    resultado = ResultadoInventario(esperados=len(inventario), corretos=0)
    for relpath, hash_esperado in sorted(inventario.items()):
        caminho = diretorio / relpath
        if not caminho.is_file():
            resultado.ausentes.append(relpath)
            continue
        if _sha256_arquivo(caminho) != hash_esperado:
            resultado.divergentes.append(relpath)
        else:
            resultado.corretos += 1
    declarados = set(inventario)
    for caminho in sorted(diretorio.rglob("*")):
        if caminho.is_file():
            relativo = caminho.relative_to(diretorio).as_posix()
            if relativo not in declarados:
                resultado.extras.append(relativo)
    return resultado


@dataclass(frozen=True)
class AmbienteOffline:
    """Status lógico de um ambiente de instalação (mapa §6/pesquisa 7a §O18)."""

    ambiente_id: str
    rede_bloqueada: bool
    cache_bundle_declarado: bool
    doctor_ok: bool
    smoke: dict[str, bool]  # etapa → passo executado com sucesso
    diagnostico_detectou_remocao: bool | None = None
    # Instalação de mutante (peso/OCR/lock removido ou hash alterado): True
    # quando o diagnóstico detectou a remoção e NÃO anunciou sucesso.
    # Verificação LÓGICA de status — não há apagamento físico aqui.


def smoke_offline(ambiente: AmbienteOffline) -> tuple[bool, list[str]]:
    """Smoke completo offline: TODAS as etapas exigidas (mapa §6/W12).

    Etapa ausente/falha → sucesso negado com lista clara (não anunciar
    sucesso sem check — mapa §6 do fluxo W12).
    """
    faltando = [
        etapa
        for etapa in ETAPAS_SMOKE
        if not ambiente.smoke.get(etapa, False)
    ]
    return (not faltando), [f"etapa ausente/falha no smoke: {e}" for e in faltando]


def reproduction_success(ambientes: list[AmbienteOffline]) -> tuple[float | None, str | None]:
    """``#ambientes que passam todos os checks / #ambientes elegíveis ensaiados``.

    Aprovação NUNCA por omissão: o controle mutante do diagnóstico DEVE ter
    sido executado e se comportado corretamente
    (``diagnostico_detectou_remocao is True`` — detectou a remoção do mutante
    e não anunciou sucesso). ``None`` (controle não executado) NÃO aprova;
    a validação de que o controle rodou em cada camada de campanha (005/006)
    não substitui o check aqui.
    """
    if not ambientes:
        return None, "nenhum ambiente ensaiado — reproduction_success N/A com razão"
    aprovados = 0
    for ambiente in ambientes:
        smoke_ok, _ = smoke_offline(ambiente)
        if (
            ambiente.rede_bloqueada
            and ambiente.cache_bundle_declarado
            and ambiente.doctor_ok
            and smoke_ok
            and ambiente.diagnostico_detectou_remocao is True
        ):
            aprovados += 1
    return aprovados / len(ambientes), None


@dataclass
class ResultadoRestore:
    snapshot_logico_igual: bool
    fks_integras: bool
    replay_completo: bool
    artefatos_hashes_iguais: bool
    wal_presente: bool
    uids_agenda_preservados: bool
    violacoes: list[str] = field(default_factory=list)

    @property
    def integro(self) -> bool:
        return not self.violacoes


def verifica_restore(
    *,
    snapshot_antes: dict[str, list[tuple[object, ...]]],
    snapshot_depois: dict[str, list[tuple[object, ...]]],
    fks_integras: bool,
    replay_completo: bool,
    hashes_artefatos_antes: dict[str, str],
    hashes_artefatos_depois: dict[str, str],
    wal_presente_no_backup: bool,
    uids_agenda_antes: list[str],
    uids_agenda_depois: list[str],
) -> ResultadoRestore:
    """Restore íntegro por snapshot lógico/FK/artefatos (pesquisa 7a §O18).

    - snapshot LÓGICO (tabelas → linhas) comparado por conteúdo, não byte a
      byte (checkpoint pode reorganizar páginas);
    - DB copiado sem WAL é fixture NEGATIVA — backup não aceito;
    - hashes de artefatos IMUTÁVEIS devem ser iguais;
    - tombstones aplicados antes do restore é checagem do O16/exclusão
      (mapa §12); aqui confere-se replay, fontes/citações e recibos via
      snapshot e replay_completo.
    """
    violacoes: list[str] = []
    tabelas_iguais = set(snapshot_antes) == set(snapshot_depois) and all(
        sorted(map(repr, snapshot_antes[t])) == sorted(map(repr, snapshot_depois.get(t, [])))
        for t in snapshot_antes
    )
    if not tabelas_iguais:
        violacoes.append("snapshot lógico diverge após restore (conteúdo/versionamento)")
    if not fks_integras:
        violacoes.append("integridade FK violada após restore")
    if not replay_completo:
        violacoes.append("replay incompleto após restore")
    if hashes_artefatos_antes != hashes_artefatos_depois:
        violacoes.append("hashes de artefatos imutáveis divergem após restore")
    if not wal_presente_no_backup:
        violacoes.append(
            "backup sem WAL — DB aberto copiado sem WAL é fixture negativa, "
            "não backup aceito (sqlitewal/pesquisa 7a §O18)"
        )
    if uids_agenda_antes != uids_agenda_depois:
        violacoes.append("UIDs da agenda não preservados após restore")
    return ResultadoRestore(
        snapshot_logico_igual=tabelas_iguais,
        fks_integras=fks_integras,
        replay_completo=replay_completo,
        artefatos_hashes_iguais=hashes_artefatos_antes == hashes_artefatos_depois,
        wal_presente=wal_presente_no_backup,
        uids_agenda_preservados=uids_agenda_antes == uids_agenda_depois,
        violacoes=violacoes,
    )
