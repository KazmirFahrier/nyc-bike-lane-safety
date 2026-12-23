# October 2026 correction record

Updated October 1, 2026. This correction replaces the original published analysis and explains what changed, why it mattered, and how the corrected computation was checked.

## What changed in the results

| Published quantity | Before correction | Corrected run |
|---|---:|---:|
| Descriptive corridors | 2,234 | 2,244 |
| Corridors first treated during 2013 through 2024 | 519 | 523 |
| Treated corridors in the matched design | 472 | 383 |
| Staggered adoption, last preyear | −17.7% | −30.6%, interval −79.9% to +6.7% |
| Staggered adoption, earlier prewindow | +8.0% | −4.2%, interval −30.4% to +20.6% |
| Poisson on common support | +12.1% | +21.3%, interval +2.0% to +44.3% |

The corrected estimates jointly reflect changes to treatment histories, eligibility, cohort windows, time specific support, Poisson sample coverage and weighting. This table does not isolate the contribution of any individual correction. The old Poisson regression used maximum cohort weights; the corrected specification is an unweighted restriction to the common support population. The old count sample omitted 2013; the corrected sample retains it. These changes are part of the specification change and are not evidence of a new policy effect.

The primary estimates are additive injury differences divided by the matched treated sample's observed preperiod mean. The Poisson percentage is exp(coefficient) minus one. These are different estimands and sample definitions. Their percentages should not be read as directly comparable causal safety effects.

The original claims that the preperiod baseline reverses the estimate's sign and that every specification is indistinguishable from zero have been withdrawn. The two corrected staggered adoption intervals include zero. The common support Poisson interval is above zero. The analysis does not establish that lanes cause harm or safety benefits.

## 1. Annual treatment and corridor construction

**What was wrong.** The count models rebuilt treatment as every year after the first installation, even where the panel recorded a later removal. The previous exported panel contained 101 contradictory corridor years across 18 corridors. Corridors were also grouped only by street, borough and first installation year, which could combine segments with different subsequent treatment histories.

**What changed.** Count models use the recorded annual `is_treated` flag. Connected segments are now grouped by their complete annual treatment trajectory as well as street, borough and first year. The corrected panel contains 2,244 corridors instead of 2,234. Its injury totals are conserved. Fourteen corridors with undated removal histories are excluded from model estimation. The standard absorbing treatment design also excludes all corridors whose recorded status contradicts continued treatment after installation; the descriptive panel retains them.

**Why.** A removed lane must not be coded as continuing treatment. Standard staggered adoption assumes treatment persists; removals require either a different estimator or an explicit sample restriction. Combining different histories hides the relevant distinction.

**Checked by.** A new dbt test requires all segments in each corridor to agree on treatment in every year. Regression tests verify removed and undated lanes are excluded from the absorbing sample and that count models preserve recorded removals. PostGIS and Python give the same partition of all 20,439 segments.

## 2. Exposure and the meaning of the outcome

**What was wrong.** The opening question implied that the models adjusted for ridership growing specifically on treated streets. Only a citywide index was available. Its year only variation is absorbed by year fixed effects. Requiring nonmissing exposure additionally discarded 2013, although no distinct exposure correction was identified.

**What changed.** The redundant citywide offset was removed, 2013 retained, and the counter index labeled as a descriptive network proxy. The reports now call the outcomes recorded injury counts, not risk per rider. The constant corridor size offset remains; corridor effects also absorb its fixed scale.

**Why.** A citywide proxy cannot account for differential ridership changes. An offset that is collinear with year effects does not supply the missing local denominator. Growth at selected counters does not establish growth in all NYC cycling.

**Checked by.** The live pull reconciled both 6,208,848 readings and 159,183,214 passages. A regression test verifies 2013 remains eligible despite missing counter exposure. Limitations include incomplete site coverage, seasonality and unmeasured local ridership.

## 3. Matching, changing controls and baseline coverage

**What was wrong.** The README listed ridership and street class as matching variables, although the implementation used only borough and prior injury counts. Initial cohort weights were retained after future treated controls left, potentially changing the represented mix of strata. The earlier four year baseline had incomplete observations for early cohorts. Poisson weights took the maximum across different cohort comparisons, which has no single documented cohort target.

**What changed.** The explanation now matches the actual variables. Each group and time cell recomputes common support and control weights, dropping unsupported treated strata. Both baseline choices use cohorts beginning in 2018, ensuring observations for all five preperiod years. The common support Poisson regression uses an unweighted sample restriction. The supplementary TWFE regression is explicitly unweighted and is not claimed to estimate the same quantity as the group and time estimator.

**Why.** Changing controls can invalidate weights calibrated to the original control population. Comparing incomplete baseline windows mixes different preperiod definitions. Arbitrarily collapsing distinct cohort weights obscures the regression's target population.

**Checked by.** A known arithmetic example checks control weights after a future treated control leaves. Block bootstrap multiplicities preserve whole corridor histories and recompute support within each draw. The bootstrap is calculated in batches with 1,000 draws and a fixed seed. Corridor IDs are sorted before assigning draws, so database row order cannot change the confidence intervals. The first fresh checkout caught this draw ordering defect. The second showed that graph component numbers also depended on database row order. Components are now numbered by their smallest segment ID. Separate regression tests shuffle the estimator inputs and segment geometry rows and require stable draws and corridor identities. All 77 Python group and time estimates agree with the independent R implementation within 3.1 × 10⁻¹⁶. This validates computation, not parallel trends or causal identification.

## 4. Equity definitions and medians

**What was wrong.** The dashboard recomputed quintiles within treated corridors, whereas the analysis and brief used quintiles over all corridors with demographics. It also truncated fractional timing medians to integers. Under the former dashboard grouping, 2021.5 became 2021, conflicting with the brief's 2022.

**What changed.** One shared timing function reuses the existing population quintiles before restricting to treated corridors. Medians are stored as floats and rendered without truncation. The report distinguishes tract quintiles for provision from corridor demographic quintiles for timing. Under the corrected population groups, the poorest and most POC corridor quintiles both have a median installation year of 2022, compared with 2019 for the richest and least POC groups.

**Why.** A subgroup should not silently be reranked into a different demographic classification. Fractional medians are real summaries, not malformed years. Tract and corridor groups represent different populations.

**Checked by.** A regression test preserves an assigned quintile and a 2021.5 median. The publication validator requires dashboard timing records to equal the shared summary of the corridor file. Reports describe mileage ever recorded as protected, including removed lanes, and identify ecological and missing demographic limitations.

## 5. Reproduction and publication consistency

**What was wrong.** `make all` did not run the count model script, so it could reuse committed outputs. The web brief contained an independent hardcoded narrative and estimate table; its equity conclusion was stale. The dashboard also typed in the numerical preperiod baseline. The clean room check did not fail on every quantitative disagreement, and its 50 draw run did not reproduce the published intervals. The README reported 39 dbt tests, although the previous project actually defined 31. The data dictionary also confused 439 retired route records with the 134 unique protected segments whose removal remained undated.

**What changed.** The build includes count models, model generated baselines, shared report generation and both brief formats. README results and the landing page are generated from the model exports. PDF and web briefs read the same rendered Markdown, authored from a report template. The publication builder rejects fewer than 1,000 bootstrap draws. The clean room script clones an explicitly selected branch into an empty directory, runs the full publication pipeline and compares model estimates and intervals to the committed reference; differences fail with an instruction to inspect receipts and versions. It no longer deletes an existing target directory. The data dictionary is regenerated after the warehouse build, and its undated removal count is queried from the model.

**Why.** A successful script must mean the current models generated the reported result. Separate numerical and narrative copies drift. Tests and arithmetic checks should fail when their stated conditions do not hold.

**Checked by.** The local run passes 47 Python tests, 32 dbt data tests and lint. The publication validator compares model estimates, baseline normalization, timing groups, generated report text and inlined dashboard data. The five page PDF was rendered and visually inspected. Sources, environment versions, code hashes and validation summaries are recorded in `analysis/output/run_manifest.json`. The fresh checkout result is recorded in the pull request after completion.

## 6. Interpretation and remaining uncertainty

Statements that injury changes prove why DOT installed lanes, that observational data can never answer the question, and that every estimate includes zero were replaced with narrower claims supported by this analysis. Differences across specifications combine conditioning and sample changes, rather than measuring the selection mechanism directly.

This analysis does not establish a credible causal safety effect. Remaining limits include reconstructed dates, undated retirements, reported and geocoded crashes, local ridership, annual treatment during partial installation years, changing cohort composition in event plots, Poisson separation and ecological demographics. A mean preperiod bootstrap test is not a joint parallel trends test. Pointwise event intervals are not simultaneous bands.

The correction preserves these limits instead of treating numerical agreement or test passage as proof of policy effectiveness.

## Addendum, November 28, 2026

The publication was regenerated from a fresh pull on GitHub's runners, with the robustness checks described in [robustness.md](robustness.md). Three things changed that are not new analysis.

**The source data moved.** The crash table now returns 57,346 cyclist injury or fatality records for the study window, seven fewer than on October 1, and serves a non-numeric `collision_id` for at least one record. The staging model cast that identifier to an integer, so the build failed on current data. The identifier is now kept as text. Source counts and pull dates in the README, brief, landing page, dashboard and data dictionary are read from the pull receipts instead of being typed.

**The headline numbers moved slightly.**

| Quantity | October 1 | November 28 |
|---|---:|---:|
| Staggered adoption, last preyear | −30.6%, −79.9% to +6.7% | −30.5%, −79.9% to +6.9% |
| Staggered adoption, earlier four years | −4.2%, −30.4% to +20.6% | −4.2%, −30.3% to +20.7% |
| Poisson on common support | +21.3%, +2.0% to +44.3% | +21.4%, +2.0% to +44.3% |

The corridor partition, treated counts and matched sample are unchanged. Library versions also changed between the two runs (for example DuckDB 1.5.6 to 2.0.1 and pyfixest 0.60 to 0.70), and dependencies are not pinned, so this comparison does not separate the data revision from the software change. The conclusions are unchanged.

**The October corridor extract mixed two corridor builds.** Corridor ids number the stretches of a street. In the files committed on October 1, `analysis/output/equity_corridors.csv` had been computed against an earlier numbering than the final warehouse. The dashboard's corridor table and `data/tableau/corridors.csv` join the two by id, so 386 of the 2,146 corridors with demographics showed the income, share of people of color, poverty rate and length of a different stretch of the same street. The provision and timing tables are computed inside the equity file and were not affected; the regenerated values are identical. The regenerated outputs come from one build, and the publication validator now fails if the two files disagree on corridor size or injury total.

**Checked by.** The hosted run passed 71 Python tests and 34 dbt data tests, matched the independent R implementation on all 77 group and time cells within 2.8 × 10⁻¹⁷, and matched the PostGIS partition on all 20,439 segments. The new validator check fails on the October files and passes on the regenerated ones.

## Addendum, December 2026

A reread of the published pages against the code found claims that the October correction had withdrawn and that were still on display, and several descriptions that did not match the code. **No estimate, interval or sample count changes.**

**What was wrong on the dashboard.** The caveats tab still said that treatment timing "is selected on a transitory injury spike" and that the estimates "disagree in sign depending on the reference year". October withdrew both: the analysis does not establish why DOT chose a corridor, and the two reference years give estimates with the same sign. The tab was typed by hand, so regenerating the numbers did not touch it. It also gave three stale numbers.

| Statement | Was | Now |
|---|---:|---:|
| Crashes that cannot be placed on a map | 7.5% | 7.4% |
| Protected segments retired with no date for the removal | 439 | 134 |
| Segments first given a protected lane during the study | 4,357 | 4,221 |

The estimate chart used a fixed scale of −60% to +40%, set before the correction, so the widest interval (−79.9% to +6.9%) ran out of its track.

**What was wrong elsewhere.** `docs/tableau.md` repeated the withdrawn claim. The note on `map_equity.png` said the income comparisons "hold geography constant"; they group areas by income and do not. `citywide_by_year.csv` carried injuries divided by the counter index, a ratio this record already rejects. `contested_crashes_excluded` was counted after the filter that removes those crashes, so it was zero on every row. The data dictionary said undocumented counter readings were never silently included; the counter index includes them. Several comments described robustness checks that were never run, or described the matching, reconciliation and tie-breaking inaccurately.

**A loss that was not reported.** Of the 25,200 uncontested crashes matched to a bike route, some match an off-street path or a route record with no install date, and neither is in the panel. The panel holds 24,444 injuries and deaths and every crash has at least one, so at least 756 crashes leave at that step. The data dictionary now has a row for it, and the next warehouse build writes the exact count.

**What changed.** The numbers on the caveats tab are read from the exported data, and the chart scale is computed from the intervals. The ratio is gone from the extract. The contested count is taken before the filter. The publication validator fails if the withdrawn wording returns or if the dashboard and the data dictionary quote different quality counts.

**Checked by.** The warehouse was not rebuilt from live sources for this update. The dashboard was rebuilt from the November data. Its other values are unchanged. The changed SQL and export code were run on a small synthetic warehouse, where a new dbt test compares the contested count with the staged crashes. The map was not redrawn: only its note was replaced, using text rendering that reproduces the old note pixel for pixel.
