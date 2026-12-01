select b.bulletin_id, b.source_id, b.teaching_date, b.revision, b.published_at, b.source_format,
       count(distinct i.row_id) as invalid_row_count,
       count(i.issue_code) as issue_count,
       count(i.issue_code) = 0 as eligible
from {{ source('raw', 'bulletins') }} b
left join {{ ref('stg_row_issues') }} i on i.bulletin_id = b.bulletin_id
group by b.bulletin_id, b.source_id, b.teaching_date, b.revision, b.published_at, b.source_format
