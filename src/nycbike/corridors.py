"""Aggregate street segments into corridors.

Three separate problems all point at the same fix.

**Power.** 92.5% of segment-years carry zero cyclist injuries. Matching on
injury history at segment level is mostly matching zeros to zeros, and a
negative binomial fit on a 92.5%-zero outcome has very little to work with.

**The policy unit is wrong.** DOT does not install a protected lane on one
block. It installs on a corridor -- 1st Avenue from Houston to 34th. Estimating
a per-block effect answers a question nobody asked and that no agency can act on.

**Intersection assignment.** 92% of matched crashes sit within a foot of two
or more centerlines. For 13.4% of matched crashes the tie survives the street
name check and the tied segments disagree about treatment. Most other
ambiguity is *within* a corridor: adjacent blocks of the same street with
the same lane. Aggregating makes it disappear rather than requiring it to be
adjudicated.

**Definition.** A corridor is a maximal run of segments that are contiguous,
on the same street, in the same borough, and share the same treatment history.
The treatment split is deliberate: where 1st Avenue got a lane on blocks 1-20
in 2019 and blocks 21-30 never did, those are two corridors, not one, because
they are two different interventions.

Contiguity is computed as connected components over an endpoint-adjacency
graph. Two segments are adjacent when an endpoint of one lies within
ENDPOINT_TOLERANCE_FT of an endpoint of the other -- LION centerlines are meant
to share endpoints exactly, but coordinate rounding leaves sub-foot gaps.

Usage:
    python -m nycbike.corridors
"""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely import wkt

from . import config
from .logging_setup import setup

# LION centerlines nominally share endpoints exactly; coordinate rounding
# leaves gaps well under a foot. 10 ft is loose enough to close those without
# bridging genuinely separate stretches of a street.
ENDPOINT_TOLERANCE_FT = 10.0

# A comparison corridor this close to a lane installed during the study window
# is not an untouched comparison: riders reroute onto the new lane and drivers
# reroute off it. Manhattan avenues are roughly 750 to 920 ft apart, so 1,000 ft
# reaches the next parallel avenue and the cross streets feeding the lane.
SPILLOVER_BUFFER_FT = 1000.0


def _endpoints(geom):
    """First and last coordinate of a (multi)linestring."""
    if geom is None or geom.is_empty:
        return None
    if geom.geom_type == "MultiLineString":
        parts = list(geom.geoms)
        coords = list(parts[0].coords) + list(parts[-1].coords)
    else:
        coords = list(geom.coords)
    return coords[0], coords[-1]


def components_within_tolerance(geoms: gpd.GeoSeries, tolerance: float = ENDPOINT_TOLERANCE_FT,
                                unit_ids=None):
    """Label connected components over an endpoint-adjacency graph.

    Two geometries are adjacent when an endpoint of one lies within `tolerance`
    of an endpoint of the other; components are the transitive closure of that.
    Split out from build_corridors so the graph logic can be tested on
    hand-built geometry without a database.

    Returns an integer label per input geometry, in input order. When unit IDs
    are supplied, components are numbered by their smallest stable unit ID.
    """
    n = len(geoms)
    if n == 0:
        return np.empty(0, dtype=int)
    if n == 1:
        return np.zeros(1, dtype=int)

    ends = geoms.map(_endpoints)
    pts = np.array([p for e in ends for p in (e if e else ((np.nan, np.nan),) * 2)])
    owner = np.repeat(np.arange(n), 2)

    tree = gpd.GeoSeries(gpd.points_from_xy(pts[:, 0], pts[:, 1]), crs=geoms.crs)
    near = tree.sindex.query(tree.buffer(tolerance), predicate="intersects")
    a, b = owner[near[0]], owner[near[1]]
    keep = a != b
    adj = coo_matrix((np.ones(keep.sum()), (a[keep], b[keep])), shape=(n, n))
    _, labels = connected_components(adj, directed=False)
    if unit_ids is not None:
        # Graph component numbers otherwise depend on the database row order.
        units = np.asarray(unit_ids)
        minimum = {label: min(units[labels == label]) for label in np.unique(labels)}
        rank = {label: i for i, label in enumerate(sorted(minimum, key=minimum.get))}
        labels = np.array([rank[label] for label in labels])
    return labels


def spillover_flags(gdf: gpd.GeoDataFrame, buffer_ft: float = SPILLOVER_BUFFER_FT) -> pd.DataFrame:
    """Flag corridors within `buffer_ft` of a different corridor's new lane.

    `gdf` has one row per segment with `corridor_id`, `treatment_cohort` and a
    projected geometry in feet. A corridor is flagged when any of its segments
    lies within the buffer of a segment belonging to another corridor that
    first received a protected lane during the study window. A corridor is
    never flagged by its own segments. Returns one row per corridor.
    """
    ids = sorted(gdf["corridor_id"].unique())
    new_lanes = gdf[gdf["treatment_cohort"] == "switcher"]
    near: set = set()
    if len(new_lanes) and len(gdf):
        hits = new_lanes.sindex.query(gdf.geometry.buffer(buffer_ft), predicate="intersects")
        a = gdf["corridor_id"].to_numpy()[hits[0]]
        b = new_lanes["corridor_id"].to_numpy()[hits[1]]
        near = set(a[a != b])
    return pd.DataFrame({"corridor_id": ids, "near_protected": [c in near for c in ids]})


def build_corridors() -> gpd.GeoDataFrame:
    log = setup("corridors")

    routes = pd.read_parquet(config.DATA_RAW / "bike_routes.parquet")
    routes = routes[routes["geometry_wkt"].notna()].copy()

    # One geometry and one treatment history per segmentid.
    #
    # This step sits *inside* the dbt DAG rather than before or after it, and
    # the dependency is genuinely circular at the project level: this module
    # reads int_segment_treatment, while dbt's fct_corridor_year_panel reads
    # the parquet this module writes. dbt cannot express a Python step in its
    # graph, so the Makefile sequences it -- `make dbt-stage` builds staging
    # and the treatment history, then `make corridors`, then `make dbt` builds
    # the rest. Deriving treatment history here instead would duplicate the
    # dbt model and the two would drift.
    import duckdb

    if not config.DUCKDB_PATH.exists():
        raise SystemExit(
            f"{config.DUCKDB_PATH.name} does not exist.\n"
            "nycbike.corridors reads int_segment_treatment, so the staging and "
            "intermediate models must be built first:\n"
            "    make dbt-stage && make corridors && make dbt\n"
            "or simply: make all"
        )

    con = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    treat = con.execute("""
        select segmentid, any_value(street) as street, any_value(boro_code) as boro_code,
               any_value(treatment_cohort) as treatment_cohort,
               any_value(first_protected_year) as first_protected_year,
               bool_and(is_offstreet_path) as is_offstreet_path,
               string_agg(is_treated::int::varchar, '' order by panel_year) as treatment_history
        from main.int_segment_treatment group by segmentid
    """).df()
    con.close()

    geom = (
        routes.sort_values("instdate")
        .drop_duplicates("segmentid", keep="last")[["segmentid", "geometry_wkt"]]
    )
    df = treat.merge(geom, on="segmentid", how="inner")
    df = df[~df["is_offstreet_path"]].copy()
    log.info("on-street segments to group: %s", f"{len(df):,}")

    gdf = gpd.GeoDataFrame(
        df, geometry=df["geometry_wkt"].map(wkt.loads), crs=config.CRS_WGS84
    ).to_crs(config.CRS_NYC)

    # Treatment history is part of the grouping key: two stretches of the same
    # street treated in different years are different interventions.
    gdf["group_key"] = (
        gdf["street"].fillna("(unnamed)")
        + "|" + gdf["boro_code"].fillna("?")
        + "|" + gdf["first_protected_year"].fillna(-1).astype(int).astype(str)
        + "|" + gdf["treatment_history"]
    )

    corridor_ids = np.empty(len(gdf), dtype=object)
    n_groups = 0
    for key, idx in gdf.groupby("group_key").groups.items():
        sub = gdf.loc[idx]
        n = len(sub)
        if n == 1:
            corridor_ids[gdf.index.get_indexer(idx)] = [f"{key}|0"]
            n_groups += 1
            continue

        labels = components_within_tolerance(sub.geometry, unit_ids=sub["segmentid"])
        corridor_ids[gdf.index.get_indexer(idx)] = [f"{key}|{lb}" for lb in labels]
        n_groups += 1

    gdf["corridor_id"] = corridor_ids
    log.info("street x borough x treatment groups: %s", f"{n_groups:,}")
    log.info("corridors formed: %s", f"{gdf['corridor_id'].nunique():,}")

    sizes = gdf.groupby("corridor_id").size()
    log.info("segments per corridor: median %.0f, mean %.1f, max %d",
             sizes.median(), sizes.mean(), sizes.max())
    log.info("single-segment corridors: %s (%.1f%%)",
             f"{int((sizes == 1).sum()):,}", 100 * (sizes == 1).mean())

    out = gdf[["segmentid", "corridor_id", "street", "boro_code",
               "treatment_cohort", "first_protected_year"]].copy()
    path = config.DATA_INTERIM / "segment_corridors.parquet"
    out.to_parquet(path, index=False)
    log.info("wrote %s", path.name)

    flags = spillover_flags(gdf)
    flags.to_parquet(config.DATA_INTERIM / "corridor_spillover.parquet", index=False)
    log.info("corridors within %.0f ft of another corridor's new lane: %s of %s",
             SPILLOVER_BUFFER_FT, f"{int(flags['near_protected'].sum()):,}", f"{len(flags):,}")
    return gdf


if __name__ == "__main__":
    build_corridors()
