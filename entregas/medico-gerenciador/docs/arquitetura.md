# Arquitetura

Fluxo ponta a ponta: o formulário clínico (app Streamlit) grava um JSON por
avaliação num Volume do Unity Catalog. A chegada do arquivo dispara um Job do
Databricks, que ingere o JSON em Delta (bronze), valida, coloca em quarentena
o que for inválido e transforma o restante com dbt até a camada ouro, lida
pelo dashboard AI/BI.

## Diagrama

```mermaid
flowchart LR
    subgraph Captura["1. Ingestão (fonte)"]
        A[Formulário Streamlit<br/>Databricks App<br/>apps/formulario_transicao] -->|grava 1 JSON por avaliação| B[(Volume<br/>pipeline_tcc.ingestao.formularios_json)]
        G0[dados/gerar_formularios.py<br/>carga histórica sintética] -->|217 JSON| B
    end

    B -->|file arrival trigger| C{{"4. Orquestração<br/>Job pipeline_tcc_medallion"}}

    subgraph T1["Task 1 — ingest_bronze"]
        C --> D[Auto Loader<br/>pipeline/src/ingest_bronze.py]
        D -->|Delta incremental,<br/>checkpoint| E[(bronze.formularios)]
    end

    subgraph T2["Task 2 — dbt build"]
        E --> F[stg_formularios<br/>tipagem + achatamento]
        F --> G["5. Qualidade<br/>formularios_validados<br/>9 regras"]
        G -->|inválidos| Q[(qualidade.quarentena_formularios)]
        G --> R[(relatorio_qualidade_resumo<br/>relatorio_qualidade_por_regra)]
        G -->|válidos| H[intermediate<br/>indicador + sequência LEAD]
        H --> I[(prata.prata_avaliacoes<br/>prata.prata_internacoes)]
        S[(seed_custo_diario_leito)] --> M
        I --> J[(ouro.mart_transicoes)]
        I --> K[(ouro.mart_operacional_hospital<br/>ouro.mart_operacional_profissional)]
        I --> M[(ouro.mart_economia_estimada<br/>ouro.mart_economia_hospital)]
        I --> N[(ouro.mart_adocao_produto)]
    end

    subgraph Consumo["6. Consumo"]
        O[Dashboard AI/BI Lakeview<br/>3 páginas]
    end

    J --> O
    K --> O
    M --> O
    N --> O
    R --> O
    Q --> O

    subgraph Infra["7. Infra e versão"]
        GH[GitHub + Actions] -->|bundle validate / deploy| DAB[Databricks Asset Bundle<br/>pipeline/databricks.yml]
    end
    DAB -.define.-> C
    DAB -.define.-> O
```

## Camadas obrigatórias

| Camada | Onde aparece no projeto | Evidência ou decisão |
| --- | --- | --- |
| Ingestão | [`pipeline/src/ingest_bronze.py`](../pipeline/src/ingest_bronze.py) | Fonte externa ao pipeline: o formulário preenchido pelo profissional ([`apps/formulario_transicao/`](../apps/formulario_transicao/)) e a carga histórica sintética ([`dados/gerar_formularios.py`](../dados/gerar_formularios.py)). Modo batch incremental: Auto Loader com `trigger(availableNow=True)` e checkpoint, ou seja, reexecutável sem duplicar arquivos já lidos. |
| Armazenamento | Unity Catalog, catalog `pipeline_tcc` | Schemas `ingestao` (Volume com o **JSON original preservado**, nunca alterado) → `bronze` (Delta 1:1 com o JSON) → `qualidade` → `prata` → `ouro`. Arquitetura medalhão. |
| Transformação | [`pipeline/dbt/models/`](../pipeline/dbt/models/) | `staging` (tipagem, achatamento do struct de critérios) → `intermediate` (regra do indicador + window function `LEAD` por internação) → `prata` (grão avaliação e grão internação) → `ouro` (6 marts). Enriquecimento com seed de custo diário de leito. |
| Orquestração | [`pipeline/resources/jobs.yml`](../pipeline/resources/jobs.yml) | Job `pipeline_tcc_medallion` disparado por **file arrival trigger** no Volume (event-driven, sem agendamento manual). Duas tasks com dependência (`ingest_bronze` → `dbt_build`). Monitoramento pela UI/API de Jobs (histórico de execuções, duração, logs por task). |
| Qualidade | [`pipeline/dbt/models/qualidade/`](../pipeline/dbt/models/qualidade/) | 9 regras linha a linha (tabela abaixo); inválidos vão para `quarentena_formularios` com o motivo e **não seguem** para prata/ouro; relatório resumo + por regra; testes dbt (`unique`, `not_null`, `accepted_values`) rodando a cada `dbt build`. |
| Consumo | [`pipeline/dashboards/pipeline_tcc_indicadores.lvdash.json`](../pipeline/dashboards/pipeline_tcc_indicadores.lvdash.json) | Dashboard AI/BI com 3 páginas: Visão Geral (indicadores clínicos), Economia & Produto, Qualidade de Dados (KPIs, falhas por regra, quarentena). |
| Infraestrutura e versão | [`pipeline/databricks.yml`](../pipeline/databricks.yml), [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) | Job, tasks e dashboard definidos como código (Databricks Asset Bundle). GitHub Actions valida o bundle em todo PR e faz deploy ao mergear na `main`. Dependências Python fixadas em `pyproject.toml` / `uv.lock`. |

## Regras de qualidade (camada 5)

Implementadas em [`formularios_validados.sql`](../pipeline/dbt/models/qualidade/formularios_validados.sql).
Cada regra vira uma coluna `chk_*`; `registro_valido` só é `true` se todas passarem.

| # | Regra (`motivos_rejeicao`) | Verificação |
| ---: | --- | --- |
| 1 | `id_formulario_invalido` | `id_formulario` não nulo e no formato UUID |
| 2 | `id_internacao_vazio` | `id_internacao` preenchido |
| 3 | `id_paciente_vazio` | `id_paciente` preenchido |
| 4 | `data_avaliacao_invalida` | `data_avaliacao` convertível para timestamp |
| 5 | `hospital_vazio` | `hospital` preenchido |
| 6 | `estado_atual_fora_do_dominio` | `estado_atual` ∈ {UTI, Semi-UTI, Enfermaria, Home Care} |
| 7 | `direcao_transicao_fora_do_dominio` | `direcao_transicao` ∈ {Manter, Desescalonar, Escalonar} |
| 8 | `pontuacao_seguranca_fora_da_faixa` | `pontuacao_seguranca` entre 0 e 10 |
| 9 | `criterios_nao_preenchidos` | critérios de estabilidade e de instabilidade aguda preenchidos |

## Tratamento de falhas

- **Registro inválido:** isolado em `qualidade.quarentena_formularios` com o motivo; o restante do lote segue normalmente (a quarentena não trava o pipeline).
- **Arquivo reprocessado / reexecução:** o checkpoint do Auto Loader garante que cada JSON seja ingerido uma única vez.
- **Mudança de schema do JSON:** `mergeSchema` + `schemaLocation` do Auto Loader absorvem campos novos sem quebrar a bronze.
- **Falha de task:** a task `dbt_build` depende de `ingest_bronze`; se a ingestão falha, a transformação não roda com dado parcial. A falha fica visível no histórico do Job.
- **Falha de contrato nos dados finais:** os testes dbt rodam dentro do `dbt build`; um teste falhando marca a execução como falha no Job.
- **Mudança de código quebrada:** o CI roda `databricks bundle validate` antes de qualquer merge.

## Decisões e alternativas

| Decisão | Alternativas consideradas | Por que |
| --- | --- | --- |
| Databricks (free tier) como plataforma única | Airflow + Postgres + MinIO em Docker | Um só ambiente para storage, compute, orquestração e BI; o grupo não precisou manter infraestrutura própria. |
| Volume do Unity Catalog como landing | Bucket S3 externo | O file arrival trigger funciona nativamente sobre Volume. S3 externo exigiria External Location com IAM Role e trust policy, e a conta AWS disponível não tinha permissão de IAM. |
| Ingestão event-driven (file arrival) | Agendamento cron diário | O dado nasce no formulário; processar na chegada aproxima o indicador do tempo real, sem custo de rodar o Job vazio. |
| Auto Loader | `COPY INTO` / leitura manual | Idempotência por checkpoint e evolução de schema sem código de deduplicação. |
| dbt para toda a transformação | Notebooks PySpark | SQL declarativo, versionado, com testes e linhagem (`ref`), e não notebooks soltos. |
| Qualidade como gate dentro do dbt | Great Expectations / Pandera | As regras ficam na mesma ferramenta e no mesmo DAG da transformação, e o resultado vira tabela consultável no dashboard. |
| Dataset sintético | Dado real de hospital | Dado clínico é sensível (LGPD); o gerador cria internações com evolução plausível, sem nenhum dado real. |
| Indicador calculado por regra simples (alerta ≥ 1 → Escalonar; pontuação ≥ 6 → Desescalonar; senão Manter) | Modelo de ML | Regra explicável e auditável, adequada para comparar com a decisão humana; ML fica como evolução (ver limitações no README). |
| Databricks Asset Bundles + GitHub Actions | Configurar Job/Dashboard pela UI | Recursos como código, revisáveis em PR e reimplantáveis. |
