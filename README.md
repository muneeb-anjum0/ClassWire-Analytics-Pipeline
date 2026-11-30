# ClassWire Analytics Pipeline

A planned synthetic-data analytics project inspired by the ClassWire timetable domain. It will demonstrate ingestion, SQL modelling, data quality, orchestration, and reporting without using real Gmail messages or student data.

**Status: local foundation.** PostgreSQL setup, schema migrations, and a connection check are implemented. The ingestion pipeline, generated dataset, dbt models, dashboard, and orchestration are still planned. ClassWire's live application remains a separate project.

## Local setup

Prerequisites: Python 3.12–3.14 with `venv`, Docker Engine with Compose v2 or newer, and permission to use the Docker daemon. The database is bound to `127.0.0.1:55432` and limited to one CPU and 512 MiB. Only PostgreSQL is started; Airflow and the dashboard are not required.

```sh
cp .env.example .env
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
docker compose up -d
docker compose ps
classwire-db check
classwire-db migrate
pytest -m 'not integration'
```

Wait until `docker compose ps` reports the database healthy before running the connection check. Defaults in the CLI match `.env.example`. If you change the values in `.env`, export them in the shell before running Python commands: `set -a; . ./.env; set +a`. The example password is only for local synthetic data. PostgreSQL applies the user, password, and database settings only when its named volume is first initialized; changing `.env` later does not update an existing volume.

Run `docker compose stop` to stop the service without deleting the database. `docker compose start` starts it again; `classwire-db migrate` can be run repeatedly. Migration history is stored in `raw.schema_migrations`; changing an already-applied migration is rejected instead of silently rewriting it. Create a new numbered SQL file for later schema changes.

For an integration check, use a **dedicated disposable test database**, configure its `POSTGRES_*` variables, and run `CLASSWIRE_TEST_DATABASE=1 pytest -m integration`. The test creates schemas and migration metadata in that database. It does not delete them.

If the connection fails, check that Docker is running, your account can access its daemon, the port is free, and `.env` values match the initialized database. The database image is pinned to PostgreSQL 17.12; Python uses psycopg 3.3.9 and pytest 9.1.1. dbt, Airflow, and Streamlit versions will be pinned and verified in their implementation phases.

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

The planned stack is Python, PostgreSQL, SQL, dbt Core with the PostgreSQL adapter, Airflow, Streamlit, Docker Compose, Pytest, and GitHub Actions.

All examples, names, and metrics in this project must be clearly identified as fictional. No real ClassWire account, Gmail message, credentials, or student timetable is needed.
