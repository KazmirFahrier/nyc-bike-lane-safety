"""Published source counts come from the pull receipts, not from typed text."""

from __future__ import annotations

import json

import pytest

from nycbike.source_facts import pull_date, replace_block, source_facts, sources_table


def _write(raw, name, **fields):
    (raw / f"{name}.receipt.json").write_text(json.dumps(fields))


@pytest.fixture
def raw(tmp_path):
    _write(tmp_path, "crashes_cyclist", rows_landed=57346, started_utc="2026-11-28T00:27:59+00:00")
    _write(tmp_path, "bike_routes", rows_landed=29695, started_utc="2026-11-28T00:28:18+00:00")
    _write(tmp_path, "bike_counters", rows_landed=41, started_utc="2026-11-28T00:28:22+00:00")
    _write(tmp_path, "bike_counts_daily", rows_landed=65162, started_utc="2026-11-28T00:28:23+00:00",
           control_totals={"daily_counts": 159183214, "intervals": 6208848})
    return tmp_path


def test_facts_are_read_from_receipts(raw):
    facts = source_facts(raw)
    assert facts == {"pull_date": "November 28, 2026", "crashes": "57,346", "routes": "29,695",
                     "counter_sites": "41", "readings": "6,208,848", "passages": "159,183,214"}


def test_pull_date_has_no_leading_zero_and_accepts_z():
    assert pull_date("2026-10-01T14:03:11Z") == "October 1, 2026"


def test_sources_table_quotes_the_receipt_counts(raw):
    table = sources_table(source_facts(raw))
    assert "Live pulls on November 28, 2026 (UTC) reconciled:" in table
    assert "| NYPD Motor Vehicle Collisions | 57,346 cyclist injury or fatality crashes |" in table


def test_replace_block_swaps_only_the_marked_region():
    text = "a\n<!-- DATA_START -->\nold\n<!-- DATA_END -->\nz\n"
    assert replace_block(text, "DATA", "new") == "a\n<!-- DATA_START -->\nnew\n<!-- DATA_END -->\nz\n"
    with pytest.raises(ValueError):
        replace_block("no markers", "DATA", "new")
