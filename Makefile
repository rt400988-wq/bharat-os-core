.PHONY: install frontend test benchmark run

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt
	npm install

frontend:
	npm run build

test:
	.venv/bin/pytest -q

benchmark:
	.venv/bin/python benchmarks/evaluate.py

run: frontend
	.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 3000
