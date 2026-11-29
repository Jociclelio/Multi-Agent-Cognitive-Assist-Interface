# Fixtures de registros (mapa etapa 8, §3) — task 002

Fixtures **sintéticas** para validação dos cinco schemas estritos
(`CaseRecord`, `GoldRecord`, `RunRecord`, `MetricRecord`, `AnnotationRecord`):

- `positivos/` — documentos válidos, um por schema; devem passar em
  `eval.schemas.validate_document`.
- `negativos/` — documentos inválidos, um por regra violada (campo extra,
  split fora do enum, ref sem formato sha256, arrays vazios no ouro,
  condição fora do §5, harness_error sem message, métrica indefinida sem
  `missing_reason`, denominador zero com valor, `infinite` com valor, label
  ausente, span invertido); devem ser **rejeitados com erro claro**
  (caminho JSON + causa).

Tudo aqui é sintético e commitável: nenhum conteúdo de corpus restrito,
nenhuma execução real e nenhum resultado medido. O corpo dos documentos usa
hashes fabricados (`sha256:aaaa...`, `b2b2...`, ...) apenas para satisfazer o
formato content-addressed do mapa §3.
