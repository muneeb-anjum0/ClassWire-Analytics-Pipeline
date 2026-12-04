# ClassWire Analytics Pipeline

A data engineering project built around fictional university timetables. I’m using it to explore batch ingestion, data quality, SQL modelling, and reporting in the ClassWire domain.

The PostgreSQL foundation, synthetic data generator, ingestion, dbt transformations, dashboard, and optional Airflow orchestration are in place. The project is independent of the [ClassWire application](https://github.com/muneeb-anjum0/ClassWire-SZABIST-ISB) and does not use real Gmail or student data.

## Architecture

The pipeline loads synthetic bulletins into PostgreSQL, validates and models them with dbt, and reports results in Streamlit. Airflow runs the same standalone workflow on a schedule. See the [architecture](docs/architecture.md) for the data flow and design decisions.

**Current stack:** Python, PostgreSQL, SQL, dbt Core, Streamlit, Airflow, Docker Compose, GitHub Actions, and Pytest.

## Documentation

- [Synthetic data generator](data/README.md)
- [Data model](docs/data-model.md) and [data dictionary](docs/data-dictionary.md)
- [Lineage](docs/lineage.md) and [technical walkthrough](docs/technical-walkthrough.md)
- [Pipeline contracts](docs/pipeline-contracts.md)
- [Roadmap](docs/roadmap.md)
