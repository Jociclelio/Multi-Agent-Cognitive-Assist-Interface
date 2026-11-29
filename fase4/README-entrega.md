# EduAgent-OS — Entrega da Fase 4 (Resultado Experimental)

**Dupla:** Rafael Attilio Agricola (`RA 249245`) e Jociclelio Castro Macedo Junior (`RA 231722`)
**Disciplina:** MO810A/MC959A — Sistemas Multiagentes com Modelos de Linguagem (IC/UNICAMP, 2026)

## Arquivos principais da pasta `fase4/`

- [Fonte LaTeX do relatório](fase4_relatorio_experimental.tex) e [Bibliografia BibTeX](references.bib).
- [Figuras vetoriais](figuras/resumo-figuras.json): `figuras/bateria-latencia.pdf`, `figuras/bateria-modos.pdf`, `figuras/ensaio-telemetria-passos.pdf`, `figuras/comparativo-ablacoes.pdf` e `figuras/injecao-falhas.pdf` (empacotadas em `fase4/figuras/` no ZIP e cobertas por `SHA256SUMS.txt`).
- [Template Oficial da Fase 4](template-fase4.tex) (original da disciplina, **não modificar**) e [Enunciado Oficial](MO810_2026-Fase4.pdf).
- [Instruções de entrega](README-entrega.md) (este arquivo).
- Scripts de verificação e empacotamento: [verificar_documentos.py](scripts/verificar_documentos.py) e [gerar_entrega.py](scripts/gerar_entrega.py).
- Artefatos de entrega gerados pelo build (nomes reservados): `fase4_relatorio_experimental.pdf`, [PDF com nome oficial de submissão](fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf), [Metadados de Verificação Documental](verificacao_documental.json), [Checksums SHA-256](SHA256SUMS.txt) e `eduagent_fase4_entrega.zip` (17 arquivos empacotados).

## Compilação e Verificação Mecânica

A partir da raiz do repositório:

```bash
python3 fase4/scripts/verificar_documentos.py
python3 fase4/scripts/gerar_entrega.py            # build completo (grava PDFs, SHA256SUMS.txt e ZIP em fase4/)
python3 fase4/scripts/gerar_entrega.py --smoke    # build de prova: compila apenas em /tmp/opencode/
```

O script `gerar_entrega.py` valida a estrutura do template (capa com título do projeto e alunos/RA, seções `Contexto da Avaliação`, `Resultados Experimentais`, `Discussão`, `Conclusão` e `Apêndice`), a higiene de citações (`\cite`/`\citeonline`, nunca `\citep`/`\citet`, chaves BibTeX únicas case-sensitive), a ausência de marcadores de template (`$<$...$>$`, `%isso deve ser removido`) nas seções já redigidas, a compilação `pdflatex -> bibtex -> pdflatex -> pdflatex` em diretório temporário em `/tmp/opencode/` sem referências indefinidas ou *overfull boxes*, os digests em `SHA256SUMS.txt` e o pacote `eduagent_fase4_entrega.zip`.

O `bibliographystyle` é `aasjournal` quando o estilo está disponível no TeX Live local; caso contrário, `plainnat` (verificado com `kpsewhich`).

## Checklist de Submissão (Classroom)

Conforme o [Enunciado Oficial](MO810_2026-Fase4.pdf) — submissão por **apenas um membro da dupla**, via Classroom, dentro do limite de data/hora do sistema:

- [x] **Arquivo único de relatório em PDF** com a nomeação exata do enunciado (`fase4_relatorio_<nome1>_<nome2>.pdf`): [`fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`](fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf) — 14 páginas (capa + conteúdo/apêndice/referências; 13 páginas antes da revisão da task 006, que incluiu a Tabela de alinhamento à Fase 2 no Apêndice), capa com título do projeto e alunos/RA.
- [x] **Verificação mecânica integral:** `python3 fase4/scripts/verificar_documentos.py --check-delivery` → `status: passed` (14/14 referências citadas com `uncited_unique: 0`, seções obrigatórias e Apêndice preenchidos, sem marcadores de template ou placeholders).
- [x] **Integridade dos checksums:** `sha256sum --check fase4/SHA256SUMS.txt` a partir da raiz do repositório → 16/16 `OK` (`17` arquivos verificados no pacote `eduagent_fase4_entrega.zip`).
- [x] **Código atualizado no repositório** (requisito do enunciado): dados, scripts de experimentação (`eval/bateria_agenda.py`, `eval/sonda_thinking.py`, `eval/ensaio_longitudinal.py`, `eval/experimento_comparativo.py`, `eval/experimento_falhas.py`, `eval/gerar_figuras_fase4.py`, `eval/datasets/`) e instruções de reprodução na seção ["Experimentos da Fase 4 (Reprodutibilidade)"](../README.md#experimentos-da-fase-4-reprodutibilidade) do README raiz.
- [ ] **Submeter via Classroom** (um membro da dupla, até **30/11/2026**): anexar apenas o PDF de submissão acima.
- [x] Convenção de versionamento do repositório: os **PDFs de entrega são versionados** no Git (`fase4_relatorio_experimental.pdf` e o PDF de submissão); o `eduagent_fase4_entrega.zip` é artefato local de conferência (`.gitignore`: `*.zip`) e **não** precisa ser submetido.

## Estado do preenchimento

O verificador mantém, em `FILLED_SECTIONS` (`fase4/scripts/verificar_documentos.py`), a lista de seções já redigidas. As tasks de redação devem mover o nome da seção para esse conjunto ao preenchê-la; enquanto uma seção estiver pendente, o placeholder visível do template (`$<$...$>$`) é obrigatório e o build de smoke passa com ele.
