"""Counts and dates quoted in the publications, read from the pull receipts.

NYC revises its open data, so a count typed into a document is wrong the first
time a record is withdrawn upstream. Everything that names a source quantity
reads it from here instead.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path


def _receipt(raw: Path, name: str) -> dict:
    return json.loads((raw / f"{name}.receipt.json").read_text())


def pull_date(started_utc: str) -> str:
    """'2026-10-01T14:03:11+00:00' -> 'October 1, 2026'."""
    d = datetime.fromisoformat(started_utc.replace("Z", "+00:00"))
    return f"{d:%B} {d.day}, {d.year}"


def source_facts(raw: Path) -> dict[str, str]:
    crashes = _receipt(raw, "crashes_cyclist")
    routes = _receipt(raw, "bike_routes")
    counts = _receipt(raw, "bike_counts_daily")
    counters = _receipt(raw, "bike_counters")
    totals = counts.get("control_totals") or {}
    return {
        "pull_date": pull_date(crashes["started_utc"]),
        "crashes": f"{crashes['rows_landed']:,}",
        "routes": f"{routes['rows_landed']:,}",
        "counter_sites": f"{counters['rows_landed']:,}",
        "readings": f"{totals['intervals']:,}",
        "passages": f"{totals['daily_counts']:,}",
    }


def crash_quality(raw: Path, interim: Path) -> dict[str, float]:
    """Geocoding and tie-break losses, computed from this run's crashes and QA counts.

    The data dictionary and the dashboard both quote these.
    """
    import pandas as pd

    from .spatial_join import NYC_BBOX

    qa = pd.read_parquet(interim / "spatial_join_qa.parquet").iloc[0]
    total, usable = int(qa["crashes_total"]), int(qa["geocoded_usable"])
    matched, contested = int(qa["crashes_matched"]), int(qa["contested_treatment"])
    df = pd.read_parquet(raw / "crashes_cyclist.parquet",
                         columns=["crash_date", "latitude", "longitude"])
    lat = pd.to_numeric(df["latitude"], errors="coerce")
    lon = pd.to_numeric(df["longitude"], errors="coerce")
    ok = lat.between(*NYC_BBOX["lat"]) & lon.between(*NYC_BBOX["lon"])
    rate = 100 * ok.groupby(pd.to_datetime(df["crash_date"]).dt.year).mean()
    return {
        "crashes": total,
        "unusable": total - usable,
        "unusable_pct": round(100 * (total - usable) / total, 1),
        "geocoded_min_pct": round(float(rate.min()), 1),
        "geocoded_min_year": int(rate.idxmin()),
        "geocoded_max_pct": round(float(rate.max()), 1),
        "geocoded_max_year": int(rate.idxmax()),
        "matched": matched,
        "contested": contested,
        "contested_pct": round(100 * contested / matched, 1),
    }


def sources_table(facts: dict[str, str]) -> str:
    return "\n".join([
        f"Live pulls on {facts['pull_date']} (UTC) reconciled:",
        "",
        "| Source | Study window quantity | Role |",
        "|---|---:|---|",
        f"| NYPD Motor Vehicle Collisions | {facts['crashes']} cyclist injury or fatality crashes | Outcomes |",
        f"| NYC DOT Bike Routes | {facts['routes']} route records | Geometry and treatment |",
        f"| NYC DOT Bicycle Counts | {facts['readings']} readings; {facts['passages']} passages | Descriptive counter index |",
        f"| NYC DOT Bicycle Counters | {facts['counter_sites']} site records | Counter geography |",
        "| Census ACS 2018 through 2022 and TIGER | 2,327 NYC tract records | Neighborhood descriptions |",
    ])


def replace_block(text: str, name: str, body: str) -> str:
    """Swap the text between <!-- NAME_START --> and <!-- NAME_END -->."""
    start, end = f"<!-- {name}_START -->", f"<!-- {name}_END -->"
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    return before + start + "\n" + body.rstrip("\n") + "\n" + end + after
