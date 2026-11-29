# Task 006: Ajustar o alcance das evidências da Fase 4

Estado: pendente
Depende de: 005
Origem: revisão posterior da entrega, com aplicação das correções aprovada pelo usuário.

## Prompt
Corrigir a redação, a apresentação das métricas e o pacote da Fase 4 com os registros já coletados. Preservar evidências observacionais e medidas brutas; não reexecutar experimentos com GPU nem ampliar os experimentos. Sincronizar as afirmações nas fontes do relatório, na consolidação, no README raiz, nas figuras afetadas, nos metadados derivados e nos artefatos de entrega. Preservar o enunciado, o template e o trabalho local alheio.

## Contexto
- `fase4/fase4_relatorio_experimental.tex`, `eval/RESULTADOS-FASE4.md` e `README.md`: resultados e conclusões atuais.
- `eval/experimento_comparativo.py`, `eval/gerar_figuras_fase4.py` e `eval/evidencias-fase4/`: implementação e registros do piloto.
- `eval/experimento_falhas.py` e `eval/ensaio_longitudinal.py`: delimitação do que F16 e F18 observam.
- `fase2/documentos/08_mapa_completo_da_testagem.md`: protocolo normativo.
- `fase4/relatorio_de_correcao_fase4.md`, `fase4/README-entrega.md` e `fase4/scripts/gerar_entrega.py`: registro de correção, checklist e build.

## Corretude
- [ ] C1 — Descrever o comparativo como piloto de componentes, sem atribuição causal à arquitetura; explicitar que, na Família A, Tutor com reparos e chamada direta diferem também em esquema e orçamento de reparo. Não afirmar crescimento linear com base num tamanho de histórico.
- [ ] C2 — Nomear a métrica histórica `pass_at_1_any_seed` como sucesso em pelo menos uma de três sementes; marcar `pass^3` do CP-SAT como não aplicável (uma execução por caso), inclusive no gráfico. Usar registros existentes, sem inventar repetições. Se ajustar o agregador para novos resultados, manter leitura das evidências versionadas legadas e coerência entre código, texto e figuras.
- [ ] C3 — Identificar F16 como sonda de texto sintético injetado diretamente no Tutor, 0/3 respostas com marcadores, sem citações preservadas e sem verificação de ingestão/recuperação ou efeito externo. Identificar F18 como SIGKILL de subprocesso ainda vivo seguido de integridade SQLite e novo turno na mesma sessão, sem comprovação de geração em curso, checkpoint transacional específico ou ausência de duplicação atribuível ao kill. Rever as afirmações no relatório, consolidação e figuras/legendas pertinentes. F22 comprova coleta positiva agregada após a correção; não alegar um confronto antes/depois medido se não houver registro.
- [ ] C4 — Incluir tabela concisa de alinhamento à Fase 2, explicitando que TSR longitudinal, recall de recuperação, acordo humano e intervalos pareados por cluster não foram medidos. Registrar agenda de borda como quatro concordâncias e duas ausências parciais; corrigir a afirmação conflitante de 6/6 no relatório auxiliar com uma nota de retificação se necessário. Distinguir 14/100 de concordância de status no modo contíguo.
- [ ] C5 — Regenerar figuras afetadas e o build final, atualizar checklist se a paginação mudar, validar verificador documental, ambos os PDFs, 16 checksums e ZIP atual de 17 entradas, incluindo figuras. Não adicionar o ZIP ignorado ao Git. Registrar verificações e limitações.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
5/10 — correção apoiada em evidências existentes, com sincronização entre código de apresentação, LaTeX e artefatos derivados.

### Dificuldade sentida
_/10

### Revisão
- Orquestrador: —
- Alvo: —
- Avaliações: —
- Nota final: —
- Parecer: —
- Decisão: pendente
- Reversão: —
- Próximo passo: —

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
