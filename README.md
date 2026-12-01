# ClassWire Analytics Pipeline

A data engineering project built around fictional university timetables. I’m using it to explore batch ingestion, data quality, SQL modelling, and reporting in the ClassWire domain.

The PostgreSQL foundation, synthetic data generator, and raw ingestion layer are in place. Transformations, orchestration, and the dashboard are under development. The project is independent of the [ClassWire application](https://github.com/muneeb-anjum0/ClassWire-SZABIST-ISB) and does not use real Gmail or student data.

## Architecture

The planned pipeline loads synthetic bulletins into PostgreSQL, validates and models them with dbt, and presents analytics in Streamlit. Airflow will orchestrate the workflow. See the [architecture](docs/architecture.md) for the data flow and design decisions.

**Current stack:** Python, PostgreSQL, Docker Compose, and Pytest.

**Planned:** dbt Core, Airflow, Streamlit, and GitHub Actions.

## Documentation

- [Synthetic data generator](data/README.md)
- [Data model](docs/data-model.md)
- [Pipeline contracts](docs/pipeline-contracts.md)
- [Roadmap](docs/roadmap.md)
