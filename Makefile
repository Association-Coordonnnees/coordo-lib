build:
	cd coordo-ts && npm install && npm run build
	mkdir -p coordo-py/coordo/static/
	cp -r coordo-ts/dist/* coordo-py/coordo/static/

catalog:
	# Carto-Campement
	uv run coordo add file .data/carto-campement/campements.zip --package catalog/carto-campement --geom camp_locat
	uv run coordo add file .data/carto-campement/carto-campement_rapports.xlsx --package catalog/carto-campement
	uv run --project coordo-py python scripts/normalize_carto_campement_fields.py --package catalog/carto-campement
	
	uv run coordo add foreignkey campements rapports_passage lat lat lon lon --package catalog/carto-campement
	uv run coordo add 
