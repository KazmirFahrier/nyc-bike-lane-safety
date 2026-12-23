{{ config(materialized='table') }}

-- Segment-level counterpart to int_matched_corridors. Same macro, so the two
-- units cannot drift apart. The segment outcome is 92.5% zeros, which is why the
-- design uses corridors. No analysis reads this table.

{{ coarsened_exact_matching(ref('fct_segment_year_panel'), 'segmentid', var('study_start_year') + 3) }}
