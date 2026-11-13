# Handshake Lab 2 (Pair 05). CI runs the same targets, so local and CI behave alike.
# Uses backend/venv if it exists (as an absolute path, because some targets cd first), otherwise `python3` from the PATH.

PYTHON ?= $(shell [ -x backend/venv/bin/python ] && echo $(CURDIR)/backend/venv/bin/python || echo python3)

.PHONY: help up down build logs ps smoke failures memory-demo harness trace-50 compaction-demo load-crud load-assistant load-report jmeter-plans dlq k8s-render k8s-secret aws-cluster-up aws-ecr aws-deploy aws-seed aws-evidence aws-failures aws-pause aws-resume aws-cluster-down mongo-up seed seed-load migrate test test-backend test-frontend lint hygiene check

help:           ## list the targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/'

mongo-up:       ## start MongoDB on host port 9052 and wait until healthy
	docker compose up -d --wait mongo

build:          ## build the images (six services, the worker, the frontend/gateway)
	docker compose build

up:             ## build and start the whole stack (MongoDB, Kafka, six services, five workers, gateway), wait until healthy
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

memory-demo:    ## Part 3: seed 62 memory entries, consolidate through Kafka, verify (needs make up and Ollama); add ARGS="--email ..."
	$(PYTHON) scripts/seed_memory.py $(ARGS)

harness:        ## Part 6: the agent evaluation harness (scripted model, no Ollama; needs MongoDB: make mongo-up)
	cd backend && $(PYTHON) -m evals.harness

trace-50:       ## Part 6: 50 assistant requests, which stage dominates latency (needs make up and Ollama); ARGS="--n 10"
	$(PYTHON) scripts/trace_50.py $(ARGS)

compaction-demo: ## Part 6: fill a conversation, /compact, show tokens before/after and prove recall (needs make up and Ollama)
	$(PYTHON) scripts/compaction_demo.py $(ARGS)

load-crud:      ## Part 5: JMeter login, job search, apply, event at 100..500 users (needs make up, make seed-load, jmeter); LEVELS="2" for a smoke run
	PYTHON=$(PYTHON) bash jmeter/run.sh crud

load-assistant: ## Part 5: JMeter assistant chat at 5, 10, 20, 50 users (needs make up, make seed-load, Ollama)
	PYTHON=$(PYTHON) bash jmeter/run.sh assistant

load-report:    ## Part 5: rebuild jmeter/results/summary.md and the graphs from the results
	$(PYTHON) jmeter/analyze.py

jmeter-plans:   ## Part 5: regenerate the five .jmx plans from jmeter/build_plans.py
	python3 jmeter/build_plans.py

dlq:            ## show what is on the dead-letter topic (messages that failed for good)
	docker exec p05-kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic p05.dlq --from-beginning --timeout-ms 8000 --property print.headers=true

seed:           ## seed the base data set (SEED=5); add RESET=1 to replace existing data
	cd backend && $(PYTHON) -m tools.seed_generator $(if $(RESET),--reset,)

seed-load:      ## seed the large JMeter data set (replaces existing data)
	cd backend && $(PYTHON) -m tools.seed_generator --scale load --reset
	rm -f jmeter/data/used_*.txt

migrate:        ## copy the Lab 1 MySQL data into MongoDB (needs the legacy mysql container)
	docker compose --profile legacy up -d --wait mysql
	cd backend && $(PYTHON) -m tools.migrate_mysql_to_mongo $(if $(RESET),--reset,)

test-backend:   ## backend pytest suite (needs MongoDB: make mongo-up)
	cd backend && $(PYTHON) -m pytest -q

test-frontend:  ## frontend architecture checks
	cd frontend && npm test

test: test-backend test-frontend ## everything

lint:           ## ruff: syntax errors and unused or undefined names
	$(PYTHON) -m ruff check backend

hygiene:        ## fail if venvs, node_modules, caches, .env or key files are tracked by git
	bash scripts/check_repo_hygiene.sh

check: lint hygiene test ## what CI runs

# ---- Kubernetes and AWS (see docs/lab2/aws-runbook.md). The aws-* targets use YOUR AWS login and cost money while running.
k8s-render:     ## print the manifests an overlay produces: make k8s-render OVERLAY=aws (or local)
	kubectl kustomize k8s/overlays/$(or $(OVERLAY),aws)

k8s-secret:     ## create the MongoDB password Secret in the current cluster (MONGO_PASSWORD, or a random one)
	kubectl create namespace p05-handshake --dry-run=client -o yaml | kubectl apply -f -
	kubectl create secret generic p05-secrets -n p05-handshake --from-literal=MONGO_PASSWORD="$${MONGO_PASSWORD:-$$(openssl rand -hex 16)}"

aws-cluster-up: ## create the EKS cluster (15-20 min): AWS_REGION=us-west-2 make aws-cluster-up
	infra/cluster.sh up

aws-ecr:        ## create the ECR repositories and push the 8 images: TAG=v1 make aws-ecr
	infra/ecr.sh create
	infra/ecr.sh push

aws-deploy:     ## deploy to EKS and wait until healthy: TAG=v1 make aws-deploy
	infra/deploy.sh

aws-seed:       ## fill the cluster's empty database with the seed data (asks first); add ARGS="--scale load" for the big set
	infra/seed.sh $(ARGS)

aws-evidence:   ## save the text evidence for the report into docs/lab2/evidence/aws/
	infra/evidence.sh

aws-failures:   ## the three Kafka failure cases against the cluster
	$(PYTHON) scripts/kafka_failures.py --k8s

aws-pause:      ## stop the machines to stop paying (data disks are kept)
	infra/cluster.sh pause

aws-resume:     ## start the machines again
	infra/cluster.sh resume

aws-cluster-down: ## delete the cluster and everything in it (asks first)
	infra/cluster.sh down
