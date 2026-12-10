with rows_with_duplicates as (
    select *,
           count(*) over (
               partition by bulletin_id, teaching_date, section_code_normalized,
                            course_code_normalized, start_time, end_time
           ) as identity_count
    from {{ ref('stg_timetable_rows') }}
)
select r.source_id, r.bulletin_id, r.teaching_date, r.source_format, r.row_id,
       issue.issue_code, issue.explanation
from rows_with_duplicates r
cross join lateral (values
    ('invalid_faculty_value', 'Faculty field contains only a location label.', lower(r.faculty_id) in ('fm radio','mcr','outdoor activity','meeting room')),
    ('placeholder_value', 'Required field contains a placeholder.',
        lower(r.course_name) in ('tbd','unknown','n/a','none','-','?') or lower(r.faculty_id) in ('tbd','unknown','n/a','none','-','?') or lower(r.room_name) in ('tbd','unknown','n/a','none','-','?') or lower(r.section_code) in ('tbd','unknown','n/a','none','-','?')),
    ('invalid_course_code', 'Course code must contain a letter and a number.',
        r.course_code is not null and (r.course_code !~ '[[:alpha:]]' or r.course_code !~ '[[:digit:]]')),
    ('invalid_field_length', 'A required field exceeds 500 characters.',
        greatest(length(r.course_code),length(r.course_name),length(r.section_code),length(r.faculty_id),length(r.room_id)) > 500),
    ('invalid_control_character', 'A required field contains a control character.',
        concat(r.course_code,r.course_name,r.section_code,r.faculty_id,r.room_id) ~ '[[:cntrl:]]'),
    ('parse_error', 'Source row could not be parsed.', r.fields is null),
    ('missing_course_code', 'Course code is missing.', r.fields is not null and r.course_code_normalized is null),
    ('missing_course_name', 'Course name is missing.', r.fields is not null and r.course_name is null),
    ('missing_section_code', 'Section code is missing.', r.fields is not null and r.section_code_normalized is null),
    ('missing_faculty_id', 'Faculty ID is missing.', r.fields is not null and r.faculty_id is null),
    ('missing_room_id', 'Room ID is missing.', r.fields is not null and r.room_id is null),
    ('invalid_delivery_mode', 'Delivery mode is missing or invalid.', r.fields is not null and (r.delivery_mode is null or r.delivery_mode not in ('online', 'in_person'))),
    ('invalid_time', 'Start and end must be valid same-day times with end after start.',
        r.fields is not null and (r.start_time is null or r.end_time is null or r.end_time <= r.start_time)),
    ('duplicate_class', 'Class identity occurs more than once in this bulletin.',
        r.fields is not null and r.course_code_normalized is not null and r.section_code_normalized is not null
        and r.start_time is not null and r.end_time > r.start_time and r.identity_count > 1)
) as issue(issue_code, explanation, present)
where issue.present
