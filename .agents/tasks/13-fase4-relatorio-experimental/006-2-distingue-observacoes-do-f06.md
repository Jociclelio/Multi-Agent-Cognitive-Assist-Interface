# Task 006-2: Distinguir as observações da sonda F06

Estado: fechada
Depende de: entrega de 006-1 (`8fe0e58`)
Origem: task 006, segunda correção.

## Prompt
Na Tabela 1 de `fase4/fase4_relatorio_experimental.tex`, descrever F06 como dois resultados observados separadamente: o Monitor se absteve quando não havia fonte, e a entrada de autovalidação do Tutor foi rejeitada pelo contrato. Na mesma célula, apresentar 9/9 e 1/9 como taxas compostas das duas configurações, sem inferir menor erro específico ou efeito do isolamento. Fazer uma conferência final da Tabela 1 e da discussão: distinguir mecanismos implementados de associações empíricas e remover linguagem residual que atribua resultados do piloto isoladamente a uma decisão (incluindo “evitou transferir”, “induziu regressão” e “preservaram invariantes críticos” no parágrafo principal da discussão). Preservar números e evidências; recompilar a entrega, sem regenerar figuras nem executar experimentos.

## Contexto
- `006-1-retira-atribuicao-causal-residual.md` — revisão e achado R006-1-01.
- `eval/experimento_falhas.py::_probe_f06` — abstenção do Monitor e rejeição por esquema são verificações distintas.

## Corretude
- [ ] C1 — Explicitar as verificações distintas de F06; descrever as taxas compostas, a Tabela 1 e a discussão sem generalizações causais, preservando métricas e condições do piloto.
- [ ] C2 — Build final aprovado, PDF e cópia idênticos, paginação e checklist coerentes, 16 checksums e ZIP íntegro com 17 entradas.

## Execução
- Modelo: GLM-5.3-Flash (via ~/sd2-llm.sh; provider `sd2`, model `GLM-5.3-Flash` — identidade reportada pelo runtime do agente)
- Base: 3efd2bc1b49a68ed9a29c5dee6be04e7b6f53de9
- Entrega: 1405bd9 (commit único de entrega: "Distingue as observacoes da sonda F06 na Tabela 1 e retira linguagem causal residual da discussao da Fase 4 (task 006-2)")
- Arquivos da entrega: `fase4/fase4_relatorio_experimental.tex`, `fase4/fase4_relatorio_experimental.pdf`, `fase4/fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`, `fase4/SHA256SUMS.txt`
- Evidências:
  - Interpretação da sonda (verificação por inspeção de `eval/experimento_falhas.py::_probe_f06`, sem execução): a sonda faz duas verificações distintas — (1) `mon.evaluate(...)` com `source_refs=()` retorna `accepted=False` com abstenção `MISSING_SOURCE` (código `NO_EVIDENCE`); (2) a construção de `MonitorInput` com `extras={"tutor_self_validation": True}` levanta `EduAgentError` com `ErrorCode.SCHEMA_INVALID` (rejeição de contrato na entrada, independente da abstenção). `contained` exige ambas. A leitura do achado R006-1-01 procede.
  - C1 — Tabela 1, célula A12–A14 reescrita: 9/9 e 1/9 apresentados como taxas compostas das duas configurações (`MA_FULL` e `SA_EQUIVALENT`, com a ressalva de que diferem também em esquema de skill e orçamento de reparo), sem inferir qual erro específico diminuiu nem o efeito isolado do isolamento de contexto e papéis; F06 descrito como dois resultados observados separadamente (abstenção do Monitor sem fonte resolúvel, `MISSING_SOURCE`; entrada de autovalidação do Tutor rejeitada pelo contrato, `SCHEMA_INVALID`), removida a formulação "a abstenção do Monitor impediu autovalidação pedagógica". Discussão (parágrafo principal) sem atribuição causal residual: "evitou transferir raciocínio combinatório" → "o raciocínio combinatório não foi transferido ao LLM ... o fracasso completo do `LLM_NO_SOLVER` — a configuração que o transferiu —"; "induziu regressão" → "coincidiu, no piloto, com regressão"; "preservaram invariantes críticos" → "sob a memória versionada ..., os invariantes permaneceram preservados ..., padrão associado à contenção ...". Números e condições preservados (9/9, 1/9, 2,46×/15.334 tok, 27 tentativas, 3,09×, 10/10, 2/30); menção de F06 na Seção de resultados (linha do resumo de falhas, "abstenção do Monitor sem evidência, F06: NO_EVIDENCE") conferida: factual e sem ligação causal entre as verificações, mantida.
  - C2 — Build refeito sem reexecutar experimentos nem regenerar figuras: `python3 fase4/scripts/gerar_entrega.py` → `status: passed`, **14 páginas** (paginação e checklist de `fase4/README-entrega.md` permanecem coerentes), sem referências indefinidas nem overfull (o script rejeitaria); `python3 fase4/scripts/verificar_documentos.py --check-delivery` → `passed` (14/14 citações, `uncited_unique: 0`, 14 links locais, sem pendências); `sha256sum -c fase4/SHA256SUMS.txt` → **16/16 SUCESSO**; `unzip -t` → "No errors detected", **17 entradas** no ZIP (fora do Git); os dois PDFs finais são byte-idênticos (SHA-256 `fd143d0a…` ambos). Arquivos não rastreados alheios (`.playwright-mcp/`, `data/`, `eval/runs/`, `materiais-demo/`, etc.) intocados e fora dos commits.
- Corretude: C1=1, C2=1

## Notas

### Dificuldade esperada
2/10 — ajustes de interpretação e build pontual.

### Dificuldade sentida
1/10 — correções textuais pontuais guiadas pela inspeção da sonda; o build existente validou formatação e integridade sem iterações.

### Revisão
- Orquestrador: GPT-6.2 Sol (OpenAI)
- Alvo: entrega `1405bd9`, registro `688688d`
- Avaliações: GPT-5.6 Terra 9,5/10 (fechar); GLM-5.3-Flash 9/10 (fechar; mesma identidade do executor, sessão independente); GPT-6 Luna 7/10 (corrigir).
- Nota final: 8,50/10 (média dos três pareceres).
- Parecer: C1 e C2 atendidos. F06 registra separadamente a abstenção e a rejeição pelo contrato. A frase questionada por Luna admite leitura mais enfática quando isolada, mas o parágrafo qualifica explicitamente a associação como observacional e declara que o desenho não demonstra causalidade; não ficou pendente correção neste escopo. O orquestrador confirmou build de prova isolado com 14 páginas, verificador documental aprovado, 16 checksums, PDFs idênticos e CRC do ZIP íntegro; 17 entradas confirmadas pelos revisores.
- Decisão: fechar
- Reversão: não se aplica
- Próximo passo: nenhuma pendência da família 006.

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
