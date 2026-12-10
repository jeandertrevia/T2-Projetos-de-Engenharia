# Mapa de vínculo com as disciplinas

Relação entre os conceitos das disciplinas anteriores da especialização e
onde eles aparecem na arquitetura e no código deste projeto.

## Disciplinas aplicadas diretamente

| Disciplina | Conceito aplicado | Onde aparece no projeto |
| --- | --- | --- |
| Arquitetura de Sistemas | Problema de negócio antes da tecnologia; requisitos e decisões registradas, com alternativas e trade-offs | [README](../README.md#problema-de-negócio), [decisões e alternativas](arquitetura.md#decisões-e-alternativas), [especificação do formulário](formulario-avaliacao-transicao-spec.pdf) |
| Arquitetura de Microsserviços | Desacoplamento produtor/consumidor por eventos: o app só grava o JSON e não conhece o pipeline, e o pipeline reage à chegada do arquivo. Cada parte é implantada de forma independente | [`apps/formulario_transicao/`](../apps/formulario_transicao/) (produtor), [`app.yaml`](../app.yaml), file arrival trigger em [`jobs.yml`](../pipeline/resources/jobs.yml) (consumidor) |
| Tecnologias de Big Data | Spark (Structured Streaming / Auto Loader), formato Delta Lake, lakehouse e arquitetura medalhão (bronze/prata/ouro) | [`ingest_bronze.py`](../pipeline/src/ingest_bronze.py), schemas `bronze`/`prata`/`ouro` em [`dbt_project.yml`](../pipeline/dbt/dbt_project.yml) |
| Processamento de Dados (batch e tempo real) | Ingestão incremental com checkpoint (exactly-once por arquivo), `trigger(availableNow)` como micro-batch disparado por evento, window functions (`LEAD`) para sequência temporal por internação | [`ingest_bronze.py`](../pipeline/src/ingest_bronze.py), [`int_internacoes_sequencia.sql`](../pipeline/dbt/models/intermediate/int_internacoes_sequencia.sql) |
| DataOps | Pipeline como código (Databricks Asset Bundle), CI/CD com validação em PR e deploy no merge, testes automatizados (dbt tests), observabilidade da qualidade como métrica | [`databricks.yml`](../pipeline/databricks.yml), [`ci.yml`](../.github/workflows/ci.yml), `_*__models.yml` em [`pipeline/dbt/models/`](../pipeline/dbt/models/), página "Qualidade de Dados" do dashboard |
| Governança de Dados | Qualidade de dados como gate (regras, quarentena, relatório), dicionário de dados, catálogo centralizado (Unity Catalog), privacidade (LGPD): uso de dado sintético no lugar de dado clínico real | [`models/qualidade/`](../pipeline/dbt/models/qualidade/), [`dicionario_de_dados.md`](dicionario_de_dados.md), [`dados/gerar_formularios.py`](../dados/gerar_formularios.py) |
| Análise de Dados | Definição de KPIs a partir de perguntas de negócio, agregações por dimensão (hospital, profissional, mês), visualização para quem decide | marts em [`pipeline/dbt/models/ouro/`](../pipeline/dbt/models/ouro/), [dashboard](../pipeline/dashboards/pipeline_tcc_indicadores.lvdash.json), [resultados](../README.md#dados-e-resultados) |

## Disciplinas aplicadas parcialmente ou como evolução

| Disciplina | Situação | Próximo passo possível |
| --- | --- | --- |
| Machine Learning para Engenharia de Dados | Parcial: o pipeline já produz as variáveis que um modelo usaria (`total_criterios_favoraveis`, `total_criterios_alerta`, `pontuacao_seguranca`, `horas_ate_proxima_avaliacao`), e o alvo `transicao_efetivada_real` fica na camada prata. O indicador atual é uma regra explicável, não um modelo. | Treinar um classificador para prever a efetivação da transição, usando `prata_avaliacoes` como fonte de features. |
| Processamento de Linguagem Natural | Não aplicado: o campo `justificativa` (texto livre) é armazenado, mas não é analisado. | Classificar ou resumir as justificativas (LLM como etapa da transformação) e cruzar com a concordância. |
