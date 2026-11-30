# Local setup

The current foundation starts PostgreSQL and creates the schemas used by future pipeline stages. It does not yet include ingestion, dbt models, Airflow, or a dashboard.

## Prerequisites

- Python 3.12–3.14 with `venv`
- Docker Engine and Docker Compose v2 or newer
- Permission to access the Docker daemon

The database listens only on `127.0.0.1:55432` and is limited to one CPU and 512 MiB. No other service starts with it.

## Start the database

From the repository root:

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

Wait until `docker compose ps` reports the database healthy before running the connection check. If your account cannot access the Docker daemon, use `sudo` for the Docker commands or configure access according to your system's Docker documentation. Docker daemon access grants substantial privileges.

CLI defaults match `.env.example`. If you change `.env`, export the values before running Python commands:

```sh
set -a
. ./.env
set +a
```

The example password is only for local synthetic data. PostgreSQL applies its user, password, and database settings when the named volume is first initialized; changing `.env` later does not update an existing database.

## Stop and restart

`docker compose stop` stops PostgreSQL without deleting the database. `docker compose start` starts it again. `classwire-db migrate` is safe to rerun: migration history is stored in `raw.schema_migrations`, and a changed checksum is rejected. Add a new numbered SQL file for later changes rather than editing an applied migration.

## Database integration tests

Use a **dedicated disposable test database** and configure its `POSTGRES_*` environment variables before running:

```sh
CLASSWIRE_TEST_DATABASE=1 pytest -m integration
```

The integration test creates schemas and migration metadata in that database; it does not delete them. Do not point it at a database containing data you need.

## Troubleshooting

If the connection fails, check that Docker is running, the service is healthy, the port is free, and `.env` matches the initialized database. The image is pinned to PostgreSQL 17.12; Python uses psycopg 3.3.9 and pytest 9.1.1. dbt, Airflow, and Streamlit versions will be chosen and verified in their implementation phases.
