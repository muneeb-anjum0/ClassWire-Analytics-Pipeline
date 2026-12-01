select a.source_id, a.teaching_date, a.faculty_id,
       a.bulletin_id as left_bulletin_id, a.row_id as left_row_id,
       b.bulletin_id as right_bulletin_id, b.row_id as right_row_id,
       extract(epoch from (least(a.end_time, b.end_time) - greatest(a.start_time, b.start_time))) / 60.0 as overlap_minutes
from {{ ref('fct_class_occurrences') }} a
join {{ ref('fct_class_occurrences') }} b
  on a.source_id = b.source_id and a.teaching_date = b.teaching_date and a.faculty_id = b.faculty_id
 and (a.bulletin_id, a.row_id) < (b.bulletin_id, b.row_id)
 and a.start_time < b.end_time and b.start_time < a.end_time
