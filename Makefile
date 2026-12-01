.PHONY: dev test frontend

dev:
	FNM_DATA_DIR=.dev-data .venv/bin/fnmctl dev --history-days 7

test:
	.venv/bin/pytest -q

frontend:
	cd frontend && npm ci && npm run build
