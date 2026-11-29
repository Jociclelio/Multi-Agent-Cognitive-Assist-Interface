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


# Tolerância POSITIVA por TEMPLATE LITERAL do .blg real: o único caso aceito
# com bibtex em falha (returncode != 0) é o esqueleto sem ``\\cite``, e a
# aceitação exige que o conteúdo BRUTO do .blg (sem nenhuma normalização) case
# por INTEIRO, na ordem, com o template literal abaixo — copiado linha a linha
# do .blg positivo REAL capturado com BibTeX 0.99e (TeX Live 2026/Arch Linux;
# esqueleto da Fase 4 sem ``\\cite``, estilo plainnat). O .blg real observado
# tem 48 linhas, terminador LF, newline final e nenhuma linha em branco:
#
#     This is BibTeX, Version 0.99e (TeX Live 2026/Arch Linux)
#     Capacity: max_strings=200000, hash_size=200000, hash_prime=170003
#     The top-level auxiliary file: <caminho do .aux>
#     The style file: plainnat.bst
#     I found no \citation commands---while reading file <caminho do .aux>
#     Database file #1: <caminho do .bib>
#     You've used 0 entries,
#                 2773 wiz_defined-function locations,
#                 592 strings with 4878 characters,
#     and the built_in function-call counts, 33 in all, are:
#     = -- 0
#     ... (as 37 contagens de built-in, com os valores REAIS observados) ...
#     write$ -- 7
#     (There was 1 error message)
#
# Os ÚNICOS campos voláteis são os caminhos de arquivo ecoados pelo BibTeX
# (.aux na linha 3 e no diagnóstico; .bib na linha "Database file #1"),
# substituídos pelo placeholder {caminho} → padrão [^ \r\n]+ (caminhos SEM
# espaço). Todo o restante é literal: banner/versão, capacidades, contagens do
# cabeçalho de estatísticas, as 37 linhas de contagem de built-ins (nomes,
# ordem e valores) e o resumo singular. NÃO há wildcard, lista negativa nem
# campo permissivo: qualquer desvio — banner/versão alterados, "Database file
# #2"/"#999", segundo "#1", capacidades diferentes, header de contagens
# divergente, contagem de built-in diferente, linha em branco (no meio ou no
# fim), CRLF, EOF sem newline final, linha desconhecida, ordem impossível,
# ocorrência extra, "Warning--" ou conteúdo após o resumo — é falha fatal
# (fail-closed por construção). O caso positivo REAL não contém nenhuma linha
# "Warning--"; avisos só ocorrem no caminho trivial (returncode == 0), onde
# não chegam a este predicado.
#
# CUSTO DELIBERADO da filosofia fail-closed (declarado, aceito):
#   - Atualização do TeX Live / BibTeX que altere banner, versão ou formato do
#     .blg → build fatal até o template ser re-gerado a partir do novo .blg
#     real;
#   - Mudança de .bst (ou de opções que alterem as estatísticas/contagens do
#     .blg) → build fatal até o template ser re-gerado;
#   - Caminho de arquivo (.aux/.bib) COM ESPAÇO → rejeitado (limitação
#     declarada; caminhos com espaço tornam o build fatal — a entrega usa
#     caminhos sem espaço).
# Re-geração do template: rodar o smoke do esqueleto, capturar o .blg real e
# substituir este literal (apenas inserindo {caminho} nos ecos de caminho).

_BLG_PATH_PLACEHOLDER = "{caminho}"
# Caminho arbitrário sem espaço e sem terminador (fail-closed: espaço no
# caminho é rejeitado — limitação declarada no comentário do template).
_BLG_PATH_PATTERN = r"[^ \r\n]+"

# Template literal do .blg positivo real (48 linhas, na ordem observada).
_BIBTEX_BLG_TEMPLATE = (
    "This is BibTeX, Version 0.99e (TeX Live 2026/Arch Linux)\n"
    "Capacity: max_strings=200000, hash_size=200000, hash_prime=170003\n"
    "The top-level auxiliary file: {caminho}\n"
    "The style file: plainnat.bst\n"
    "I found no \\citation commands---while reading file {caminho}\n"
    "Database file #1: {caminho}\n"
    "You've used 0 entries,\n"
    "            2773 wiz_defined-function locations,\n"
    "            592 strings with 4878 characters,\n"
    "and the built_in function-call counts, 33 in all, are:\n"
    "= -- 0\n"
    "> -- 0\n"
    "< -- 0\n"
    "+ -- 0\n"
    "- -- 0\n"
    "* -- 2\n"
    ":= -- 10\n"
    "add.period$ -- 0\n"
    "call.type$ -- 0\n"
    "change.case$ -- 0\n"
    "chr.to.int$ -- 0\n"
    "cite$ -- 0\n"
    "duplicate$ -- 0\n"
    "empty$ -- 1\n"
    "format.name$ -- 0\n"
    "if$ -- 1\n"
    "int.to.chr$ -- 1\n"
    "int.to.str$ -- 1\n"
    "missing$ -- 0\n"
    "newline$ -- 8\n"
    "num.names$ -- 0\n"
    "pop$ -- 0\n"
    "preamble$ -- 1\n"
    "purify$ -- 0\n"
    "quote$ -- 0\n"
    "skip$ -- 1\n"
    "stack$ -- 0\n"
    "substring$ -- 0\n"
    "swap$ -- 0\n"
    "text.length$ -- 0\n"
    "text.prefix$ -- 0\n"
    "top$ -- 0\n"
    "type$ -- 0\n"
    "warning$ -- 0\n"
    "while$ -- 0\n"
    "width$ -- 0\n"
    "write$ -- 7\n"
    "(There was 1 error message)"
)

def _blg_line_pattern(line: str) -> re.Pattern[str]:
    fragments = line.split(_BLG_PATH_PLACEHOLDER)
    pattern = _BLG_PATH_PATTERN.join(re.escape(fragment) for fragment in fragments)
    return re.compile(pattern)


_BIBTEX_BLG_TEMPLATE_LINE_RES = tuple(
    _blg_line_pattern(line) for line in _BIBTEX_BLG_TEMPLATE.split("\n")
)


def _assert_bibtex_only_missing_citations(blg: str) -> None:
    """Exige que o conteúdo BRUTO do .blg case por inteiro com o template literal.

    O template é a cópia literal do .blg positivo real (esqueleto sem
    ``\\cite``, BibTeX 0.99e, TeX Live 2026, estilo plainnat); os únicos
    campos voláteis são os caminhos de arquivo ecoados pelo BibTeX. A
    validação é feita SEM qualquer normalização: terminador CRLF é fatal, EOF
    sem newline final é fatal e linha em branco (no meio ou no fim) é fatal.
    Falha fatal (RuntimeError) também para: contagem de linhas diferente de 48
    ou qualquer linha desviando do template (banner/versão alterados,
    "Database file" diferente de exatamente um "#1", capacidades diferentes,
    header de contagens divergente, contagem de built-in diferente, linha
    desconhecida, ordem impossível, "Warning--", conteúdo após o resumo,
    .blg truncado).
    """
    if "\r" in blg:
        raise RuntimeError(
            ".blg com terminador CR/CRLF: fail-closed; o .blg real do BibTeX "
            "0.99e usa somente LF"
        )
    if not blg.endswith("\n"):
        raise RuntimeError(
            ".blg sem newline final (EOF sem LF): fail-closed; o .blg real do "
            "BibTeX 0.99e termina com LF"
        )
    blg_lines = blg.split("\n")
    blg_lines.pop()  # entrada vazia gerada pelo newline final obrigatório
    blank = next((i + 1 for i, line in enumerate(blg_lines) if line == ""), None)
    if blank is not None:
        raise RuntimeError(
            f".blg com linha em branco (linha {blank}): fail-closed; o .blg "
            "real do BibTeX 0.99e não tem linhas em branco"
        )
    if len(blg_lines) != len(_BIBTEX_BLG_TEMPLATE_LINE_RES):
        raise RuntimeError(
            f".blg com {len(blg_lines)} linhas; o template literal do caso "
            f"positivo real tem {len(_BIBTEX_BLG_TEMPLATE_LINE_RES)}"
        )
    for number, (line, pattern, template_line) in enumerate(
        zip(blg_lines, _BIBTEX_BLG_TEMPLATE_LINE_RES, _BIBTEX_BLG_TEMPLATE.split("\n")),
        start=1,
    ):
        if not pattern.fullmatch(line):
            raise RuntimeError(
                f".blg fora do template literal do caso positivo real na linha "
                f"{number}: {line!r} (esperado: {template_line!r})"
            )


def run_bibtex_tolerant(bibtex_bin: str, base: str, out: Path, env: dict[str, str]) -> None:
    """Executa o bibtex tolerando exclusivamente a ausência de comandos de citação.

    O esqueleto da Fase 4 (pré-redação) pode não ter nenhum ``\\cite``; nesse caso
    o bibtex termina com o diagnóstico "I found no \\citation commands" mas ainda
    grava um .bbl vazio válido. A tolerância é um TEMPLATE LITERAL do .blg
    positivo real: aceita somente o .blg cujo conteúdo bruto case, por inteiro
    e sem normalização, com o template capturado do caso positivo real (banner/
    versão 0.99e ancorados, exatamente um "Database file #1", capacidades,
    estatísticas, 37 contagens de built-in e resumo singular literais; únicos
    campos voláteis = caminhos de arquivo). Qualquer desvio — banner alterado,
    "Database file #2"/"#999" ou segundo "#1", capacidades inconsistentes,
    header de contagens divergente, CRLF, EOF sem newline, linha em branco,
    resumo plural, resumo duplicado, linha desconhecida, ordem impossível,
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
    # Leitura BRUTA (sem tradução universal de newline): `read_text` converteria
    # CRLF/bare-CR em LF ANTES do predicado e abriria buraco no caminho real
    # (achado R002-4-T1). `read_bytes().decode` preserva `\r` para a validação
    # bruta de terminadores em _assert_bibtex_only_missing_citations.
    blg = (out / (base + ".blg")).read_bytes().decode(errors="replace")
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

    # A contagem pode vir quebrada pelo pdflatex em 2+ dígitos ("(1\n1 pages");
    # a classe [\d\s] tolera whitespace interno e re.sub o remove (002-6). O
    # \d inicial exige ao menos um dígito (número ausente → sem match).
    page_match = re.search(r"Output written on .*?\((\d[\d\s]*?)pages?", log, re.DOTALL)
    total_pages = int(re.sub(r"\s", "", page_match.group(1))) if page_match else 0
    if total_pages == 0:
        raise RuntimeError("Não foi possível determinar o total de páginas do PDF.")
    return log, total_pages


def build(smoke: bool = False, approved_dir: Path | None = None) -> None:
    # A validação documental é gravada uma única vez, após a compilação
    # bem-sucedida e com os metadados de compilação (correção ACHADO-2:
    # escrita duplicada de verificacao_documental.json removida).
    verification = verify(check_delivery=False)

    if approved_dir is not None:
        approved_parent = Path(approved_dir)
    else:
        env_dir = os.environ.get("EDUAGENT_APPROVED_DIR")
        if env_dir:
            approved_parent = Path(env_dir)
        else:
            candidate = Path("/tmp/opencode")
            approved_parent = (
                candidate
                if candidate.exists() or os.access(candidate.parent, os.W_OK)
                else Path(tempfile.gettempdir()) / "opencode"
            )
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
        shutil.copyfile(out / (TEX_NAME.removesuffix(".tex") + ".pdf"), ROOT / "fase4_relatorio_experimental.pdf")

    submission = ROOT / SUBMISSION_PDF
    shutil.copyfile(ROOT / "fase4_relatorio_experimental.pdf", submission)

    verification = verify(check_delivery=False)
    verification["compilation"] = (
        "pdflatex + bibtex + pdflatex ×2; sem referência indefinida ou overfull"
    )
    verification["total_pages"] = total_pages
    (ROOT / "verificacao_documental.json").write_text(
        json.dumps(verification, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    figuras_dir = ROOT / "figuras"
    figuras_payload = (
        [*sorted(figuras_dir.glob("*.pdf")), *sorted(figuras_dir.glob("*.json"))]
        if figuras_dir.exists()
        else []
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
        *figuras_payload,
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
        help="Compila apenas em diretório temporário para provar o pipeline; não grava artefatos em fase4/.",
    )
    parser.add_argument(
        "--approved-dir",
        type=Path,
        default=None,
        help="Diretório base para arquivos temporários de compilação (default: /tmp/opencode ou tempdir do SO).",
    )
    args = parser.parse_args()
    build(smoke=args.smoke, approved_dir=args.approved_dir)
