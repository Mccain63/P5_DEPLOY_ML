# Schéma de la base de données

Base **PostgreSQL 15+** — schéma principal : **`P5_DEPLOY_ML`**.

Toutes les tables sont créées automatiquement par `setup_everything()`
(`API_FastAPI/src/setup_database.py`) au démarrage de l'API (lifespan)
ou via `make db_init`.

---

## 1. Vue d'ensemble

| Table | Rôle | Clé primaire |
|---|---|---|
| `donnees_batiment` | Données brutes (CSV) | `ose_building_id` |
| `consobat_cleaned` | Données nettoyées (prêtes pour le ML) | `ose_building_id` |
| `model_metrics` | Métriques d'entraînement / test par cible | `(target, timestamp)` |
| `prediction_logs` | Historique des prédictions API | `id` (SERIAL) |
| `error_logs` | Journal des erreurs en tâche de fond | `id` (SERIAL) |
| `users` | Comptes & rôles (auth JWT) | `id` (SERIAL) |
| `Outliers` | Lignes écartées par le pipeline ETL | *(aucune PK, append)* |
| `staging_donnees_batiment` | **Transitoire** — créée/détruite lors de l'upload CSV | `ose_building_id` |

> **`staging_donnees_batiment`** n'est **pas** une table persistante :
> elle est créée par `to_sql(if_exists='replace')` puis supprimée
> (`DROP TABLE`) après l'upsert vers `donnees_batiment`.
> Elle n'apparaît que durant le traitement d'un fichier CSV.

---

## 2. Diagramme ERD (Mermaid)

```mermaid
erDiagram
    %% ──────────────────────────────────────────────
    %%  DONNÉES BÂTIMENTS
    %% ──────────────────────────────────────────────
    donnees_batiment {
        bigint   ose_building_id        PK
        int      data_year
        string   building_type
        string   primary_property_type
        string   property_name
        string   address
        string   city
        string   state
        string   zip_code
        string   tax_parcel_id
        int      council_district_code
        string   neighborhood
        float    latitude
        float    longitude
        int      year_built
        int      number_of_floors
        float    number_of_buildings
        float    property_gfa_total
        float    property_gfa_parking
        float    property_gfa_buildings
        string   compliance_status
        string   list_of_all_property_use_types
        string   largest_property_use_type
        float    largest_property_use_type_gfa
        string   second_largest_property_use_type
        float    second_largest_property_use_type_gfa
        string   third_largest_property_use_type
        float    third_largest_property_use_type_gfa
        string   years_energy_star_certified
        float    energy_star_score
        float    site_eui_kBtu_sf
        float    site_eui_wn_kBtu_sf
        float    source_eui_kBtu_sf
        float    source_eui_wn_kBtu_sf
        float    site_energy_use_kBtu
        float    site_energy_use_wn_kbtu
        float    steam_use_kBtu
        float    electricity_kWh
        float    electricity_kBtu
        float    natural_gas_therms
        float    natural_gas_kBtu
        boolean  default_data
        string   comments
        string   outlier
        float    total_ghg_emissions
        float    ghg_emissions_intensity
    }

    consobat_cleaned {
        bigint   ose_building_id        PK
        int      data_year
        string   primary_property_type
        string   neighborhood
        float    latitude
        float    longitude
        int      year_built
        float    number_of_buildings
        int      number_of_floors
        float    property_gfa_total
        float    property_gfa_parking
        float    property_gfa_buildings
        string   compliance_status
        string   list_of_all_property_use_types
        string   largest_property_use_type
        float    largest_property_use_type_gfa
        string   second_largest_property_use_type
        float    second_largest_property_use_type_gfa
        string   third_largest_property_use_type
        float    third_largest_property_use_type_gfa
        float    site_energy_use_wn_kbtu
        float    steam_use_kbtu
        float    electricity_kbtu
        float    natural_gas_kbtu
        string   outlier
        float    total_ghg_emissions
        int      mono_multi_usage
    }

    %% ──────────────────────────────────────────────
    %%  UTILISATEURS & AUTH
    %% ──────────────────────────────────────────────
    users {
        int      id                     PK
        string   username               UK
        string   hashed_password        "bcrypt"
        boolean  is_active              "default TRUE"
        string   role                   "admin|developer|user"
        boolean  password_reset_required "default TRUE"
    }

    %% ──────────────────────────────────────────────
    %%  MODÈLE & MÉTRIQUES
    %% ──────────────────────────────────────────────
    model_metrics {
        string   target                 PK
        timestamp timestamp            PK
        float    r2_train
        float    r2_train_std
        float    rmse_train
        float    rmse_train_std
        float    mae_train
        float    mae_train_std
        float    r2_test
        float    rmse_test
        float    mae_test
    }

    %% ──────────────────────────────────────────────
    %%  LOGS
    %% ──────────────────────────────────────────────
    prediction_logs {
        int      id                     PK  "SERIAL"
        timestamp timestamp
        string   target                 "50 chars"
        jsonb    input_data
        float    prediction
        float    uncertainty_std
        int      user_id                FK
    }

    error_logs {
        int      id                     PK  "SERIAL"
        timestamp timestamp
        string   task_name              "255 chars"
        text     error_message
        text     traceback
        string   target_table           "255 chars"
    }

    %% ──────────────────────────────────────────────
    %%  OUTLIERS (snapshots ETL)
    %% ──────────────────────────────────────────────
    Outliers {
        int      osb_building_id
        int      data_year
        string   outlier
        float    electricity_kbtu
        float    natural_gas_kbtu
        float    steam_use_kbtu
        int      number_of_buildings
        int      number_of_floors
        string   detection_date         "TIMESTAMP"
    }

    %% ══════════════════════════════════════════════
    %%  RELATIONS
    %% ══════════════════════════════════════════════

    %% ETL : 1-1 par ose_building_id (transformation, pas de FK SQL)
    donnees_batiment ||--|| consobat_cleaned : "ETL (1-1 via ose_building_id)"

    %% Prédiction : 1 utilisateur → N prédictions (FK logique)
    users ||--o{ prediction_logs : "user_id FK"

    %% Métriques : 1 cible × 1 timestamp → 1 ligne
    model_metrics ||--o{ consobat_cleaned : "entraîné sur"

    %% Erreurs : target_table référence le nom de table (VARCHAR, pas FK)
    error_logs }o--|| donnees_batiment : "target_table (nom, pas FK)"

    %% Outliers : snapshot des lignes écartées par l'ETL
    consobat_cleaned |o--o{ Outliers : "lignes écartées"
```
Note sur les relations : les flèches ETL et target_table représentent des liens logiques (même clé métier / même nom de table). Seule la relation users → prediction_logs est une vraie FK (colonne user_id INTEGER). PostgreSQL n'applique pas de REFERENCES sur target_table car ce champ contient des noms de tables (chaînes), pas des IDs.


## 3. Description des tables
### 3.1 donnees_batiment — Données brutes
Créée à partir du schéma Pydantic BuildingSchema (API_FastAPI/src/schemas.py) via create_table_from_pydantic().
```
PK : ose_building_id (BIGINT, NOT NULL)
Upsert : ON CONFLICT (ose_building_id) DO UPDATE SET … lors de l'import CSV (via la table transitoire staging_donnees_batiment).
Toutes les colonnes optionnelles acceptent NULL.
Les alias CSV (ex. OSEBuildingID → ose_building_id) sont résolus par Pydantic (populate_by_name=True).
```
### 3.2 consobat_cleaned — Données nettoyées
Créée par setup_everything() avec un CREATE TABLE IF NOT EXISTS explicite (25 colonnes). Peuplée par run_pipeline().

Colonnes cibles pour le ML :

- site_energy_use_wn_kbtu
- total_ghg_emissions

Colonnes dérivées stockées en BDD :

- mono_multi_usage (INTEGER) : nombre d'usages (list_of_all_property_use_types.count(',') + 1).
Colonnes dérivées NON stockées (produites par create_features() à l'exécution, pas en BDD) :

- compliance_status_mapped : mapping métier (Bien, Bien_ancien, Mauvais_high, Mauvais_low, erreur, autre).
- year_decade : décennie de construction (ex. 2010s).
- usage_Type_{Catégorie} : colonnes pivotées (GFA par type d'usage).
⚠️ Ces trois familles de features sont calculées à la volée par create_features() pendant l'entraînement et la prédiction. Elles n'apparaissent pas dans le schéma SQL.

## 3.3 model_metrics — Métriques de performance
Clé composite : (target, timestamp). Une ligne est insérée par train_and_save() pour chaque cible à chaque entraînement.

|Colonne	|Type	|Description|
|---|---|---|
|target	|VARCHAR(50)	|Cible : site_energy_use_wn_kbtu ou total_ghg_emissions|
|timestamp	|TIMESTAMP	|Date/heure de l'entraînement (DEFAULT CURRENT_TIMESTAMP)|
|r2_train	|FLOAT	|R² moyen (CV 5-fold)|
|r2_train_std	|FLOAT	|Écart-type du R² (CV)|
|rmse_train	|FLOAT	|RMSE moyen (CV)|
|rmse_train_std	|FLOAT	|Écart-type du RMSE (CV)|
|mae_train	|FLOAT	|MAE moyen (CV)|
|mae_train_std	|FLOAT	|Écart-type du MAE (CV)|
|r2_test	|FLOAT	|R² sur l'ensemble de test (20 %)|
|rmse_test	|FLOAT	|RMSE sur le test|
|mae_test	|FLOAT	|MAE sur le test|

## 3.4 prediction_logs — Historique des prédictions
Chaque appel à POST /predict insère une ligne via log_prediction_to_db() (BackgroundTask).

|Colonne	|Type	|Description|
|---|---|---|
|id	|SERIAL PK	|Identifiant auto-incrementé|
|timestamp	|TIMESTAMP	|Date/heure de la prédiction|
|target	|VARCHAR(50)	|Cible prédite|
|input_data	|JSONB	|Payload complet envoyé par le client|
|prediction	|FLOAT	|Valeur prédite (échelle originale)|
|uncertainty_std	|FLOAT	|Écart-type des 200 arbres|
|user_id	|INTEGER|	ID de l'utilisateur qui a appelé l'API|

La relation user_id → users.id est une FK logique (non contrainte par SQL, mais vérifiée en application).

### 3.5 error_logs — Journal des erreurs
Insérée par log_error_to_db() en cas d'exception pendant le traitement asynchrone (upload CSV, nettoyage).

|Colonne|	Type|	Description|
|---|---|---|
|id	|SERIAL PK	|Identifiant auto-incrementé|
|timestamp	|TIMESTAMP|	Date/heure de l'erreur|
|task_name	|VARCHAR(255)	|Nom de la tâche (ex. process_and_clean)|
|error_message|	TEXT	|Message d'erreur|
|traceback	|TEXT|	Stack trace complète|
|target_table|	VARCHAR(255)	|Table concernée (ex. donnees_batiment)|

target_table est un nom de table (chaîne), pas une FK. Consultable via GET /errors/ (rôle developer+).

### 3.6 users — Comptes & rôles
|Colonne|	Type|	Description|
|---|---|---|
|id	|SERIAL PK	|Identifiant auto-incrementé|
|username	|VARCHAR(50)	|UK Nom unique|
|hashed_password	|TEXT	|Haché bcrypt (passlib)|
|is_active	|BOOLEAN	|DEFAULT TRUE — désactivation par l'admin|
|role	|VARCHAR(20)	|admin (3) / developer (2) / user (1)|
|password_reset_required	|BOOLEAN	|DEFAULT TRUE — bloque l'API si TRUE|
Voir Authentification & Rôles pour le flux complet.

### 3.7 Outliers — Snapshots ETL
Créée dynamiquement par handle_outliers_and_negatives() dans clean_consobat_data.py via to_sql(if_exists='append'). Contient les lignes avant clipping (traçabilité).

|Colonne|	Type|	Description|
|---|---|---|
|(colonnes du DataFrame source)|	—|	Miroir de consobat_cleaned|
|detection_date	|TIMESTAMP	|Date de détection|
Cette table n'a pas de PK (mode append). Elle peut croître indéfiniment ; un purge périodique est recommandé.

### 3.8 staging_donnees_batiment — Table transitoire
Créée par process_csv_with_schema() lors de l'upload CSV :

to_sql(staging_table, if_exists='replace')   ← premier chunk
to_sql(staging_table, if_exists='append')    ← chunks suivants
INSERT … SELECT … FROM staging ON CONFLICT   ← upsert atomique
DROP TABLE staging_donnees_batiment          ← nettoyage
Elle n'existe pas en dehors du traitement d'un fichier. En cas d'exception, un DROP TABLE IF EXISTS est tenté dans le finally.

## 4. Flux de données (résumé)
CSV externe
    │
    ▼  POST /upload-csv/  (rôle developer)
    │
    staging_donnees_batiment  ←── transitoire
    │
    ▼  Upsert ON CONFLICT(ose_building_id)
    │
    donnees_batiment
    │
    ▼  run_pipeline() : extract → clean → load
    │
    consobat_cleaned  ──────►  Outliers  (lignes écartées)
    │
    ▼  train_and_save()
    │
    model_metrics  (SQL)  +  models/*.joblib  (disque)
    │
    ▼  POST /predict  (rôle user+)
    │
    prediction_logs  ──►  user_id  →  users

## 5. Notes de conception
|Décision	|Justification|
|---|---|
|ose_building_id comme PK unique sur donnees_batiment / consobat_cleaned	|Permet l'upsert idempotent (ON CONFLICT)|
|model_metrics avec PK composite (target, timestamp)	|Historique complet : plusieurs entraînements par cible|
|input_data en JSONB (pas TEXT)	|Requêtes futures sur le contenu sans dé-sérialisation|
|target_table en error_logs est un VARCHAR (pas FK)	|Il référence des noms de tables, pas des IDs|
|Outliers sans PK, mode append	|Traçabilité simple ; purge périodique recommandée|
|staging_donnees_batiment transitoire	|Isolation du traitement : rollback complet en cas d'erreur|
|hashed_password en TEXT (pas VARCHAR)	|La taille bcrypt (60 chars) varie avec la version|
|role en VARCHAR (pas ENUM)	|Flexibilité : ajout de rôles sans migration|
