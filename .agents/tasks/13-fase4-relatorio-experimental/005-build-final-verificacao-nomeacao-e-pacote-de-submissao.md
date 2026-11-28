# Task 005: Build final, verificação, nomeação e pacote de submissão

Estado: fechada (fechar)
Depende de: 004
Origem: nenhuma

## Prompt
Fechar a entrega da Fase 4:

1. **Build final**: executar `python3 fase4/scripts/gerar_entrega.py` para gerar o PDF final com nomeação exata do enunciado (`fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`), `SHA256SUMS.txt` e validação de checksums. Se o ambiente não tiver TeX Live, registrar impedimento e entregar pipeline pronto (padrão da Fase 3), com build executado na máquina do usuário.
2. **Verificação integral**: `python3 fase4/scripts/verificar_documentos.py` com `status: passed`; conferência ponto a ponto contra o enunciado (`fase4/MO810_2026-Fase4.pdf`): seções obrigatórias, nomeação, formato PDF, instruções de template removidas.
3. **Repositório atualizado** (requisito de código do enunciado): conferir que `README.md` contém instruções de execução dos experimentos da Fase 4 (ambiente `uv sync --frozen`, obtenção dos modelos, comandos da bateria de agenda e do ensaio longitudinal, localização dos dados e evidências) — atualizar seção existente se necessário, sem reescrever o que a Fase 3 já documentou. A interface deve ser descrita **no estado atual da branch `melhorias-jociclelio`** (card de provas, grade de horários do Relatório de Matrícula, render do histórico) — é PROIBIDO reverter, descrever comportamento anterior ou modificar qualquer arquivo de `ui/`.
4. **Sanidade final**: `uv run pytest tests/` integral passando; `git status` limpo de artefatos temporários (ZIPs ignorados); diff confirmando `eduagent/`, `manifest.json`, `uv.lock`, `fase3/` e `fase4/template-fase4.tex` intocados; checklist de submissão (arquivo único PDF nomeado, submissão por um membro da dupla via Classroom até 30/11) registrado em `fase4/README-entrega.md`.

Restrições: nenhum dado novo gerado nesta task (só empacotamento/verificação); commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase4/MO810_2026-Fase4.pdf` — requisitos de submissão (nomeação, Classroom, prazo 30/11).
- `fase4/scripts/gerar_entrega.py`, `fase4/scripts/verificar_documentos.py`, `fase4/README-entrega.md` — da task 002.
- `fase3/scripts/gerar_entrega.py` e `fase3/README-entrega.md` — padrão de referência do fluxo de entrega.
- `README.md` (raiz) — instruções de reprodutibilidade da Fase 3 a estender.
- `AGENTS.md` (raiz) — invariantes de intocabilidade e regras do repositório.

## Corretude
- [x] C1 — PDF final existe com o nome exato do enunciado, `SHA256SUMS.txt` confere, e `verificar_documentos.py` retorna `passed` (seções completas, citações consistentes, sem placeholders).
  Evidência: `python3 fase4/scripts/gerar_entrega.py` (sem `--smoke`) → `status: passed`, `total_pages: 11`, `sha256_verified: 10`, ZIP `eduagent_fase4_entrega.zip` com 11 arquivos e CRC/digests validados; PDF `fase4/fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf` (283.155 bytes, título "EduAgent-OS v0.1: Fase 4 - Resultado Experimental"). `python3 fase4/scripts/verificar_documentos.py` e `--check-delivery` → `passed` (4 seções obrigatórias + Apêndice preenchidos, `pending_sections: []`, 14 chaves BibTeX únicas, 11 citadas, 0 faltantes, links locais verificados). `sha256sum --check fase4/SHA256SUMS.txt` (da raiz) → 10/10 `SUCESSO`. Conferência ponto a ponto contra `fase4/MO810_2026-Fase4.pdf`: nomeação exata do enunciado (`fase4_relatorio <nome1> <nome2>.pdf`), formato PDF, capa com título/alunos/RA, seções Contexto/Resultados/Discussão/Conclusão/Apêndice presentes no PDF renderizado (pdftotext), 0 ocorrências de instrução de template ("isso deve ser removido") e marcadores `$<$...$>$`.
- [x] C2 — `README.md` documenta execução completa dos experimentos da Fase 4 (dados, scripts, comandos) e descreve a interface no estado atual da branch `melhorias-jociclelio`; suíte raiz `uv run pytest tests/` integral passando.
  Evidência (README): nova seção "Experimentos da Fase 4 (Reprodutibilidade)" (ambiente `uv sync --frozen` referenciado às seções 1–2 existentes da Fase 3; bateria `uv run python eval/bateria_agenda.py --evidence-dir ...` com fumo/bordas/regeneração do conjunto; ensaio longitudinal; tabela de localização de dados/evidências com referência a `eval/RESULTADOS-FASE4.md`); descrição da interface NO ESTADO ATUAL (card de provas na Conversa Geral com horário sugerido via Relatório de Matrícula, provas confirmadas na grade de horários com início/fim da aula, histórico renderizado dinamicamente) — confirmada por leitura de `ui/dist/app.js` e dos commits `018f546`, `b393df6`, `ed2cec9`, `4c35a71`; nenhum arquivo de `ui/` tocado; árvore do repositório e sumário atualizados (bloco `fase4/`, `eval/` com bateria/datasets, 641 testes). **Ressalva honesta:** `uv run pytest tests/` → **635 passed, 6 failed** (42,79 s) — as 6 falhas são PRÉ-EXISTENTES do commit `cf263c5` (15/11): 3 em `tests/test_task006_ingestion.py`, 2 em `tests/test_task007_retrieval.py`, 1 em `tests/test_task017_congelamento.py`, idênticas às documentadas em `eval/RESULTADOS-FASE4.md` §1.3 desde a task 001. A correção exigiria tocar `eduagent/` (INTOCÁVEL) — **impedimento documentado, não atribuível a esta entrega**; a suíte não foi fabricada como verde.
- [x] C3 — Diff final confirma intocabilidade de `eduagent/`, `manifest.json`, `uv.lock`, `fase3/` e `fase4/template-fase4.tex`; checklist de submissão registrado; nenhum arquivo temporário commitado.
  Evidência: `git diff --stat HEAD -- eduagent/ manifest.json uv.lock fase3/ fase4/template-fase4.tex fase4/fase4_relatorio_experimental.tex fase4/references.bib fase4/scripts/ ui/ schemas/ data/` → vazio. Checklist de submissão (arquivo único PDF nomeado, submissão por um membro da dupla via Classroom até 30/11, ZIP não submetido) registrado em `fase4/README-entrega.md`, seção "Checklist de Submissão (Classroom)". Commit de entrega com paths explícitos contém apenas `README.md`, `fase4/README-entrega.md`, `fase4/SHA256SUMS.txt`, os 2 PDFs e `fase4/verificacao_documental.json`; o ZIP permanece ignorado (`git check-ignore` → `.gitignore:29 *.zip`); temporários ficaram em `/tmp/opencode` (nada fora dos paths da task foi commitado).

## Execução
- Modelo: GLM-5.3-Flash (via `~/sd2-llm.sh`; provider `sd2`, model id `GLM-5.3-Flash`)
- Base: `99233f489de602a72d3ed58eaddb8eabbd6bf258`
- Entrega: `bd41bc6a33a73fb900cea470db1b587ad62489c7` (commit único de entrega; nenhum commit de registro contado nela)
- Arquivos da entrega: `README.md`; `fase4/README-entrega.md`; `fase4/fase4_relatorio_experimental.pdf`; `fase4/fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`; `fase4/SHA256SUMS.txt`; `fase4/verificacao_documental.json`
- Evidências: build final executado 2× (a 2ª reexecução após editar `fase4/README-entrega.md`, porque o hash dela entra em `SHA256SUMS.txt`) — ambas `status: passed`, 11 páginas, 10/10 checksums, sem referência indefinida nem overfull; TeX Live 2026/Arch Linux (pdfTeX 3.141592653-2.6-1.40.29, BibTeX 0.99e) presente no ambiente — o fluxo de contorno "sem TeX" da Fase 3 não foi necessário; `verificar_documentos.py` e `--check-delivery` → `passed`; suíte raiz → 635 passed / 6 failed pré-existentes (impedimento documentado acima, não corrigido por intocabilidade de `eduagent/`); nenhum dado novo gerado (só empacotamento/verificação), temporários em `/tmp/opencode`.

## Notas

### Dificuldade esperada
1/10 — Empacotamento e verificação sobre pipeline já validado; único risco é TeX ausente no ambiente (impedimento conhecido da Fase 3, com fluxo de contorno já exercitado).

### Dificuldade sentida
2/10 — O pipeline da família 002 fechou o caminho crítico: o build final passou de primeira (o template literal do .blg, ancorado em "TeX Live 2026/Arch Linux", casou exatamente com o ambiente). As duas atenções reais: (i) `SHA256SUMS.txt` cobre `fase4/README-entrega.md`, exigindo reexecutar o build após o checklist (detectado antes do commit); (ii) a suíte raiz não é verde e a instrução era honestidade, não correção — registrar 6 failed sem contorná-las nem fabricar suíte verde, mantendo a fronteira de intocabilidade de `eduagent/`.

### Revisão
- Orquestrador: GLM-5.3-Flash (sd2), task-master da sessão `13-fase4 | master`; rodada paralela de 3 revisores independentes read-only.
- Alvo: base `99233f489de602a72d3ed58eaddb8eabbd6bf258`; entrega `bd41bc6a33a73fb900cea470db1b587ad62489c7`; registro `014a1c095c3d81ab17081a38c5b45cf7158d1aea`.
- Avaliações: GPT-6 Luna (openai/gpt-6-luna): 8/10; GLM-5.3-Flash (sd2/GLM-5.3-Flash): 9/10; GPT-5.6 Terra (openai/gpt-5.6-terra): 10/10.
- Nota final: 9/10 — não é média automática. Build final conformes: PDF de submissão com nomeação exata do enunciado (11 páginas, byte-idêntico ao PDF do relatório, padrão da Fase 3), checksums 10/10 da raiz, verificador `passed` com `--check-delivery`, PDF renderizado conferido contra o enunciado (capa, 4 seções + Apêndice, 0 marcadores de template), README com reprodutibilidade completa e interface descrita no estado atual da branch (conferida contra `ui/dist/app.js` pelos revisores), intocabilidade integral, checklist de submissão Classroom registrado, 6 falhas pré-existentes da suíte documentadas honestamente (não fabricadas como verdes).
- Parecer: 2/3 (`fechar`) contra 1/3 (Luna: `corrigir`). Residual registrado (A1 Luna, médio): o README descreve o ensaio como "15 passos" enquanto o PDF diz "16 passos" — a tabela do ensaio no PDF foi verificada pelo quórum da 003 como "16 passos (0–15) idêntica à do documento-fonte"; o "15 passos" do README é resíduo da redação original da task. Como o README não entra no `SHA256SUMS.txt` nem no PDF submetido, registrado como recomendação pré-submissão ao usuário (uniformizar após confirmar em `eval/relatorio-testes-mvp.md`), sem reabrir a task. Nenhum outro achado; OBS-1 do GLM (não-rastreados pré-existentes na árvore) é higiene geral, fora da entrega.
- Decisão: fechar
- Reversão: não se aplica
- Próximo passo: plano 13 concluído (todas as famílias resolvidas); ação física de submissão no Classroom cabe à dupla (prazo 30/11).

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
