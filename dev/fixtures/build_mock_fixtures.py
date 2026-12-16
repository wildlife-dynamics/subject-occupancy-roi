"""Build the synthetic subjects that mock-IO test runs use.

With ``mock_io: true``, ``dev/pytest-cli.sh`` serves two parquet files from ``dev/mock-io/``
in place of ``get_subjectgroup_observations`` and ``get_spatial_features_group``, so a run
never calls EarthRanger:

- **Regions** (``get-spatial-features-group...``): MEP-DEV's "Mara Census Blocks" feature
  group, recorded by ``record_mep_dev_regions.py``. Real shapes from a test instance.
- **Subjects** (``get-subjectgroup-observations...``): written here, and entirely made up
  (seeded, so a rebuild writes the same data). Five collars with a fix every hour from 1 to
  29 March 2026 UTC. Each wanders around its own centre, which is placed from the recorded
  blocks, so its home range is a patch a few kilometres across:

  - Alpha stays inside the Mara Triangle block.
  - Bravo straddles the boundary between the Mara North and National Reserve blocks.
  - Charlie straddles the boundary between the National Reserve and Keekorok blocks.
  - Delta stays inside the Pardamat Ol Kinyei Naboisho block.
  - Echo ranges just outside every block, so it is drawn on the map but has no row in the
    occupancy table.

  The larger census blocks (Mara 2006, 2014, 2017, 2021) overlap the others, so the first
  four subjects each appear in several regions.

The thumbnail (``resources/thumbnail.png``) is the map of the ``mock`` test case. The test
cases in ``test-cases.yaml`` cover these dates; change both together.

From the repo root, after compiling:

    pixi run --manifest-path ecoscope-workflows-subject-occupancy-roi-workflow/pixi.toml \\
        python dev/fixtures/build_mock_fixtures.py
"""

from __future__ import annotations

import uuid
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point
from shapely.ops import nearest_points

MOCK_IO = Path(__file__).resolve().parent.parent / "mock-io"
REGIONS = MOCK_IO / "get-spatial-features-group.example-return.parquet"
OBSERVATIONS = MOCK_IO / "get-subjectgroup-observations.example-return.parquet"

SEED = 20261216
NAMESPACE = uuid.UUID("3b0e6c1a-52f4-4b7e-9d2a-7c1f5e8a9b64")
START, END = "2026-03-01 00:00", "2026-03-29 00:00"
BLOCK = "Mara 2005 2007 2010 "  # the blocks the subjects are placed from share this prefix

# name: (spread in metres, sex, hex colour). The spread is the typical distance from the centre.
SUBJECTS = {
    "Alpha": (2_600.0, "female", "#1f77b4"),
    "Bravo": (3_000.0, "male", "#ff7f0e"),
    "Charlie": (2_400.0, "female", "#2ca02c"),
    "Delta": (3_400.0, "male", "#d62728"),
    "Echo": (2_200.0, "female", "#9467bd"),
}
# How far Echo's centre is from the nearest block: enough for its whole home range to miss them.
ECHO_CLEARANCE = 11_000.0
# How strongly a subject is pulled back to its centre each hour (0 = free walk, 1 = no memory).
PULL = 0.06


def _centres(regions: gpd.GeoDataFrame) -> dict[str, Point]:
    """Where each subject lives, in the regions' UTM zone, worked out from the blocks."""
    blocks = regions.set_index("name").geometry

    def inside(name: str) -> Point:
        return blocks[BLOCK + name].centroid

    def between(a: str, b: str) -> Point:
        shared = blocks[BLOCK + a].buffer(200).intersection(blocks[BLOCK + b].buffer(200))
        if shared.is_empty:
            raise ValueError(f"The {a} and {b} blocks no longer touch; pick another pair.")
        return shared.centroid

    # Echo: the spot nearest the middle of the named blocks that is ECHO_CLEARANCE metres
    # from every block, the larger census blocks included.
    middle = blocks[blocks.index.str.startswith(BLOCK)].union_all().centroid
    echo = nearest_points(blocks.union_all().buffer(ECHO_CLEARANCE).exterior, middle)[0]
    centres = {
        "Alpha": inside("Mara Triangle"),
        "Bravo": between("Mara North", "National Reserve"),
        "Charlie": between("National Reserve", "Keekorok"),
        "Delta": inside("Pardamat Ol Kinyei Naboisho"),
        "Echo": echo,
    }
    for name in ("Alpha", "Delta"):
        if not blocks.contains(centres[name]).any():
            raise ValueError(f"{name}'s centre is outside every block; place it by hand.")
    return centres


def _track(name: str, centre: Point, crs, rng: np.random.Generator) -> gpd.GeoDataFrame:
    spread, sex, hex_colour = SUBJECTS[name]
    fixtime = pd.date_range(START, END, freq="1h", tz="UTC", inclusive="left")

    # A walk that is pulled back towards its centre, so the fixes fill a patch a few times
    # `spread` across instead of drifting away.
    step = spread * np.sqrt(2 * PULL - PULL**2)
    east, north = np.empty(len(fixtime)), np.empty(len(fixtime))
    x, y = rng.normal(0, spread, 2)
    for k in range(len(fixtime)):
        east[k], north[k] = x, y
        x += -PULL * x + rng.normal(0, step)
        y += -PULL * y + rng.normal(0, step)
    points = gpd.GeoSeries(gpd.points_from_xy(centre.x + east, centre.y + north), crs=crs).to_crs(4326)

    subject_id = str(uuid.uuid5(NAMESPACE, name))
    ids = [str(uuid.uuid5(NAMESPACE, f"{name}-{t.isoformat()}")) for t in fixtime]
    return gpd.GeoDataFrame(
        {
            "id": ids,
            "extra__id": ids,
            "extra__created_at": fixtime + pd.Timedelta(minutes=2),
            "extra__recorded_at": fixtime,
            "extra__source": str(uuid.uuid5(NAMESPACE, f"{name}-source")),
            "extra__exclusion_flags": 0,
            "extra__subject_id": subject_id,
            "extra__subject__id": subject_id,
            "extra__subject__name": name,
            "extra__subject__subject_type": "wildlife",
            "extra__subject__subject_subtype": "elephant",
            "extra__subject__sex": sex,
            "extra__subject__hex": hex_colour,
            "groupby_col": subject_id,
            "fixtime": fixtime,
            "junk_status": False,
        },
        geometry=gpd.points_from_xy(points.x.round(6), points.y.round(6)),
        crs=4326,
    ).set_index("id")


def main() -> None:
    if not REGIONS.exists():
        raise SystemExit(f"{REGIONS} is missing: record it with dev/fixtures/record_mep_dev_regions.py")
    regions = gpd.read_parquet(REGIONS)
    regions = regions.to_crs(regions.estimate_utm_crs())
    centres = _centres(regions)

    rng = np.random.default_rng(SEED)
    observations = pd.concat([_track(name, centres[name], regions.crs, rng) for name in SUBJECTS])
    observations.to_parquet(OBSERVATIONS)

    counts = observations.groupby("extra__subject__name").size().to_dict()
    print(
        f"Wrote {len(observations)} fixes for {counts} to {OBSERVATIONS} "
        f"({OBSERVATIONS.stat().st_size / 1e3:.0f} kB)"
    )


if __name__ == "__main__":
    main()
