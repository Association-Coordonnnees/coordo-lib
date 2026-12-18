build:
	cd coordo-ts && npm install && npm run build
	mkdir -p coordo-py/coordo/static/
	cp -r coordo-ts/dist/* coordo-py/coordo/static/

carto-campement:
	# Carto-Campement
	uv run coordo add file .data/carto-campement/campements.zip --package catalog/carto-campement --geom camp_locat
	uv run coordo add file .data/carto-campement/carto-campement_rapports.xlsx --package catalog/carto-campement
	uv run --project coordo-py python scripts/normalize_carto_campement_fields.py --package catalog/carto-campement
	
	uv run coordo add foreignkey campements rapports_passage lat lat lon lon --package catalog/carto-campement

default-catalog:
	uv run coordo add file data/arbres_remarquables.csv --geom geom_x_y --package catalog/arbres
	
