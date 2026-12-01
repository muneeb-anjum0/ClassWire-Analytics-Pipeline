select bulletin_id, teaching_date, section_code_normalized, course_code_normalized, start_time, end_time
from {{ ref('fct_class_occurrences') }}
group by 1, 2, 3, 4, 5, 6
having count(*) > 1
