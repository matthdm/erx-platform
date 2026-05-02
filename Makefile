# ── eRx Platform — developer commands ────────────────────────────────────────
.PHONY: help build dev dev-down mongo mongo-down mongo-reset \
        init-db seed seed-edge seed-fresh verify-seed \
        lint fmt test test-cov \
        gen-keys install

# Default target
help:
	@echo ""
	@echo "  eRx Platform — available commands"
	@echo ""
	@echo "  Local development (MongoDB only — run Python services directly)"
	@echo "    make mongo          Start MongoDB container (docker-compose.yml)"
	@echo "    make mongo-down     Stop MongoDB"
	@echo "    make mongo-reset    Wipe MongoDB data volume and restart"
	@echo "    make shell-mongo    Open a mongosh session"
	@echo ""
	@echo "  Full stack (all 13 containers — requires: make build first)"
	@echo "    make build          Build the shared Docker image"
	@echo "    make dev            Start all 13 containers (detached)"
	@echo "    make dev-down       Stop all containers"
	@echo "    make logs           Tail all container logs"
	@echo ""
	@echo "  Database"
	@echo "    make init-db        Create collections + indexes (run once after mongo is up)"
	@echo "    make seed           Seed all 9 domain collections + SOPs"
	@echo "    make seed-edge      Seed 17 edge-case test scenarios"
	@echo "    make seed-fresh     Drop everything and re-seed from scratch"
	@echo "    make verify-seed    Print document counts for all 11 collections"
	@echo ""
	@echo "  Quality"
	@echo "    make lint           ruff + mypy + bandit"
	@echo "    make fmt            ruff format (auto-fix)"
	@echo "    make test           pytest"
	@echo "    make test-cov       pytest with coverage report"
	@echo ""
	@echo "  Setup"
	@echo "    make gen-keys       Generate PHI_ENCRYPTION_KEY and SECRET_KEY"
	@echo "    make install        pip install -e .[dev]"
	@echo ""

# ── Local development — MongoDB only ─────────────────────────────────────────
# Run Python services directly on your machine (no Docker image needed).

mongo:
	podman-compose up -d
	@echo ""
	@echo "  MongoDB started at mongodb://localhost:27017"
	@echo "  Next: make init-db && make seed"
	@echo ""

mongo-down:
	podman-compose down

mongo-reset:
	podman-compose down -v
	podman-compose up -d
	@echo "  MongoDB data wiped and restarted."

shell-mongo:
	podman exec -it erx-mongodb mongosh "mongodb://localhost:27017/erx_platform"

# ── Full stack — all 13 containers ───────────────────────────────────────────
# Requires: make build first

build:
	podman build -t erx-platform:latest .

dev:
	podman-compose -f infra/podman-compose.yml up -d
	@echo ""
	@echo "  All services started. UI: http://localhost:8000"
	@echo ""

dev-down:
	podman-compose -f infra/podman-compose.yml down

logs:
	podman-compose -f infra/podman-compose.yml logs -f

logs-%:
	podman-compose -f infra/podman-compose.yml logs -f $*

# ── Database ──────────────────────────────────────────────────────────────────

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

# ── Setup ─────────────────────────────────────────────────────────────────────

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
	@echo "  Add these to your .env file."
	@echo ""
