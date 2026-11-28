"""The published robustness wording must follow the numbers, whatever they are."""

from __future__ import annotations

import pandas as pd

from nycbike.robustness_report import robustness_markdown, robustness_sentences

DIAG = {"pretrend_joint_supt_pvalue": 0.2, "pretrend_mean_pvalue": 0.1,
        "event_study_supt_critical_value": 2.71}


def _row(sample, base, pct, lo, hi, mde=40.0, treated=100, controls=1500):
    return {"sample": sample, "base": base, "pct": pct, "pct_lo": lo, "pct_hi": hi,
            "mde_pct": mde, "treated_corridors": treated, "control_corridors": controls}


def _frame(checks):
    return pd.DataFrame([
        _row("primary", "last_pre_year", -30.0, -80.0, 7.0, mde=61.2),
        _row("primary", "early_pre_window", -4.0, -30.0, 21.0, mde=36.4),
        *checks])


def test_counts_intervals_that_include_zero_and_reports_signs():
    text = robustness_sentences(_frame([
        _row("donut_install_year", "last_pre_year", -20.0, -50.0, 10.0),
        _row("lagged_match", "last_pre_year", 12.0, 2.0, 22.0),
        _row("lagged_match", "early_pre_window", 5.0, -9.0, 19.0),
    ]), DIAG)
    assert "2 of the 3 alternative estimates have intervals that include zero." in text
    assert "1 point estimates are negative and 2 are positive." in text


def test_unanimous_results_are_stated_without_a_fraction():
    all_null = robustness_sentences(_frame([
        _row("donut_install_year", "last_pre_year", -20.0, -50.0, 10.0),
        _row("no_nearby_controls", "last_pre_year", -5.0, -40.0, 30.0)]), DIAG)
    assert "All 2 alternative estimates have intervals that include zero." in all_null
    assert "Every point estimate is negative." in all_null
    none_null = robustness_sentences(_frame([
        _row("donut_install_year", "last_pre_year", 20.0, 5.0, 40.0)]), DIAG)
    assert "None of the 1 alternative estimates has an interval that includes zero." in none_null


def test_power_sentence_quotes_the_primary_design_and_one_decimal():
    text = robustness_sentences(_frame([
        _row("donut_install_year", "last_pre_year", -20.0, -50.0, 10.0)]), DIAG)
    assert "about 61.2% of the baseline injury rate" in text and "or 36.4% against" in text


def test_joint_pretrend_verdict_follows_the_p_value():
    frame = _frame([_row("donut_install_year", "last_pre_year", -20.0, -50.0, 10.0)])
    assert "does not reject" in robustness_sentences(frame, DIAG)
    rejected = robustness_sentences(frame, DIAG | {"pretrend_joint_supt_pvalue": 0.012})
    assert "p = 0.012" in rejected and "the joint test rejects" in rejected


def test_table_has_one_row_per_estimate_in_a_fixed_order():
    md = robustness_markdown(_frame([
        _row("lagged_match", "last_pre_year", 12.0, 2.0, 22.0, treated=350),
        _row("donut_install_year", "last_pre_year", -20.0, -50.0, 10.0)]), DIAG)
    lines = [ln for ln in md.splitlines() if ln.startswith("| ") and "Check" not in ln]
    assert [ln.split(" | ")[0] for ln in lines] == [
        "| Primary matched design", "| Primary matched design",
        "| Installation year left out", "| Matched on injuries five to three years before"]
    assert "| +12.0% | +2.0% to +22.0% | ±40.0% | 350 | 1,500 |" in md
