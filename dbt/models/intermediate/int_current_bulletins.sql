with eligible as (
    select *, row_number() over (
        partition by source_id, teaching_date order by revision desc
    ) as revision_rank
    from {{ ref('stg_bulletin_quality') }}
    where eligible
)
select bulletin_id, source_id, teaching_date, revision, published_at, source_format
from eligible
where revision_rank = 1
