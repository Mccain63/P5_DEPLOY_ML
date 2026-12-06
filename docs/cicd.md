# CI/CD — GitHub Actions

## Deux workflows

| Fichier | Déclencheur | Rôle |
|---|---|---|
| `CI_Feature.yml` | `push` sur `feature/**` / PR vers `develop` | Lint + tests + coverage |
| `CD_Main.yml` | `push` / PR vers `main` | Integration tests → train → validate → deploy |

---

## CI — Feature branches (`CI_Feature.yml`)

job: quality-check runs-on: ubuntu-latest services: postgres:16-alpine (port 5432) env: DATABASE_URL=postgresql://postgres:postgres@localhost:5432/P5_DEPLOY_ML

steps:

1. checkout 
2. setup-python 3.12 
3. pip install -r requirements.txt + pytest + pytest-cov + flake8 + psycopg[binary]
4. Wait for PostgreSQL (pg_isready × 30 tentatives)
5. Init schema (SQL) + seed 10 lignes dans consobat_cleaned 
6. flake8 (E9, F63, F7, F82)
7. pytest --cov → coverage.xml + junitxml 
8. upload-artifact: coverage-report (7 j), pytest-results (7 j)

## CD — Main (`CD_Main.yml`)

job: integration-tests services: postgres:15 pytest tests/ (DATABASE_URL injectée via secrets)

job: train_and_validate (needs: integration-tests, if: ref == main) services: postgres:15

1. python train_model.py (2 cibles)

2. python validate_model.py (R² ≥ 0.40, sinon échec)

3. upload-artifact: production-models (models/)

4. Deploy to production (S3 / MLflow / Azure)

---

## Secrets GitHub Actions

| Secret | Valeur par défaut | Utilisé dans |
|---|---|---|
| `DB_USER` | `postgres` | CI + CD |
| `DB_PASSWORD` | *(à définir)* | CI + CD |
| `DB_NAME` | `P5_DEPLOY_ML` | CI + CD |

Configurer via **Settings → Secrets and variables → Actions**.

---

## Schéma du pipeline

┌─────────────────────────────────────────────────────────────────┐ │ feature/* ──push──▶ CI_Feature.yml │ │ ──▶ lint → tests → coverage → artifacts │ │ ──▶ PR vers develop / main │ │ │ │ main ──push──▶ CD_Main.yml │ │ ──▶ integration-tests │ │ ──▶ train_and_validate │ │ ──▶ upload models/ │ │ ──▶ deploy (S3 / MLflow / Azure) │ └─────────────────────────────────────────────────────────────────┘

