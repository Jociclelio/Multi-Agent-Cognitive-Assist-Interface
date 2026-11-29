"""Schemas JSON estritos dos registros do harness (mapa etapa 8, §3).

Cinco registros — ``CaseRecord`` (§3.1), ``GoldRecord`` (§3.2),
``RunRecord`` (§3.3), ``MetricRecord`` e ``AnnotationRecord`` (§3.4) — com
``additionalProperties: false`` (campos extras proibidos), IDs estáveis e refs
content-addressed (``sha256:...``). Arquivos binários/corpus restrito ficam
FORA de JSONL (mapa §3).

A validação combina duas camadas:

1. **Estrutural** — JSON Schema draft 2020-12 via ``jsonschema`` (grupo
   ``dev``); erro rejeita o documento com caminho e causa claros.
2. **Semântica** — regras do mapa que o JSON Schema não expressa:
   ``MetricRecord`` com ``value=null`` exige ``missing_reason``;
   ``eligible=false`` também exige ``missing_reason``;
   ``denominator=0`` proíbe ``value`` não-nulo (nunca zero automático);
   ``infinite=true`` exige ``value=null`` (a infinidade é serializada como
   flag, nunca JSON Infinity); exatamente um de ``output_id``/``failure_id``;
   ``AnnotationRecord`` exige ``start <= end`` nos spans.

A captura do dataset e o auditor de parentesco vivem em ``eval/audit.py`` e
``eval/capture.py`` (task 002).

Nenhum valor aqui é resultado medido; thresholds do mapa são propostos.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import best_match

__all__ = [
    "RECORD_SCHEMAS",
    "SCHEMA_DIR",
    "RecordValidationError",
    "iter_record_fixtures",
    "load_schema",
    "validate_document",
    "validate_record_fixtures",
]

#: Diretório dos arquivos de schema (mapa §3), relativo a este pacote.
SCHEMA_DIR = Path(__file__).resolve().parent

#: Tipos de registro do mapa §3 e seus arquivos de schema.
RECORD_SCHEMAS: dict[str, str] = {
    "case": "case-record.schema.json",
    "gold": "gold-record.schema.json",
    "run": "run-record.schema.json",
    "metric": "metric-record.schema.json",
    "annotation": "annotation-record.schema.json",
}

_SCHEMA_CACHE: dict[str, dict[str, Any]] = {}


class RecordValidationError(ValueError):
    """Documento rejeitado por schema estrito ou regra semântica do mapa §3.

    A mensagem indica o tipo de registro, o caminho JSON do problema e a
    causa — "documento inválido rejeitado com erro claro" (task 002).
    """


def load_schema(record_type: str) -> dict[str, Any]:
    """Carrega (com cache) o schema estrito do tipo de registro informado."""
    try:
        filename = RECORD_SCHEMAS[record_type]
    except KeyError:
        raise RecordValidationError(
            f"tipo de registro desconhecido: {record_type!r} "
            f"(esperados: {sorted(RECORD_SCHEMAS)})"
        ) from None
    if filename not in _SCHEMA_CACHE:
        path = SCHEMA_DIR / filename
        _SCHEMA_CACHE[filename] = json.loads(path.read_text(encoding="utf-8"))
    return _SCHEMA_CACHE[filename]


def _semantic_checks(record_type: str, document: Mapping[str, Any]) -> None:
    """Regras do mapa §3 que o JSON Schema não expressa (ver docstring)."""
    if record_type == "metric":
        value = document.get("value")
        if value is None and not document.get("missing_reason"):
            raise RecordValidationError(
                "MetricRecord inválido em missing_reason: value=null exige "
                "missing_reason não vazio (mapa §3.4: value=null se "
                "indefinida, nunca zero automático)"
            )
        if document.get("eligible") is False and not document.get("missing_reason"):
            raise RecordValidationError(
                "MetricRecord inválido em missing_reason: eligible=false "
                "exige missing_reason não vazio (mapa §3.4: registrar por "
                "que a métrica é inelegível, nunca silenciar)"
            )
        denominator = document.get("denominator")
        if denominator == 0 and value is not None:
            raise RecordValidationError(
                "MetricRecord inválido em value: denominator=0 exige "
                "value=null (mapa §3.4: value nunca vira zero automático)"
            )
        if document.get("infinite") and value is not None:
            raise RecordValidationError(
                "MetricRecord inválido em value: infinite=true exige "
                "value=null (mapa §3.4: serializar flag, não JSON Infinity)"
            )
        has_output = "output_id" in document
        has_failure = "failure_id" in document
        if has_output and has_failure:
            raise RecordValidationError(
                "MetricRecord inválido em output_id/failure_id: exatamente um "
                "deles deve estar presente (mapa §3.4: output_id/failure_id)"
            )
    if record_type == "annotation":
        for i, span in enumerate(document.get("spans") or ()):
            if span["start"] > span["end"]:
                raise RecordValidationError(
                    f"AnnotationRecord inválido em spans[{i}]: start > end "
                    f"({span['start']} > {span['end']})"
                )


def validate_document(record_type: str, document: Any) -> None:
    """Valida ``document`` contra o schema estrito de ``record_type``.

    Levanta :class:`RecordValidationError` com mensagem clara (caminho JSON e
    causa) em caso de rejeição; retorna None quando válido.
    """
    schema = load_schema(record_type)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    error = best_match(validator.iter_errors(document))
    if error is not None:
        path = "$" + "".join(
            f"[{part!r}]" if isinstance(part, int) else f".{part}"
            for part in error.absolute_path
        )
        raise RecordValidationError(
            f"{record_type} inválido em {path}: {error.message}"
        )
    if not isinstance(document, Mapping):
        raise RecordValidationError(
            f"{record_type} inválido: documento não é um objeto JSON"
        )
    _semantic_checks(record_type, document)


# ---------------------------------------------------------------------------
# Fixtures de schema (positivas e negativas) — usadas pelos testes e pelo CLI
# ---------------------------------------------------------------------------

_FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "records"
_POSITIVE_DIR = _FIXTURE_DIR / "positivos"
_NEGATIVE_DIR = _FIXTURE_DIR / "negativos"

#: Prefixo do nome de arquivo -> tipo de registro (ex.: ``case-positivo.json``).
_FIXTURE_TYPE_PREFIXES: tuple[tuple[str, str], ...] = tuple(
    (f"{record_type}-", record_type) for record_type in sorted(RECORD_SCHEMAS)
)


def _record_type_of(path: Path) -> str:
    name = path.name
    for prefix, record_type in _FIXTURE_TYPE_PREFIXES:
        if name.startswith(prefix):
            return record_type
    raise RecordValidationError(
        f"fixture de registro sem tipo reconhecível: {path.name} "
        f"(prefixos esperados: {[p for p, _ in _FIXTURE_TYPE_PREFIXES]})"
    )


def iter_record_fixtures(directory: Path) -> list[tuple[Path, str, dict[str, Any]]]:
    """Lista fixtures ``*.json`` como ``(caminho, tipo, documento)``."""
    fixtures: list[tuple[Path, str, dict[str, Any]]] = []
    for path in sorted(directory.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        fixtures.append((path, _record_type_of(path), document))
    return fixtures


def validate_record_fixtures(records_dir: Path | None = None) -> list[str]:
    """Valida o diretório de fixtures de registros (mapa §3).

    Positivas devem passar; negativas devem ser rejeitadas com erro claro.
    Retorna uma lista de problemas (vazia = tudo conforme).
    """
    records_dir = records_dir if records_dir is not None else _FIXTURE_DIR
    problems: list[str] = []
    positive_dir = records_dir / "positivos"
    negative_dir = records_dir / "negativos"
    if not positive_dir.is_dir() or not negative_dir.is_dir():
        return [f"diretórios de fixtures de registros ausentes em {records_dir}"]
    for path, record_type, document in iter_record_fixtures(positive_dir):
        try:
            validate_document(record_type, document)
        except RecordValidationError as exc:
            problems.append(f"fixture positiva rejeitada: {path.name}: {exc}")
    for path, record_type, document in iter_record_fixtures(negative_dir):
        try:
            validate_document(record_type, document)
        except RecordValidationError:
            continue  # rejeição com erro claro é o comportamento esperado
        problems.append(
            f"fixture negativa aceita (deveria ser rejeitada): {path.name}"
        )
    return problems
