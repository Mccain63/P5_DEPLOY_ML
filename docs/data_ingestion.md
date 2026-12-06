
# Ingestion de données CSV

## Pipeline

Fichier CSV (externe) │ ▼ POST /upload-csv/?table_name=donnees_batiment │ ▼ BackgroundTasks process_csv_with_schema() │ ├── Lecture chunkée (5 000 lignes) │ ├── sanitize_value() + validate_and_collect() (Pydantic) │ ├── to_sql → staging_donnees_batiment │ └── Upsert (ON CONFLICT ose_building_id) → donnees_batiment │ ▼ run_pipeline("donnees_batiment", "consobat_cleaned") │ ├── extract_data() │ ├── clean_data() │ │ ├── Normalisation (lower, strip) │ │ ├── Filtrage : Nonresidential + Campus/K-12 │ │ ├── mono_multi_usage (nb virgules + 1) │ │ ├── Corrections manuelles (ID 21611, 773, 26532 — année 2016) │ │ ├── handle_outliers_and_negatives() → table Outliers │ │ └── Suppression colonnes inutiles (data leakage) │ └── load_data() → Upsert → consobat_cleaned │ ▼ Erreurs → error_logs (SQL) + fichier errors_{filename}.csv


## Schéma d'entrée (`BuildingSchema`)

Toutes les colonnes du CSV doivent matcher les **alias** Pydantic
exposés dans `API_FastAPI/src/schemas.py`.
Les deux champs obligatoires sont `OSEBuildingID` et `DataYear`.

> Voir la table complète dans [Schéma BDD](database_schema.md).

## Accès

L'endpoint `/upload-csv/` est restreint au rôle **`developer`** (ou `admin`).
Le traitement est **asynchrone** : la réponse est immédiate (202),
le traitement s'exécute en `BackgroundTasks`.
