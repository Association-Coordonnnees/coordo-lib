# Copyright COORDONNÉES 2025, 2026
# SPDX-License-Identifier: MPL-2.0

import pandas as pd
import pytest
from shapely import Point, to_wkb

from coordo.datapackage.db_helpers import (
    convert_df_to_geodf,
    duckdb_geometry_crs,
)


class _DuckDBGeometryType:
    id = "geometry"

    def __str__(self) -> str:
        return "GEOMETRY('EPSG:3857')"


def test_duckdb_geometry_crs_reads_srid_from_type():
    assert duckdb_geometry_crs(_DuckDBGeometryType()) == "EPSG:3857"


def test_convert_df_to_geodf_reprojects_source_crs_to_wgs84():
    df = pd.DataFrame(
        {
            "geom": [
                to_wkb(Point(262319.37045462447, 6250119.4746811325)),
            ]
        }
    )

    geodf = convert_df_to_geodf(df, ["geom"], source_crs="EPSG:3857")

    assert geodf.crs.to_epsg() == 4326
    assert geodf.geometry.iloc[0].x == pytest.approx(2.356454998)
    assert geodf.geometry.iloc[0].y == pytest.approx(48.85397053)
