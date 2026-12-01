select source_id, teaching_date from {{ ref('int_current_bulletins') }}
group by 1, 2 having count(*) > 1
