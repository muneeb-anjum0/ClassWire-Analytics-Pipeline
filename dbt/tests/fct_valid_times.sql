select * from {{ ref('fct_class_occurrences') }}
where start_time is null or end_time is null or end_time <= start_time
