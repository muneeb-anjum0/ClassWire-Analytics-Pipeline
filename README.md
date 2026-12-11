# ClassWire Analytics Pipeline

A university timetable data pipeline built around [ClassWire](https://github.com/muneeb-anjum0/ClassWire-SZABIST-ISB). It turns saved timetable snapshots into searchable schedules, room occupancy reports, faculty conflict analysis, and traceable data quality findings.

**Python · PostgreSQL · SQL · dbt Core · Streamlit · Airflow · Docker Compose · GitHub Actions**

## Run the synthetic demo

Requires Docker Engine and Docker Compose v2. No Python installation, ClassWire credentials, GPU, or model download is required. AI is optional and excluded from this demo.

```bash
git clone https://github.com/muneeb-anjum0/ClassWire-Analytics-Pipeline.git
cd ClassWire-Analytics-Pipeline
docker compose -f compose.demo.yaml up --build -d
docker compose -f compose.demo.yaml logs -f pipeline
```

Open **[localhost:8502](http://localhost:8502)** after the pipeline exits successfully. The first image build can take several minutes. The stack uses a separate database volume and leaves the real-data stack alone.

Stop with `docker compose -f compose.demo.yaml down`. Add `--volumes` to delete only the demo database. Follow the [two-minute walkthrough](docs/demo.md) or inspect the [AI evaluation](evaluation/README.md).

## Pipeline

```mermaid
flowchart TD
    subgraph Sources[Data sources]
        CW[(ClassWire saved timetable in Firestore)]
        SG[Reproducible synthetic fixtures]
    end

    CW --> SY[Polling worker or dashboard refresh]
    SY --> CH{Source or repair policy changed?}
    CH -->|No| SK[Reuse published data]
    CH -->|Yes| NM[Normalize fields and validate rows]
    NM -->|Valid| RV[Versioned daily bulletin]
    NM -->|Invalid| EV{Recoverable source evidence?}
    EV -->|Yes| AI[Local Qwen3 model selects corrections]
    AI --> GT[Verify field evidence and validation improvement]
    GT -->|Accepted| AU[Retain original values and repair audit]
    GT -->|Rejected or unavailable| UR[Retain unresolved row]
    EV -->|No| UR
    AU --> RV
    UR --> RV
    AI -.-> CA[(Cached repair decisions)]

    AF[Optional Airflow workflow] --> SG
    SG --> IN[Validate batch contracts and ingest]
    RV --> IN
    IN --> RAW[(PostgreSQL raw records and run history)]
    RAW --> ST[dbt staging checks]
    ST -->|Valid rows| CU[Select current daily revisions]
    ST -->|Failed checks| Q[Quality findings and quarantine]
    CU --> MA[Schedule, course, room and faculty marts]
    MA --> PG{Recorded build succeeded and inputs unchanged?}
    Q --> PG
    PG -->|Yes| UI[Streamlit dashboard]
    PG -->|No| BL[Hold reporting until a successful build]
    SK --> UI
    UI -. Refresh .-> SY
```

## What it delivers

- **Reliable imports.** Changed teaching dates receive new revisions. Repeated inputs are safe to replay, and previous snapshots remain available for investigation.
- **Evidence-backed AI repair.** Valid rows bypass inference. The local model can select corrections supported by the affected row's source cells. Unsupported suggestions stay unresolved; accepted changes retain their original values and audit trail.
- **Quality checks before reporting.** Missing fields, placeholders, malformed codes, invalid times, duplicate classes, control characters, and oversized fields are flagged. Real imports publish valid rows while rejected rows remain inspectable.
- **Useful analytics.** Search schedules, course meeting counts, campus-qualified room occupancy, faculty overlaps, and invalid records. Inspect AI decisions or download excluded rows for review.
- **Verified execution.** Transactional ingestion, advisory locks, recorded transformation status, dbt tests, and PostgreSQL integration tests protect the path from source to dashboard. GitHub Actions runs the automated checks.

## Scope

The stack runs locally in Docker. The real-data worker reads the selected ClassWire database snapshot; Gmail fetching belongs to ClassWire. Airflow orchestrates the synthetic workflow. Local inference uses Qwen3 VL 4B through llama.cpp with CPU and GPU support.

Teaching dates follow a receipt-date/weekday policy. The dashboard reports source-sync failures and the last successful check separately from warehouse build status. Availability depends on the host. Large-scale performance is unbenchmarked; the small [AI evaluation](evaluation/README.md) found no accuracy advantage over the rule-only baseline. Missing source information remains unresolved.

## Documentation

[Architecture](docs/architecture.md) · [Data model](docs/data-model.md) · [Data dictionary](docs/data-dictionary.md) · [Lineage](docs/lineage.md) · [Pipeline contracts](docs/pipeline-contracts.md) · [ClassWire imports](docs/classwire-import.md) · [AI repair](docs/ai-parsing.md) · [Synthetic fixtures](data/README.md)
