"""Turn the robustness outputs into the table and sentences that get published.

Every sentence here is computed from the estimator's files. None of it is
typed in, so the wording cannot disagree with the numbers when they change.
"""

from __future__ import annotations

import pandas as pd

SAMPLE_LABELS = {
    "primary": "Primary matched design",
    "donut_install_year": "Installation year left out",
    "no_nearby_controls": "Nearby comparison corridors removed",
    "lagged_match": "Matched on years five to three before",
}
BASE_LABELS = {
    "last_pre_year": "last preyear",
    "early_pre_window": "earlier four years",
}


def robustness_table(robust: pd.DataFrame) -> str:
    rows = ["| Check | Baseline | Change | 95% interval | Smallest detectable change "
            "| Treated corridors | Comparison corridors |",
            "|---|---|---:|---:|---:|---:|---:|"]
    for sample, label in SAMPLE_LABELS.items():
        for _, r in robust[robust["sample"] == sample].iterrows():
            rows.append(
                f"| {label} | {BASE_LABELS[r['base']]} | {r['pct']:+.1f}% | "
                f"{r['pct_lo']:+.1f}% to {r['pct_hi']:+.1f}% | "
                f"±{r['mde_pct']:.1f}% | {int(r['treated_corridors']):,} | "
                f"{int(r['control_corridors']):,} |")
    return "\n".join(rows)


def robustness_sentences(robust: pd.DataFrame, diagnostics: dict) -> str:
    """Plain statements of what the checks show, derived from the numbers."""
    checks = robust[robust["sample"] != "primary"]
    includes_zero = (checks["pct_lo"] <= 0) & (checks["pct_hi"] >= 0)
    n, k = len(checks), int(includes_zero.sum())
    if k == n:
        first = f"All {n} alternative estimates have intervals that include zero."
    elif k == 0:
        first = f"None of the {n} alternative estimates has an interval that includes zero."
    else:
        first = f"{k} of the {n} alternative estimates have intervals that include zero."
    signs = checks["pct"].lt(0)
    if signs.all():
        first += " Every point estimate is negative."
    elif not signs.any():
        first += " Every point estimate is positive."
    else:
        neg, pos = int(signs.sum()), int((~signs).sum())
        first += (f" Of the point estimates, {neg} {'is' if neg == 1 else 'are'} negative "
                  f"and {pos} {'is' if pos == 1 else 'are'} positive.")

    primary = robust[robust["sample"] == "primary"].set_index("base")
    power = ""
    if {"last_pre_year", "early_pre_window"} <= set(primary.index):
        power = (
            "With 80% power, the primary design would detect a true change of about "
            f"{primary.loc['last_pre_year', 'mde_pct']:.1f}% of the baseline injury rate against "
            f"the last preyear, or {primary.loc['early_pre_window', 'mde_pct']:.1f}% against the "
            "earlier four years. A smaller true effect, in either direction, would usually "
            "go undetected, so an interval that includes zero is not evidence of no effect.")

    joint, mean = (diagnostics["pretrend_joint_supt_pvalue"],
                   diagnostics["pretrend_mean_pvalue"])
    verdict = ("At the 5% level the joint test rejects flat pre-installation differences."
               if joint < 0.05 else
               "At the 5% level the joint test does not reject flat pre-installation "
               "differences, which is not the same as showing they are flat.")
    pre = (f"A joint test that every pre-installation estimate is zero gives p = {joint:.3f}; "
           f"the test on their mean gives p = {mean:.3f}. {verdict} The whole-path band "
           f"uses a critical value of {diagnostics['event_study_supt_critical_value']:.2f} "
           "in place of the pointwise 1.96.")
    return "\n\n".join(s for s in (first, power, pre) if s)


def robustness_markdown(robust: pd.DataFrame, diagnostics: dict) -> str:
    return robustness_table(robust) + "\n\n" + robustness_sentences(robust, diagnostics)
