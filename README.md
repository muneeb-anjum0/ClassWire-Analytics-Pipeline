# ClassWire Analytics Pipeline

A planned synthetic-data analytics project inspired by the ClassWire timetable domain. It will demonstrate ingestion, SQL modelling, data quality, orchestration, and reporting without using real Gmail messages or student data.

**Status: design and scaffolding.** The repository does not yet contain a runnable pipeline, generated dataset, dashboard, or deployment. ClassWire's live application remains a separate project.

## Planned data flow

```mermaid
flowchart LR
  G[Synthetic bulletin generator] --> R[PostgreSQL: raw]
  R --> S[dbt: staging and validation]
  S --> Q[Quality issues and rejected rows]
  S --> M[dbt: current schedule and analytics marts]
  M --> D[Streamlit dashboard]
  Q --> D
  A[Airflow: scheduling and retries] -.-> G
  A -.-> R
  A -.-> S
  A -.-> M
```

This is the target architecture, not a claim that these components are already implemented.

## Documentation

- [Architecture and technology choices](docs/architecture.md)
- [Data model and analytical definitions](docs/data-model.md)
- [Pipeline contracts and failure handling](docs/pipeline-contracts.md)
- [Implementation roadmap and acceptance criteria](docs/roadmap.md)

## Repository layout

| Directory | Intended responsibility |
| --- | --- |
| [data](data/README.md) | Synthetic input format and generated fixtures |
| [ingestion](ingestion/README.md) | Validate envelopes and load raw batches |
| [dbt](dbt/README.md) | Staging, quality, and analytics models |
| [airflow](airflow/README.md) | Optional local orchestration |
| [dashboard](dashboard/README.md) | Fictional analytics and pipeline health |
| [tests](tests/README.md) | Cross-layer automated verification |
| [docs](docs/architecture.md) | Contracts, decisions, and implementation roadmap |

The planned stack is Python, PostgreSQL, SQL, dbt Core with the PostgreSQL adapter, Airflow, Streamlit, Docker Compose, Pytest, and GitHub Actions. Exact versions and runnable commands will be added and verified during implementation.

All examples, names, and metrics in this project must be clearly identified as fictional. No real ClassWire account, Gmail message, credentials, or student timetable is needed.
