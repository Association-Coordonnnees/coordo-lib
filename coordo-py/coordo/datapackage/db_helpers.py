# Copyright COORDONNÉES 2025, 2026
# SPDX-License-Identifier: MPL-2.0

import re
from pathlib import Path

import geopandas as gpd
import pandas as pd
from duckdb.sqltypes import DuckDBPyType
from pandas.api.types import (
    is_datetime64_dtype,
    is_float_dtype,
    is_integer_dtype,
    is_string_dtype,
)
from shapely import from_wkb
from shapely.geometry import Point


def prepare_path(path: Path):
    from_ = str(path)
    if path.suffix in (".geojson", ".zip"):
        if path.suffix == ".zip":
            from_ = "/vsizip/" + from_
        from_ = f"ST_Read('{from_}')"
    else:
        from_ = f'"{from_}"'
    return from_


def duckdb_type_to_dp_type(type: DuckDBPyType) -> dict:
    match type.id:
        case "bigint" | "integer":
            return {"type": "integer"}
        case "geometry":
            return {"type": "geojson"}
        case "double":
            return {"type": "number"}
        case "date":
            return {"type": "date"}
        case "list":
            return {"type": "list", "itemType": type.children[0]}
        case _:
            return {"type": "string"}


def duckdb_geometry_crs(type: DuckDBPyType) -> str | None:
    if type.id != "geometry":
        return None

    match = re.fullmatch(r"geometry\('([^']+)'\)", str(type), re.IGNORECASE)
    return match.group(1) if match else None


def pandas_type_to_dp_type(type: str) -> dict:
    """
    Convert a pandas type to a Data Package type.
    Note that pandas parses list columns as object,
    and that pandas (unlike Geopandas) does not have a built-in dtype of geometry data.
    """
    if is_integer_dtype(type):
        return {"type": "integer"}
    elif is_float_dtype(type):
        return {"type": "number"}
    elif is_string_dtype(type):
        return {"type": "string"}
    elif is_datetime64_dtype(type):
        return {"type": "date"}
    else:
        return {"type": "string"}


def clean_str(s: str) -> str:
    return re.sub(r"[^a-z0-9._-]", "", s.strip().lower())


def find_geo_cols(resource, df): 
    """
    find geometry data in dataframe columns
    returns an empty array if no geo_cols have been found
    """
    geo_cols = [
        f.name
        for f in resource.schema.fields
        if f.type == "geojson"
        and f.name in df.columns
        and df[f.name].notna().any()
    ]

    return geo_cols


def _parse_lat_lon(value: object, column: str) -> Point | None:
    if pd.isna(value):
        return None
    if not isinstance(value, str):
        raise TypeError(
            f"Expected a latitude/longitude string in geometry column {column!r}, "
            f"got {value!r}"
        )

    coordinates = re.split(r"[\s,]+", value.strip())
    if len(coordinates) != 2:
        raise ValueError(
            f"Expected two coordinates in geometry column {column!r}, got {value!r}"
        )

    try:
        latitude, longitude = (float(coordinate) for coordinate in coordinates)
    except ValueError as error:
        raise ValueError(
            f"Invalid latitude/longitude in geometry column {column!r}: {value!r}"
        ) from error

    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError(
            f"Coordinates out of range in geometry column {column!r}: {value!r}"
        )

    return Point(longitude, latitude)


def convert_df_to_geodf(df, geo_cols, source_crs: str | None = None):
    """
    Convert a Dataframe into GeoDataframe
    GeoPandas only supports one active geometry column in a GeoDataFrame.
    Convert any additional geo columns into WKB strings so parquet export can succeed.
    """
    for col in geo_cols[1:]:
        print(f"Converting {col} to WKB for parquet export")
        print(df[col].head(10))
        df[col] = df[col].apply(
            lambda geom: (
                geom.wkb
                if hasattr(geom, "wkb")
                else bytes(geom)
                if isinstance(geom, (bytes, bytearray, memoryview))
                else None
                if geom is None
                else geom
            )
        )

    active_geometry = geo_cols[0]
    print("BEFORE TRANSFORMATION")
    print(df[active_geometry].head(10))
    df[active_geometry] = df[active_geometry].apply(
        lambda geom: (
            from_wkb(bytes(geom))
            if isinstance(geom, (bytes, bytearray, memoryview))
            else geom
        )
    )
    print("AFTER TRANSFORMATION")
    print(df[active_geometry].head(10))

    geodf = gpd.GeoDataFrame(
        df,
        geometry=active_geometry,
        crs=source_crs if source_crs is not None else "EPSG:4326",
    )
    return geodf.to_crs("EPSG:4326")


def prepare_geo_columns(
    resource,
    df,
    geom: str | None = None,
    source_crs_by_column: dict[str, str | None] | None = None,
):
    """
    Select geometry columns, parse explicit coordinate-pair columns, and convert the dataframe.
    """
    if geom is None:
        geo_cols = find_geo_cols(resource, df)
        if not geo_cols:
            return df
    else:
        if geom not in df.columns:
            raise ValueError(
                f"Geometry column not found: {geom}"
            )

        non_null_values = df[geom].dropna()
        if non_null_values.empty or isinstance(non_null_values.iloc[0], str):
            df[geom] = df[geom].map(
                lambda value, column=geom: _parse_lat_lon(value, column)
            )

        geo_cols = [geom]

    source_crs = (source_crs_by_column or {}).get(geo_cols[0])
    return convert_df_to_geodf(df, geo_cols, source_crs=source_crs)