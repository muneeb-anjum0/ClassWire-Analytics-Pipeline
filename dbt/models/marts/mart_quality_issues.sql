with row_issues as (
    select link.batch_id, i.source_id, i.bulletin_id, i.teaching_date, i.source_format,
           i.row_id, i.issue_code, i.explanation
    from {{ ref('stg_row_issues') }} i
    join {{ source('raw', 'batch_bulletins') }} link on link.bulletin_id = i.bulletin_id
), latest_bulletin as (
    select *, row_number() over (partition by source_id, teaching_date order by revision desc) as rank
    from {{ ref('stg_bulletin_quality') }}
), missing_snapshot as (
    select link.batch_id, b.source_id, b.bulletin_id, b.teaching_date, b.source_format,
           null::text as row_id, 'no_eligible_snapshot'::text as issue_code,
           'No eligible bulletin is available for this source and date.'::text as explanation
    from latest_bulletin b
    join {{ source('raw', 'batch_bulletins') }} link on link.bulletin_id = b.bulletin_id
    where b.rank = 1 and not exists (
        select 1 from {{ ref('int_current_bulletins') }} current_bulletin
        where current_bulletin.source_id = b.source_id and current_bulletin.teaching_date = b.teaching_date
    )
)
select * from row_issues
union all
select * from missing_snapshot
