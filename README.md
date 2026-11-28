# Protected bike lanes and cyclist injuries in New York City

[![CI](https://github.com/KazmirFahrier/nyc-bike-lane-safety/actions/workflows/ci.yml/badge.svg)](https://github.com/KazmirFahrier/nyc-bike-lane-safety/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Question.** Did recorded cyclist injuries fall on New York City streets after a protected bike lane was installed, compared with similar streets that did not get one?

**Answer.** The public record cannot say. Across 2013 through 2024 the estimates change sign with the specification, most intervals include zero, and the design could only detect very large effects. Injuries are counted per street, not per rider, because ridership on individual streets is not measured. This repository shows why the question stays open and how each number was checked.

[Interactive dashboard and policy brief](https://kazmirfahrier.github.io/nyc-bike-lane-safety/)

![Injury differences between treated and matched comparison corridors by year relative to installation](analysis/output/event_study.png)

Independent analysis by Kazmir Fahrier. Not affiliated with, commissioned by, or endorsed by NYC DOT or any government agency. Findings and errors are my own.

## Current results

<!-- RESULTS_START -->
The corrected panel contains **2,244 corridors**, including **523** first treated during 2013 through 2024. The matched absorbing design includes **383 treated corridors**, with complete baseline windows and dated treatment histories.

| Specification | Change relative to baseline | 95% interval |
|---|---:|---:|
| Staggered adoption, last preyear | -30.5% | -79.9% to +6.9% |
| Staggered adoption, earlier four years | -4.2% | -30.3% to +20.7% |
| Poisson FE, unweighted common support sample | +21.4% | +2.0% to +44.3% |

The staggered adoption intervals include zero. The common support Poisson interval is above zero, but neither design establishes a credible causal safety effect. These are injury count estimates, not risk per cyclist.

### Robustness checks

| Check | Baseline | Change | 95% interval | Smallest detectable change | Treated corridors | Comparison corridors |
|---|---|---:|---:|---:|---:|---:|
| Primary matched design | last preyear | -30.5% | -79.9% to +6.9% | ±60.9% | 383 | 1,927 |
| Primary matched design | earlier four years | -4.2% | -30.3% to +20.7% | ±36.2% | 383 | 1,927 |
| Installation year left out | last preyear | -24.9% | -78.8% to +19.5% | ±70.5% | 309 | 1,927 |
| Installation year left out | earlier four years | +1.7% | -29.8% to +30.5% | ±43.4% | 309 | 1,927 |
| Comparison corridors near a new lane removed | last preyear | -16.7% | -69.5% to +29.9% | ±69.6% | 373 | 597 |
| Comparison corridors near a new lane removed | earlier four years | -7.7% | -32.4% to +20.9% | ±38.2% | 373 | 597 |
| Matched on injuries five to three years before | last preyear | -25.4% | -81.2% to +17.9% | ±69.8% | 383 | 1,927 |
| Matched on injuries five to three years before | earlier four years | -5.5% | -29.6% to +19.5% | ±36.5% | 383 | 1,927 |

All 6 alternative estimates have intervals that include zero. 5 point estimates are negative and 1 are positive.

With 80% power, the primary design would detect a true change of about 60.9% of the baseline injury rate against the last preyear, or 36.2% against the earlier four years. A smaller true effect, in either direction, would usually go undetected, so an interval that includes zero is not evidence of no effect.

A joint test that every pre-installation estimate is zero gives p = 0.073; the test on their mean gives p = 0.100. At the 5% level the joint test does not reject flat pre-installation differences, which is not the same as showing they are flat. The whole-path band uses a critical value of 2.77 in place of the pointwise 1.96.

Smallest detectable change is the true effect the design would find with 80% power at the 5% level. [What each check does](docs/robustness.md).
<!-- RESULTS_END -->

The staggered adoption rows and the Poisson row are different estimands on different samples, so their opposite signs are a finding about sensitivity, not two measurements of one effect. [How to read them](docs/robustness.md#how-to-read-the-three-headline-numbers).

This analysis does not establish why DOT selected a corridor, whether protected lanes cause harm, or whether they improve safety per cyclist.

## Method

The primary analysis uses staggered adoption group and time comparisons on an absorbing treatment sample. Matching uses borough and injury counts in the three years before installation. Cohorts begin in 2018 to give both baseline specifications complete observations. Never treated and not yet treated controls are eligible; support and control weights are recalculated at each comparison year. Inference uses 1,000 corridor block bootstrap draws with a fixed seed. The event study reports pointwise intervals and a sup-t band for the whole path.

Three robustness checks rerun that design: without the installation year, without comparison corridors within 1,000 ft of another corridor's new lane, and with matching on injuries five to three years before installation. Each estimate carries the smallest change detectable with 80% power. [What each check does](docs/robustness.md).

The count models use annual recorded treatment, exclude undated removals and report corridor and year fixed effects Poisson associations. The common support specification is an unweighted sample restriction, not a collapse of different cohort weights. A pooled negative binomial association and unweighted TWFE comparison are supplementary.

The citywide counter index is descriptive. It is absorbed by year effects and cannot adjust different ridership growth on treated streets. These models estimate recorded injury counts, not risk per rider.

## Why each tool

| Tool | Job here |
|---|---|
| Python | Ingestion with reconciled row counts, spatial joins, estimators, figures |
| dbt on DuckDB | The warehouse: typed staging, treatment histories, matching, panels, and the data tests that guard them. No server to run |
| SQL | Matching and panel construction, in one macro shared by the corridor and segment designs |
| PostGIS | An independent rebuild of the corridor partition, compared segment by segment with the Python build |
| R | An independent implementation of the group and time estimates, compared cell by cell with Python |

PostGIS and R are checks, not dependencies of the main build.

## Data and equity

<!-- DATA_START -->
Live pulls on November 28, 2026 (UTC) reconciled:

| Source | Study window quantity | Role |
|---|---:|---|
| NYPD Motor Vehicle Collisions | 57,346 cyclist injury or fatality crashes | Outcomes |
| NYC DOT Bike Routes | 29,695 route records | Geometry and treatment |
| NYC DOT Bicycle Counts | 6,208,848 readings; 159,183,214 passages | Descriptive counter index |
| NYC DOT Bicycle Counters | 41 site records | Counter geography |
| Census ACS 2018 through 2022 and TIGER | 2,327 NYC tract records | Neighborhood descriptions |
<!-- DATA_END -->

Every source pull reconciles row counts or aggregate control totals. Source hashes and receipts are recorded in [the run manifest](analysis/output/run_manifest.json). Raw data are downloaded separately and are not committed.

Provision quintiles use tracts with observed demographics. Timing quintiles use all corridors with observed demographics before restricting to treated corridors. Fractional medians are retained. Mileage describes facilities ever recorded as protected, including later removals; it does not measure the current network or the demographics of riders.

## Reproduction

Requires Python 3.11 or later and uv. PDF rendering also requires Pandoc and WeasyPrint system libraries, such as Pango. Docker is required only for the independent PostGIS check; R with data.table, MASS and ggplot2 is required for the R check.

```bash
git clone https://github.com/KazmirFahrier/nyc-bike-lane-safety.git
cd nyc-bike-lane-safety
make setup
make all
.venv/bin/pytest tests/ -q
make postgis-up postgis-corridors
Rscript analysis/did_validation.R
```

A free Socrata app token can be placed in `.env` to reduce throttling; it is optional. Census ingestion uses public summary files and needs no API key.

The main build includes the staggered adoption estimator, its robustness checks and the count models. It also regenerates figures, the dashboard, the landing page, the web brief and PDF. The report builder refuses bootstrap smoke outputs with fewer than 1,000 draws. PDF and web content are generated from [one report template](docs/brief/brief_template.md).

Run `bash scripts/clean_room.sh` for a fresh checkout reproduction. Upstream backfills can change results; receipts distinguish source changes from computational differences.

The same build runs on GitHub's runners with no local machine: add the `reproduce` label to a pull request, or run the [Reproduce workflow](.github/workflows/reproduce.yml) by hand. It pulls the sources, rebuilds the warehouse, runs every estimator and test, reports any difference from the committed numbers, and on a pull request commits the regenerated outputs to the branch.

## Validation and limits

CI checks lint, Python unit tests and dbt parsing. The Reproduce workflow additionally rebuilds the warehouse from live sources and runs all data tests. The [correction record](docs/corrections.md) gives the October 2026 results and separates numerical verification from causal identification.

The design still depends on parallel trends, reconstructed annual treatment dates, reported and geocoded injuries, incomplete counter coverage and ecological demographics. Event time averages can contain different cohorts. Poisson separation changes its sample. The robustness checks vary analytic choices; they do not supply ridership or make installation timing random. Passing tests does not validate these assumptions.

## October 2026 correction

[What changed, why it mattered and how it was verified](docs/corrections.md)

The original sign reversal narrative has been withdrawn. The correction preserves annual lane removals, separates different treatment histories, repairs support and weighting as controls become treated, uses complete baseline windows, removes a redundant citywide exposure offset, aligns equity groupings and regenerates the full publication together. [Current scope](docs/scope.md) describes the implemented design.

## Repository

`src/nycbike/` contains ingestion and spatial construction. `dbt/` builds and tests the warehouse. `analysis/` estimates models and produces figures. `scripts/` builds the publications. `docs/` contains scope, corrections, robustness notes, the dashboard and brief. `tests/` exercises known computational failure modes.

## License

Code is released under the [MIT License](LICENSE). Data remain under the terms of the City of New York and Census Bureau.
