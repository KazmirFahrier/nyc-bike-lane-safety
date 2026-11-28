{{ config(materialized='table') }}

-- Matching-window sensitivity for the primary design.
--
-- int_matched_corridors matches on injuries in the three years immediately
-- before installation. If lanes tend to arrive after an injury peak, those are
-- the years the peak sits in, and matching on them has an ambiguous effect:
-- comparison corridors picked for a similar recent count may be on a temporary
-- high of their own (which offsets regression to the mean) or may be ordinary
-- corridors having an unusual run (which adds it).
--
-- This model matches on years g-5 through g-3 instead. The matching years then
-- stop two years before installation, at the cost of matching on older
-- information. Same macro, same strata, same cohorts (2018 onward), so the
-- only difference from the primary design is the window.

{{ coarsened_exact_matching(ref('fct_corridor_year_panel'), 'corridor_id',
                            var('study_start_year') + 5, pre_start=5, pre_end=3) }}
