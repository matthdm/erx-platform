#!/usr/bin/env bash
# =============================================================================
#  eRx Platform -- full environment reset
#
#  Usage:
#    ./scripts/reset.sh            # tear down + reseed reference data only (demo mode)
#    ./scripts/reset.sh --full     # also seed all 80 historical orders
#    ./scripts/reset.sh --edge     # also seed 17 edge-case scenarios
#
#  Uses the same CONTAINER_ENGINE variable as the Makefile (default: docker).
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."

CONTAINER_ENGINE="${CONTAINER_ENGINE:-docker}"
COMPOSE="${CONTAINER_ENGINE} compose -f infra/podman-compose.yml"
MONGO_URI="mongodb://erx-mongodb:27017"
DB="erx_platform"
FULL=0; EDGE=0

for arg in "$@"; do
  case $arg in
    --full) FULL=1 ;;
    --edge) EDGE=1 ;;
  esac
done

log() { printf "\n\033[1;36m>> %s\033[0m\n" "$*"; }
ok()  { printf "\033[1;32m   OK  %s\033[0m\n" "$*"; }
die() { printf "\033[1;31m   ERR %s\033[0m\n" "$*"; exit 1; }

# 1. Tear down all containers + data volume
log "Tearing down containers and wiping data volume"
$COMPOSE down -v --remove-orphans 2>&1 | grep -Ev "^time=|^$" || true
ok "All containers stopped, MongoDB volume wiped"

# 2. Start fresh
log "Starting all services"
$COMPOSE up -d 2>&1 | grep -Ev "^time=|^$" || true
ok "Services starting..."

# 3. Wait for MongoDB
log "Waiting for MongoDB"
for i in $(seq 1 30); do
  if $COMPOSE exec -T erx-mongodb mongosh --quiet \
       --eval "db.adminCommand('ping').ok" 2>/dev/null | grep -q "^1$"; then
    ok "MongoDB ready"; break
  fi
  [ $i -eq 30 ] && die "MongoDB not ready after 60 s"
  printf "   attempt %d/30...\r" $i; sleep 2
done

# 4. Wait for gateway health endpoint
log "Waiting for gateway"
for i in $(seq 1 25); do
  if curl -sf http://localhost/api/health > /dev/null 2>&1; then
    ok "Gateway ready"; break
  fi
  [ $i -eq 25 ] && die "Gateway not ready after 75 s"
  printf "   attempt %d/25...\r" $i; sleep 3
done

# 5. Init collections + indexes (including app_logs TTL)
log "Initialising collections and indexes"
$COMPOSE exec -T gateway \
  python db/setup/init_collections.py --uri "$MONGO_URI" --db "$DB"
ok "Collections and indexes ready"

# 6. Seed reference data only (no orders -- clean slate for demo)
log "Seeding reference data"
$COMPOSE exec -T gateway \
  python db/run_seed.py --uri "$MONGO_URI" --db "$DB" --drop --skip-orders
ok "Reference data ready (patients, drugs, prescribers, pharmacies, sigs, SOPs)"

# 7. Optional: full historical orders
if [ $FULL -eq 1 ]; then
  log "Seeding full historical orders"
  $COMPOSE exec -T gateway \
    python db/run_seed.py --uri "$MONGO_URI" --db "$DB" --orders-only
  ok "Historical orders seeded"
fi

# 8. Optional: edge-case scenarios
if [ $EDGE -eq 1 ]; then
  log "Seeding edge-case scenarios"
  $COMPOSE exec -T gateway \
    python db/scenarios/seed_edge_cases.py --uri "$MONGO_URI" --db "$DB"
  ok "Edge cases seeded"
fi

printf "\n\033[1;32m============================================================\033[0m\n"
printf "\033[1;32m  eRx Platform ready at http://localhost\033[0m\n"
printf "\033[1;32m  Login: admin / erx_test_2026\033[0m\n"
if [ $FULL -eq 0 ]; then
  printf "\033[0;33m  No orders yet. Submit demo scenarios:\033[0m\n"
  printf "\033[0;33m    python scripts/demo.py list\033[0m\n"
  printf "\033[0;33m    python scripts/demo.py submit routine\033[0m\n"
fi
printf "\033[1;32m============================================================\033[0m\n\n"
