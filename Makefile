.PHONY: start setup backend frontend seed import test build

VENV_PY := backend/.venv/bin/python
VENV_PIP := backend/.venv/bin/pip

start:
	./start.sh

setup:
	python3 -m venv backend/.venv
	$(VENV_PIP) install -r backend/requirements.txt
	npm install --prefix frontend

backend:
	$(VENV_PY) -c "from backend.database import init_db; init_db(seed_if_empty=True)"
	$(VENV_PY) -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload

frontend:
	npm run dev --prefix frontend

seed:
	$(VENV_PY) -m backend.scripts.import_problems data/seed_sample.json

import:
	@if [ -z "$(FILE)" ]; then echo "Usage: make import FILE=path/to/problems.json"; exit 1; fi
	$(VENV_PY) -m backend.scripts.import_problems $(FILE)

test:
	$(VENV_PY) -m pytest backend/tests -v

build:
	npm run build --prefix frontend
