import json

import pytest
from coordo.map import Map


def test_kml_layer_adds_feature_collection_to_maplibre_style(tmp_path):
    kml_path = tmp_path / "cameras.kml"
    kml_path.write_text(
        """\
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Placemark>
      <ExtendedData>
        <Data name="LOCALISATI"><value>Place A</value></Data>
        <SchemaData>
          <SimpleData name="NUMÉRO">123</SimpleData>
        </SchemaData>
      </ExtendedData>
      <Point><coordinates>2.285098,48.837464,0</coordinates></Point>
    </Placemark>
  </Document>
</kml>
""",
        encoding="utf-8",
    )
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "layers": [
                    {
                        "id": "cameras",
                        "type": "geodata",
                        "path": kml_path.name,
                        "popup": {"trigger": "click"},
                        "paint": {"circle-color": "#ff0000"},
                    }
                ],
                "controls": [],
            }
        ),
        encoding="utf-8",
    )

    style = Map.from_file(config_path).get_maplibre_style()

    source = style["sources"]["cameras"]
    assert source["type"] == "geojson"
    assert source["data"]["features"] == [
        {
            "type": "Feature",
            "id": 0,
            "geometry": {
                "type": "Point",
                "coordinates": [2.285098, 48.837464, 0.0],
            },
            "properties": {"LOCALISATI": "Place A", "NUMÉRO": "123"},
        }
    ]
    assert style["layers"][0]["paint"] == {"circle-color": "#ff0000"}
    assert style["layers"][0]["metadata"]["popup"] == {
        "trigger": "click",
        "html": None,
    }


def test_geojson_layer_adds_incremental_feature_ids(tmp_path):
    geojson_path = tmp_path / "regions.geojson"
    geojson_path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {"type": "Feature", "geometry": None, "properties": {}},
                    {"type": "Feature", "geometry": None, "properties": {}},
                ],
            }
        ),
        encoding="utf-8",
    )
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "layers": [
                    {
                        "id": "regions",
                        "type": "geodata",
                        "path": geojson_path.name,
                    }
                ],
                "controls": [],
            }
        ),
        encoding="utf-8",
    )

    style = Map.from_file(config_path).get_maplibre_style()

    features = style["sources"]["regions"]["data"]["features"]
    assert [feature["id"] for feature in features] == [0, 1]


def test_kml_layer_rejects_non_point_placemarks(tmp_path):
    kml_path = tmp_path / "line.kml"
    kml_path.write_text(
        """\
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Placemark><LineString><coordinates>2,48 3,49</coordinates></LineString></Placemark>
</kml>
""",
        encoding="utf-8",
    )
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "layers": [{"id": "line", "type": "geodata", "path": kml_path.name}],
                "controls": [],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Only KML Point placemarks"):
        Map.from_file(config_path).get_maplibre_style()
