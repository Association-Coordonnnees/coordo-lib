#!/usr/bin/env python3
"""Rename Carto-Campement report fields to their technical Survey123 names."""

import argparse
import json
import os
import tempfile
from pathlib import Path

import pyarrow.parquet as pq


FIELD_RENAMES = {
    "&#128170; Nom association ou collectif": "nom_association_ou_collectif",
    "Specify other_": "nom_association_ou_collectif_other",
    "&#128197; Date et heure de passage": "report_date",
    "&#128205; Campement visité": "camp",
    "Specify other__1": "camp_other",
    "Latitude (y)": "lat",
    "Longitude (x)": "lon",
    "Campement évacué/mis à l'abri ou condition d'accès changées?": "camp_changes",
    "Consignes d'accès au campement": "camp_access_guidelines",
    "Type de maraude": "type_maraude",
    "Distributions / Services réalisés lors de la maraude": "liste_services",
    "Quantité de couvertures distribuées": "qty_couvertures",
    "Quantité de matériel hygiénique distribué": "qty_materielhygiene",
    "Quantité de nourriture distribuée": "qty_nourrriture",
    "Quantité de tentes distribuées": "qty_tentes",
    "Quantité de vêtements distribués": "qty_vetements",
    "Quantité de sous-vêtements distribués": "qty_svetements",
    "Quantité de bâches distribuées": "qty_baches",
    "Quantité de téléphones distribués": "qty_telephone",
    "Quantité de cartes SIM distribuées": "qty_sim",
    "Nombre de consultations médicales effectuées": "qty_consultationmedi",
    "Nombre d'informations / orientations donnés": "qty_infoorientation",
    "Autres": "field_30_12",
    "Formulaire Nouveau Campement": "new_camp_note",
    "&#9200; Heure du passage": "report_time",
    "Nombre de résidents": "nb_personnes",
    "Nombre d'installations comptabilisées": "nb_tentes_comptees",
    "Quantité d'eau distribuée": "qty_eau",
    "Commentaires sur les Distributions / Services": "services_commentaires",
    "Besoins non couvert - Niveau": "besoins_non_couverts",
    "Besoins non couverts - Détails": "besoins_non_couverts_details",
    "Conditions d'évacuation et/ou de mis à l'abri du campement (si connues)": "conditions_evacuations",
    "Infomations connues sur les conditions d'évacuation et/ou de mis à l'abri": "conditions_evacuations_detail",
    "Le campement héberge-t-il une/des familles?": "yn_familles",
    "Le campement héberge-t-il un_e/des mineur_es isolées": "yn_mineurs",
    "Vous avez reperé des familles ou mineur_es isolé_es?": "astreinte_utopia56",
    "Consentement des résident_es": "consentement",
    "Consentement obligatoire": "warning_consentement",
    "Informations complémentaires sur les mineur_es isolé_es identifié_es": "mineurs_info",
}


def _temporary_path(destination: Path) -> Path:
    fd, path = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    os.close(fd)
    return Path(path)


def _rename_pandas_metadata(
    metadata: dict[bytes, bytes] | None,
) -> dict[bytes, bytes] | None:
    if not metadata or b"pandas" not in metadata:
        return metadata

    pandas_metadata = json.loads(metadata[b"pandas"].decode("utf-8"))
    for column in pandas_metadata.get("columns", []):
        for key in ("name", "field_name"):
            if key in column:
                column[key] = FIELD_RENAMES.get(column[key], column[key])
    return {
        **metadata,
        b"pandas": json.dumps(pandas_metadata, ensure_ascii=False).encode("utf-8"),
    }


def normalize_package(package_dir: Path, resource_name: str) -> int:
    datapackage_path = package_dir / "datapackage.json"
    package = json.loads(datapackage_path.read_text(encoding="utf-8"))
    resources = [
        resource
        for resource in package["resources"]
        if resource["name"] == resource_name
    ]
    if len(resources) != 1:
        raise ValueError(
            f"Expected exactly one resource named {resource_name!r} in {datapackage_path}"
        )

    resource = resources[0]
    fields = resource["schema"]["fields"]
    old_names = [field["name"] for field in fields]
    parquet_path = package_dir / resource["path"]
    parquet = pq.read_table(parquet_path)
    if parquet.schema.names != old_names:
        raise ValueError(
            f"Parquet columns do not match the datapackage schema for {resource_name!r}"
        )

    new_names = [FIELD_RENAMES.get(name, name) for name in old_names]
    if len(new_names) != len(set(new_names)):
        raise ValueError("Renaming would create duplicate field names")

    changed = sum(old != new for old, new in zip(old_names, new_names))
    if not changed:
        print(f"{resource_name}: field names already normalized.")
        return 0

    for field, new_name in zip(fields, new_names):
        field["name"] = new_name

    renamed_parquet = parquet.rename_columns(new_names).replace_schema_metadata(
        _rename_pandas_metadata(parquet.schema.metadata)
    )
    file_metadata = pq.ParquetFile(parquet_path).metadata
    compression = (
        file_metadata.row_group(0).column(0).compression.lower()
        if file_metadata.num_row_groups
        else "snappy"
    )
    if compression == "uncompressed":
        compression = None

    temporary_parquet = _temporary_path(parquet_path)
    temporary_datapackage = _temporary_path(datapackage_path)
    try:
        pq.write_table(renamed_parquet, temporary_parquet, compression=compression)
        verified = pq.read_table(temporary_parquet)
        if verified.schema.names != new_names or verified.num_rows != parquet.num_rows:
            raise ValueError("Parquet verification failed after renaming")
        if any(
            not parquet.column(index).equals(verified.column(index))
            for index in range(parquet.num_columns)
        ):
            raise ValueError("Parquet values changed during field renaming")

        temporary_datapackage.write_text(
            json.dumps(package, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary_parquet, parquet_path)
        os.replace(temporary_datapackage, datapackage_path)
    finally:
        temporary_parquet.unlink(missing_ok=True)
        temporary_datapackage.unlink(missing_ok=True)

    print(f"{resource_name}: renamed {changed} field(s).")
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--package",
        type=Path,
        required=True,
        help="Path to the catalog package directory",
    )
    parser.add_argument(
        "--resource",
        default="rapports_passage",
        help="Datapackage resource to normalize (default: rapports_passage)",
    )
    args = parser.parse_args()
    normalize_package(args.package, args.resource)


if __name__ == "__main__":
    main()
