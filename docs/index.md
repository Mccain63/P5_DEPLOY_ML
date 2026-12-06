# ConsoBat — Prédiction de la consommation d'énergie

ConsoBat est un projet d'apprentissage automatique qui prédit simultanément :

- **`site_energy_use_wn_kbtu`** — consommation énergétique du site (kBtu)
- **`total_ghg_emissions`** — émissions de gaz à effet de serre (tonnes CO₂e)

pour les **bâtiments non résidentiels** de la ville de **Seattle (WA)**, à partir des données publiées par la ville (Programme *Office of Sustainability & Environment*).

---

## 🧭 Architecture en un coup d'œil

┌─────────────────────────────────────────────────────────────────────┐ │ CLIENT (curl / Python / Swagger) │ │ POST /token → Bearer JWT → POST /predict / GET /metrics/… │ └──────────────────────────────┬──────────────────────────────────────┘ │ HTTPS / HTTP ▼ ┌──────────────────────────────────────────────────────────────────────┐ │ FastAPI (API_FastAPI/src/main.py :8080) │ │ • Auth JWT + rôles (admin / developer / user) │ │ • /predict / /train_all / /upload-csv / /metrics / /errors│ │ • Chargement des modèles .joblib en mémoire (lifespan) │ └─────────┬──────────────────────────────────────┬────────────────────┘ │ │ ▼ ▼ ┌─────────────────────┐ ┌──────────────────────────────┐ │ PostgreSQL │ │ Modèles .joblib (disque) │ │ • donnees_batiment │ │ • consobat_model_.joblib │ │ • consobat_cleaned │ │ • feature_cols_.joblib │ │ • model_metrics │ │ • col_types_.joblib │ │ • prediction_logs │ │ • final_features_.txt │ │ • error_logs │ └──────────────────────────────┘ │ • users │ │ • Outliers │ └─────────────────────┘


---

## 📁 Structure du dépôt

| Dossier / fichier | Rôle |
|---|---|
| `API_FastAPI/` | Service web FastAPI (endpoints, auth, schemas) |
| `Load_CSV_to_SQL/` | Ingestion CSV → PostgreSQL + pipeline de nettoyage ETL |
| `Modeling_Train_Predict/` | Feature engineering, entraînement, validation |
| `models/` | Artefacts `.joblib` (modèles + métadonnées) |
| `notebooks/` | Jupyter (EDA, prototypage) |
| `tests/` | Suite pytest (API, cleaning, training, import, DB) |
| `Makefile` | Cibles d'automatisation |
| `conftest.py` | Fixtures pytest + `sys.path` |
| `pyproject.toml` | Dépendances, configuration pytest, packaging |
| `.github/workflows/` | CI (feature branches) + CD (main) |
| `docs/` | Cette documentation (MkDocs) |

---

## 🛠️ Stack technique

| Domaine | Outils |
|---|---|
| Langage | **Python ≥ 3.12** |
| Web | **FastAPI** + **Uvicorn** |
| BDD | **PostgreSQL 15+** via **SQLAlchemy** |
| ML | **scikit-learn** (RandomForestRegressor + ColumnTransformer) |
| Sérialisation | **Joblib** |
| Auth | **python-jose** (JWT) + **passlib/bcrypt** |
| Data | **Pandas**, **NumPy** |
| Env | **uv** (recommandé) ou **pip / venv** |
| Tests | **pytest** + **pytest-cov** + **flake8 / ruff** |
| CI/CD | **GitHub Actions** |
| Docs | **MkDocs Material** |

---

## 📖 Navigation rapide

| Je suis… | → |
|---|---|
| **Développeur** | [Workflow développeur](developer-workflow.md) |
| **Utilisateur** (prédictions) | [Workflow utilisateur](user-workflow.md) |
| **Nouveau sur le projet** | [Installation macOS](install_macos.md) / [Windows](install_windows.md) |
| **Admin** (gestion users) | [Auth & rôles](auth.md) |
