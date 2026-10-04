PYTHON := venv/bin/python
PIP := venv/bin/pip
APP := Src.app:app

.PHONY: install run test test-cov compile clean

install:
	python3 -m venv venv
	$(PIP) install -r requirements.txt

run:
	ENVIRONMENT=development $(PYTHON) -m uvicorn $(APP) --host 0.0.0.0 --port 8000 --reload

test:
	ENVIRONMENT=test $(PYTHON) -m pytest

test-cov:
	ENVIRONMENT=test $(PYTHON) -m pytest --cov=Src --cov-report=term-missing

compile:
	$(PYTHON) -m compileall Src

clean:
	find -type d -name __pycache__ -prune -exec rm -rf {} +
	find Src -type f -name '*.pyc' -delete
	find -type f -name '*.sqlite' -delete
	find -type f -name '.coverage' -delete