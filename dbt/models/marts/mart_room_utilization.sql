with parameters as (
    select time '{{ var("campus_open") }}' as campus_open,
           time '{{ var("campus_close") }}' as campus_close
), classes as (
    select c.*, p.campus_open, p.campus_close,
           (extract(epoch from greatest(c.start_time, p.campus_open) - time '00:00') / 60)::integer as clipped_start,
           (extract(epoch from least(c.end_time, p.campus_close) - time '00:00') / 60)::integer as clipped_end
    from {{ ref('fct_class_occurrences') }} c cross join parameters p
    where c.delivery_mode = 'in_person'
), room_ranges as (
    select source_id, teaching_date, room_id, campus_open, campus_close,
           count(*) as class_count,
           range_agg(case when clipped_start < clipped_end then int4range(clipped_start, clipped_end, '[)') end) as occupied
    from classes
    group by source_id, teaching_date, room_id, campus_open, campus_close
), room_overlaps as (
    select a.source_id, a.teaching_date, a.room_id, count(*) as overlap_pair_count
    from classes a join classes b
      on a.source_id = b.source_id and a.teaching_date = b.teaching_date and a.room_id = b.room_id
     and (a.bulletin_id, a.row_id) < (b.bulletin_id, b.row_id)
     and a.start_time < b.end_time and b.start_time < a.end_time
    group by a.source_id, a.teaching_date, a.room_id
), totals as (
    select r.*, coalesce((select sum(upper(period) - lower(period)) from unnest(r.occupied) as period), 0) as occupied_minutes,
           extract(epoch from (campus_close - campus_open)) / 60 as available_minutes,
           coalesce(o.overlap_pair_count, 0) as overlap_pair_count
    from room_ranges r left join room_overlaps o using (source_id, teaching_date, room_id)
)
select source_id, teaching_date, room_id, class_count, occupied_minutes, available_minutes,
       round(100.0 * occupied_minutes / nullif(available_minutes, 0), 2) as utilization_percent,
       overlap_pair_count
from totals
