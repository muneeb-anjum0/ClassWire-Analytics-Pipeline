select 1 as invalid_campus_hours
where time '{{ var("campus_open") }}' >= time '{{ var("campus_close") }}'
