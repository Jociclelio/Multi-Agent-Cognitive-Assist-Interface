# Task 006-1: Retirar atribuição causal residual

Estado: aguardando revisão
Depende de: entrega da 006 (`4451557`)
Origem: task 006, correção

## Prompt
Em `fase4/fase4_relatorio_experimental.tex`, substituir a síntese causal na subseção de técnicas da disciplina e o cabeçalho “Contribuição medida aos objetivos” da Tabela 1 por formulações observacionais. Revisar as células para remover generalizações causais residuais sem apagar resultados medidos. Na conclusão, especificar que 14/100 no modo contíguo é concordância de status de viabilidade. Recompilar a entrega com o script existente, mantendo dados, figuras, experimentos e trabalho local alheio.

## Contexto
- `006-ajusta-alcance-das-evidencias.md` — parecer consolidado e achado TA-006-01.
- `fase4/fase4_relatorio_experimental.tex` — fonte do relatório.

## Corretude
- [ ] C1 — Contexto, Tabela 1 e conclusão coerentes com o piloto observacional e com a métrica de agenda; números preservados.
- [ ] C2 — PDFs regenerados e idênticos, checklist com paginação correta, verificador aprovado, 16 checksums válidos e 17 entradas íntegras no ZIP.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider `sd2`, model `GLM-5.3-Flash` — identidade reportada pelo runtime do agente)
- Base: efafda6fdd71f955a40a1839968c17584452ed51
- Entrega: 8fe0e58 (commit único de entrega: "Retira atribuicao causal residual do relatorio da Fase 4: sintese observacional, cabecalho e celulas da Tabela 1 e concordancia de status do modo contiguo na conclusao (task 006-1)")
- Arquivos da entrega: `fase4/fase4_relatorio_experimental.tex`, `fase4/fase4_relatorio_experimental.pdf`, `fase4/fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`, `fase4/SHA256SUMS.txt`
- Evidências:
  - C1 — Correção textual pontual em `fase4_relatorio_experimental.tex` (diff com exatamente 5 modificações): (1) §"Conexão explícita às técnicas da disciplina": "Em síntese causal, os objetivos … foram atingidos não por … mas pela separação neuro-simbólica" substituído por formulação observacional ("Em síntese observacional, os resultados coletados são consistentes com o papel desempenhado pela separação neuro-simbólica …; em leitura de piloto, sem atribuição causal à arquitetura, essa consistência é padrão associado --- não demonstração de causa"); (2) cabeçalho da Tabela 1 "Contribuição medida aos objetivos" → "Evidência observada associada aos objetivos"; (3) célula A1/A2/A6 "Elimina alucinação aritmética" → "Nenhum erro aritmético observado em agendas sob delegação exata ao CP-SAT"; (4) célula A5/A10 "Evitou falhas silenciosas de truncamento" → "Nenhuma falha silenciosa de truncamento observada"; (5) conclusão: "(contra 14/100 no modo contíguo)" → "(contra 14/100 no modo contíguo --- concordância de **status de viabilidade**, não de cronograma, pois o modo contíguo sem preempção difere do oráculo preemptivo por construção)". Números preservados (100/100, 10/10, 2/30 = 6,67%, 4/4 × 3/4, 2,72×, 4,40×); demais células da Tabela 1 já observacionais (ex. A12–A14 "associou-se a menor erro") conferidas sem generalização causal residual; Tabela de bordas, Fig. 2 e legenda da Fig. 2 já coerentes com "concordância de status de viabilidade".
  - C2 — Build refeito sem reexecutar experimentos: `python3 fase4/scripts/gerar_entrega.py` → `status: passed` (validação documental interna primeiro, `pdflatex→bibtex→pdflatex→pdflatex`, sem referências indefinidas nem overfull — o script rejeitaria); **14 páginas** (sem mudança de paginação, checklist de `fase4/README-entrega.md` permanece correto, 14 páginas); `python3 fase4/scripts/verificar_documentos.py --check-delivery` → `passed` (14/14 citações, `uncited_unique: 0`, 14 links locais, sem pendências); `sha256sum -c fase4/SHA256SUMS.txt` → **16/16 SUCESSO**; `unzip -l` → **17 entradas** (ZIP fora do Git); os dois PDFs finais são byte-idênticos (SHA-256 `523433e4…` ambos). Nenhum experimento, dado ou figura reexecutado; arquivos não rastreados alheios (`.playwright-mcp/`, `data/`, `eval/runs/`, `materiais-demo/`, etc.) intocados e fora dos commits.
- Corretude: C1=1, C2=1

## Notas

### Dificuldade esperada
2/10 — redação e recompilação pontuais.

### Dificuldade sentida
1/10 — correção textual pontual conforme esperado; o build existente rejeita problemas automaticamente, o que eliminou iterações de formatação.

### Revisão
- Orquestrador: GPT-6.2 Sol (OpenAI)
- Alvo: entrega `8fe0e58`, registro `f3d6634`
- Avaliações: GPT-6 Luna 9/10 (fechar); GLM-5.3-Flash 9,5/10 (fechar); GPT-5.6 Terra 7/10 (corrigir).
- Nota final: 8,50/10 (média dos três pareceres).
- Parecer: C2 confirmado, incluindo build de prova. O achado R006-1-01 procede: a sonda F06 observa a abstenção e a rejeição da autovalidação em verificações distintas. A redação não deve atribuir a segunda à primeira.
- Decisão: corrigir
- Reversão: não se aplica
- Próximo passo: [006-2](006-2-distingue-observacoes-do-f06.md)

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
