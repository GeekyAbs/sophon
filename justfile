# Project Sophon command runner. Run `just` to list recipes.

set shell := ["bash", "-euo", "pipefail", "-c"]

venv_bin := justfile_directory() + "/backend/.venv/bin"

# List available recipes
default:
    @just --list

# --- Backend ---

# Create backend/.venv and install backend + dev dependencies (requires uv)
[working-directory: 'backend']
setup:
    uv venv --python 3.11 .venv
    uv pip install --python .venv/bin/python -e ".[dev]"

# Lint backend with ruff
[working-directory: 'backend']
lint:
    PATH="{{venv_bin}}:$PATH" ruff check .

# Format backend with ruff
[working-directory: 'backend']
fmt:
    PATH="{{venv_bin}}:$PATH" ruff format .

# Run backend tests offline; extra args pass through, e.g. `just test tests/test_schemas.py`
[working-directory: 'backend']
test *args:
    PATH="{{venv_bin}}:$PATH" OFFLINE_REPLAY=1 pytest -q {{args}}

# Fast local check: lint + offline tests
check: lint test

# Validate Compose config
compose-check:
    docker compose -f backend/docker-compose.yml config > /dev/null

# Same checks as CI (includes Compose validation)
ci: check compose-check

# --- Local services (Redis + Postgres) ---

# Start Redis + Postgres in the background
compose-up:
    docker compose -f backend/docker-compose.yml up -d

# Stop and remove Redis + Postgres
compose-down:
    docker compose -f backend/docker-compose.yml down

# Follow Redis + Postgres logs
compose-logs:
    docker compose -f backend/docker-compose.yml logs -f

# --- Dashboard ---

# Install dashboard dependencies
[working-directory: 'dashboard']
ui-setup:
    npm install

# Run the Vite dev server
[working-directory: 'dashboard']
ui-dev:
    npm run dev

# Type-check and build the dashboard
[working-directory: 'dashboard']
ui-build:
    npm run build
