# ClassWire Analytics Pipeline

A data engineering project built around fictional university timetables. I’m using it to explore batch ingestion, data quality, SQL modelling, and reporting in the ClassWire domain.

The PostgreSQL foundation, synthetic data generator, ingestion, and dbt transformations are in place. Orchestration and the dashboard are planned. The project is independent of the [ClassWire application](https://github.com/muneeb-anjum0/ClassWire-SZABIST-ISB) and does not use real Gmail or student data.

## Architecture

The pipeline loads synthetic bulletins into PostgreSQL and validates and models them with dbt. Streamlit reporting and Airflow orchestration are planned. See the [architecture](docs/architecture.md) for the data flow and design decisions.

**Current stack:** Python, PostgreSQL, SQL, dbt Core, Docker Compose, and Pytest.

**Planned:** Airflow, Streamlit, and GitHub Actions.

## Documentation

- [Synthetic data generator](data/README.md)
- [Data model](docs/data-model.md)
- [Pipeline contracts](docs/pipeline-contracts.md)
- [Roadmap](docs/roadmap.md)
