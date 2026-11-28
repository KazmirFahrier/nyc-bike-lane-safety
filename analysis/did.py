"""Staggered difference-in-differences: did protected lanes cut cyclist injuries?

**Estimator.** Callaway & Sant'Anna (2021) group-time average treatment
effects, implemented directly. Two-way fixed effects is *not* used as the
headline, because with staggered adoption and effects that change over time,
TWFE weights some 2x2 comparisons negatively -- already-treated corridors serve
as controls for later-treated ones, and the estimate can carry the wrong sign
even when every underlying effect is negative (Goodman-Bacon 2021). The supplementary
TWFE number uses an unweighted common support sample. Its differences from the
main estimator combine weighting and sample changes, not just TWFE bias.

For each cohort g and period t:

    ATT(g,t) = [Y_treated(t) - Y_treated(g-1)] - [Y_control(t) - Y_control(g-1)]

Controls are never-treated plus not-yet-treated corridors, CEM-weighted within
borough x pre-period-injury stratum. The base period is g-1, the last year
before the lane went in.

**Outcome** is cyclist injuries per segment-year. Corridors vary from 1 to 105
segments; using raw counts would let long corridors dominate and would confound
corridor length with effect size.

**On exposure.** Contemporaneous controls account for common time shocks
under the identifying assumptions. They do not measure local ridership or
remove differential exposure changes. The citywide counter index supplies no
local denominator, so these injury count estimates are not risk per rider.

**Inference** is a corridor-level block bootstrap. Injuries within a corridor
are correlated across years; treating corridor-years as independent would
produce standard errors that are far too small.

Usage:
    python analysis/did.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nycbike import config
from nycbike.logging_setup import setup

# 1,000 replications for published numbers. Override for a fast smoke run:
#   NYCBIKE_N_BOOT=50 python analysis/did.py
# The fresh checkout reproduction uses all 1,000 draws and compares intervals.
N_BOOT = int(os.environ.get("NYCBIKE_N_BOOT", "1000"))
RNG_SEED = 20260824  # fixed so the numbers in the brief are reproducible
EVENT_WINDOW = (-5, 5)
# Matched designs estimated here. The primary table matches on injuries in the
# three years before installation; the lagged table matches on years g-5..g-3,
# which do not overlap the years immediately before the lane went in.
PRIMARY_MATCH = "int_matched_corridors"
LAGGED_MATCH = "int_matched_corridors_lagged"


def load(matched_table: str = PRIMARY_MATCH) -> tuple[pd.DataFrame, pd.DataFrame]:
    if matched_table not in (PRIMARY_MATCH, LAGGED_MATCH):
        raise ValueError(f"unknown matched table: {matched_table}")
    con = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    panel = con.execute("""
        select corridor_id, panel_year, boro_code, n_segments,
               treatment_cohort, first_protected_year, is_treated, has_undated_removal,
               cyclist_injured, cyclist_killed, crash_count, log_segments, log_exposure, has_exposure,
               cyclist_injured::double / n_segments as injuries_per_segment
        from main.fct_corridor_year_panel
    """).df()
    matched = con.execute(f"""
        select cohort_year, unit_id as corridor_id, is_treated_here,
               is_eligible_control, in_common_support, cem_weight, boro_code, injury_bin
        from main.{matched_table}
        where in_common_support and cem_weight > 0
    """).df()
    con.close()
    return absorbing_sample(panel, matched)


def absorbing_sample(panel: pd.DataFrame, matched: pd.DataFrame):
    """Keep only corridors with dated, absorbing treatment histories.

    The full descriptive panel retains exclusions and recorded annual status.
    Standard staggered adoption cannot represent removal as continued treatment.
    """
    expected = panel["first_protected_year"].notna() & (
        panel["panel_year"] >= panel["first_protected_year"])
    bad = panel["has_undated_removal"].fillna(False) | (expected != panel["is_treated"])
    excluded = panel.loc[bad, "corridor_id"].unique()
    return (panel[~panel["corridor_id"].isin(excluded)].copy(),
            matched[~matched["corridor_id"].isin(excluded)].copy())


def att_gt(panel: pd.DataFrame, matched: pd.DataFrame,
           base_window: tuple[int, ...] = (-1,)) -> pd.DataFrame:
    """Group-time ATTs. One row per (cohort, year).

    `base_window` is the set of event times averaged to form the pre-treatment
    reference. The canonical choice is (-1,), the last year before treatment.
    The baseline choice requires sensitivity analysis: preperiod injuries vary
    before installation. A preperiod peak can confound comparisons, but does
    not prove why DOT chose a corridor. Passing (-5,-4,-3,-2) anchors on the earlier,
    earlier preperiod instead. The gap mixes baseline and possible selection
    sensitivity; it is not a direct measure of the selection mechanism.
    """
    y = panel.set_index(["corridor_id", "panel_year"])["injuries_per_segment"]
    rows = []

    for g, mg in matched.groupby("cohort_year"):
        base_years = [g + e for e in base_window]
        treated = mg[mg["is_treated_here"]]
        controls = mg[~mg["is_treated_here"]]
        if treated.empty or controls.empty:
            continue

        for t in sorted(panel["panel_year"].unique()):
            if t in base_years:
                continue
            # A not-yet-treated corridor stops being a valid control once its
            # own lane goes in. Dropping it then is what keeps already-treated
            # units out of the control group -- the whole point of using this
            # estimator instead of TWFE.
            ctrl = controls.merge(
                panel[["corridor_id", "first_protected_year"]].drop_duplicates(),
                on="corridor_id", how="left",
            )
            ctrl = ctrl[
                ctrl["first_protected_year"].isna()
                | (ctrl["first_protected_year"] > max(t, g))
            ]
            if ctrl.empty:
                continue

            # Future treated controls leave at t. Rebuild support and weights
            # so remaining control strata still represent treated strata.
            treated_cell = treated.copy()
            strata = [c for c in ("boro_code", "injury_bin") if c in mg.columns]
            if strata:
                nt = treated_cell.groupby(strata).size().rename("nt")
                nc = ctrl.groupby(strata).size().rename("nc")
                support = pd.concat([nt, nc], axis=1).dropna().reset_index()
                treated_cell = treated_cell.merge(support[strata], on=strata)
                ctrl = ctrl.drop(columns="cem_weight").merge(support, on=strata)
                ctrl["cem_weight"] = ctrl["nt"] / ctrl["nc"]
                if treated_cell.empty or ctrl.empty:
                    continue

            def wdiff(units: pd.DataFrame, t=t, base_years=base_years) -> float | None:
                # t and base_years bound as defaults: the closure is only called
                # within this iteration, but binding makes that explicit rather
                # than load-bearing.
                idx_t = list(zip(units["corridor_id"], [t] * len(units), strict=True))
                yt = y.reindex(idx_t).to_numpy(dtype=float)
                # Average the outcome across every year in the base window.
                bs = [
                    y.reindex(list(zip(units["corridor_id"], [b] * len(units), strict=True)))
                     .to_numpy(dtype=float)
                    for b in base_years
                ]
                yb = np.nanmean(np.vstack(bs), axis=0) if len(bs) > 1 else bs[0]
                w = units["cem_weight"].to_numpy(dtype=float)
                ok = ~(np.isnan(yt) | np.isnan(yb))
                if ok.sum() == 0 or w[ok].sum() == 0:
                    return None
                return float(np.average((yt - yb)[ok], weights=w[ok]))

            dt, dc = wdiff(treated_cell), wdiff(ctrl)
            if dt is None or dc is None:
                continue
            rows.append({
                "cohort": g, "year": t, "event_time": t - g,
                "att": dt - dc, "n_treated": len(treated_cell), "n_control": len(ctrl),
            })

    return pd.DataFrame(rows)


def aggregate_event_study(gt: pd.DataFrame) -> pd.DataFrame:
    """Average ATT(g,t) by event time, weighting cohorts by size."""
    lo, hi = EVENT_WINDOW
    w = gt[gt["event_time"].between(lo, hi)]
    out = (
        w.groupby("event_time")
        .apply(lambda d: pd.Series({
            "att": np.average(d["att"], weights=d["n_treated"]),
            "n_cohorts": d["cohort"].nunique(),
            "n_treated": d["n_treated"].sum(),
        }), include_groups=False)
        .reset_index()
    )
    return out


def bootstrap_pvalue(draws: np.ndarray, observed: float) -> float:
    """Two-sided bootstrap p-value for `observed` against a null of zero.

    The subtlety that cost a real bug: the bootstrap distribution is centred on
    the observed statistic, so comparing |draw| against |observed| directly
    returns ~0.5 whatever the data say. The distribution has to be recentred
    first -- then the question is how often a draw falls at least as far from
    the centre as zero does.
    """
    draws = np.asarray(draws, dtype=float)
    draws = draws[~np.isnan(draws)]
    if draws.size == 0:
        return float("nan")
    centred = draws - draws.mean()
    return float(np.mean(np.abs(centred) >= abs(observed)))


def aggregate_overall(gt: pd.DataFrame, post_from: int = 0) -> float:
    """Cohort-size-weighted mean of post-treatment ATT(g,t).

    `post_from=1` is the donut: the installation year mixes untreated and
    treated months, so it is left out of the average.
    """
    post = gt[gt["event_time"] >= post_from]
    if post.empty:
        return np.nan
    return float(np.average(post["att"], weights=post["n_treated"]))


BASE_SPECS = {
    "last_pre_year": (-1,),
    "early_pre_window": (-5, -4, -3, -2),
}


def bootstrap_all(panel: pd.DataFrame, matched: pd.DataFrame, n_boot: int = N_BOOT) -> dict:
    """Corridor-level block bootstrap. Resamples corridors, not corridor-years.

    Both base-period specifications are computed on the same resamples, so the
    difference between them is not itself bootstrap noise. Returns, per base
    specification, draws of the overall post-treatment average ("overall"),
    of the average that leaves out the installation year ("donut"), and of
    every event-time average ("events").
    """
    rng = np.random.default_rng(RNG_SEED)
    # Canonical IDs keep fixed draws independent of database row order.
    corridors = np.sort(matched["corridor_id"].unique())
    positions = pd.Series(range(len(corridors)), index=corridors)
    # Multinomial multiplicities are exactly a corridor block bootstrap.
    # Compute all resamples together, avoiding thousands of repeated joins.
    counts = rng.multinomial(len(corridors), np.full(len(corridors), 1 / len(corridors)),
                             size=n_boot).astype(float)
    y = panel.pivot(index="corridor_id", columns="panel_year", values="injuries_per_segment")
    first = panel.drop_duplicates("corridor_id").set_index("corridor_id")["first_protected_year"]
    results: dict = {"overall": {}, "donut": {}, "events": {}}
    for spec, offsets in BASE_SPECS.items():
        numerator, denominator = np.zeros(n_boot), np.zeros(n_boot)
        donut_num, donut_den = np.zeros(n_boot), np.zeros(n_boot)
        event_sums, event_weights = {}, {}
        for g, mg in matched.groupby("cohort_year"):
            bases = y.reindex(columns=[g + e for e in offsets]).mean(axis=1)
            for t in sorted(y.columns):
                if t in [g + e for e in offsets]:
                    continue
                d = mg.copy()
                d = d[d["is_treated_here"] | d["corridor_id"].map(first).isna()
                      | (d["corridor_id"].map(first) > max(t, g))]
                d["delta"] = d["corridor_id"].map(y[t] - bases)
                d = d.dropna(subset=["delta"])
                strata = [c for c in ("boro_code", "injury_bin") if c in d.columns]
                groups = d.groupby(strata, observed=True) if strata else [(None, d)]
                change, weight = np.zeros(n_boot), np.zeros(n_boot)
                for _, st in groups:
                    tr, co = st[st["is_treated_here"]], st[~st["is_treated_here"]]
                    if tr.empty or co.empty:
                        continue
                    tc = counts[:, positions.loc[tr["corridor_id"]].to_numpy()]
                    cc = counts[:, positions.loc[co["corridor_id"]].to_numpy()]
                    nt, nc = tc.sum(axis=1), cc.sum(axis=1)
                    ok = (nt > 0) & (nc > 0)
                    st_change = tc @ tr["delta"].to_numpy() - nt * np.divide(
                        cc @ co["delta"].to_numpy(), nc, out=np.zeros(n_boot), where=nc > 0)
                    change += np.where(ok, st_change, 0)
                    weight += np.where(ok, nt, 0)
                event = int(t - g)
                if event >= 0:
                    numerator += change
                    denominator += weight
                if event >= 1:
                    donut_num += change
                    donut_den += weight
                if EVENT_WINDOW[0] <= event <= EVENT_WINDOW[1]:
                    event_sums[event] = event_sums.get(event, np.zeros(n_boot)) + change
                    event_weights[event] = event_weights.get(event, np.zeros(n_boot)) + weight
        results["overall"][spec] = np.divide(
            numerator, denominator, out=np.full(n_boot, np.nan), where=denominator > 0)
        results["donut"][spec] = np.divide(
            donut_num, donut_den, out=np.full(n_boot, np.nan), where=donut_den > 0)
        results["events"][spec] = pd.DataFrame({
            e: np.divide(event_sums[e], event_weights[e],
                         out=np.full(n_boot, np.nan), where=event_weights[e] > 0)
            for e in sorted(event_sums)})
    return results


def bootstrap(panel: pd.DataFrame, matched: pd.DataFrame, n_boot: int = N_BOOT):
    """Headline draws: (last pre-year overall, its event draws, early-window overall)."""
    r = bootstrap_all(panel, matched, n_boot)
    return (r["overall"]["last_pre_year"], r["events"]["last_pre_year"],
            r["overall"]["early_pre_window"])


def uniform_band(draws: pd.DataFrame, level: float = 0.95) -> tuple[float, pd.Series]:
    """Sup-t critical value and bootstrap SEs for a simultaneous band.

    A pointwise 95% interval covers each event time 95% of the time, so across
    ten event times some will miss by chance alone. The sup-t band widens every
    interval by one common critical value, chosen so that the whole path is
    covered together at `level` (Montiel Olea & Plagborg-Moller 2019). The band
    is estimate +/- critical * se.
    """
    se = draws.std(ddof=1)
    usable = se[se > 0].index
    if len(usable) == 0:
        return float("nan"), se
    t = ((draws[usable] - draws[usable].mean()) / se[usable]).abs().max(axis=1)
    t = t[np.isfinite(t)]
    if t.empty:
        return float("nan"), se
    return float(np.quantile(t, level)), se


def joint_pretrend_pvalue(pre_att: pd.Series, pre_draws: pd.DataFrame) -> float:
    """Sup-t test that every pre-period estimate is zero at once.

    The mean pre-period estimate can be near zero while individual years are
    not, because opposite-signed years cancel. This compares the largest
    studentized pre-period estimate with the recentred bootstrap distribution
    of the same maximum.
    """
    se = pre_draws.std(ddof=1)
    usable = [e for e in pre_att.index if e in se.index and se[e] > 0]
    if not usable:
        return float("nan")
    observed = float((pre_att[usable] / se[usable]).abs().max())
    null = ((pre_draws[usable] - pre_draws[usable].mean()) / se[usable]).abs().max(axis=1)
    null = null[np.isfinite(null)]
    if null.empty:
        return float("nan")
    return float(np.mean(null >= observed))


def minimum_detectable_effect(se: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """Smallest true effect this design would detect with the given power.

    For a two-sided test the multiplier is z(1-alpha/2) + z(power), about 2.80
    at the conventional 5% and 80%. An interval that includes zero says little
    when the minimum detectable effect is larger than any plausible effect.
    """
    from scipy.stats import norm

    return float((norm.ppf(1 - alpha / 2) + norm.ppf(power)) * se)


def baseline_rate(panel: pd.DataFrame, matched: pd.DataFrame) -> float:
    """Matched treated corridors' own mean outcome before installation."""
    treated = matched[matched["is_treated_here"]][["corridor_id", "cohort_year"]].drop_duplicates()
    pre = panel.merge(treated, on="corridor_id").query("panel_year < cohort_year")
    return float(pre["injuries_per_segment"].mean())


def robustness_rows(label: str, panel: pd.DataFrame, matched: pd.DataFrame,
                    n_boot: int = N_BOOT, donut: bool = False) -> list[dict]:
    """Both base-period estimates for one sample, with intervals and power."""
    if matched.empty or not matched["is_treated_here"].any():
        return []
    draws = bootstrap_all(panel, matched, n_boot)
    base = baseline_rate(panel, matched)
    rows = []
    for spec, offsets in BASE_SPECS.items():
        gt = att_gt(panel, matched, offsets)
        if gt.empty:
            continue
        d = draws["donut" if donut else "overall"][spec]
        if np.isnan(d).all():
            continue
        post_from = 1 if donut else 0
        est = aggregate_overall(gt, post_from=post_from)
        # Treated corridors that still have a comparison corridor in their
        # stratum in the first averaged year. Removing comparison corridors can
        # leave treated ones unsupported, and those drop out of the estimate.
        supported = int(gt.loc[gt["event_time"] == post_from, "n_treated"].sum())
        se = float(np.nanstd(d, ddof=1))
        lo, hi = np.nanpercentile(d, [2.5, 97.5])
        rows.append({
            "sample": label, "base": spec, "att": est, "ci_lo": float(lo), "ci_hi": float(hi),
            "se": se, "baseline_rate": base, "pct": 100 * est / base,
            "pct_lo": 100 * lo / base, "pct_hi": 100 * hi / base,
            "mde_pct": 100 * minimum_detectable_effect(se) / base,
            "treated_corridors": supported,
            "control_corridors": int(matched.loc[~matched["is_treated_here"],
                                                 "corridor_id"].nunique()),
            "n_boot": n_boot,
        })
    return rows


def drop_spillover_controls(matched: pd.DataFrame, near: set) -> pd.DataFrame:
    """Remove comparison corridors close to a lane installed in the window.

    Riders reroute onto a new protected lane, and drivers reroute off it, so a
    nearby street is not an untouched comparison. Treated corridors are kept.
    """
    return matched[matched["is_treated_here"] | ~matched["corridor_id"].isin(near)].copy()


def load_spillover() -> set | None:
    path = config.DATA_INTERIM / "corridor_spillover.parquet"
    if not path.exists():
        return None
    flags = pd.read_parquet(path)
    return set(flags.loc[flags["near_protected"], "corridor_id"])


def twfe(panel: pd.DataFrame, matched: pd.DataFrame) -> float:
    """The naive two-way fixed effects estimate, for comparison only."""
    import pyfixest as pf

    units = matched[["corridor_id"]].drop_duplicates()
    d = panel.merge(units, on="corridor_id")
    d["treated_now"] = d["is_treated"].astype(int)
    m = pf.feols("injuries_per_segment ~ treated_now | corridor_id + panel_year", data=d)
    return float(m.coef().iloc[0])


def main() -> None:
    log = setup("did")
    panel, matched = load()
    base_rate = baseline_rate(panel, matched)
    log.info("corridors in matched design: %s", f"{matched['corridor_id'].nunique():,}")

    panel.to_csv(config.DATA_INTERIM / "corridor_panel.csv", index=False)
    matched.to_csv(config.DATA_INTERIM / "matched_corridors.csv", index=False)
    gt = att_gt(panel, matched)
    log.info("group-time ATTs estimated: %s", len(gt))

    ev = aggregate_event_study(gt)
    overall = aggregate_overall(gt)

    log.info("running %s bootstrap replications (corridor-level)...", N_BOOT)
    boot = bootstrap_all(panel, matched)
    boot_overall = boot["overall"]["last_pre_year"]
    boot_events = boot["events"]["last_pre_year"]
    boot_alt = boot["overall"]["early_pre_window"]

    se = float(np.nanstd(boot_overall, ddof=1))
    lo, hi = np.nanpercentile(boot_overall, [2.5, 97.5])

    ev["se"] = ev["event_time"].map(boot_events.std(ddof=1))
    ev["ci_lo"] = ev["event_time"].map(boot_events.quantile(0.025))
    ev["ci_hi"] = ev["event_time"].map(boot_events.quantile(0.975))
    # Simultaneous band: one critical value for the whole event path.
    supt_crit, _ = uniform_band(boot_events)
    ev["band_lo"] = ev["att"] - supt_crit * ev["se"]
    ev["band_hi"] = ev["att"] + supt_crit * ev["se"]

    # --- the pre-trend test, which is what makes or breaks the design -----
    # The bootstrap distribution is centered on the observed statistic, so
    # comparing |bootstrap| against |observed| returns ~0.5 whatever the data
    # say. The test has to be built on the *recentered* distribution: how often
    # does a draw fall as far from the observed value as zero does.
    pre = ev[ev["event_time"] < 0]
    pre_boot = boot_events[[c for c in boot_events.columns if c < 0]]
    pre_mean = float(pre["att"].mean())
    pre_draws = pre_boot.mean(axis=1).to_numpy(dtype=float)
    pre_draws = pre_draws[~np.isnan(pre_draws)]
    pre_se = float(np.std(pre_draws, ddof=1))
    centered = pre_draws - pre_draws.mean()
    pre_mean_pvalue = float(np.mean(np.abs(centered) >= abs(pre_mean)))
    pre_ci = np.percentile(pre_draws, [2.5, 97.5])
    joint_p = joint_pretrend_pvalue(pre.set_index("event_time")["att"], pre_boot)

    out = ROOT / "analysis" / "output"
    out.mkdir(exist_ok=True)
    gt.to_csv(out / "att_gt.csv", index=False)
    ev.to_csv(out / "event_study.csv", index=False)


    tw = twfe(panel, matched)

    gt_alt = att_gt(panel, matched, BASE_SPECS["early_pre_window"])
    overall_alt = aggregate_overall(gt_alt)
    lo_alt, hi_alt = np.nanpercentile(boot_alt, [2.5, 97.5])

    # Persist the headline numbers rather than only logging them. The dashboard
    # quotes these, and anything reading them from a log -- or worse, having
    # them typed in by hand -- goes stale silently the first time the analysis
    # is re-run. Written here rather than beside the other CSVs above because
    # every value below has to exist first.
    summary = pd.DataFrame([
        {"spec": "cs_did_base_last_pre_year", "att": overall, "ci_lo": lo, "ci_hi": hi, "se": se},
        {"spec": "cs_did_base_early_window", "att": overall_alt, "ci_lo": lo_alt,
         "ci_hi": hi_alt, "se": float(np.nanstd(boot_alt, ddof=1))},
        {"spec": "twfe_naive", "att": tw, "ci_lo": None, "ci_hi": None, "se": None},
        {"spec": "pretrend_mean", "att": pre_mean, "ci_lo": pre_ci[0],
         "ci_hi": pre_ci[1], "se": pre_se},
    ])
    summary["baseline_rate"] = base_rate
    summary["n_boot"] = N_BOOT
    summary["matched_treated_corridors"] = matched.loc[
        matched["is_treated_here"], "corridor_id"].nunique()
    summary.to_csv(out / "did_summary.csv", index=False)

    # --- robustness: does the answer survive other defensible choices? ----
    log.info("")
    log.info("=== ROBUSTNESS (each re-runs the bootstrap; this takes a while) ===")
    rows = robustness_rows("primary", panel, matched)
    rows += robustness_rows("donut_install_year", panel, matched, donut=True)
    near = load_spillover()
    if near is None:
        log.info("  corridor_spillover.parquet missing -- run `make corridors`; skipping")
    else:
        rows += robustness_rows("no_nearby_controls", panel,
                                drop_spillover_controls(matched, near))
    try:
        lag_panel, lag_matched = load(LAGGED_MATCH)
        rows += robustness_rows("lagged_match", lag_panel, lag_matched)
    except duckdb.Error as exc:
        log.info("  %s missing -- run `make dbt`; skipping (%s)", LAGGED_MATCH, exc)
    robust = pd.DataFrame(rows)
    robust.to_csv(out / "robustness.csv", index=False)
    for _, r in robust.iterrows():
        log.info("  %-20s base=%-16s %+6.1f%% [%+6.1f%%, %+6.1f%%]  MDE %.0f%%  treated=%d",
                 r["sample"], r["base"], r["pct"], r["pct_lo"], r["pct_hi"],
                 r["mde_pct"], r["treated_corridors"])

    diagnostics = {
        "pretrend_mean_pvalue": pre_mean_pvalue,
        "pretrend_joint_supt_pvalue": joint_p,
        "event_study_supt_critical_value": supt_crit,
        "pointwise_critical_value": 1.96,
        "mde_power": 0.80, "mde_alpha": 0.05,
        "n_boot": N_BOOT,
    }
    (out / "diagnostics.json").write_text(json.dumps(diagnostics, indent=2) + "\n")

    log.info("")
    log.info("=== EVENT STUDY (injuries per segment-year) ===")
    for _, r in ev.iterrows():
        star = "  <- base" if r["event_time"] == -1 else ""
        log.info("  e=%+d  ATT=%+.4f  [%+.4f, %+.4f]  cohorts=%d%s",
                 int(r["event_time"]), r["att"], r["ci_lo"], r["ci_hi"],
                 int(r["n_cohorts"]), star)
    log.info("")
    log.info("=== HEADLINE ===")
    log.info("  Callaway-Sant'Anna ATT (post-treatment): %+.4f", overall)
    log.info("    bootstrap SE %.4f, 95%% CI [%+.4f, %+.4f]", se, lo, hi)
    log.info("  naive TWFE (biased under staggered adoption): %+.4f", tw)
    log.info("")
    log.info("=== BASE-PERIOD SENSITIVITY ===")
    log.info("  base = last pre-year (e=-1):        ATT %+.4f  [%+.4f, %+.4f]",
             overall, lo, hi)
    log.info("  base = early pre-window (e=-5..-2): ATT %+.4f  [%+.4f, %+.4f]",
             overall_alt, lo_alt, hi_alt)
    log.info("  Baseline sensitivity does not by itself establish causal selection.")
    log.info("")
    log.info("=== PRE-TREND TEST ===")
    log.info("  mean pre-treatment ATT: %+.4f (SE %.4f, 95%% CI [%+.4f, %+.4f])",
             pre_mean, pre_se, pre_ci[0], pre_ci[1])
    log.info("  bootstrap p-value for zero pre-trend: %.3f", pre_mean_pvalue)
    log.info("  joint sup-t p-value, all pre-period estimates zero: %.3f", joint_p)
    log.info("  sup-t critical value for the uniform band: %.2f (pointwise 1.96)", supt_crit)
    # Failing to reject a flat pre-trend is NOT evidence that the pre-trend is
    # flat. With four pre-period estimates on a sparse count outcome this test
    # has very little power, and reporting a non-rejection as "parallel trends
    # holds" is how underpowered designs get published. What the pre-trend
    # must be judged against is the effect it is supposed to identify.
    log.info("  NOTE: this test is underpowered. A non-rejection is not evidence")
    log.info("        of parallel trends; judge the pre-trend against the effect size.")
    # The comparison that actually matters for a causal reading: an estimated
    # effect no larger than the pre-existing trend is not evidence of an effect.
    log.info("  pre-trend as a share of the post-treatment ATT: %.0f%%",
             100 * abs(pre_mean) / abs(overall) if overall else float("nan"))
    if abs(pre_mean) >= 0.5 * abs(overall):
        log.info("  WARNING: the pre-treatment trend is at least half the size of the")
        log.info("           estimated effect. The effect cannot be cleanly separated")
        log.info("           from a trend that was already underway before the lane.")

    # Relative effect, which is what a policy reader needs. Baseline is the
    # treated corridors' own pre-treatment mean.
    log.info("")
    log.info("=== IN RELATIVE TERMS ===")
    log.info("  treated corridors' pre-treatment mean: %.4f injuries/segment-year", base_rate)
    log.info("  ATT as %% of that baseline: %+.1f%% (95%% CI %+.1f%% to %+.1f%%)",
             100 * overall / base_rate, 100 * lo / base_rate, 100 * hi / base_rate)
    log.info("")
    log.info("wrote %s and %s", "att_gt.csv", "event_study.csv")


if __name__ == "__main__":
    main()
