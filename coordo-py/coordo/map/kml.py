# Copyright COORDONNÉES 2025, 2026
# SPDX-License-Identifier: MPL-2.0

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Literal

from pydantic import ConfigDict

from .base import BaseLayerModel
from .datapackage import Popup
from .maplibre_style_spec_v8 import GeoJSONSource, Layer


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _read_kml(path: Path) -> dict[str, Any]:
    root = ET.parse(path).getroot()
    features = []

    for placemark in root.iter():
        if _local_name(placemark.tag) != "Placemark":
            continue

        properties: dict[str, str] = {}
        for extended_data in placemark.iter():
            if _local_name(extended_data.tag) != "ExtendedData":
                continue
            for item in extended_data.iter():
                item_type = _local_name(item.tag)
                if item_type not in {"Data", "SimpleData"}:
                    continue

                name = item.get("name")
                if not name:
                    raise ValueError("KML ExtendedData field is missing its name")
                if name in properties:
                    raise ValueError(
                        f"Duplicate KML ExtendedData field {name!r} in a Placemark"
                    )

                if item_type == "Data":
                    value = next(
                        (
                            child.text
                            for child in item
                            if _local_name(child.tag) == "value"
                        ),
                        None,
                    )
                else:
                    value = item.text
                properties[name] = value or ""

        point = next(
            (
                element
                for element in placemark.iter()
                if _local_name(element.tag) == "Point"
            ),
            None,
        )
        if point is None:
            raise ValueError(
                f"Only KML Point placemarks are supported (in {path})"
            )

        coordinate_text = next(
            (
                element.text
                for element in point
                if _local_name(element.tag) == "coordinates"
            ),
            None,
        )
        if not coordinate_text:
            raise ValueError(f"KML Point has no coordinates (in {path})")

        coordinate_values = coordinate_text.split()
        if len(coordinate_values) != 1:
            raise ValueError(f"KML Point must have one coordinate tuple (in {path})")
        try:
            coordinates = [float(value) for value in coordinate_values[0].split(",")]
        except ValueError as error:
            raise ValueError(f"Invalid KML Point coordinates in {path}") from error
        if len(coordinates) not in (2, 3):
            raise ValueError(f"Invalid KML Point coordinates in {path}")

        features.append(
            {
                "type": "Feature",
                "id": len(features),
                "geometry": {"type": "Point", "coordinates": coordinates},
                "properties": properties,
            }
        )

    return {"type": "FeatureCollection", "features": features}


class KMLLayer(BaseLayerModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["kml"]
    path: str
    layerType: str = "circle"
    popup: Popup | None = None

    def get_data(self, *, base_path: Path | None, filter=None):
        if filter is not None:
            raise NotImplementedError("Filtering KML layers is not supported")

        path = Path(self.path)
        if not path.is_absolute() and base_path is not None:
            path = base_path / path
        return _read_kml(path)

    def to_maplibre(self, base_path: Path | None):
        source: GeoJSONSource = {
            "type": "geojson",
            "data": self.get_data(base_path=base_path),
        }
        layer: Layer = {
            "id": self.id,
            "type": self.layerType,
            "source": self.id,
        }
        if self.popup:
            layer["metadata"] = {"popup": self.popup.model_dump()}
        extra = self.__pydantic_extra__ or {}
        for key in ("paint", "layout", "minzoom", "maxzoom"):
            if key in extra:
                layer[key] = extra[key]
        return {self.id: source}, layer
