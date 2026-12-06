# Installation & Configuration — Vue d'ensemble

Ce document présente le **chemin commun** à toutes les plateformes.
Pour les commandes spécifiques, consultez :

- 🍎 [Installation sous macOS](install_macos.md)
- 🪟 [Installation sous Windows (PowerShell)](install_windows.md)

---

## Prérequis système

| Élément | Version minimale | Vérification |
|---|---|---|
| Python | **3.12** | `python --version` / `python3 --version` |
| PostgreSQL | **15** (16 recommandé) | `psql --version` |
| Git | ≥ 2.30 | `git --version` |
| uv *(recommandé)* | ≥ 0.4 | `uv --version` |
| Node.js *(optionnel, pour MkDocs)* | ≥ 18 | `node --version` |

---

## Étape 1 — Cloner le dépôt

```bash
git clone <url_du_depot>
cd P5_DEPLOY_ML
```

## Étape 2 — Créer l'environnement virtuel

Option A — uv (recommandé, ~10× plus rapide)
# Installer uv si absent
curl -LsSf https://astral.sh/uv/install.sh | sh   # macOS / Linux
# ou :
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"  # Windows

# Créer l'env et installer les dépendances
make install-uv
# ou manuellement :
uv venv .venv
uv pip install -r requirements.txt
uv pip install -e .

Option B — pip + venv (stdlib)
make install
# ou manuellement :
python -m venv .venv
# Activer l'env (voir plateformes ci-dessous)
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .

## Étape 3 — Configurer la base de données
Créer (ou éditer) le fichier .env à la racine du projet :
```bash
# ── Format URL directe (le plus simple) ──
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/P5_DEPLOY_ML

# ── OU format JSON ──
# DATABASE_URL={"PG_USER":"postgres","PG_PASSWORD":"postgres","DB_HOST":"localhost","DB_PORT":"5432","DB_NAME":"P5_DEPLOY_ML"}

# ── Identifiants de l'admin seed ──
SEED_ADMIN_USERNAME=admin
SEED_ADMIN_PASSWORD=MonPassSecret123!

# ── URL de l'API (pour le client prédiction) ──
API_URL=http://127.0.0.1:8080
```
Deux formats DATABASE_URL sont acceptés (détectés automatiquement par database.py) :

postgresql://user:pass@host:port/db
{"PG_USER":"…","PG_PASSWORD":"…","DB_HOST":"…","DB_PORT":"…","DB_NAME":"…"}

## Étape 4 — Initialiser la base de données
```bash
make db_init
# Exécute setup_database.py qui crée :
#   • la base P5_DEPLOY_ML (si absente)
#   • tables : donnees_batiment, consobat_cleaned, model_metrics,
#             prediction_logs, error_logs, users, Outliers
```

Puis seeder l'administrateur :
```bash
python seed_users.py
# Crée l'admin depuis SEED_ADMIN_USERNAME / SEED_ADMIN_PASSWORD
```

## Étape 5 — Lancer l'API
```bash
make run
# → uvicorn sur 127.0.0.1:8080 en mode reload
# → lifespan : setup_everything() + load_models_if_exists()
```
Vérifier : http://127.0.0.1:8080/docs (Swagger UI) ou GET / pour le health-check.

## Étape 6 — Entraîner les modèles (obligatoire avant /predict)

```bash
# Via le Makefile
make train

# Ou via l'API (bloquant, peut prendre plusieurs minutes)
curl -X POST http://127.0.0.1:8080/train_all \
  -H "Authorization: Bearer <token_admin>"
```
Cela génère dans models/ :

Fichier	Contenu
consobat_model_{target}.joblib	Pipeline sklearn (preprocessor + RF)
feature_cols_{target}.joblib	X.columns.tolist() (ordre exact)
col_types_{target}.joblib	{"numeric_features": […], "categorical_features": […]}
final_features_{target}.txt	Noms post-get_feature_names_out() (audit)

Cibles Makefile — Récapitulatif

Commande	Rôle
make install	venv + pip (stdlib)
make install-uv	venv + uv (recommandé)
make db_init	Créer les tables PostgreSQL
make run	Lancer l'API (port 8080, reload)
make train	Entraîner les 2 modèles
make test	pytest rapide
make coverage	Couverture HTML + terminal
make ci_local	Réplique locale du CI (lint + test + coverage)
make help	Liste toutes les cibles
