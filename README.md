# ClassWire Analytics Pipeline

A data engineering project for university timetable analytics, with reproducible synthetic fixtures and automatic synchronization from an explicitly selected ClassWire source snapshot. I’m using it to explore batch ingestion, data quality, SQL modelling, and reporting in the ClassWire domain.

The PostgreSQL foundation, synthetic data generator, ingestion, dbt transformations, dashboard, and optional Airflow orchestration are in place. The project is independent of the [ClassWire application](https://github.com/muneeb-anjum0/ClassWire-SZABIST-ISB) and does not access Gmail. Real timetable imports use an explicitly selected saved source snapshot.

The core pipeline is implemented and runs locally in Docker. Real-data synchronization has been exercised against the selected Firestore snapshot and tested with changed-day fixtures. AI extraction is experimental and requires review; it does not parse the real-data imports automatically.

Teaching dates currently follow a receipt-date/weekday policy. Monitoring is basic, the stack depends on the host staying online, and no production-scale performance or AI accuracy claims are made.

## Architecture

Synthetic batches and selected ClassWire snapshots enter PostgreSQL, pass through dbt models and quality checks, and reach a Streamlit dashboard. Airflow schedules the synthetic workflow; a separate worker polls ClassWire for changed daily snapshots. See the [architecture](docs/architecture.md) for the data flow and design decisions.

**Current stack:** Python, PostgreSQL, SQL, dbt Core, Streamlit, Airflow, Docker Compose, GitHub Actions, and Pytest.

## Documentation

- [Synthetic data generator](data/README.md)
- [Data model](docs/data-model.md) and [data dictionary](docs/data-dictionary.md)
- [Lineage](docs/lineage.md) and [technical walkthrough](docs/technical-walkthrough.md)
- [Pipeline contracts](docs/pipeline-contracts.md)
- [ClassWire imports](docs/classwire-import.md)
- [AI-assisted extraction](docs/ai-parsing.md)
- [Roadmap](docs/roadmap.md)
