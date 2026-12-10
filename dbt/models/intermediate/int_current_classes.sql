select r.source_id, r.bulletin_id, r.row_id, r.position, r.teaching_date,
       r.revision, r.source_format, r.course_code, r.course_code_normalized,
       r.course_name, r.section_code, r.section_code_normalized,
       r.faculty_id, r.room_id, r.room_name, r.campus, r.delivery_mode, r.start_time, r.end_time
from {{ ref('stg_timetable_rows') }} r
join {{ ref('int_current_bulletins') }} b on b.bulletin_id = r.bulletin_id

where not exists (select 1 from {{ ref('stg_row_issues') }} issue
                  where issue.bulletin_id = r.bulletin_id and issue.row_id = r.row_id)
