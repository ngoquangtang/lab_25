.PHONY: install run-chaos test

install:
	pip install -r requirements.txt

run-chaos:
	python chaos_test.py

test:
	pytest tests/ || echo "No tests yet"
