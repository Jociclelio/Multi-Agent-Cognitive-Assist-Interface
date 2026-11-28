# Task 005: Build final, verificação, nomeação e pacote de submissão

Estado: pendente
Depende de: 004
Origem: nenhuma

## Prompt
Fechar a entrega da Fase 4:

1. **Build final**: executar `python3 fase4/scripts/gerar_entrega.py` para gerar o PDF final com nomeação exata do enunciado (`fase4_relatorio_rafael-attilio-agricola_jociclelio-castro-macedo-junior.pdf`), `SHA256SUMS.txt` e validação de checksums. Se o ambiente não tiver TeX Live, registrar impedimento e entregar pipeline pronto (padrão da Fase 3), com build executado na máquina do usuário.
2. **Verificação integral**: `python3 fase4/scripts/verificar_documentos.py` com `status: passed`; conferência ponto a ponto contra o enunciado (`fase4/MO810_2026-Fase4.pdf`): seções obrigatórias, nomeação, formato PDF, instruções de template removidas.
3. **Repositório atualizado** (requisito de código do enunciado): conferir que `README.md` contém instruções de execução dos experimentos da Fase 4 (ambiente `uv sync --frozen`, obtenção dos modelos, comandos da bateria de agenda e do ensaio longitudinal, localização dos dados e evidências) — atualizar seção existente se necessário, sem reescrever o que a Fase 3 já documentou.
4. **Sanidade final**: `uv run pytest tests/` integral passando; `git status` limpo de artefatos temporários (ZIPs ignorados); diff confirmando `eduagent/`, `manifest.json`, `uv.lock`, `fase3/` e `fase4/template-fase4.tex` intocados; checklist de submissão (arquivo único PDF nomeado, submissão por um membro da dupla via Classroom até 30/11) registrado em `fase4/README-entrega.md`.

Restrições: nenhum dado novo gerado nesta task (só empacotamento/verificação); commits de entrega e registro separados; temporários em `/tmp/opencode`.

## Contexto
- `fase4/MO810_2026-Fase4.pdf` — requisitos de submissão (nomeação, Classroom, prazo 30/11).
- `fase4/scripts/gerar_entrega.py`, `fase4/scripts/verificar_documentos.py`, `fase4/README-entrega.md` — da task 002.
- `fase3/scripts/gerar_entrega.py` e `fase3/README-entrega.md` — padrão de referência do fluxo de entrega.
- `README.md` (raiz) — instruções de reprodutibilidade da Fase 3 a estender.
- `AGENTS.md` (raiz) — invariantes de intocabilidade e regras do repositório.

## Corretude
- [ ] C1 — PDF final existe com o nome exato do enunciado, `SHA256SUMS.txt` confere, e `verificar_documentos.py` retorna `passed` (seções completas, citações consistentes, sem placeholders).
- [ ] C2 — `README.md` documenta execução completa dos experimentos da Fase 4 (dados, scripts, comandos); suíte raiz `uv run pytest tests/` integral passando.
- [ ] C3 — Diff final confirma intocabilidade de `eduagent/`, `manifest.json`, `uv.lock`, `fase3/` e `fase4/template-fase4.tex`; checklist de submissão registrado; nenhum arquivo temporário commitado.

## Execução
- Modelo: —
- Base: —
- Entrega: —
- Arquivos da entrega: —
- Evidências: —

## Notas

### Dificuldade esperada
1/10 — Empacotamento e verificação sobre pipeline já validado; único risco é TeX ausente no ambiente (impedimento conhecido da Fase 3, com fluxo de contorno já exercitado).

### Dificuldade sentida
_/10 — <Justificativa do executor, na mesma escala.>

### Revisão
- Orquestrador: —
- Alvo: <SHAs da entrega e versão do registro revisado>
- Avaliações: <modelo A: _/10; modelo B: _/10; modelo C: _/10>
- Nota final: _/10
- Parecer: <síntese dos achados, evidências, divergências e Corretude pendente>
- Decisão: <fechar | corrigir | reiniciar | repartir; pendente se bloqueada>
- Reversão: <SHA ou não se aplica>
- Próximo passo: <subtasks em ordem ou próxima task liberada>

Plano: [plan.md](../../plans/13-fase4-relatorio-experimental/plan.md)
