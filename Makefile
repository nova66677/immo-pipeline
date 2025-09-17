.ONESHELL:
init:
	python -m pip install --upgrade pip pre-commit
	pre-commit install

env:
	@echo "Create env with poetry OR conda"
	@echo "poetry install  # or: conda env create -f environment.yml"

dvf:
	bash scripts/get_dvf.sh

rentals:
	python scripts/seed_rentals_sample.py

eda:
	jupyter notebook notebooks/01_eda_ville_pilote.ipynb

fmt:
	ruff check --fix .
	black .
