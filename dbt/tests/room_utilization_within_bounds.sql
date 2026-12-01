select * from {{ ref('mart_room_utilization') }}
where available_minutes <= 0 or utilization_percent is null or utilization_percent < 0 or utilization_percent > 100
