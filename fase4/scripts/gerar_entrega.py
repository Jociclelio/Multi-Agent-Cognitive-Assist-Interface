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


# Mensagens de erro fatais do BibTeX, além de qualquer "I found no ..." que não
# seja o diagnóstico de ausência de citações (ex.: "I found no database files",
# "I found no \\bibdata command"). Detectadas case-insensitive no .blg.
_BIBTEX_FATAL_MARKERS = re.compile(
    r"there were \d+ error messages"  # "There were N error messages" (N > 0)
    r"|couldn't open"  # "I couldn't open database file ..."
    r"|i didn't find"  # "I didn't find a database entry ..."
    r"|while executing"  # erros durante a execução do estilo
    r"|you're missing"  # "You're missing a field ..." / entrada malformada
    r"|a bad cross reference"
    r"|repeated entry"
    r"|i'm skipping"  # "I'm skipping whatever remains of this command"
    r"|i was expecting"
    r"|aborted"
    r"|illegal"
)


def run_bibtex_tolerant(bibtex_bin: str, base: str, out: Path, env: dict[str, str]) -> None:
    """Executa o bibtex tolerando exclusivamente a ausência de comandos de citação.

    O esqueleto da Fase 4 (pré-redação) pode não ter nenhum ``\\cite``; nesse caso
    o bibtex termina com o diagnóstico "I found no \\citation commands" mas ainda
    grava um .bbl vazio válido. A tolerância aceita **somente** esse diagnóstico
    único e completo: qualquer outra mensagem de erro no .blg (ex.: "There were
    N error messages", "I couldn't open database file", "I found no database
    files", "I didn't find", "while executing" etc.) torna a falha fatal.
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
    lowered = blg.lower()
    diagnosis = "i found no \\citation commands"
    # Remove o diagnóstico tolerado; qualquer outro "I found no ..." restante
    # (bibdata/bibstyle ausente, database não encontrado etc.) é erro fatal.
    residue = lowered.replace(diagnosis, "")
    only_no_citations = (
        diagnosis in lowered
        and "i found no" not in residue
        and _BIBTEX_FATAL_MARKERS.search(residue) is None
    )
    if only_no_citations:
        return
    raise RuntimeError(result.stdout + result.stderr + "\n-- bibtex blg --\n" + blg)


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
