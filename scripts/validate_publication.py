"""Verify that displayed estimates and timing agree with estimator outputs."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from nycbike.equity_summary import timing_records

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    data = json.loads((ROOT / 'docs/dashboard/data.json').read_text())
    did = pd.read_csv(ROOT / 'analysis/output/did_summary.csv').set_index('spec')
    cm = pd.read_csv(ROOT / 'analysis/output/count_models.csv').set_index('spec')
    for i, spec in enumerate(['cs_did_base_last_pre_year', 'cs_did_base_early_window']):
        r = did.loc[spec]
        expected = [round(100 * r[c] / r.baseline_rate, 1) for c in ['att', 'ci_lo', 'ci_hi']]
        assert expected == [data['estimates'][i][c] for c in ['pct', 'lo', 'hi']]
    r = cm.loc['4_poisson_fe_matched']
    expected = [round(100 * (np.exp(x) - 1), 1) for x in
                [r.coef, r.coef - 1.96 * r.se, r.coef + 1.96 * r.se]]
    assert expected == [data['estimates'][2][c] for c in ['pct', 'lo', 'hi']]
    equity = pd.read_csv(ROOT / 'analysis/output/equity_corridors.csv')
    # The equity file and the corridor extract must describe the same corridors.
    # Corridor ids are labels within a street; outputs built from two different
    # corridor builds share ids while meaning different stretches of road.
    extract = pd.read_csv(ROOT / 'data/tableau/corridors.csv')
    both = equity.merge(extract, on='corridor_id', suffixes=('_equity', '_extract'))
    assert len(both) == len(equity), 'equity corridors missing from the corridor extract'
    assert (both.n_segments_equity == both.n_segments_extract).all(), 'corridor sizes disagree'
    assert (both.cyclist_injured == both.injuries).all(), 'corridor injury totals disagree'
    assert data['timing'] == timing_records(equity)
    html = (ROOT / 'docs/dashboard/dashboard.html').read_text()
    assert json.dumps(data, separators=(',', ':')) in html
    for file in ['README.md', 'docs/brief/brief.md', 'docs/brief/brief_web.html', 'docs/index.html']:
        text = (ROOT / file).read_text()
        for estimate in data['estimates']:
            assert f"{estimate['pct']:+.1f}%" in text, (file, estimate)
        assert '55%' not in text and 'one part in a quadrillion' not in text
    # Claims the October 2026 correction withdrew. They outlived it in text typed by
    # hand in the dashboard template and the Tableau notes, which no build step rewrites.
    for file in ['docs/dashboard/template.html', 'docs/dashboard/dashboard.html', 'docs/tableau.md']:
        text = ' '.join((ROOT / file).read_text().split())
        for claim in ['transitory injury spike', 'disagree in sign', 'three different answers']:
            assert claim not in text, (file, claim)
    # The caveats tab and the data dictionary quote the same quality counts.
    dictionary = (ROOT / 'docs/data_dictionary.md').read_text()
    q = data['quality']
    for cell in [f"{q['unusable']:,} of {q['crashes']:,} ({q['unusable_pct']:.1f}%)",
                 f"{q['contested']:,} of {q['matched']:,} matched ({q['contested_pct']:.1f}%)",
                 f"date the removal | {q['undated_segments']:,} |"]:
        assert cell in dictionary, cell
    robust = pd.read_csv(ROOT / 'analysis/output/robustness.csv')
    primary = robust[robust['sample'].eq('primary')].set_index('base')
    # The robustness table restates the headline rows; they must be the same numbers.
    for base, spec in [('last_pre_year', 'cs_did_base_last_pre_year'),
                       ('early_pre_window', 'cs_did_base_early_window')]:
        assert np.allclose(primary.loc[base, ['att', 'ci_lo', 'ci_hi']].astype(float),
                           did.loc[spec, ['att', 'ci_lo', 'ci_hi']].astype(float)), base
    for file in ['README.md', 'docs/current_results.md', 'docs/brief/brief.md']:
        text = (ROOT / file).read_text()
        for r in robust.itertuples():
            cell = f"| {r.pct:+.1f}% | {r.pct_lo:+.1f}% to {r.pct_hi:+.1f}% | ±{r.mde_pct:.1f}% |"
            assert cell in text, (file, r.sample, r.base)
    print('Publication estimates, robustness rows, baseline, timing groups and inlined data agree')


if __name__ == '__main__':
    main()
