select source_id, teaching_date, course_code_normalized,
       min(course_code) as course_code, count(*) as class_count
from {{ ref('fct_class_occurrences') }}
group by source_id, teaching_date, course_code_normalized
