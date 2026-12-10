# Testes e validações

Os testes e as validações de qualidade de dados deste projeto ficam junto do
pipeline dbt e rodam automaticamente em toda execução do Job
(`dbt build` = `dbt run` + `dbt test`).

| Tipo | Onde | O que verifica |
| --- | --- | --- |
| Regras de qualidade linha a linha (9 regras) | [`pipeline/dbt/models/qualidade/formularios_validados.sql`](../pipeline/dbt/models/qualidade/formularios_validados.sql) | Formato de UUID, campos obrigatórios, domínios de `estado_atual` e `direcao_transicao`, faixa de `pontuacao_seguranca`, critérios preenchidos |
| Quarentena | [`quarentena_formularios.sql`](../pipeline/dbt/models/qualidade/quarentena_formularios.sql) | Isola os registros inválidos com `motivos_rejeicao` |
| Relatório de qualidade | [`relatorio_qualidade_resumo.sql`](../pipeline/dbt/models/qualidade/relatorio_qualidade_resumo.sql), [`relatorio_qualidade_por_regra.sql`](../pipeline/dbt/models/qualidade/relatorio_qualidade_por_regra.sql) | Totais válidos/rejeitados, % de qualidade, falhas por regra |
| Testes de contrato (dbt tests) | `_*__models.yml` em [`pipeline/dbt/models/`](../pipeline/dbt/models/) | `unique` e `not_null` nas chaves de cada mart, `accepted_values` nos domínios |
| Validação de infraestrutura | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) | `databricks bundle validate` em todo PR |

## Como executar

```bash
cd pipeline/dbt
dbt build      # roda modelos + testes
dbt test       # somente os testes
```

Resultado esperado: 0 falhas nos testes dbt. Os registros rejeitados podem ser
consultados em `pipeline_tcc.qualidade.quarentena_formularios` e na página
"Qualidade de Dados" do dashboard.
