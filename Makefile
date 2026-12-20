.PHONY: start setup backend frontend seed seed-sql import import-sql test build

VENV_PY := backend/.venv/bin/python
VENV_PIP := backend/.venv/bin/pip
BACKEND_PORT ?= 6020
FRONTEND_PORT ?= 6021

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

seed:
	$(VENV_PY) -m backend.scripts.import_problems --replace data/4son_200_problems.json

seed-sql:
	$(VENV_PY) -m backend.scripts.import_sql_problems --replace data/4son_100_sql_problems.json

import:
	@if [ -z "$(FILE)" ]; then echo "Usage: make import FILE=path/to/problems.json"; exit 1; fi
	$(VENV_PY) -m backend.scripts.import_problems $(FILE)

import-sql:
	@if [ -z "$(FILE)" ]; then echo "Usage: make import-sql FILE=path/to/sql_problems.json"; exit 1; fi
	$(VENV_PY) -m backend.scripts.import_sql_problems --replace $(FILE)

test:
	$(VENV_PY) -m pytest backend/tests -v

build:
	npm run build --prefix frontend
