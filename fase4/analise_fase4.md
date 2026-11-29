# Análise Crítica da Entrega da Fase 4 — EduAgent-OS v0.1

**Data da análise:** 2026-11-29  
**Escopo:** Revisão exploratória dos requisitos da Fase 4 (`fase4/MO810_2026-Fase4.pdf` e `fase4/template-fase4.tex`)  

---

## 1. Requisitos Explicitamente Exigidos pela Fase 4

### 1.1 Requisitos do enunciado (`fase4/MO810_2026-Fase4.pdf`)

O enunciado oficial estabelece dois grupos de requisitos — **Desenvolvimento** e **Submissão** — e uma **Nota** de avaliação:

1. **Conteúdo experimental:** apresentar os resultados experimentais obtidos a partir da implementação e avaliação da solução, evidenciando impactos e benefícios de acordo com os procedimentos de avaliação definidos na **Fase 2**.
2. **Resultados qualitativos e quantitativos (se aplicável):** demonstrar como as técnicas de agentes e sistemas multiagentes com LLMs contribuíram para atingir os objetivos definidos, abrangendo:
   - arquitetura multiagente adotada;
   - mecanismos de orquestração, cooperação e coordenação entre os agentes;
   - uso de ferramentas (*tool use*);
   - estratégias de raciocínio, planejamento e memória;
   - **comparação com os *baselines* considerados**.
3. **Uso obrigatório do template (`fase4/template-fase4.tex`):** seguir as seções obrigatórias e suas instruções de escrita, que são utilizadas diretamente como **critérios de avaliação**:
   - **Capa:** título do projeto, nomes e RAs da dupla.
   - **Seção 1 — Contexto da Avaliação:** contexto da avaliação, como a solução foi testada/avaliada, critérios de sucesso retomando a Fase 2, cenários de teste, *baselines* de comparação, condições de execução (LLMs, ferramentas, limites), relevância do problema e conexão com os ODS.
   - **Seção 2 — Resultados Experimentais:** resultados quantitativos (gráficos, tabelas, números — ex.: taxa de sucesso, precisão, correção de uso de ferramentas, número de interações entre agentes, custo e latência) e qualitativos (*feedback* de usuários-alvo, observações de comportamento, exemplos de execução, benefícios intangíveis no contexto do ODS); descrição detalhada de como foram obtidos e o que indicam sobre o cumprimento dos objetivos.
   - **Seção 3 — Discussão:** análise crítica dos resultados (o que funcionou bem, o que não funcionou e por quê), cobrindo aspectos próprios de MAS com LLMs (falhas de orquestração, erros de *tool use*, propagação de erros entre agentes, alucinações, sensibilidade a *prompts*, custo de execução), comparação esperado × alcançado, fundamentação na literatura/trabalhos da Fase 1 e sugestões de melhorias/extensões.
   - **Seção 4 — Conclusão:** síntese dos achados e aprendizados (incluindo lições sobre projeto e uso de agentes com LLMs) e trabalhos futuros/aplicações.
   - **Apêndice (opcional):** tabelas completas, exemplos, *logs* e instrumentos de apoio, se necessário.
   - **Bibliografia.**
4. **Submissão (Classroom):**
   - Apenas um membro da dupla submete dentro do prazo.
   - **Relatório em PDF** com nomeação exata: `fase4_relatorio_<nome_1>_<nome_2>.pdf`.
   - **Código atualizado no repositório:** versão final do projeto contendo os **dados**, os **scripts de experimentação** e as **instruções de execução**.
5. **Nota de avaliação:** a qualidade e a clareza da apresentação dos resultados são aspectos críticos; as evidências devem sustentar as conclusões e estar alinhadas aos critérios de sucesso e métricas definidos na Fase 2.

---

## 2. Inventário do Que Foi Produzido para a Fase 4

### 2.1 Pasta `fase4/`

| Arquivo | Papel na entrega | Estado observado |
|---|---|---|
| `fase4/fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf` | PDF oficial de submissão | 12 páginas (capa + 10 pág. de conteúdo/apêndice + 1 pág. de referências); SHA-256 idêntico a `fase4_relatorio_experimental.pdf` |
| `fase4/fase4_relatorio_experimental.tex` | Fonte LaTeX do relatório | 328 linhas; compila sem referências indefinidas nem *overfull boxes* |
| `fase4/fase4_relatorio_experimental.pdf` | Cópia de build do PDF | Idêntico ao PDF de submissão (`1c85c0b9...`) |
| `fase4/references.bib` | Base BibTeX | 14 entradas únicas (11 citadas, 3 não citadas) |
| `fase4/figuras/bateria-latencia.pdf` | Figura 1 (Seção 2.1) | **Defeito visual grave no eixo X** (ver Seção 4.2) |
| `fase4/figuras/bateria-modos.pdf` | Figura 2 (Seção 2.1) | **Inconsistência métrica/conceitual** (ver Seção 4.2) |
| `fase4/figuras/resumo-figuras.json` | Metadados das figuras | Estatísticas extraídas de JSON temporário em `/tmp/opencode/...` |
| `fase4/README-entrega.md` | Guia e checklist de submissão | **Desatualizado na contagem de páginas** (diz 11; PDF tem 12) e não menciona `figuras/` |
| `fase4/verificacao_documental.json` | Saída do verificador + build | `status: "passed"`, `total_pages: 12` |
| `fase4/SHA256SUMS.txt` | Digests SHA-256 | 10/10 válidos contra disco, mas **omite `fase4/figuras/*`** |
| `fase4/scripts/verificar_documentos.py` | Verificador documental stdlib | Executa e retorna `status: "passed"` |
| `fase4/scripts/gerar_entrega.py` | Pipeline de compilação e ZIP | Compila e valida, mas **não empacota `fase4/figuras/`** |
| `fase4/template-fase4.tex` e `fase4/MO810_2026-Fase4.pdf` | Referências oficiais da disciplina | Preservados intactos |

### 2.2 Artefatos de experimentação e documentação no restante do repositório

- **Consolidação de evidências:** `eval/RESULTADOS-FASE4.md` (consolida executado, ausências declaradas, proposto-não-medido e comandos de reprodução).
- **Scripts de experimentação:** `eval/bateria_agenda.py` (novo na Fase 4), `eval/gerar_figuras_fase4.py` (novo na Fase 4), `eval/ensaio_longitudinal.py` (herdado da Fase 3 / task 017) e `eval/datasets/scripts/gerar_agenda.py`.
- **Dados e manifestos:** `eval/datasets/agenda/{pequenas.jsonl, borda.jsonl, manifesto.json}` (100 instâncias sintéticas + 6 bordas com SHA-256 verificados), `eval/datasets/contagens-vs-metas.md`, `eval/annotation/README.md`, `eval/relatorio-testes-mvp.md` e manifestos das demais coleções (atualmente com contagem 0).
- **Instruções de execução:** `README.md` (seções *"Experimentos da Fase 4 (Reprodutibilidade)"* e *"Compilação, Validação e Pacote da Fase 4"*).

---

## 3. Verificação de Aderência aos Requisitos Explicitamente Exigidos

A tabela abaixo verifica exclusivamente os entregáveis e critérios explicitamente exigidos por `MO810_2026-Fase4.pdf` (e, por remissão direta dele, por `template-fase4.tex`).

| Requisito explícito (`MO810_2026-Fase4.pdf`) | Status | Avaliação objetiva |
|---|---|---|
| **PDF com nomeação exata** (`fase4_relatorio_<nome_1>_<nome_2>.pdf`) | **Atendido** | `fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf` existe, abre corretamente (12 pág.) e segue exatamente o padrão pedido. |
| **Template oficial e seções obrigatórias** | **Atendido** | Capa preenchida (título, nomes, RAs), 4 seções obrigatórias, Apêndice e Bibliografia presentes; nenhum marcador `$<...>$` ou `%isso deve ser removido` remanescente. |
| **Contexto da Avaliação (Seção 1)** | **Atendido** | Retoma o protocolo da Fase 2 (`08_mapa_completo_da_testagem.md`), lista critérios propostos, *baselines* previstos, condições reais de execução (`manifest.json`, hardware, limites), cenários executados, conexão com ODS 4 e declara explicitamente o escopo parcial. |
| **Resultados Experimentais (Seção 2) — quantitativos e qualitativos** | **Parcial (com defeitos nos gráficos)** | Apresenta 3 blocos quantitativos (bateria determinística de agenda, síntese do ensaio longitudinal, suíte `pytest`) e 4 observações qualitativas. Porém: (i) **nenhuma métrica de qualidade pedagógica, RAG, citações, tokens ou latência por agente foi medida**; (ii) a bateria de agenda não envolve LLM nem fluxo ponta a ponta; (iii) **Figuras 1 e 2 têm defeitos relevantes** (ilegibilidade e imprecisão métrica); (iv) não há *feedback* de usuários (ausência declarada). |
| **Comparação com os *baselines* considerados** | **Não atendido (ausência declarada)** | Os *baselines* e ablações da Fase 2 (`MA_FULL` vs. `SA_EQUIVALENT`, `MA_NO_LONG_MEMORY`, `MA_NO_COMPACTION`, `MA_ALL_SKILLS`, `MA_REDUCED_SKILL`) são descritos, mas **nenhum foi executado**. |
| **Alinhamento aos critérios de sucesso e métricas da Fase 2** | **Parcial (alinhado no discurso, não executado nos números)** | O relatório referencia fielmente o Mapa 08 e não fabrica números nem confunde metas propostas com resultados. Contudo, **nenhum dos critérios de sucesso da Fase 2** (TSR, recall ≥ 0,90, $\kappa \ge 0,70$, F01–F24 via `FaultController`, bootstrap pareado) foi efetivamente avaliado. |
| **Discussão (Seção 3)** | **Atendido** | Cobre o que funcionou e o que falhou com explicação de mecanismo, aborda orquestração, *tool use*, sensibilidade a *prompts*, custo/limites de memória, esperado × alcançado, literatura (MetaGPT, Voyager, RRF, etc.) e melhorias priorizadas. A propagação de erros F01–F24 é corretamente delimitada como não medida. |
| **Conclusão (Seção 4)** | **Atendido** | Sintetiza achados dentro dos limites da evidência, extrai lições sólidas sobre engenharia de MAS *fail-closed* e delimita trabalhos futuros. |
| **Clareza e qualidade da apresentação dos resultados** | **Parcial** | A redação e as tabelas têm alta qualidade, mas a **Figura 1 ilegível** e a **Figura 2 com rótulo/métrica inconsistentes** comprometem diretamente esse critério crítico destacado na Nota do enunciado. |
| **Código atualizado no repositório (dados, scripts e instruções)** | **Atendido com ressalvas** | Código, dataset sintético de agenda, drivers (`bateria_agenda.py`, `ensaio_longitudinal.py`, `gerar_figuras_fase4.py`) e instruções no `README.md` estão presentes. Ressalvas: 6 falhas pré-existentes em `pytest`, inconsistências no `README.md` (`timezone`, promessa da Fase 4 na linha 839, omissão de `gerar_figuras_fase4.py`), e `fase4/figuras/` fora do ZIP/checksums. |

---

## 4. Análise Crítica Detalhada dos Entregáveis

### 4.1 Pontos fortes

1. **Rigor e honestidade epistemológica exemplares:** o relatório separa com disciplina rara o que é *executado com evidência*, o que é *ausência declarada* e o que é *proposto-não-medido*. Não há inflação artificial de resultados, simulação indevida de anotadores humanos nem apresentação de metas da Fase 2 como métricas atingidas.
2. **Transparência sobre o desvio de protocolo na bateria de agenda:** a Seção 2.1 declara abertamente que `eval/bateria_agenda.py` invoca `eduagent.services.scheduling.solve_schedule` por *import* direto (sem LLM e sem passar pela CLI/API) e justifica tecnicamente o motivo com evidências das tentativas em `eval/RESULTADOS-FASE4.md`. Tratar a própria falta de canal sintético na superfície pública como achado de desenho na Seção 3 é uma leitura madura.
3. **Qualidade da análise técnica de falhas na Seção 3:** a discussão dos achados do ensaio longitudinal (deriva de API do Docling, `fork` × `RLIMIT_AS` vs. `spawn`, desalinhamento de `MemoryPack.Origin`, reuso de `operation_id`, rubricas multi-critério geradas pelo LLM rejeitadas por `FORMAL_DIVERGENCE`) conecta-se bem à literatura de MAS (ex.: `MetaGPT`) e evidencia o valor prático do desenho *fail-closed*.
4. **Rastreabilidade documental:** cada afirmação numérica do relatório remete explicitamente à seção correspondente de `eval/RESULTADOS-FASE4.md` ou `eval/relatorio-testes-mvp.md`, e o Apêndice consolida bordas, correções e ausências sem introduzir números novos.

### 4.2 Defeitos críticos (alto impacto na avaliação)

#### C1. Figura 1 (`fase4/figuras/bateria-latencia.pdf`, pág. 5) tem eixo X ilegível e rótulos inconsistentes
- **O que ocorre:** na renderização real do PDF (página 5), os 10 rótulos horizontais das famílias (`janela-unica`, `duas-janelas`, `densidade-baixa`, ..., `janelas-esparsas`) sobrepõem-se completamente, formando uma mancha de texto ilegível. Além disso, os números acima dos nomes aparecem como `1, 2, 3, 4, 5, 6, 7, 8, 9, f10`.
- **Causa raiz:** em `eval/gerar_figuras_fase4.py:44`:
  ```python
  tick_labels=[r.removeprefix("f0").replace("-", "\n", 1) for r in rotulos]
  ```
  `removeprefix("f0")` remove `f0` de `f01`..`f09`, mas preserva `f10`; e os nomes extensos em fonte padrão na horizontal não cabem lado a lado em `figsize=(7.2, 3.4)`.
- **Impacto:** alto. A Nota de `MO810_2026-Fase4.pdf` destaca que *"A qualidade e a clareza da apresentação dos resultados serão aspectos críticos na avaliação"*.

#### C2. Figura 2 (`fase4/figuras/bateria-modos.pdf`, pág. 5) compara grandezas heterogêneas sob rótulo incorreto
- **O que ocorre:** a Figura 2 exibe duas barras (`100` para `emulado` e `4` para `contíguo`) com o eixo Y rotulado como `"casos OPTIMAL concordantes com o oráculo (de 100)"`, e a legenda no `.tex` (linha 165) afirma `"100/100 no modo emulado ... contra 4/100 no modo contíguo"`.
- **Causa raiz:** em `eval/gerar_figuras_fase4.py:79-93`:
  - A barra esquerda plota `conc` = **concordância total** nos 100 casos, que soma **90 casos `OPTIMAL` + 10 casos `INFEASIBLE`** (família `f08-inviavel-marginal`). Portanto, **não** são 100 casos `OPTIMAL`.
  - A barra direita plota `status_co.get("OPTIMAL", 0)` = **4**, contando apenas os casos viáveis resolvidos como `OPTIMAL` e **excluindo** os 10 casos `INFEASIBLE` de `f08-inviavel-marginal` (que também retornaram `INFEASIBLE`, concordando com o oráculo inviável!).
- **Impacto:** alto. Em um relatório cuja principal virtude é o rigor metodológico, misturar *concordância total (viáveis + inviáveis)* em uma barra com *contagem de `OPTIMAL` (só viáveis)* na outra — e rotular o eixo como `OPTIMAL concordantes (de 100)` — é um erro factual verificável pelo leitor. A comparação precisa ser homogênea:
  - ou **sobre os 90 casos viáveis por construção**: `90/90` (`emulado`) vs. `4/90` (`contíguo`) retornando `OPTIMAL`;
  - ou **sobre todos os 100 casos (concordância com o oráculo)**: `100/100` (`emulado`: 90 `OPTIMAL` + 10 `INFEASIBLE`) vs. `14/100` (`contíguo`: 4 `OPTIMAL` + 10 `INFEASIBLE`, verificando no JSON se todos os 10 de `f08` deram `INFEASIBLE` no modo contíguo — o que é matematicamente garantido, já que restrição mais forte preserva inviabilidade).

#### C3. Lacuna substantiva frente ao objetivo central da Fase 4 (risco avaliativo estrutural)
- **Diagnóstico:** embora a campanha parcial esteja impecavelmente declarada, o enunciado pede que o relatório demonstre **como as técnicas de agentes e MAS com LLMs contribuíram para atingir os objetivos** e **a comparação com os *baselines* considerados**. Hoje:
  - O único experimento novo da Fase 4 (`bateria_agenda.py`) testa apenas o solver CP-SAT sem LLM e sem orquestração multiagente.
  - O ensaio longitudinal (`eval/relatorio-testes-mvp.md`) é evidência qualitativa/funcional herdada da Fase 3 (22/10/2026) e perdeu seus traces de execução (latência, tokens, número de interações por agente).
  - Não há nenhuma execução de *baseline* (`SA_EQUIVALENT`) nem de ablação (`MA_NO_*`).
- **Impacto:** alto risco na nota de mérito experimental, mesmo que a honestidade proteja contra penalidades éticas/metodológicas. Se houver tempo antes da submissão, mesmo uma pequena comparação controlada reproduzível (ou a reexecução do ensaio longitudinal com coleta preservada de traces, tokens e latência por agente/passo) fortaleceria substancialmente a Seção 2. Caso não haja tempo/recurso, a honestidade atual é a postura correta — mas não se deve subestimar o peso dessa lacuna na rubrica da disciplina.

---

### 4.3 Defeitos médios (inconsistências documentais, reprodutibilidade e empacotamento)

#### M1. `fase4/scripts/gerar_entrega.py` não empacota `fase4/figuras/` no `SHA256SUMS.txt` nem no ZIP
- Em `fase4/scripts/gerar_entrega.py:342-352`, a lista `payload` não inclui `fase4/figuras/bateria-latencia.pdf`, `fase4/figuras/bateria-modos.pdf` nem `fase4/figuras/resumo-figuras.json`.
- Consequência: o `eduagent_fase4_entrega.zip` não é autossuficiente para recompilar `fase4_relatorio_experimental.tex`, e as figuras incluídas no PDF final não têm integridade registrada em `fase4/SHA256SUMS.txt`.

#### M2. `fase4/README-entrega.md` desatualizado após o commit `6c05f1c`
- A linha 32 informa `11 páginas (capa + conteúdo)`, enquanto o PDF atual possui **12 páginas** (confirmado por `fase4/verificacao_documental.json:21` e inspeção do PDF).
- A seção de arquivos principais (linhas 6–12) não menciona `fase4/figuras/` nem `eval/gerar_figuras_fase4.py`.

#### M3. Contradição aparente sobre `timezone` entre o relatório da Fase 4 e o `README.md` raiz
- O relatório (`fase4_relatorio_experimental.tex`, linhas 107, 169, 174, 184, 238, 270) afirma reiteradamente que o sistema opera com `timezone: null` (UTC, pendente de confirmação explícita).
- Já o `README.md` (linha 552 e exemplo na linha 608) descreve detecção automática de fuso horário IANA (`America/Sao_Paulo`, `source: "system_auto:env"`).
- Mesmo que a explicação seja a diferença entre o estado congelado da task 017 (`config/default.yaml` / `manifest.json`) e melhorias posteriores na branch `melhorias-jociclelio`, um avaliador lendo ambos os documentos perceberá a contradição se ela não for explicitada.

#### M4. Expectativa inconsistente no `README.md:839`
- A seção *"Convenções de Desenvolvimento e Versionamento"* do `README.md` (linha 839) afirma: *"os experimentos comparativos (`MA_FULL` vs. `SA_EQUIVALENT`) e ablações estatísticas pertencem à Fase 4 (Mapa 08)"*.
- Como esses experimentos não foram executados na Fase 4, a frase cria uma contradição direta com o relatório e com `eval/RESULTADOS-FASE4.md`.

#### M5. 6 falhas pré-existentes na suíte `pytest` sem aviso na seção de testes do `README.md`
- O relatório (Seção 2.3) e `eval/RESULTADOS-FASE4.md` (§1.3) registram honestamente **635 passed, 6 failed** (regressão de testes após o commit `cf263c5`).
- Porém, o `README.md` (linhas 447 e 583–586) anuncia *"641 Testes Pytest"* e instrui rodar `uv run pytest tests/` sem alertar que 6 testes falham no estado atual da branch. Um avaliador reproduzindo o README encontrará falhas inesperadas.

#### M6. Reprodutibilidade das figuras ausente do `README.md` e acoplada a caminho temporário
- A seção *"Experimentos da Fase 4 (Reprodutibilidade)"* do `README.md` (linhas 728–777) não documenta o comando de `eval/gerar_figuras_fase4.py` nem informa que ele requer `matplotlib` (fora do `uv.lock`).
- `fase4/figuras/resumo-figuras.json` aponta para `"fonte": "/tmp/opencode/fase4-correcao-001/bateria-agenda/resultados-bateria-agenda.json"`, arquivo temporário inexistente no repositório.

---

### 4.4 Defeitos menores e polimento editorial

1. **Acentuação ausente em `fase4/references.bib` visível no PDF (pág. 12):** as entradas `bonsai2`, `docling`, `lgstate` e `pydstrict` contêm `"Documentacao"` e `"Revisao"` sem acento/cedilha, renderizados literalmente na página 12 do PDF.
2. **3 referências não citadas em `fase4/references.bib`:** `pydstrict`, `packer2023memgpt` e `gou2024tora` (`uncited_unique: 3`). Como a Seção 3 do template pede retomar a literatura da Fase 1, `MemGPT` (memória) e `ToRA` (integração de ferramentas determinísticas) são referências naturais que poderiam ser citadas ou removidas se não usadas.
3. **Estilo bibliográfico (`plainnat` vs. `aasjournal`):** o template usa `\bibliographystyle{aasjournal}`, e o relatório usa `plainnat` (documentado em `README-entrega.md` como fallback quando `aasjournal` não está no TeX Live local). Funciona bem e passa no verificador, mas vale confirmar se o estilo está aceitável para o docente.
4. **Comentário desatualizado no preâmbulo do `.tex` (linha 35):** cita `teto orientado de ~6 páginas fora a capa`, enquanto o documento atual tem 11 páginas fora a capa (12 no total).
5. **Portabilidade Windows nos scripts de `fase4/` e `eval/`:** `gerar_entrega.py` e `bateria_agenda.py` usam `/tmp/opencode` por padrão, e `gerar_entrega.py` fixa `_BIBTEX_BLG_TEMPLATE` para `TeX Live 2026/Arch Linux` (não dispara atualmente pois há citações no `.tex`, mas vale ciência).

---

## 5. Sugestões de Modificação (Não Executadas)

As sugestões abaixo estão ordenadas por prioridade (**P0** = corrigir antes de submeter; **P1** = recomendável para coerência e reprodutibilidade; **P2** = polimento).

### Prioridade P0 (Bloqueantes / Alto impacto)

1. **Corrigir a legibilidade e os rótulos da Figura 1 (`eval/gerar_figuras_fase4.py` + regenerar `fase4/figuras/bateria-latencia.pdf`):**
   - Em `eval/gerar_figuras_fase4.py:44`, substituir `r.removeprefix("f0")` por formatação uniforme (`f01`..`f10` ou `F01`..`F10`), usando rótulos curtos e/ou rotacionados (`rotation=30` ou `35`, `ha="right"`, `fontsize=8`) ou um boxplot horizontal (`vert=False` / `orientation="horizontal"`) para que todos os 10 nomes das famílias fiquem 100% legíveis.
2. **Corrigir a inconsistência métrica/conceitual da Figura 2 (`eval/gerar_figuras_fase4.py` + `fase4/fase4_relatorio_experimental.tex`):**
   - Alinhar o que é contado nas duas barras de `fig_modos` e o rótulo do eixo Y:
     - **Opção A (recomendada, sobre todos os 100 casos):** plotar **concordância total com o oráculo** — ou empilhar `OPTIMAL` (viáveis) e `INFEASIBLE` (inviáveis) — deixando explícito `100/100` (`90 OPTIMAL + 10 INFEASIBLE`) no modo emulado vs. `14/100` (`4 OPTIMAL + 10 INFEASIBLE`) no modo contíguo, com eixo Y `"casos concordantes com o oráculo (de 100)"`.
     - **Opção B (sobre os 90 casos viáveis):** filtrar `esperado["viavel"] == True` e comparar `90/90` vs. `4/90` com eixo Y `"casos viáveis resolvidos como OPTIMAL (de 90)"`.
   - Atualizar a legenda da Figura 2 em `fase4/fase4_relatorio_experimental.tex:165` para refletir exatamente a mesma grandeza.
3. **Recompilar o PDF e atualizar artefatos derivados após ajustar as figuras:**
   - Reexecutar `python3 fase4/scripts/gerar_entrega.py` para regenerar `fase4_relatorio_experimental.pdf`, `fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`, `verificacao_documental.json` e `SHA256SUMS.txt`.

### Prioridade P1 (Coerência, reprodutibilidade e empacotamento)

4. **Incluir `fase4/figuras/` no empacotamento e checksums (`fase4/scripts/gerar_entrega.py`):**
   - Adicionar `*sorted((ROOT / "figuras").glob("*"))` (ou os arquivos `.pdf` e `.json` de `figuras/`) em `payload` (`gerar_entrega.py:342-352`) para que o ZIP seja autocontido e os hashes das figuras constem em `SHA256SUMS.txt`.
5. **Atualizar `fase4/README-entrega.md`:**
   - Corrigir a contagem de páginas na linha 32 (`11 páginas` → número real após recompilação, hoje `12 páginas`).
   - Listar `fase4/figuras/` e `eval/gerar_figuras_fase4.py` na seção de arquivos principais e atualizar a contagem de checksums (`10/10` → novo total).
6. **Alinhar o `README.md` raiz com o estado real da Fase 4:**
   - Linha 839: corrigir a frase que promete `MA_FULL` vs. `SA_EQUIVALENT` e ablações na Fase 4, indicando que o desenho pertence ao Mapa 08 e que a Fase 4 entrega a campanha parcial documentada em `eval/RESULTADOS-FASE4.md`.
   - Linhas 583–586: acrescentar nota breve indicando as 6 falhas pré-existentes registradas em `eval/RESULTADOS-FASE4.md` §1.3 (ou corrigi-las antes da entrega final, caso decidam abrir exceção para `tests/`).
   - Seção *"Experimentos da Fase 4 (Reprodutibilidade)"* (linhas 728–777): incluir o comando de geração das figuras (`eval/gerar_figuras_fase4.py`) e a nota de dependência do `matplotlib`.
   - Esclarecer em uma linha (no `README.md` ou no `.tex`) a diferença entre `timezone: null` no estado congelado da avaliação (`config/default.yaml` / `manifest.json`) e a detecção automática de fuso na branch atual (`eduagent/config.py`).

### Prioridade P2 (Polimento e opcional de mérito experimental)

7. **Corrigir acentuação em `fase4/references.bib`:** trocar `Documentacao` → `Documentação` e `Revisao` → `Revisão` (linhas 11, 18, 44, 52).
8. **Limpar ou aproveitar as 3 entradas não citadas em `fase4/references.bib`:** citar `packer2023memgpt` e `gou2024tora` na Seção 3 (onde fazem conexão direta com memória bitemporal e integração de solver determinístico) e remover `pydstrict` se não for citado.
9. **Remover comentário desatualizado em `fase4/fase4_relatorio_experimental.tex:35`** (`~6 páginas fora a capa`).
10. **(Opcional, se houver tempo hábil antes da entrega) Reforçar evidência empírica de LLM/MAS:** reexecutar `eval/ensaio_longitudinal.py` preservando o resumo de traces (contagem de spans, tokens de entrada/saída e latência por passo/agente) em arquivo versionado sob `eval/`, para preencher a ausência de métricas de interação/custo/latência por agente que o template sugere na Seção 2.
