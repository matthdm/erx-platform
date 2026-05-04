# eRx Platform - developer commands
.PHONY: help setup reset demo \
        build dev dev-down down \
        mongo mongo-down mongo-reset shell-mongo \
        init-db seed seed-edge seed-fresh verify-seed \
        init-db-full seed-full \
        lint fmt test test-cov \
        logs logs-all \
        gen-keys install

CONTAINER_ENGINE ?= docker
COMPOSE         ?= $(CONTAINER_ENGINE) compose
COMPOSE_FULL     = $(COMPOSE) -f infra/podman-compose.yml
MONGO_URI        = mongodb://erx-mongodb:27017
DB_NAME          = erx_platform

# ── Help ──────────────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  eRx Platform — developer commands"
	@echo ""
	@echo "  First time"
	@echo "    make setup          Full first-time setup (build + start + init + seed)"
	@echo "    make gen-keys       Generate PHI_ENCRYPTION_KEY and SECRET_KEY"
	@echo "    make install        pip install -e .[dev]  (local dev mode)"
	@echo ""
	@echo "  Full stack  (all 13 containers)"
	@echo "    make build          Build the shared Docker image"
	@echo "    make dev            Start all 13 containers (detached)"
	@echo "    make dev-down       Stop all containers"
	@echo "    make reset          Tear down + wipe data + reseed (demo mode)"
	@echo ""
	@echo "  Local dev  (MongoDB only — Python services run directly)"
	@echo "    make mongo          Start MongoDB container"
	@echo "    make mongo-down     Stop MongoDB"
	@echo "    make mongo-reset    Wipe MongoDB data and restart"
	@echo "    make shell-mongo    Open a mongosh session"
	@echo ""
	@echo "  Database — local mode  (Python on host, MongoDB at localhost:27017)"
	@echo "    make init-db        Create collections + indexes"
	@echo "    make seed           Seed all domain data"
	@echo "    make seed-edge      Seed 17 edge-case scenarios"
	@echo "    make seed-fresh     Drop + reseed from scratch"
	@echo "    make verify-seed    Print document counts for all collections"
	@echo ""
	@echo "  Database — full-stack mode  (runs inside gateway container)"
	@echo "    make init-db-full   Create collections + indexes (via container exec)"
	@echo "    make seed-full      Seed all domain data (via container exec)"
	@echo ""
	@echo "  Demo"
	@echo "    make demo           List available demo scenarios"
	@echo ""
	@echo "  Logs"
	@echo "    make logs           Tail gateway + orchestrator logs"
	@echo "    make logs-all       Tail all container logs"
	@echo "    make logs-gateway   Tail a specific service (replace 'gateway')"
	@echo ""
	@echo "  Quality"
	@echo "    make lint           ruff + mypy + bandit"
	@echo "    make fmt            ruff format (auto-fix)"
	@echo "    make test           pytest"
	@echo "    make test-cov       pytest with HTML coverage report"
	@echo ""

# ── First-time setup ─────────────────────────────────────────────────────────

setup: build dev _wait-healthy init-db-full seed-full
	@echo ""
	@echo "  Setup complete. UI: http://localhost"
	@echo "  Login: admin / erx_test_2026"
	@echo ""
	@echo "  Submit a demo order:"
	@echo "    python scripts/demo.py submit routine"
	@echo ""

reset:
	@chmod +x scripts/reset.sh
	./scripts/reset.sh $(ARGS)

demo:
	python scripts/demo.py list

# ── Full stack ────────────────────────────────────────────────────────────────

build:
	$(CONTAINER_ENGINE) build -t erx-platform:latest .

dev:
	$(COMPOSE_FULL) up -d
	@echo ""
	@echo "  All services starting. UI: http://localhost"
	@echo "  Check status: make logs"
	@echo ""

dev-down:
	$(COMPOSE_FULL) down

down:
	$(COMPOSE_FULL) down

# Internal: wait for gateway health before continuing (used by setup)
_wait-healthy:
	@echo "  Waiting for gateway..."
	@for i in $$(seq 1 30); do \
	  if curl -sf http://localhost/api/health > /dev/null 2>&1; then \
	    echo "  Gateway ready."; exit 0; \
	  fi; \
	  sleep 3; \
	done; \
	echo "  Gateway not ready after 90 s. Check: make logs-gateway"; exit 1

# ── Local dev ─────────────────────────────────────────────────────────────────

mongo:
	$(COMPOSE) up -d mongodb
	@echo ""
	@echo "  MongoDB started at mongodb://localhost:27017"
	@echo "  Next: make init-db && make seed"
	@echo ""

mongo-down:
	$(COMPOSE) down

mongo-reset:
	$(COMPOSE) down -v
	$(COMPOSE) up -d mongodb
	@echo "  MongoDB data wiped and restarted."

shell-mongo:
	$(CONTAINER_ENGINE) exec -it erx-mongodb mongosh "mongodb://localhost:27017/erx_platform"

# ── Database — local mode ─────────────────────────────────────────────────────
# Connects to localhost:27017 — only works when Python services run on the host.

init-db:
	python db/setup/init_collections.py

seed:
	python db/run_seed.py

seed-edge:
	python db/scenarios/seed_edge_cases.py

seed-fresh:
	python db/run_seed.py --drop
	python db/scenarios/seed_edge_cases.py
	@echo "  Fresh seed complete."

verify-seed:
	python db/verify_seed.py

# ── Database — full-stack mode ────────────────────────────────────────────────
# Runs commands inside the gateway container — use these when all services
# are running via `make dev` (full 13-container stack).

init-db-full:
	$(COMPOSE_FULL) exec -T gateway \
	  python db/setup/init_collections.py --uri $(MONGO_URI) --db $(DB_NAME)

seed-full:
	$(COMPOSE_FULL) exec -T gateway \
	  python db/run_seed.py --uri $(MONGO_URI) --db $(DB_NAME) --skip-orders

seed-full-all:
	$(COMPOSE_FULL) exec -T gateway \
	  python db/run_seed.py --uri $(MONGO_URI) --db $(DB_NAME)

# ── Logs ──────────────────────────────────────────────────────────────────────

logs:
	$(COMPOSE_FULL) logs -f orchestrator gateway

logs-all:
	$(COMPOSE_FULL) logs -f

logs-%:
	$(COMPOSE_FULL) logs -f $*

# ── Quality ───────────────────────────────────────────────────────────────────

lint:
	ruff check .
	mypy agents/ orchestrator/ services/ shared/ schemas/ sops/ --ignore-missing-imports
	bandit -r agents/ orchestrator/ services/ shared/ -c pyproject.toml

fmt:
	ruff check --fix .
	ruff format .

test:
	pytest

test-cov:
	pytest --cov=agents --cov=orchestrator --cov=services --cov=shared \
	       --cov-report=term-missing --cov-report=html
	@echo "  Coverage report: htmlcov/index.html"

# ── Setup helpers ─────────────────────────────────────────────────────────────

install:
	pip install -e ".[dev]"

gen-keys:
	@echo ""
	@echo "  PHI_ENCRYPTION_KEY:"
	@python -c "from cryptography.fernet import Fernet; print('  ' + Fernet.generate_key().decode())"
	@echo ""
	@echo "  SECRET_KEY:"
	@python -c "import secrets; print('  ' + secrets.token_hex(32))"
	@echo ""
	@echo "  Paste these into your .env file."
	@echo ""
