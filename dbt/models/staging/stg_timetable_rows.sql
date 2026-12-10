with parsed as (
    select b.source_id, b.bulletin_id, b.teaching_date, b.revision, b.source_format,
           r.row_id, r.position, r.payload,
           raw.parse_synthetic_payload(b.source_format, r.payload) as fields
    from {{ source('raw', 'bulletins') }} b
    join {{ source('raw', 'bulletin_rows') }} r on r.bulletin_id = b.bulletin_id
), extracted as (
    select *,
           nullif(trim(fields->>'course_code'), '') as course_code,
           nullif(trim(fields->>'course_name'), '') as course_name,
           nullif(trim(fields->>'section_code'), '') as section_code,
           nullif(trim(fields->>'faculty_id'), '') as faculty_id,
           nullif(trim(fields->>'room_id'), '') as room_name,
           nullif(trim(payload->'provenance'->>'campus'), '') as campus,
           case when payload->'provenance'->>'origin' = 'classwire' and nullif(trim(fields->>'room_id'), '') is not null
             then concat_ws(' · ', nullif(trim(payload->'provenance'->>'campus'), ''), trim(fields->>'room_id'))
             else nullif(trim(fields->>'room_id'), '') end as room_id,
           lower(nullif(trim(fields->>'delivery_mode'), '')) as delivery_mode,
           fields->>'start_time' as start_text,
           fields->>'end_time' as end_text
    from parsed
), typed as (
    select *,
           nullif(upper(regexp_replace(course_code, '[^[:alnum:]]', '', 'g')), '') as course_code_normalized,
           nullif(upper(regexp_replace(section_code, '[^[:alnum:]]', '', 'g')), '') as section_code_normalized,
           case when start_text ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$' then start_text::time end as start_time,
           case when end_text ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$' then end_text::time end as end_time
    from extracted
)
select * from typed
