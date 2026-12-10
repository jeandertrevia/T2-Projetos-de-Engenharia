# Avaliação de Transição de Nível de Cuidado — Médico Gerenciador

## Equipe

| Integrante | Matrícula |
| --- | --- |
| Jeander Trevia | 2519758 |
| Joabe Levi | 2518430 |
| Lianderson Falcão | 2518671 |

- **Repositório/código:** <https://github.com/joabe-levi/project_tcc>. O histórico de commits foi trazido para esta pasta via `git subtree`, preservando a autoria de cada integrante.

## Problema de negócio

Em hospitais, decidir quando um paciente internado pode **mudar de nível de
cuidado** (sair da UTI para semi-UTI, ir para enfermaria ou Home Care, ou
voltar para a UTI) é uma decisão diária, tomada por um profissional
("médico gerenciador") a cada visita. Hoje essa decisão costuma ficar
registrada de forma não estruturada. Com isso, a gestão não consegue
responder se as decisões seguem critérios clínicos objetivos, se as
transições recomendadas de fato acontecem e quanto custa manter um paciente
num nível mais caro do que o necessário (um leito de UTI custa várias vezes
um leito de enfermaria).

**Quem precisa:** gestores hospitalares e de operadoras de saúde, e a
coordenação médica.

**Perguntas de negócio respondidas pela camada ouro:**

1. As decisões dos profissionais concordam com o que os critérios clínicos recomendariam? (`mart_transicoes.flag_concordancia`)
2. Quando uma transição é recomendada, ela de fato acontece na avaliação seguinte? (`mart_transicoes.transicao_efetivada_real`)
3. Existe diferença de comportamento entre hospitais e entre profissionais? (`mart_operacional_hospital`, `mart_operacional_profissional`)
4. Quanto se economiza, em custo de leito, com desescalonamentos efetivados? (`mart_economia_estimada`, `mart_economia_hospital`)
5. O uso da ferramenta está crescendo? (`mart_adocao_produto`)

## Solução e arquitetura

1. O profissional preenche o **formulário** (app Streamlit publicado como Databricks App). Cada envio grava um JSON no Volume `pipeline_tcc.ingestao.formularios_json`.
2. A chegada do arquivo dispara o **Job** `pipeline_tcc_medallion` (file arrival trigger).
3. Task 1: o **Auto Loader** ingere o JSON, de forma incremental, na tabela Delta `bronze.formularios`.
4. Task 2: o **dbt** tipa os dados, aplica 9 regras de qualidade (os inválidos vão para a quarentena), calcula o indicador e a sequência por internação e gera as camadas prata e ouro.
5. O **dashboard AI/BI** lê a camada ouro e as tabelas de qualidade.

O indicador central compara a decisão do profissional com uma direção
calculada de forma independente a partir dos critérios (≥ 1 critério de
alerta → Escalonar; pontuação ≥ 6 → Desescalonar; senão Manter).

Diagrama, as 7 camadas obrigatórias, tratamento de falhas e decisões técnicas:
**[docs/arquitetura.md](docs/arquitetura.md)**.

| Camada | Ferramenta |
| --- | --- |
| 1. Ingestão | Databricks App (Streamlit) → Volume; Auto Loader |
| 2. Armazenamento | Unity Catalog + Delta (`ingestao` → `bronze` → `prata` → `ouro`) |
| 3. Transformação | dbt (`dbt-databricks`) |
| 4. Orquestração | Databricks Jobs com file arrival trigger |
| 5. Qualidade | Modelos dbt de validação, quarentena e relatório, além dos dbt tests |
| 6. Consumo | Dashboard AI/BI (Lakeview) com 3 páginas |
| 7. Infra e versão | Databricks Asset Bundles + GitHub Actions |

## Estrutura

```text
medico-gerenciador/
├── README.md
├── docs/
│   ├── arquitetura.md                  # diagrama, 7 camadas, regras de qualidade, decisões
│   ├── dicionario_de_dados.md
│   ├── mapa_vinculo_disciplinas.md
│   └── formulario-avaliacao-transicao-spec.pdf
├── apps/formulario_transicao/          # formulário Streamlit (Databricks App)
├── app.yaml                            # configuração do Databricks App
├── dados/
│   ├── gerar_formularios.py            # gerador do dataset sintético (seed fixa)
│   └── formularios_historico.ndjson    # lote sintético gerado (217 avaliações)
├── pipeline/
│   ├── databricks.yml                  # Databricks Asset Bundle
│   ├── resources/                      # Job e Dashboard como código
│   ├── src/ingest_bronze.py            # ingestão (Auto Loader)
│   ├── dbt/                            # staging, qualidade, intermediate, prata, ouro, seeds
│   └── dashboards/                     # definição do dashboard AI/BI
├── tests/README.md                     # onde estão e como rodar testes e validações
├── .github/workflows/ci.yml            # CI/CD (no repositório original)
├── pyproject.toml / uv.lock            # dependências do app
└── .env.example
```

## Como executar

### Pré-requisitos

- Workspace Databricks com Unity Catalog (o projeto rodou no free tier) e um SQL Warehouse.
- Catalog `pipeline_tcc` com os schemas `ingestao`, `bronze`, `qualidade`, `prata` e `ouro`, e o Volume `pipeline_tcc.ingestao.formularios_json`.
- [Databricks CLI](https://docs.databricks.com/dev-tools/cli/index.html) autenticado (`databricks configure`).
- Python 3.11 e `dbt-databricks` (para rodar o dbt localmente).

### Configuração

- Copie `.env.example` para `.env` e preencha `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` e `DATABRICKS_TOKEN` (token pessoal; nunca versionar).
- Para o dbt local, crie `~/.dbt/profiles.yml` com o profile `pipeline_tcc` (exemplo em [pipeline/README.md](pipeline/README.md)).
- No CI, configure os secrets `DATABRICKS_HOST` e `DATABRICKS_TOKEN` no repositório.

### Execução

```bash
# 1. (opcional) gerar a carga histórica sintética
python dados/gerar_formularios.py          # cria dados/formularios_json/*.json

# 2. enviar os JSON para o Volume de ingestão
databricks fs cp -r dados/formularios_json dbfs:/Volumes/pipeline_tcc/ingestao/formularios_json/

# 3. publicar Job + Dashboard e rodar o pipeline completo
cd pipeline
databricks bundle deploy -t dev
databricks bundle run pipeline_tcc_medallion
```

Depois do deploy, o Job também roda sozinho sempre que chega um arquivo
novo no Volume, seja pelo formulário ou por upload. O link do dashboard
aparece em `databricks bundle summary -t dev`.

### Testes e qualidade

```bash
cd pipeline/dbt
dbt build      # modelos + testes (já roda dentro do Job)
```

- **Relatório de qualidade:** `pipeline_tcc.qualidade.relatorio_qualidade_resumo` (totais e % de qualidade) e `relatorio_qualidade_por_regra` (falhas por regra), além da página "Qualidade de Dados" do dashboard.
- **Quarentena:** `pipeline_tcc.qualidade.quarentena_formularios` guarda cada registro rejeitado com `motivos_rejeicao`. Esses registros não seguem para prata e ouro.
- Detalhes em [tests/README.md](tests/README.md).

## Dados e resultados

- **Fontes:** formulário preenchido no Databricks App e carga histórica **sintética** gerada por [`dados/gerar_formularios.py`](dados/gerar_formularios.py): 60 internações, 5 hospitais e 6 profissionais fictícios, de junho a setembro de 2026. Não há nenhum dado real de paciente ou de empresa.
- **Camadas:** JSON original preservado no Volume `ingestao` → `bronze.formularios` → `qualidade.*` → `prata.*` → `ouro.*` (catalog `pipeline_tcc`).
- **Perguntas respondidas pela camada gold:** as 5 listadas em [Problema de negócio](#problema-de-negócio): concordância decisão × critérios, efetivação das transições, comportamento por hospital/profissional, economia estimada e adoção.
- **Dicionário de dados:** [docs/dicionario_de_dados.md](docs/dicionario_de_dados.md).

### Resultados sobre a carga histórica (217 avaliações)

| Indicador | Valor |
| --- | ---: |
| Avaliações processadas (bronze = ouro) | 217 |
| Internações | 60 |
| Distribuição das decisões | Desescalonar 94 · Manter 90 · Escalonar 33 |
| % de concordância (decisão × critérios) | 65,0% |
| % de avaliações seguidas de transição efetivada | 34,1% |
| Pontuação de segurança média (0–10) | 4,22 |
| Desescalonamentos efetivados | 57 |
| Economia estimada de custo de leito | R$ 68.395,83 |

**Leituras:**

- **Concordância por profissional:** varia de 54% a 76%. A Enf. Juliana Freitas tem 54% e o Dr. Bruno Almeida 76%, o que indica perfis de decisão diferentes e merece auditoria clínica.
- **Concordância por hospital:** varia de 58% (Hospital Central Unifor) a 69% (Hospital Vida Nova).
- **Adoção:** o volume de avaliações por mês sobe de 43 (junho) para 68 (agosto) e 64 (setembro).

## Vínculo com as disciplinas

Mapa completo em **[docs/mapa_vinculo_disciplinas.md](docs/mapa_vinculo_disciplinas.md)**.
Em resumo:

- **Tecnologias de Big Data e Processamento de Dados:** Spark/Auto Loader, Delta Lake, arquitetura medalhão e window functions.
- **DataOps:** pipeline como código (Asset Bundles), CI/CD e testes dbt.
- **Governança:** regras de qualidade, quarentena, dicionário de dados, Unity Catalog e dado sintético por conta da LGPD.
- **Arquitetura de Sistemas e de Microsserviços:** app e pipeline desacoplados por evento, com decisões registradas.
- **Análise de Dados:** KPIs a partir de perguntas de negócio e dashboard.

## Demonstração, limitações e decisões

**Demonstração (apresentada em aula):** preencher uma avaliação no
formulário → o JSON aparece no Volume → o Job dispara sozinho → a nova
avaliação aparece no dashboard. Para demonstrar a quarentena, envie ao
Volume um JSON com um valor inválido, por exemplo `"pontuacao_seguranca": 15`.
Ele aparece em `quarentena_formularios` com o motivo
`pontuacao_seguranca_fora_da_faixa` e não entra nos indicadores.

**Limitações conhecidas:**

- **Dados sintéticos:** os percentuais demonstram o funcionamento do pipeline, não um achado clínico.
- **Lote histórico sem rejeições:** o gerador só produz registros válidos, então a quarentena fica vazia na carga histórica. Ela é exercitada com registros inválidos enviados manualmente.
- **Economia estimada:** usa um custo diário de leito de referência (seed), não uma tabela de preços real.
- **Dependência do Databricks:** o pipeline depende de um workspace Databricks (host e warehouse estão configurados no bundle). Não há uma versão local em Docker.
- **Indicador por regra fixa:** é explicável, mas não aprende com os desfechos. Um modelo de ML é a evolução natural (ver mapa de disciplinas).
- **Retries:** o Job não tem política de retry configurada, então uma falha exige reexecução manual (que é idempotente).

**Principais decisões:** ver [docs/arquitetura.md — Decisões e alternativas](docs/arquitetura.md#decisões-e-alternativas).
