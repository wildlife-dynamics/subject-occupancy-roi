"""Record the regions that mock-IO test runs use, from the MEP-DEV test EarthRanger.

Writes ``dev/mock-io/get-spatial-features-group.example-return.parquet``: the features of
MEP-DEV's "Mara Census Blocks" feature group (13 polygons: the Mara's census blocks, some of
which overlap), as ``get_spatial_features_group`` returns them, keeping only each feature's
id, name and shape. With ``mock_io: true``, ``dev/pytest-cli.sh`` serves this file in place
of the task, so test runs and the thumbnail need no connection.

MEP-DEV (mep-dev.pamdas.org) is a test instance whose data may be published. Only the
regions come from it: the subjects that range over them are made up by
``build_mock_fixtures.py``, which reads this file. Run that script again after this one.

Needs the MEP-DEV connection's environment variables
(``ECOSCOPE_WORKFLOWS__CONNECTIONS__EARTHRANGER__MEP-DEV__...``). From the repo root, after
compiling:

    pixi run --manifest-path ecoscope-workflows-subject-occupancy-roi-workflow/pixi.toml \\
        python dev/fixtures/record_mep_dev_regions.py
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd

CONNECTION = "MEP-DEV"
FEATURE_GROUP = "Mara Census Blocks"
OUT = (
    Path(__file__).resolve().parent.parent
    / "mock-io"
    / "get-spatial-features-group.example-return.parquet"
)
KEEP = ["pk", "name", "short_name", "feature_type", "metadata"]


def _platform_fixture() -> Path:
    """The platform's own fixture for the task, whose columns the recording copies."""
    import ecoscope.platform.tasks.io as io_tasks

    return Path(io_tasks.__file__).parent / "get-spatial-features-group.example-return.parquet"


def main() -> None:
    from ecoscope.platform.connections import EarthRangerConnection
    from ecoscope.platform.tasks.io import get_spatial_features_group

    client = EarthRangerConnection.client_from_named_connection(CONNECTION)
    fetched = get_spatial_features_group(client, FEATURE_GROUP)
    fetched = fetched.sort_values("name").reset_index(drop=True)

    template = gpd.read_parquet(_platform_fixture())
    data = {col: fetched[col] if col in KEEP else None for col in template.columns if col != "geometry"}
    regions = gpd.GeoDataFrame(data, geometry=fetched.geometry.values, crs=fetched.crs)
    regions = regions[list(template.columns)]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    regions.to_parquet(OUT, index=False)
    print(f"Wrote {len(regions)} regions of {FEATURE_GROUP!r} to {OUT} ({OUT.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
