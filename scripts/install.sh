#!/usr/bin/env bash
# =============================================================================
#  eRx Platform -- first-time setup
#
#  Run this once after cloning the repo. It will:
#    1. Check prerequisites
#    2. Create .env from .env.example (if not already present)
#    3. Generate PHI_ENCRYPTION_KEY and SECRET_KEY
#    4. Prompt for ANTHROPIC_API_KEY
#    5. Build the Docker image
#    6. Start all 13 containers
#    7. Wait for MongoDB + gateway to become healthy
#    8. Initialise MongoDB collections and indexes
#    9. Seed reference data (patients, drugs, prescribers, pharmacies, SOPs)
#   10. Print next steps
#
#  Usage:
#    chmod +x scripts/install.sh
#    ./scripts/install.sh
#
#  To skip the ANTHROPIC_API_KEY prompt (e.g. in CI):
#    ANTHROPIC_API_KEY=sk-ant-... ./scripts/install.sh
#
#  Podman users:
#    CONTAINER_ENGINE=podman ./scripts/install.sh
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."

CONTAINER_ENGINE="${CONTAINER_ENGINE:-docker}"
COMPOSE="${CONTAINER_ENGINE} compose -f infra/podman-compose.yml"
MONGO_URI="mongodb://erx-mongodb:27017"
DB="erx_platform"

log()  { printf "\n\033[1;36m>> %s\033[0m\n" "$*"; }
ok()   { printf "\033[1;32m   ✓  %s\033[0m\n" "$*"; }
warn() { printf "\033[1;33m   ⚠  %s\033[0m\n" "$*"; }
die()  { printf "\033[1;31m   ✗  %s\033[0m\n" "$*"; exit 1; }

printf "\n\033[1;37m============================================================\033[0m\n"
printf "\033[1;37m  eRx Platform — first-time setup\033[0m\n"
printf "\033[1;37m============================================================\033[0m\n\n"

# ── 1. Prerequisites ──────────────────────────────────────────────────────────
log "Checking prerequisites"

if ! command -v "${CONTAINER_ENGINE}" &>/dev/null; then
  die "${CONTAINER_ENGINE} not found. Install Docker Desktop or Docker Engine."
fi
ok "${CONTAINER_ENGINE} found: $(${CONTAINER_ENGINE} --version | head -1)"

if ! ${CONTAINER_ENGINE} compose version &>/dev/null; then
  die "Docker Compose plugin not found. Update Docker Desktop or install the compose plugin."
fi
ok "Docker Compose: $(${CONTAINER_ENGINE} compose version --short 2>/dev/null || echo 'ok')"

if ! command -v python3 &>/dev/null; then
  die "python3 not found. Install Python 3.12+."
fi
PY_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PY_MAJOR=$(echo "$PY_VER" | cut -d. -f1)
PY_MINOR=$(echo "$PY_VER" | cut -d. -f2)
if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 12 ]; }; then
  die "Python 3.12+ required (found $PY_VER)"
fi
ok "Python $PY_VER"

# ── 2. .env file ─────────────────────────────────────────────────────────────
log "Setting up .env"
if [ -f .env ]; then
  warn ".env already exists — keeping it (delete and re-run to regenerate)"
else
  cp .env.example .env
  ok "Created .env from .env.example"
fi

# ── 3. Generate cryptographic keys ───────────────────────────────────────────
log "Generating cryptographic keys"

# Only generate if not already set (non-empty, not the placeholder)
CURRENT_PHI=$(grep "^PHI_ENCRYPTION_KEY=" .env | cut -d= -f2-)
if [ -z "$CURRENT_PHI" ]; then
  PHI_KEY=$(python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())" 2>/dev/null \
            || python3 -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())")
  # Replace the line in .env
  if [[ "$OSTYPE" == "darwin"* ]]; then
    sed -i '' "s|^PHI_ENCRYPTION_KEY=.*|PHI_ENCRYPTION_KEY=${PHI_KEY}|" .env
  else
    sed -i "s|^PHI_ENCRYPTION_KEY=.*|PHI_ENCRYPTION_KEY=${PHI_KEY}|" .env
  fi
  ok "PHI_ENCRYPTION_KEY generated"
else
  ok "PHI_ENCRYPTION_KEY already set"
fi

CURRENT_SK=$(grep "^SECRET_KEY=" .env | cut -d= -f2-)
if [ -z "$CURRENT_SK" ] || [ "$CURRENT_SK" = "dev-secret-key-change-in-production-generate-a-real-one" ]; then
  SK=$(python3 -c "import secrets; print(secrets.token_hex(32))")
  if [[ "$OSTYPE" == "darwin"* ]]; then
    sed -i '' "s|^SECRET_KEY=.*|SECRET_KEY=${SK}|" .env
  else
    sed -i "s|^SECRET_KEY=.*|SECRET_KEY=${SK}|" .env
  fi
  ok "SECRET_KEY generated"
else
  ok "SECRET_KEY already set"
fi

# ── 4. ANTHROPIC_API_KEY ─────────────────────────────────────────────────────
log "Anthropic API key"

CURRENT_AK=$(grep "^ANTHROPIC_API_KEY=" .env | cut -d= -f2-)
if [ -n "${ANTHROPIC_API_KEY:-}" ]; then
  # Provided via environment variable (CI / non-interactive)
  if [[ "$OSTYPE" == "darwin"* ]]; then
    sed -i '' "s|^ANTHROPIC_API_KEY=.*|ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}|" .env
  else
    sed -i "s|^ANTHROPIC_API_KEY=.*|ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}|" .env
  fi
  ok "ANTHROPIC_API_KEY set from environment"
elif echo "$CURRENT_AK" | grep -q "^sk-ant-"; then
  ok "ANTHROPIC_API_KEY already set in .env"
else
  printf "\n  Enter your Anthropic API key (starts with sk-ant-...):\n  > "
  read -r AK
  if [ -z "$AK" ]; then
    warn "No API key provided. LLM agent nodes will not function."
    warn "Add ANTHROPIC_API_KEY to .env before running the orchestrator."
  else
    if [[ "$OSTYPE" == "darwin"* ]]; then
      sed -i '' "s|^ANTHROPIC_API_KEY=.*|ANTHROPIC_API_KEY=${AK}|" .env
    else
      sed -i "s|^ANTHROPIC_API_KEY=.*|ANTHROPIC_API_KEY=${AK}|" .env
    fi
    ok "ANTHROPIC_API_KEY saved to .env"
  fi
fi

# ── 5. Build Docker image ─────────────────────────────────────────────────────
log "Building Docker image (erx-platform:latest)"
echo "   This takes 2–4 minutes on first run..."
${CONTAINER_ENGINE} build -t erx-platform:latest . 2>&1 | tail -5
ok "Image built"

# ── 6. Start containers ───────────────────────────────────────────────────────
log "Starting all 13 containers"
$COMPOSE up -d 2>&1 | grep -Ev "^time=|^$" || true
ok "Containers started"

# ── 7. Wait for MongoDB ───────────────────────────────────────────────────────
log "Waiting for MongoDB"
for i in $(seq 1 30); do
  if $COMPOSE exec -T erx-mongodb mongosh --quiet \
       --eval "db.adminCommand('ping').ok" 2>/dev/null | grep -q "^1$"; then
    ok "MongoDB ready"; break
  fi
  [ $i -eq 30 ] && die "MongoDB not ready after 60 s. Run: make logs-all"
  printf "   attempt %d/30...\r" $i; sleep 2
done

# ── 8. Wait for gateway ───────────────────────────────────────────────────────
log "Waiting for gateway (up to 90 s)"
for i in $(seq 1 30); do
  if curl -sf http://localhost/api/health > /dev/null 2>&1; then
    ok "Gateway ready"; break
  fi
  [ $i -eq 30 ] && die "Gateway not ready after 90 s. Run: make logs-gateway"
  printf "   attempt %d/30...\r" $i; sleep 3
done

# ── 9. Init collections ───────────────────────────────────────────────────────
log "Initialising MongoDB collections and indexes"
$COMPOSE exec -T gateway \
  python db/setup/init_collections.py --uri "$MONGO_URI" --db "$DB"
ok "Collections and indexes ready"

# ── 10. Seed reference data ───────────────────────────────────────────────────
log "Seeding reference data"
$COMPOSE exec -T gateway \
  python db/run_seed.py --uri "$MONGO_URI" --db "$DB" --skip-orders
ok "Reference data loaded (patients, drugs, prescribers, pharmacies, SOPs)"

# ── Done ──────────────────────────────────────────────────────────────────────
printf "\n\033[1;32m============================================================\033[0m\n"
printf "\033[1;32m  Setup complete!\033[0m\n\n"
printf "\033[1;32m  UI:      http://localhost\033[0m\n"
printf "\033[1;32m  Login:   admin / erx_test_2026\033[0m\n\n"
printf "\033[0;37m  No orders yet. Try a demo scenario:\033[0m\n"
printf "\033[0;37m    python scripts/demo.py list\033[0m\n"
printf "\033[0;37m    python scripts/demo.py submit routine\033[0m\n\n"
printf "\033[0;37m  Useful commands:\033[0m\n"
printf "\033[0;37m    make logs          Tail gateway + orchestrator logs\033[0m\n"
printf "\033[0;37m    make dev-down      Stop all containers\033[0m\n"
printf "\033[0;37m    ./scripts/reset.sh Wipe and start fresh\033[0m\n"
printf "\033[1;32m============================================================\033[0m\n\n"
