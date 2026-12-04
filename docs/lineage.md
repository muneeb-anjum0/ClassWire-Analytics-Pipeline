# Data lineage

```mermaid
flowchart LR
    G[Fictional batch generator] --> I[Transactional ingestion]
    I --> RB[raw.batches]
    I --> BB[raw.bulletins and bulletin_rows]
    I --> IR[raw.ingestion_runs]
    BB --> S[stg_timetable_rows]
    S --> Q[stg_row_issues]
    Q --> BQ[stg_bulletin_quality]
    BB --> BQ
    BQ --> C[int_current_bulletins]
    C --> CC[int_current_classes]
    S --> CC
    CC --> F[fct_class_occurrences]
    F --> COURSE[mart_classes_by_course_day]
    F --> ROOM[mart_room_utilization]
    F --> FACULTY[mart_faculty_conflicts]
    Q --> QUALITY[mart_quality_issues]
    BQ --> QUALITY
    QUALITY --> SUMMARY[mart_quality_summary]
    IR --> STATUS[mart_pipeline_status]
    RB --> STATUS
    TR[raw.transformation_runs] --> STATUS
    F & COURSE & ROOM & FACULTY & QUALITY & STATUS --> DASH[Streamlit dashboard]
```

The optional Airflow DAG runs migrations, synthetic ingestion, and the recorded dbt build in sequence. The standalone workflow calls the same code. Airflow retries use the logical date to reproduce the same batch; ingestion replay is idempotent.

[Back to README](../README.md)
