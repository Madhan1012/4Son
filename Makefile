.PHONY: start setup backend frontend serve serve-tailnet seed seed-sql seed-sd seed-shell import import-sql import-sd import-shell test build

VENV_PY := backend/.venv/bin/python
VENV_PIP := backend/.venv/bin/pip
BACKEND_PORT ?= 6000
FRONTEND_PORT ?= 6001
TAILSCALE_HTTPS_PORT ?= 443

start:
	FOURSON_BACKEND_PORT=$(BACKEND_PORT) FOURSON_FRONTEND_PORT=$(FRONTEND_PORT) ./start.sh

setup:
	python3 -m venv backend/.venv
	$(VENV_PIP) install -r backend/requirements.txt
	npm install --prefix frontend

backend:
	$(VENV_PY) -c "from backend.database import init_db; init_db(seed_if_empty=True)"
	$(VENV_PY) -m uvicorn backend.main:app --host 127.0.0.1 --port $(BACKEND_PORT) --reload

frontend:
	VITE_API_PORT=$(BACKEND_PORT) VITE_PORT=$(FRONTEND_PORT) npm run dev --prefix frontend

serve: build
	$(VENV_PY) -c "from backend.database import init_db; init_db(seed_if_empty=True)"
	FOURSON_BACKEND_PORT=$(BACKEND_PORT) $(VENV_PY) -m uvicorn backend.main:app --host 127.0.0.1 --port $(BACKEND_PORT)

serve-tailnet: build
	FOURSON_BACKEND_PORT=$(BACKEND_PORT) FOURSON_TAILSCALE_HTTPS_PORT=$(TAILSCALE_HTTPS_PORT) ./serve-tailnet.sh

seed:
	$(VENV_PY) -m backend.scripts.import_problems --replace data/4son_200_problems.json

seed-sql:
	$(VENV_PY) -m backend.scripts.import_sql_problems --replace data/4son_100_sql_problems.json

seed-sd:
	$(VENV_PY) -m backend.scripts.import_system_design --replace data/4son_system_design_20.json

seed-shell:
	$(VENV_PY) -m backend.scripts.import_shell_problems --replace data/4son_100_bash_problems.json data/4son_40_git_problems.json

import:
	@if [ -z "$(FILE)" ]; then echo "Usage: make import FILE=path/to/problems.json"; exit 1; fi
	$(VENV_PY) -m backend.scripts.import_problems $(FILE)

import-sql:
	@if [ -z "$(FILE)" ]; then echo "Usage: make import-sql FILE=path/to/sql_problems.json"; exit 1; fi
	$(VENV_PY) -m backend.scripts.import_sql_problems --replace $(FILE)

import-sd:
	@if [ -z "$(FILE)" ]; then echo "Usage: make import-sd FILE=path/to/sd_problems.json"; exit 1; fi
	$(VENV_PY) -m backend.scripts.import_system_design --replace $(FILE)

import-shell:
	@if [ -z "$(FILE)" ]; then echo "Usage: make import-shell FILE=path/to/shell_problems.json"; exit 1; fi
	$(VENV_PY) -m backend.scripts.import_shell_problems $(FILE)

test:
	$(VENV_PY) -m pytest backend/tests -v

build:
	npm run build --prefix frontend
