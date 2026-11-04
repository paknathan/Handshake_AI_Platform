# Handshake Lab 2 (Pair 05). CI runs the same targets, so local and CI behave alike.
# Uses backend/venv if it exists, otherwise whatever `python3` is on the PATH.

PYTHON ?= $(shell [ -x backend/venv/bin/python ] && echo backend/venv/bin/python || echo python3)

.PHONY: help up down mongo-up seed seed-load migrate test test-backend test-frontend lint hygiene check

help:           ## list the targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/'

mongo-up:       ## start MongoDB on host port 9052 and wait until healthy
	docker compose up -d --wait mongo

up: mongo-up    ## start the local stack (Mongo only for now; services are added in Phase 2)

down:           ## stop the local stack (data volumes are kept)
	docker compose down

seed:           ## seed the base data set (SEED=5); add RESET=1 to replace existing data
	cd backend && $(abspath $(PYTHON)) seed_generator.py $(if $(RESET),--reset,)

seed-load:      ## seed the large JMeter data set (replaces existing data)
	cd backend && $(abspath $(PYTHON)) seed_generator.py --scale load --reset

migrate:        ## copy the Lab 1 MySQL data into MongoDB (needs the legacy mysql container)
	docker compose --profile legacy up -d --wait mysql
	cd backend && $(abspath $(PYTHON)) migrate_mysql_to_mongo.py $(if $(RESET),--reset,)

test-backend:   ## backend pytest suite (needs MongoDB: make mongo-up)
	cd backend && $(abspath $(PYTHON)) -m pytest -q

test-frontend:  ## frontend architecture checks
	cd frontend && npm test

test: test-backend test-frontend ## everything

lint:           ## ruff: syntax errors and unused or undefined names
	$(PYTHON) -m ruff check backend

hygiene:        ## fail if venvs, node_modules, caches, .env or key files are tracked by git
	bash scripts/check_repo_hygiene.sh

check: lint hygiene test ## what CI runs
