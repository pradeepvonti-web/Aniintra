SHELL := /bin/bash
export NEXT_TELEMETRY_DISABLED := 1
PY := .venv/bin/python
.PHONY: doctor bootstrap migrate seed-demo dev check build e2e smoke integration contracts
doctor:
	@node -v && pnpm -v && uv --version && python3 --version
bootstrap:
	uv sync --frozen
	pnpm install --frozen-lockfile --ignore-scripts
migrate:
	$(PY) -m services.api.tools migrate
seed-demo:
	$(PY) -m services.api.tools seed
dev:
	@trap 'kill $$api 2>/dev/null || true' EXIT; .venv/bin/uvicorn services.api.main:app --host 127.0.0.1 --port 8000 & api=$$!; pnpm --filter @aniintra/web dev
contracts:
	$(PY) -m scripts.contract
check:
	.venv/bin/ruff check services tests scripts
	.venv/bin/ruff format --check services tests scripts
	$(PY) -m scripts.contract --check
	pnpm --filter @aniintra/web exec next typegen
	pnpm --filter @aniintra/web check
	$(PY) -m pytest -q tests/test_care.py tests/test_import.py tests/test_family.py
integration:
	@test -n "$$DATABASE_URL" || { echo 'Set DATABASE_URL to a disposable PostgreSQL database named ani_ci'; exit 1; }
	$(PY) -m pytest -q tests/test_pg.py
build:
	pnpm --filter @aniintra/web build
e2e: build
	bash scripts/e2e.sh
smoke: check data-test e2e

.PHONY: data-test
data-test:
	.venv/bin/ruff check data
	.venv/bin/ruff format --check data
	$(PY) -m pytest -q tests/test_lake.py

.PHONY: lake-demo
lake-demo:
	$(PY) -m data.aniintra.src.local
