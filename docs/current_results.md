# Current results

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

Smallest detectable change is the true effect the design would find with 80% power at the 5% level. [What each check does](robustness.md).
