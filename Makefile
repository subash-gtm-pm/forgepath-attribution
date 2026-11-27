ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
PYTHON ?= python3
export PATH := $(HOME)/.local/bin:$(PATH)
export PYTHONPATH := $(ROOT)
export DBT_PROFILES_DIR := $(ROOT)/dbt
export DUCKDB_PATH := $(ROOT)/data/warehouse.duckdb
export RAW_DIR := $(ROOT)/data/raw
export DERIVED_DIR := $(ROOT)/data/derived
export CREDITS_PATH := $(ROOT)/data/derived/channel_credits.parquet

.PHONY: install generate journeys score build test lint lint-sql demo dashboard clean report ci

install:
	pip install -e ".[dev]"

generate:
	$(PYTHON) -m forgepath.generate

journeys: generate
	cd $(ROOT)/dbt && dbt run --select +int_markov_paths

score: journeys
	$(PYTHON) -m forgepath.run_data_driven

build: score
	cd $(ROOT)/dbt && dbt build

test:
	pytest

lint:
	ruff check forgepath tests dashboard
	ruff format --check forgepath tests dashboard

lint-sql:
	sqlfluff lint dbt/models dbt/macros dbt/tests

report:
	$(PYTHON) -m forgepath.report

demo: build test report

ci: lint demo lint-sql

dashboard:
	$(PYTHON) -m streamlit run dashboard/app.py --server.address 0.0.0.0 --server.port 8741

clean:
	rm -rf data/raw data/derived data/warehouse.duckdb data/warehouse.duckdb.wal data/results.json dbt/target dbt/logs
	mkdir -p data
	touch data/.gitkeep
