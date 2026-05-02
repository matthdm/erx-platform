# ── eRx Platform — shared image for all agents and services ──────────────────
#
# All 11 Python services (gateway, orchestrator, 9 MCP agents) use this single
# image. The compose file selects which service starts via `command:`.
#
# Build:  podman build -t erx-platform:latest .
# Run:    podman-compose -f infra/podman-compose.yml up

FROM python:3.12-slim

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        # Required for cryptography package build
        libffi-dev \
        libssl-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies before copying source for better layer caching.
# Only pyproject.toml is needed for this step.
COPY pyproject.toml ./
RUN pip install --no-cache-dir -e ".[dev]"

# Copy full source
COPY . .

# Smoke-test that the package is importable
RUN python -c "import fastmcp, beanie, motor, anthropic, langgraph, structlog"

# Non-root user for security
RUN addgroup --system erx && adduser --system --ingroup erx erx
USER erx

# Default entrypoint — override in compose with `command:`
# Each service sets its own PORT via environment variable
EXPOSE 8000

CMD ["python", "-m", "services.gateway.main"]
