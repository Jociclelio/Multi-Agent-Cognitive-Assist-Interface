"""Anotação humana cega e juiz secundário (mapa §9) — implementação (task 007).

Export cego de artefatos (sem nome de condição, trace de identidade ou
resposta do Monitor), import de anotações, acordo entre dois especialistas
antes da adjudicação e adjudicação por terceiro. Formato
``AnnotationRecord`` no mapa §3.4; mapa blind→run separado e oculto aos
anotadores. Juiz LLM secundário (modelo/prompt/hash separados, order A/B e
B/A, controles de paráfrase/length) com calibração contra humanos
registrada ANTES do uso — fail-closed, sem execução de modelo nesta task.

Este diretório também preserva os documentos de rubrica v0.1 da Fase 4
(``rubricas-v0.1-rascunho.md``/``README.md``) — artefatos anteriores que
não fazem parte do harness.
"""

from importlib import import_module as _import_module

_mod = _import_module("eval.annotation.import")  # "import" é palavra reservada
AnnotationPipelineError = _mod.AnnotationPipelineError  # noqa: F401

