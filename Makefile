# Handshake Lab 2 (Pair 05). CI runs the same targets, so local and CI behave alike.
# Uses backend/venv if it exists, otherwise whatever `python3` is on the PATH.

PYTHON ?= $(shell [ -x backend/venv/bin/python ] && echo backend/venv/bin/python || echo python3)

.PHONY: help up down build logs ps smoke failures dlq mongo-up seed seed-load migrate test test-backend test-frontend lint hygiene check

help:           ## list the targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/'

mongo-up:       ## start MongoDB on host port 9052 and wait until healthy
	docker compose up -d --wait mongo

build:          ## build the images (six services, the worker, the frontend/gateway)
	docker compose build

up:             ## build and start the whole stack (MongoDB, Kafka, six services, four workers, gateway), wait until healthy
	docker compose up -d --build --wait

down:           ## stop the stack (data volumes are kept)
	docker compose down

ps:             ## show container status and health
	docker compose ps

logs:           ## follow the logs of every container
	docker compose logs -f --tail=50

smoke:          ## one request per service through the gateway (needs make up)
	python3 scripts/smoke.py $(ARGS)

failures:       ## the three Kafka failure cases against the running stack (needs make up); prefix MONGO_DB=... if you set it
	$(PYTHON) scripts/kafka_failures.py

dlq:            ## show what is on the dead-letter topic (messages that failed for good)
	docker exec p05-kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic p05.dlq --from-beginning --timeout-ms 8000 --property print.headers=true

seed:           ## seed the base data set (SEED=5); add RESET=1 to replace existing data
	cd backend && $(abspath $(PYTHON)) -m tools.seed_generator $(if $(RESET),--reset,)

seed-load:      ## seed the large JMeter data set (replaces existing data)
	cd backend && $(abspath $(PYTHON)) -m tools.seed_generator --scale load --reset

migrate:        ## copy the Lab 1 MySQL data into MongoDB (needs the legacy mysql container)
	docker compose --profile legacy up -d --wait mysql
	cd backend && $(abspath $(PYTHON)) -m tools.migrate_mysql_to_mongo $(if $(RESET),--reset,)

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
