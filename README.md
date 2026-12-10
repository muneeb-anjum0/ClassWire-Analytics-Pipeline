# ClassWire Analytics Pipeline

A university timetable data pipeline built around [ClassWire](https://github.com/muneeb-anjum0/ClassWire-SZABIST-ISB). It turns saved timetable snapshots into searchable schedules, room occupancy reports, faculty conflict analysis, and traceable data quality findings.

**Python · PostgreSQL · SQL · dbt Core · Streamlit · Airflow · Docker Compose · GitHub Actions**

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

Teaching dates follow a receipt-date/weekday policy. Monitoring is basic, availability depends on the host, and large-scale performance and model accuracy have not been benchmarked. Missing source information remains unresolved.

## Documentation

[Architecture](docs/architecture.md) · [Data model](docs/data-model.md) · [Data dictionary](docs/data-dictionary.md) · [Lineage](docs/lineage.md) · [Pipeline contracts](docs/pipeline-contracts.md) · [ClassWire imports](docs/classwire-import.md) · [AI repair](docs/ai-parsing.md) · [Synthetic fixtures](data/README.md)
