{{ config(materialized='view') }}

with last_attempt as (
    select run_id, status, started_at, finished_at, error_code, input_batch_count
    from {{ source('raw', 'transformation_runs') }}
    order by started_at desc, run_id desc limit 1
), last_success as (
    select run_id, finished_at
    from {{ source('raw', 'transformation_runs') }}
    where status = 'succeeded'
    order by started_at desc, run_id desc limit 1
), current_input as (
    select count(*) as batch_count from {{ source('raw', 'batches') }}
), last_ingestion as (
    select run_id, status, started_at, finished_at, error_code
    from {{ source('raw', 'ingestion_runs') }}
    order by started_at desc, run_id desc limit 1
)
select a.run_id as last_run_id, a.status as last_run_status, a.started_at as last_run_started_at,
       a.finished_at as last_run_finished_at, a.error_code as last_error_code,
       s.run_id as last_successful_run_id, s.finished_at as last_successful_at,
       a.input_batch_count as last_run_batch_count, c.batch_count as current_batch_count,
       i.run_id as last_ingestion_run_id, i.status as last_ingestion_status,
       i.finished_at as last_ingestion_finished_at, i.error_code as last_ingestion_error_code,
       case when a.run_id is null then 'never_run'
            when a.status = 'running' then 'running'
            when a.status = 'failed' then 'failed'
            when i.started_at > a.started_at and i.status = 'running' then 'ingesting'
            when i.started_at > a.started_at and i.status = 'failed' then 'ingestion_failed'
            when a.input_batch_count <> c.batch_count then 'stale'
            else 'fresh' end as data_status
from current_input c
left join last_attempt a on true
left join last_success s on true
left join last_ingestion i on true
