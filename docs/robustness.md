# Robustness checks

Added November 2026. These checks ask whether the primary result survives other defensible choices. They do not repair the design: local ridership is still unobserved and installation timing is still not random. Current numbers are in [current_results.md](current_results.md); this note explains what each check does and how to read it.

## The checks

**Installation year left out.** The annual panel codes a lane as present for the whole year it was installed, although it was absent for part of it. The primary average includes that year. This check averages event years one onward only. Same sample, same bootstrap draws.

**Comparison corridors near a new lane removed.** A new protected lane draws riders from nearby streets and can push drivers onto them, so a neighbouring street is not an untouched comparison. This check drops every comparison corridor with a segment within 1,000 ft of a different corridor that first received a protected lane during the study window. Manhattan avenues are roughly 750 to 920 ft apart, so the buffer reaches the next parallel avenue. Treated corridors are kept. Matching support and weights are then recalculated for each comparison year, as in the primary design. Protected lanes were built where the bike network is densest, so most corridors fall inside the buffer and this check keeps a minority of the comparison corridors; the results table reports how many. The buffer is one choice; no other distance has been tried.

**Matched on injuries five to three years before.** The primary design matches on injuries in the three years before installation. If lanes tend to follow an injury peak, the peak sits in those years. Matching on them cuts both ways: comparison corridors chosen for a similar recent count may be on a temporary high of their own, which offsets regression to the mean, or may be ordinary corridors having an unusual run, which adds it. This check matches on years five to three before installation, which stop two years short of the lane. It uses the same macro, strata and cohorts, so the window is the only difference. It trades the peak problem for older matching information. Against the earlier four year baseline the matching years and the baseline years overlap, so read that row with the last preyear row, not instead of it.

## Inference added

**Smallest detectable change.** For each estimate, the true effect the design would detect with 80% power in a two-sided 5% test: 2.80 bootstrap standard errors, expressed as a share of the treated corridors' pre-installation injury rate. An interval that includes zero means little when this number is larger than any plausible effect of a lane.

**Whole-path band for the event study.** A pointwise 95% interval covers each event year 95% of the time, so across ten event years some will miss by chance. The sup-t band uses one critical value, taken from the bootstrap distribution of the largest studentized deviation across event years, so that the whole path is covered together at 95%. The event-study figure shows pointwise intervals shaded and the band dotted.

**Joint pre-installation test.** The earlier test asked whether the mean pre-installation estimate is zero, which opposite-signed years can satisfy by cancelling. The joint test compares the largest studentized pre-installation estimate with the recentred bootstrap distribution of the same maximum. Failing to reject is not evidence that trends are parallel.

## How to read the three headline numbers

The staggered adoption rows and the Poisson row answer different questions on different samples. The staggered rows are additive injury differences against matched comparison corridors, for cohorts from 2018, divided by the treated baseline. The Poisson row is a proportional before and after association within each corridor across the whole window, on the union of matched units, with no cohort weights. Opposite signs between them show that the answer depends on these choices. They are not two measurements of one effect, and neither is a causal estimate.

## Not done

- **Ridership exposure.** Still unobserved. Bike share trip records could give a corridor-level proxy inside the service area. That is a separate ingestion and would describe bike share riders only.
- **Injury severity.** The NYPD crash table records injured and killed counts without a severity grade, and deaths are too rare to model by corridor.
- **Monthly installation dates.** Treatment remains annual.
- **Formal sensitivity to pre-trend violations.** The joint test and band describe the pre-period; they do not bound post-period bias under an assumed violation.

## Verification

Unit tests check the donut average and its bootstrap against explicit resamples, the band's joint coverage on simulated draws, a joint test case that the mean test misses, the spillover flags on hand-built geometry, and that the published wording follows the numbers. The headline bootstrap draws are unchanged by the refactor that added these outputs. As elsewhere in this repository, passing tests validates arithmetic, not the causal assumptions.
