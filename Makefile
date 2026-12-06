#################################################################################
# GLOBALS
#################################################################################

PROJECT_NAME     := P5_DEPLOY_ML
PYTHON_VERSION   := 3.13
PYTHON           := python

#################################################################################
# ENVIRONNEMENT
#################################################################################

## Créer le venv et installer toutes les dépendances
.PHONY: install
install:
	$(PYTHON) -m venv .venv
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements.txt

## (ou avec uv)
.PHONY: install-uv
install-uv:
	uv venv --python $(PYTHON_VERSION)
	uv pip install -r requirements.txt

## Supprimer les artefacts compilés
.PHONY: clean
clean:
	find . -type f -name "*.py[co]" -delete
	find . -type d -name "__pycache__" -delete
	rm -rf htmlcov .coverage .pytest_cache

#################################################################################
# BASE DE DONNÉES
#################################################################################

## Initialiser les tables PostgreSQL (setup_database.py)
.PHONY: db_init
db_init:
	$(PYTHON) -m API_FastAPI.src.setup_database

## Ingestion et nettoyage des données
.PHONY: ingest
ingest:
	$(PYTHON) -m Load_CSV_to_SQL.src.ingest_data
#################################################################################
# LINT / FORMAT
#################################################################################

## Lint (ruff)
.PHONY: lint
lint:
	ruff format --check
	ruff check

## Auto-corriger + formatter
.PHONY: format
format:
	ruff check --fix
	ruff format

#################################################################################
# TESTS / COUVERTURE
#################################################################################

## Tests rapides (sans couverture)
.PHONY: test
test:
	$(PYTHON) -m pytest tests/ -v --tb=short

## Couverture (cohérent avec le CI)
.PHONY: coverage
coverage:
	$(PYTHON) -m pytest tests/ \
		--cov=Load_CSV_to_SQL \
		--cov=Modeling_Train_Predict \
		--cov=API_FastAPI \
		--cov-report=xml \
		--cov-report=term-missing \
		--cov-fail-under=60

## Réplique locale du CI (lint + tests + couverture)
.PHONY: ci_local
ci_local: lint test coverage

#################################################################################
# APPLICATION
#################################################################################

## Lancer l'API (dev, reload)
.PHONY: run
run:
	$(PYTHON) -m uvicorn API_FastAPI.src.main:app \
		--host 127.0.0.1 --port 8080 --reload

## Entraîner les deux modèles
.PHONY: train
train:
	$(PYTHON) -m Modeling_Train_Predict.src.train_model

## Valider R² > 0.40
.PHONY: validate
validate:
	$(PYTHON) -m Modeling_Train_Predict.src.validate_model

#################################################################################
# DOCKER (à créer : Dockerfile + docker-compose.yml)
#################################################################################

.PHONY: docker_build
docker_build:
	docker compose build

.PHONY: docker_up
docker_up:
	docker compose up -d

#################################################################################
# HELP AUTO-DOCUMENTÉ
#################################################################################

.DEFAULT_GOAL := help

define PRINT_HELP_PYSCRIPT
import re, sys
lines = sys.stdin.read()
matches = re.findall(r'^##\s+(.*?)\n([\w-]+):', lines, re.MULTILINE)
print("Available rules:\n")
for desc, target in matches:
    print("  {:20s} {}".format(target, desc))
endef
export PRINT_HELP_PYSCRIPT

.PHONY: help
help:
	@$(PYTHON) -c "$(PRINT_HELP_PYSCRIPT)" < $(MAKEFILE_LIST)
