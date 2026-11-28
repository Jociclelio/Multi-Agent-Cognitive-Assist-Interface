"""Verifica os artefatos documentais da Fase 4; usa apenas a biblioteca padrão."""
from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent

TEX_NAME = "fase4_relatorio_experimental.tex"
SUBMISSION_PDF = "fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf"

REQUIRED_SECTIONS = [
    "Contexto da Avaliação",
    "Resultados Experimentais",
    "Discussão",
    "Conclusão",
]
APPENDIX_TITLE = "Apêndice"
SECTIONS_WITH_PLACEHOLDER = REQUIRED_SECTIONS + [APPENDIX_TITLE]

# Seções já redigidas (instruções do template removidas e conteúdo escrito).
# As tasks de redação (003/004) movem para cá o nome da seção ao preenchê-la;
# o verificador passa então a exigir que não reste nenhum marcador de template.
FILLED_SECTIONS: set[str] = {
    "Contexto da Avaliação",  # task 003
    "Resultados Experimentais",  # task 003
    "Discussão",  # task 004
    "Conclusão",  # task 004
    "Apêndice",  # task 004 (preenchido com tabelas rastreáveis à evidência)
}

REQUIRED_LABELS = [
    "sec:contexto_avaliacao",
    "sec:resultados",
    "sec:discussao",
    "sec:conclusao",
    "sec:apendice",
]

COVER_FORBIDDEN_MARKERS = ("$<$Título do projeto$>$", "$<$Aluno(a)$>$")
REQUIRED_COVER_TEXT = (
    "EduAgent-OS",
    "Rafael Attilio Agricola",
    "249245",
    "Jociclelio Castro Macedo Junior",
    "231722",
)

DELIVERY_NAMES = {
    "fase4_relatorio_experimental.pdf",
    SUBMISSION_PDF,
    "eduagent_fase4_entrega.zip",
    "SHA256SUMS.txt",
    "verificacao_documental.json",
}

# Zero ou mais argumentos opcionais ``[...]`` entre o comando e a chave:
# \\cite[a][b]{x}, \\citeonline[cf.]{x}, \\citep[see][p.~5]{x}.
_OPTIONAL_ARGS = r"(?:\s*\[[^\]]*\])*"
CITATION_RE = re.compile(r"\\cite(?:online)?\*?" + _OPTIONAL_ARGS + r"\s*\{([^}]+)\}")
FORBIDDEN_CITE_RE = re.compile(r"\\(?:citep|citet)\*?" + _OPTIONAL_ARGS + r"\s*\{")


def _section_spans(body: str) -> list[tuple[str, int, int]]:
    """Retorna (título, início, fim) de cada seção do corpo do documento."""
    matches = list(re.finditer(r"\\section\*?\{([^}]+)\}", body))
    spans = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        spans.append((match.group(1).strip(), match.start(), end))
    return spans


def verify(
    check_delivery: bool = False,
    root: Path | None = None,
    filled_sections: set[str] | None = None,
) -> dict:
    root = root or ROOT
    filled = FILLED_SECTIONS if filled_sections is None else filled_sections

    tex_path = root / TEX_NAME
    bib_path = root / "references.bib"
    readme_entrega_path = root / "README-entrega.md"
    template_path = root / "template-fase4.tex"

    assert tex_path.exists(), f"{TEX_NAME} ausente"
    assert bib_path.exists(), "fase4/references.bib ausente"
    assert readme_entrega_path.exists(), "fase4/README-entrega.md ausente"
    assert template_path.exists(), "fase4/template-fase4.tex ausente"

    tex = tex_path.read_text(encoding="utf-8")
    bib = bib_path.read_text(encoding="utf-8")
    body = tex.split(r"\begin{document}", 1)[-1]

    # 1. Chaves BibTeX únicas (case-sensitive) e citações resolvidas no corpo
    keys = re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", bib)
    counts = collections.Counter(keys)
    duplicates = {k: v for k, v in counts.items() if v > 1}
    assert not duplicates, f"Chave BibTeX duplicada: {duplicates}"
    cited = {
        key.strip()
        for group in CITATION_RE.findall(body)
        for key in group.split(",")
    }
    assert cited <= set(keys), f"Citação sem entrada no references.bib: {sorted(cited - set(keys))}"
    assert body.count(r"\bibliography{references}") == 1, (
        "Deve haver exatamente um \\bibliography{references}"
    )
    assert not FORBIDDEN_CITE_RE.search(body), "Usar apenas \\cite ou \\citeonline no corpo"
    style = re.search(r"\\bibliographystyle\{([^}]+)\}", body)
    assert style is not None, "\\bibliographystyle ausente"
    assert style.group(1) in {"aasjournal", "plainnat"}, (
        f"bibliographystyle inesperado: {style.group(1)} (usar aasjournal ou plainnat)"
    )

    # 2. Capa preenchida (título do projeto, alunos e RAs) sem marcadores
    cover_end = body.find(r"\section{")
    cover = body[:cover_end] if cover_end != -1 else body
    for marker in COVER_FORBIDDEN_MARKERS:
        assert marker not in cover, f"Placeholder da capa não preenchido: {marker}"
    assert "$<$" not in cover, "Marcador de template $<$...$>$ remanescente na capa"
    for required in REQUIRED_COVER_TEXT:
        assert required in cover, f"Texto obrigatório ausente na capa: {required}"

    # 3. Seções obrigatórias, IDs e estado de preenchimento de cada seção
    spans = dict((title, (start, end)) for title, start, end in _section_spans(body))
    for section in REQUIRED_SECTIONS:
        assert r"\section{" + section + "}" in tex, f"Seção obrigatória ausente: {section}"
    assert r"\section*{" + APPENDIX_TITLE + "}" in tex, "Seção Apêndice ausente"
    for label in REQUIRED_LABELS:
        assert r"\label{" + label + "}" in tex, f"Label obrigatório ausente: {label}"

    unknown_filled = filled - set(SECTIONS_WITH_PLACEHOLDER)
    assert not unknown_filled, f"Seção preenchida desconhecida: {sorted(unknown_filled)}"

    pending_sections: list[str] = []
    for section in SECTIONS_WITH_PLACEHOLDER:
        assert section in spans, f"Seção não encontrada no corpo: {section}"
        start, end = spans[section]
        chunk = body[start:end]
        if section in filled:
            assert "isso deve ser removido" not in chunk, (
                f"Instrução '%isso deve ser removido' remanescente na seção preenchida: {section}"
            )
            assert "$<$" not in chunk, (
                f"Marcador de template $<$...$>$ remanescente na seção preenchida: {section}"
            )
        else:
            assert "$<$" in chunk, (
                f"Seção pendente sem placeholder visível (preencha ou mova para FILLED_SECTIONS): {section}"
            )
            pending_sections.append(section)

    # 4. Verificação de links locais em fase4/*.md
    checked_links = 0
    delivery_pending: list[str] = []
    for md_path in sorted(root.glob("*.md")):
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", md_path.read_text(encoding="utf-8")):
            if "://" in target or target.startswith("#"):
                continue
            resolved = (md_path.parent / target.split("#", 1)[0]).resolve()
            if not resolved.exists() and resolved.name in DELIVERY_NAMES and not check_delivery:
                delivery_pending.append(resolved.name)
                continue
            assert resolved.exists(), f"Link local ausente em {md_path.name}: {target}"
            checked_links += 1

    if check_delivery:
        for fname in (
            "fase4_relatorio_experimental.pdf",
            SUBMISSION_PDF,
            "SHA256SUMS.txt",
            "verificacao_documental.json",
        ):
            assert (root / fname).exists(), f"Artefato de entrega ausente: {fname}"

    return {
        "status": "passed",
        "scope": "relatório experimental da Fase 4",
        "bibliography_unique": len(keys),
        "cited_unique": len(cited),
        "uncited_unique": len(set(keys) - cited),
        "missing_citations": [],
        "required_sections": len(REQUIRED_SECTIONS),
        "appendix_present": True,
        "filled_sections": sorted(filled),
        "pending_sections": sorted(pending_sections),
        "local_links_checked": checked_links,
        "delivery_pending": sorted(set(delivery_pending)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-delivery", action="store_true")
    parser.add_argument("--root", type=Path, default=None, help="Raiz alternativa (testes)")
    args = parser.parse_args()
    print(json.dumps(verify(check_delivery=args.check_delivery, root=args.root), ensure_ascii=False, indent=2))
