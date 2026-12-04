# uk_industrial_stock: the open-data UK industrial building stock model.
# Raw downloads live under $UKIS_DATA_ROOT (default ~/data/ukis), outside the repo (eng review D7).

UV ?= uv

.PHONY: setup test test-all

setup: ## Install DuckDB's spatial extension into $UKIS_DATA_ROOT/duckdb_ext (needs the network once)
	@$(UV) run python -m ukis.duck install

test: setup ## The pre-push gate suite: everything not marked slow (eng review D18)
	@$(UV) run pytest -q -m "not slow"

test-all: setup ## Every test, including the slow whole-pipeline repeats; run before each phase PR
	@$(UV) run pytest -q

.PHONY: fetch-pilot
fetch-pilot: ## Fetch every pilot source once into $UKIS_DATA_ROOT/raw (eng review D7); manual ones print where to get them
	@$(UV) run python -m ukis.fetch_pilot
