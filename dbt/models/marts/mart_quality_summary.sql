select batch_id, source_format, issue_code, count(*) as issue_count,
       count(distinct (bulletin_id, row_id)) filter (where row_id is not null) as affected_row_count,
       count(*) filter (where row_id is null) as bulletin_issue_count
from {{ ref('mart_quality_issues') }}
group by batch_id, source_format, issue_code
