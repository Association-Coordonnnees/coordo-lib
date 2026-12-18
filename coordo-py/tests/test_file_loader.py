# Copyright COORDONNÉES 2025, 2026
# SPDX-License-Identifier: MPL-2.0

import pandas as pd
import pytest

from coordo.datapackage.db_helpers import _parse_lat_lon, prepare_geo_columns
from coordo.loaders.excel_file_loader import ExcelFileLoader


@pytest.mark.parametrize("value", ["48.8, 2.3", "48.8 2.3"])
def test_parse_lat_lon_creates_point_in_longitude_latitude_order(value):
    point = _parse_lat_lon(value, "camp_locat")

    assert point.x == pytest.approx(2.3)
    assert point.y == pytest.approx(48.8)


def test_parse_lat_lon_rejects_invalid_coordinate_pairs():
    with pytest.raises(ValueError, match="Expected two coordinates"):
        _parse_lat_lon("48.8", "camp_locat")


def test_parse_lat_lon_rejects_non_string_values():
    with pytest.raises(TypeError, match="Expected a latitude/longitude string"):
        _parse_lat_lon(48.8, "camp_locat")


def test_prepare_geo_columns_parses_coordinate_pairs():
    df = pd.DataFrame({"camp_locat": ["48.8, 2.3", "48.9 2.4"]})

    geodf = prepare_geo_columns(None, df, ["camp_locat"])

    assert geodf.geometry.name == "camp_locat"
    assert list(geodf.geometry.x) == pytest.approx([2.3, 2.4])
    assert list(geodf.geometry.y) == pytest.approx([48.8, 48.9])


def test_excel_loader_uses_selected_coordinate_column(tmp_path):
    xlsx_path = tmp_path / "coordinates.xlsx"
    pd.DataFrame({"camp_locat": ["48.8, 2.3", "48.9 2.4"]}).to_excel(
        xlsx_path, index=False
    )
    loader = ExcelFileLoader(
        tmp_path / "package", xlsx_path, geom=["camp_locat"]
    )

    loader.parse_input()

    resource = loader.resources[0]
    geometry_field = next(
        field for field in resource.schema.fields if field.name == "camp_locat"
    )
    geodf = loader.dataframes[resource.name]
    assert geometry_field.type == "geojson"
    assert geodf.geometry.name == "camp_locat"
    assert list(geodf.geometry.x) == pytest.approx([2.3, 2.4])
    assert list(geodf.geometry.y) == pytest.approx([48.8, 48.9])
