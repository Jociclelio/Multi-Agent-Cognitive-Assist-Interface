"""Compila o relatório da Fase 4, valida referências/layout e gera SHA-256 + ZIP."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

from verificar_documentos import ROOT, SUBMISSION_PDF, TEX_NAME, verify


def run(command: list[str], cwd: Path, env: dict[str, str]) -> str:
    result = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=180,
    )
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout + result.stderr


# Tolerância POSITIVA COMPLETA do BibTeX: o único caso aceito com bibtex em
# falha (returncode != 0) é o esqueleto sem ``\\cite``, e a aceitação exige que
# o .blg INTEIRO, até o EOF, case linha a linha com a gramática positiva abaixo
# — modelada sobre o caso positivo REAL capturado com BibTeX 0.99e (TeX Live
# 2026; esqueleto da Fase 4 sem ``\\cite``). Na ordem observada, o .blg real é:
#
#     This is BibTeX, Version 0.99e (TeX Live 2026/Arch Linux)
#     Capacity: max_strings=200000, hash_size=200000, hash_prime=170003
#     The top-level auxiliary file: fase4_relatorio_experimental.aux
#     The style file: plainnat.bst
#     I found no \citation commands---while reading file fase4_relatorio_experimental.aux
#     Database file #1: references.bib
#     You've used 0 entries,
#                 2773 wiz_defined-function locations,
#                 592 strings with 4878 characters,
#     and the built_in function-call counts, 33 in all, are:
#     = -- 0
#     ... (contagens de cada built-in, na ordem fixa da tabela do BibTeX) ...
#     write$ -- 7
#     (There was 1 error message)
#
# Os únicos campos volatilizados são caminhos de arquivo (.aux/.bst/.bib) e
# contagens numéricas. NÃO há lista negativa nem wildcard: qualquer linha
# desconhecida, ordem impossível, ocorrência extra ou conteúdo após o resumo é
# falha fatal (fail-closed por construção). O caso positivo REAL não contém
# nenhuma linha "Warning--"; portanto NENHUM padrão de aviso entra na gramática
# e qualquer "Warning--" no .blg é fatal — avisos só ocorrem no caminho trivial
# (returncode == 0), onde não chegam a este predicado.

_BIBTEX_BLG_VERSION_RE = re.compile(r"This is BibTeX, Version \d+(?:\.\d+)+[a-z]? \(.*\)")
_BIBTEX_BLG_CAPACITY_RE = re.compile(
    r"Capacity: max_strings=\d+, hash_size=\d+, hash_prime=\d+"
)
_BIBTEX_BLG_TOP_AUX_RE = re.compile(r"The top-level auxiliary file: .+")
_BIBTEX_BLG_STYLE_RE = re.compile(r"The style file: \S+\.bst")

# Diagnóstico ancorado no formato real integral: o sufixo após "---" é
# literalmente "while reading file <aux>"; sufixos arbitrários não casam.
_BIBTEX_BLG_DIAGNOSIS_RE = re.compile(
    r"I found no \\citation commands---while reading file \S+"
)
_BIBTEX_BLG_DATABASE_RE = re.compile(r"Database file #\d+: .+")

_BIBTEX_BLG_ENTRIES_RE = re.compile(r"You've used 0 entries,")
_BIBTEX_BLG_WIZ_RE = re.compile(r"\s+\d+ wiz_defined-function locations,")
_BIBTEX_BLG_STRINGS_RE = re.compile(r"\s+\d+ strings with \d+ characters,")
_BIBTEX_BLG_COUNTS_HEADER_RE = re.compile(
    r"and the built_in function-call counts, \d+ in all, are:"
)

# Tabela de built-ins do BibTeX 0.99e, na ordem exata impressa no .blg real
# (37 linhas de contagem "<nome> -- <dígito(s)>"); a tabela é estrutura fixa do
# BibTeX, não do estilo.
_BIBTEX_BUILTIN_NAMES = (
    "=",
    ">",
    "<",
    "+",
    "-",
    "*",
    ":=",
    "add.period$",
    "call.type$",
    "change.case$",
    "chr.to.int$",
    "cite$",
    "duplicate$",
    "empty$",
    "format.name$",
    "if$",
    "int.to.chr$",
    "int.to.str$",
    "missing$",
    "newline$",
    "num.names$",
    "pop$",
    "preamble$",
    "purify$",
    "quote$",
    "skip$",
    "stack$",
    "substring$",
    "swap$",
    "text.length$",
    "text.prefix$",
    "top$",
    "type$",
    "warning$",
    "while$",
    "width$",
    "write$",
)
_BIBTEX_BUILTIN_COUNT_LINE_RES = tuple(
    re.compile(re.escape(name) + r" -- \d+") for name in _BIBTEX_BUILTIN_NAMES
)

# Resumo: exatamente o literal singular do BibTeX 0.99e para 1 erro, e ele é a
# ÚLTIMA linha não vazia do arquivo. O plural "(There were N error messages)"
# é sempre fatal (N erros > 1 jamais é o caso tolerado — inclusive a forma
# malformada "(There were 1 error messages)").
_BIBTEX_BLG_SUMMARY = "(There was 1 error message)"
_BIBTEX_BLG_PLURAL_RE = re.compile(r"\(There were \d+ error messages?\)")


def _assert_bibtex_only_missing_citations(blg: str) -> None:
    """Exige que o .blg inteiro (até o EOF) case com a gramática positiva.

    A gramática é a estrutura completa do caso positivo real (esqueleto sem
    ``\\cite``), com apenas caminhos de arquivo e contagens volatilizados.
    Falha fatal (RuntimeError) se: o resumo singular não for a última linha
    não vazia; houver resumo plural, duplicado ou ausente; o diagnóstico não
    ocorrer exatamente 1 vez; ou qualquer linha desviar da gramática (linha
    desconhecida, ordem impossível, conteúdo após as estatísticas, .blg
    truncado, "Warning--" inesperado).
    """
    lines = blg.splitlines()
    # Descarta somente rastro de whitespace no fim do arquivo (newline final);
    # nada não-vazio além do resumo é tolerado.
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        raise RuntimeError(".blg vazio: sem conteúdo reconhecível")
    if lines[-1] != _BIBTEX_BLG_SUMMARY:
        raise RuntimeError(
            ".blg deve terminar com o resumo singular do BibTeX "
            f"{_BIBTEX_BLG_SUMMARY!r}; última linha não vazia: {lines[-1]!r}"
        )
    plural = _BIBTEX_BLG_PLURAL_RE.search(blg)
    if plural:
        raise RuntimeError(
            f"resumo plural no .blg é sempre fatal (tolerado somente 1 erro): "
            f"{plural.group(0)!r}"
        )
    if blg.count(_BIBTEX_BLG_SUMMARY) != 1:
        raise RuntimeError("resumo do BibTeX duplicado ou ausente no .blg")
    if sum(1 for line in lines if _BIBTEX_BLG_DIAGNOSIS_RE.fullmatch(line)) != 1:
        raise RuntimeError(
            "diagnóstico 'I found no \\citation commands' ausente ou duplicado no .blg"
        )

    body = lines[:-1]
    cursor = 0

    def expect(pattern: re.Pattern[str], stage: str) -> None:
        nonlocal cursor
        line = body[cursor] if cursor < len(body) else ""
        if not pattern.fullmatch(line):
            raise RuntimeError(
                f".blg fora da gramática positiva na etapa {stage!r} "
                f"(linha {cursor + 1}): {line!r}"
            )
        cursor += 1

    expect(_BIBTEX_BLG_VERSION_RE, "cabeçalho: versão do BibTeX")
    expect(_BIBTEX_BLG_CAPACITY_RE, "cabeçalho: capacidade")
    expect(_BIBTEX_BLG_TOP_AUX_RE, "cabeçalho: arquivo auxiliar")
    expect(_BIBTEX_BLG_STYLE_RE, "cabeçalho: arquivo de estilo")
    expect(_BIBTEX_BLG_DIAGNOSIS_RE, "diagnóstico de ausência de citações")
    expect(_BIBTEX_BLG_DATABASE_RE, "arquivo de base de dados")
    while cursor < len(body) and _BIBTEX_BLG_DATABASE_RE.fullmatch(body[cursor]):
        cursor += 1
    expect(_BIBTEX_BLG_ENTRIES_RE, "estatísticas: entradas")
    expect(_BIBTEX_BLG_WIZ_RE, "estatísticas: funções wiz_defined")
    expect(_BIBTEX_BLG_STRINGS_RE, "estatísticas: strings")
    expect(_BIBTEX_BLG_COUNTS_HEADER_RE, "estatísticas: cabeçalho de contagens")
    for name, pattern in zip(_BIBTEX_BUILTIN_NAMES, _BIBTEX_BUILTIN_COUNT_LINE_RES):
        expect(pattern, f"estatísticas: contagem de {name!r}")
    if cursor != len(body):
        raise RuntimeError(
            "conteúdo inesperado após as estatísticas do BibTeX "
            f"(linha {cursor + 1}): {body[cursor]!r}"
        )


def run_bibtex_tolerant(bibtex_bin: str, base: str, out: Path, env: dict[str, str]) -> None:
    """Executa o bibtex tolerando exclusivamente a ausência de comandos de citação.

    O esqueleto da Fase 4 (pré-redação) pode não ter nenhum ``\\cite``; nesse caso
    o bibtex termina com o diagnóstico "I found no \\citation commands" mas ainda
    grava um .bbl vazio válido. A tolerância é positiva e completa: aceita somente
    o .blg que case, por inteiro até o EOF, com a gramática do caso positivo real
    (resumo singular como última linha não vazia, diagnóstico de ausência de
    citações exatamente 1 vez, estatísticas na ordem observada). Qualquer desvio
    — resumo plural, resumo duplicado, linha desconhecida, ordem impossível,
    conteúdo após as estatísticas, .blg truncado ou aviso inesperado — torna a
    falha fatal. Avisos (returncode 0) seguem o caminho trivial; citações
    indefinidas são capturadas depois por compile_report no log do pdflatex.
    """
    result = subprocess.run(
        [bibtex_bin, base],
        cwd=out,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=180,
    )
    if result.returncode == 0:
        return
    blg = (out / (base + ".blg")).read_text(errors="replace")
    try:
        _assert_bibtex_only_missing_citations(blg)
    except RuntimeError as exc:
        raise RuntimeError(
            str(exc) + "\n" + result.stdout + result.stderr + "\n-- bibtex blg --\n" + blg
        ) from exc


def compile_report(out: Path, env: dict[str, str]) -> tuple[str, int]:
    """Compila pdflatex -> bibtex -> pdflatex -> pdflatex e valida o log."""
    pdflatex_bin = shutil.which("pdflatex")
    bibtex_bin = shutil.which("bibtex")
    if not (pdflatex_bin and bibtex_bin):
        raise RuntimeError(
            "pdflatex/bibtex não encontrados no PATH deste ambiente. Execute "
            "`python3 fase4/scripts/gerar_entrega.py` em um ambiente com TeX Live "
            "(pdflatex + bibtex) instalado."
        )

    command = [
        pdflatex_bin,
        "-interaction=nonstopmode",
        "-halt-on-error",
        f"-output-directory={out}",
        TEX_NAME,
    ]
    run(command, ROOT, env)
    run_bibtex_tolerant(bibtex_bin, TEX_NAME.removesuffix(".tex"), out, env)
    run(command, ROOT, env)
    run(command, ROOT, env)

    log = (out / (TEX_NAME.removesuffix(".tex") + ".log")).read_text(errors="replace")
    bad = [
        "undefined citations",
        "undefined references",
        "There were undefined",
        "Overfull \\hbox",
        "Overfull \\vbox",
    ]
    if any(term in log for term in bad):
        raise RuntimeError("Compilação com referências/layout pendentes; consultar log:\n" + log)

    page_match = re.search(r"Output written on .*?\((\d+)\s+pages?", log, re.DOTALL)
    total_pages = int(page_match.group(1)) if page_match else 0
    if total_pages == 0:
        raise RuntimeError("Não foi possível determinar o total de páginas do PDF.")
    return log, total_pages


def build(smoke: bool = False) -> None:
    # A validação documental é gravada uma única vez, após a compilação
    # bem-sucedida e com os metadados de compilação (correção ACHADO-2:
    # escrita duplicada de verificacao_documental.json removida).
    verification = verify(check_delivery=False)

    approved_parent = Path("/tmp/opencode")
    approved_parent.mkdir(parents=True, exist_ok=True)
    if smoke:
        # Build de prova: diretório fixo e persistente em /tmp/opencode (evidência);
        # nada é gravado em fase4/.
        out = approved_parent / "fase4-smoke"
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        env = os.environ.copy()
        env["BIBINPUTS"] = str(ROOT) + os.pathsep + env.get("BIBINPUTS", "")
        log, total_pages = compile_report(out, env)
        print(
            json.dumps(
                {
                    "status": "passed",
                    "mode": "smoke",
                    "pdf": str(out / (TEX_NAME.removesuffix(".tex") + ".pdf")),
                    "log": str(out / (TEX_NAME.removesuffix(".tex") + ".log")),
                    "total_pages": total_pages,
                    "placeholders_pending": verification["pending_sections"],
                    "note": "PDF de smoke em /tmp/opencode/fase4-smoke; nenhum artefato gravado em fase4/.",
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    with tempfile.TemporaryDirectory(prefix="eduagent-fase4-", dir=approved_parent) as temp:
        out = Path(temp)
        env = os.environ.copy()
        env["BIBINPUTS"] = str(ROOT) + os.pathsep + env.get("BIBINPUTS", "")

        log, total_pages = compile_report(out, env)
        shutil.copy2(out / (TEX_NAME.removesuffix(".tex") + ".pdf"), ROOT / "fase4_relatorio_experimental.pdf")

    submission = ROOT / SUBMISSION_PDF
    shutil.copy2(ROOT / "fase4_relatorio_experimental.pdf", submission)

    verification = verify(check_delivery=False)
    verification["compilation"] = (
        "pdflatex + bibtex + pdflatex ×2; sem referência indefinida ou overfull"
    )
    verification["total_pages"] = total_pages
    (ROOT / "verificacao_documental.json").write_text(
        json.dumps(verification, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    payload = [
        ROOT / TEX_NAME,
        ROOT / "references.bib",
        ROOT / "fase4_relatorio_experimental.pdf",
        submission,
        ROOT / "template-fase4.tex",
        ROOT / "MO810_2026-Fase4.pdf",
        ROOT / "README-entrega.md",
        ROOT / "verificacao_documental.json",
        *sorted((ROOT / "scripts").glob("*.py")),
    ]
    files = {"fase4/" + str(p.relative_to(ROOT)): p for p in payload}
    digests = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in files.items()
    }
    sums = "".join(f"{digest}  {name}\n" for name, digest in sorted(digests.items()))
    (ROOT / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")

    target = ROOT / "eduagent_fase4_entrega.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in sorted(files.items()):
            archive.write(path, name)
        archive.writestr("fase4/SHA256SUMS.txt", sums)

    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None, "CRC incorreto no ZIP"
        for name, digest in digests.items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == digest, name

    verified = verify(check_delivery=True)
    print(
        json.dumps(
            {
                "status": "passed",
                "pdf": str(submission),
                "total_pages": total_pages,
                "zip": str(target),
                "archive_files": len(files) + 1,
                "sha256_verified": len(digests),
                "documentation": verified,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Compila apenas em /tmp/opencode para provar o pipeline; não grava artefatos em fase4/.",
    )
    args = parser.parse_args()
    build(smoke=args.smoke)
