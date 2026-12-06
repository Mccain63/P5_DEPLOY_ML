# 🛠️ Workflow Développeur

Ce workflow décrit le cycle complet d'un développeur sur le projet ConsoBat :

**code → lint → test → train → CI → merge → CD**.

---

## 1. Préparation de l'espace de travail

### Cloner & brancher

```bash
# macOS / Linux
git clone <url_du_depot>
cd P5_DEPLOY_ML
git checkout -b feature/mon-fonctionnement
```
```
# Windows PowerShell
git clone <url_du_depot>
cd P5_DEPLOY_ML
git checkout -b feature/mon-fonctionnement
```
Activer l'environnement
```
# macOS
source .venv/bin/activate
```
```
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```
## 2. Cycle de développement standard
┌───────────────────────────────────────────────────────────────────┐
│  1. Écrire / modifier le code                                     │
│  2. make lint        →  flake8 / ruff                             │
│  3. make test        →  pytest (tests/ )                          │
│  4. make coverage    →  rapport HTML + terminal                   │
│  5. git commit + git push                                         │
│  6. CI_Feature.yml s'exécute automatiquement (lint + tests)       │
│  7. Ouvre un Pull Request vers develop / main                     │
│  8. Merge → CD_Main.yml : train + validate + deploy               │
└───────────────────────────────────────────────────────────────────┘
### 2.1 Linting
```
make lint
```
ou
```
ruff check .
```
ou
```
flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
```
### 2.2 Tests unitaires
```
make test
```
ou
```
python -m pytest tests/ -v
```
|Fichier de test	|Ce qu'il couvre|
|---|--- |
|tests/test_api.py	|Endpoints FastAPI (predict, train, upload, metrics, errors)|
|tests/test_cleaning.py	|Pipeline ETL (clean_data, filtrage, mono_multi_usage)|
|tests/test_features.py	|create_features() — structure, exclusions, alignment|
|tests/test_training.py	|train_and_save() — artefacts .joblib, métriques|
|tests/test_import.py	|Ingestion CSV (sanitize_value, validate_and_collect)|
|tests/test_database.py	|get_db_engine() — format URL / JSON|

### 2.3 Couverture
```
make coverage
# Génère htmlcov/index.html + rapport terminal
# Seuil recommandé : > 80 %
```
### 2.4 Réplique CI locale
```
make ci_local
# Équivaut à : ruff + pytest --cov --cov-report=xml
```
## 3. Workflow d'ingestion de données (Developer / Admin)
3.1. Upload CSV via l'API
```
curl -X POST "http://127.0.0.1:8080/upload-csv/?table_name=donnees_batiment" \
  -H "Authorization: Bearer <token_dev>" \
  -F "file=@chemin/vers/donnees_batiment.csv"
```
```
# → Réponse 202 : "Traitement lancé en arrière-plan."
# En tâche de fond :
#   a. process_csv_with_schema() → staging → upsert dans donnees_batiment
#   b. run_pipeline() → nettoyage → upsert dans consobat_cleaned
#   c. En cas d'erreur : log dans error_logs (visible via GET /errors/)
```
L'upload est asynchrone (BackgroundTasks). Le développeur peut vérifier le résultat via GET /errors/ ou en relançant le pipeline manuellement.

## 4. Entraînement des modèles

Option A : via le Makefile
```
make train
```
Option B : via l'API (bloquant)
```
curl -X POST http://127.0.0.1:8080/train_all \
  -H "Authorization: Bearer <token_dev>"
```
Option C : script direct
```
python Modeling_Train_Predict/src/train_model.py
```
Ce qui se passe (par cible)
consobat_cleaned (SQL)
    │
    ▼
create_features()  ──→  X, y, preprocessor, numeric_features, categorical_features
    │
    ▼
train_test_split (80/20, seed=42)
    │
    ▼
KFold(5) cross_validate  ──→  r2_train, rmse_train, mae_train (+ std)
    │
    ▼
Pipeline.fit(X_train, y_train)
    │
    ▼
Évaluation test  ──→  r2_test, rmse_test, mae_test
    │
    ▼
Sauvegarde :
  models/consobat_model_{target}.joblib
  models/feature_cols_{target}.joblib
  models/col_types_{target}.joblib
  models/final_features_{target}.txt
  model_metrics (SQL)

Validation (seuil R² ≥ 0.40)
```
python Modeling_Train_Predict/src/validate_model.py

# Renvoie exit 0 si OK, exit 1 sinon (bloquant pour le CD)
```
## 5. Workflow Git & CI/CD
Branches

|Branche	|Rôle|
|---|---|
|main	|Production. Déclenche CD (train + validate + deploy)|
|develop	|Intégration continue|
|feature/*	|Branches de développement. Déclenche CI (lint + tests)|

CI — CI_Feature.yml (feature branches)
```
push / PR  ──→  lint (flake8)  ──→  pytest + coverage  ──→  upload artifacts
CD — CD_Main.yml (main)
push main  ──→  integration-tests (pytest + PG)  ──→  train  ──→  validate (R²≥0.4)
              ──→  upload-artifact (models/)  ──→  deploy (S3/MLflow/Azure)
```
Commit & push
```
git add .
git commit -m "feat: ajouter la gestion du rôle developer dans /upload-csv"
git push origin feature/mon-fonctionnement
```
## 6. Dépannage développeur
|Problème	|Diagnostic	|Action|
|---|---|---|
|503 Service Unavailable sur /predict|	Aucun .joblib dans models/	|make train|
|423 Locked	|password_reset_required = true	|POST /change-password|
|403 Forbidden sur /train_all	|Rôle insuffisant	|Demander à un admin de créer un compte developer|
|500 sur /upload-csv	|Voir GET /errors/	|Corriger le CSV / le schéma|
|Tests ImportError	|sys.path manquant	|Vérifier conftest.py et pyproject.toml (pythonpath)|
|psycopg crash	|Manque psycopg[binary]	|pip install psycopg[binary]|
|R² < 0.40 en validation	|Données insuffisantes / fuite	|Vérifier consobat_cleaned, relancer make train|
