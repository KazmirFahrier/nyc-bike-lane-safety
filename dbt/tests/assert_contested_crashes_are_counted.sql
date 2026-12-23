-- contested_crashes_excluded must report the crashes that were left out. It once
-- counted them after the filter that removes them, so it was zero on every row
-- while 3,911 crashes were being excluded.
with staged as (
    select count(*) as n
    from {{ ref('stg_crashes') }}
    where segmentid is not null
      and crash_year between {{ var('study_start_year') }} and {{ var('study_end_year') }}
      {% if var('include_contested_crashes') %}
      and false
      {% else %}
      and assignment_contested
      {% endif %}
      and segmentid in (
          select segmentid from {{ ref('int_segment_treatment') }}
          where not is_offstreet_path
      )
),
panel as (
    select sum(contested_crashes_excluded) as n from {{ ref('fct_segment_year_panel') }}
)
select staged.n as staged_contested, panel.n as panel_contested
from staged cross join panel
where staged.n is distinct from panel.n
