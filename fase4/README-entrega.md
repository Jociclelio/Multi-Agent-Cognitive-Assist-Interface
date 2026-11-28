# EduAgent-OS — Entrega da Fase 4 (Resultado Experimental)

**Dupla:** Rafael Attilio Agricola (`RA 249245`) e Jociclelio Castro Macedo Junior (`RA 231722`)
**Disciplina:** MO810A/MC959A — Sistemas Multiagentes com Modelos de Linguagem (IC/UNICAMP, 2026)

## Arquivos principais da pasta `fase4/`

- [Fonte LaTeX do relatório](fase4_relatorio_experimental.tex) e [Bibliografia BibTeX](references.bib).
- [Template Oficial da Fase 4](template-fase4.tex) (original da disciplina, **não modificar**) e [Enunciado Oficial](MO810_2026-Fase4.pdf).
- [Instruções de entrega](README-entrega.md) (este arquivo).
- Scripts de verificação e empacotamento: [verificar_documentos.py](scripts/verificar_documentos.py) e [gerar_entrega.py](scripts/gerar_entrega.py).
- Artefatos de entrega gerados pelo build (nomes reservados): `fase4_relatorio_experimental.pdf`, [PDF com nome oficial de submissão](fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf), [Metadados de Verificação Documental](verificacao_documental.json), [Checksums SHA-256](SHA256SUMS.txt) e `eduagent_fase4_entrega.zip`.

## Compilação e Verificação Mecânica

A partir da raiz do repositório:

```bash
python3 fase4/scripts/verificar_documentos.py
python3 fase4/scripts/gerar_entrega.py            # build completo (grava PDFs, SHA256SUMS.txt e ZIP em fase4/)
python3 fase4/scripts/gerar_entrega.py --smoke    # build de prova: compila apenas em /tmp/opencode/
```

O script `gerar_entrega.py` valida a estrutura do template (capa com título do projeto e alunos/RA, seções `Contexto da Avaliação`, `Resultados Experimentais`, `Discussão`, `Conclusão` e `Apêndice`), a higiene de citações (`\cite`/`\citeonline`, nunca `\citep`/`\citet`, chaves BibTeX únicas case-sensitive), a ausência de marcadores de template (`$<$...$>$`, `%isso deve ser removido`) nas seções já redigidas, a compilação `pdflatex -> bibtex -> pdflatex -> pdflatex` em diretório temporário em `/tmp/opencode/` sem referências indefinidas ou *overfull boxes*, os digests em `SHA256SUMS.txt` e o pacote `eduagent_fase4_entrega.zip`.

O `bibliographystyle` é `aasjournal` quando o estilo está disponível no TeX Live local; caso contrário, `plainnat` (verificado com `kpsewhich`).

## Estado do preenchimento

O verificador mantém, em `FILLED_SECTIONS` (`fase4/scripts/verificar_documentos.py`), a lista de seções já redigidas. As tasks de redação devem mover o nome da seção para esse conjunto ao preenchê-la; enquanto uma seção estiver pendente, o placeholder visível do template (`$<$...$>$`) é obrigatório e o build de smoke passa com ele.
