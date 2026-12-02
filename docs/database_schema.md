# Schéma de la base de données

Ce document décrit le schéma de la base de données utilisé par le projet ConsoBat. Le projet utilise une base de données PostgreSQL pour stocker les données des bâtiments et les résultats des prédictions.

## Diagramme de relation entité-association (ERD)

Le diagramme suivant représente la structure principale des tables.

```mermaid
erDiagram
    BUILDING_DATA {
        int ose_building_id PK
        int data_year
        string building_type
        string primary_property_type
        string property_name
        string address
        string city
        string state
        string tax_parcel_id
        int council_district_code
        string neighborhood
        float latitude
        float longitude
        int year_built
        int number_of_floors
        float property_gfa_total
        float property_gfa_parking
        float property_gfa_buildings
        string compliance_status
        string zip_code
        float number_of_buildings
        string list_of_all_property_use_types
        string largest_property_use_type
        float largest_property_use_type_gfa
        string second_largest_property_use_type
        float second_largest_property_use_type_gfa
        string third_largest_property_use_type
        float third_largest_property_use_type_gfa
        float energy_star_score
        float site_eui_kBtu_sf
        float site_eui_wn_kBtu_sf
        float source_eui_kBtu_sf
        float source_eui_wn_kBtu_sf
        float site_energy_use_kBtu
        float site_energy_use_wn_kBtu
        float steam_use_kBtu
        float electricity_kWh
        float electricity_kBtu
        float natural_gas_therms
        float natural_gas_kBtu
        boolean default_data
        string comments
        string outlier
        float total_ghg_emissions
        float ghg_emissions_intensity
    }

erDiagram
    CLEANED_DATA {
        int ose_building_id PK
        int data_year
        string primary_property_type
        string neighborhood
        float latitude
        float longitude
        int year_built
        float number_of_buildings
        int number_of_floors
        float property_gfa_total
        float property_gfa_parking
        float property_gfa_buildings
        string compliance_status
        string list_of_all_property_use_types
        string largest_property_use_type
        float largest_property_use_type_gfa
        string second_largest_property_use_type
        float second_largest_property_use_type_gfa
        string third_largest_property_use_type
        float third_largest_property_use_type_gfa
        float site_energy_use_wn_kbtu
        float steam_use_kbtu
        float electricity_kbtu
        float natural_gas_kbtu
        string outlier
        float total_ghg_emissions
        int mono_multi_usage
    }


    MODEL_METRICS {
        string target PK
        float r2_train
        float r2_train_std
        float rmse_train
        float rmse_train_std
        float mae_train
        float mae_train_std
        float r2_test
        float rmse_test
        float mae_test
        timestamp timestamp PK
    }

    PREDICTION_HISTORY {
        int id SERIAL PK
        float predicted_value
        jsonb input_data
        float uncertainty_std
        timestamp timestamp
    }

    ERROR_LOGS {
        int id PK
        timestamp timestamp
        string task_name
        string error_message
        string traceback
        string target_table
    }

    OUTLIERS {
        string detection_date
        ...
    }

    BUILDING_DATA ||--|| CLEANED_DATA : "est nettoyée en"
    BUILDING_DATA ||--o{ PREDICTION_HISTORY : "fait l'objet de"
    MODEL_METRICS ||--o{ BUILDING_DATA : "est liée à"
```

## Description des tables

### `BUILDING_DATA` (Données brutes)
Cette table stocke les données brutes importées à partir de fichiers CSV. Elle contient tous les champs définis dans le `BuildingSchema`.

### `CLEANED_DATA` (Données nettoyées)
Cette table contient les données traitées et nettoyées, spécifiquement préparées pour les modèles d'apprentissage automatique. Elle inclut les variables cibles :
- `site_energy_use_wn_kbtu`
- `total_ghg_emissions`

Elle contient également des variables dérivées:
- `mono_multi_usage` : Indique si le bâtiment a un ou plusieurs types d'usage.
- `compliance_status_mapped` : Statut de conformité transformé (ex: 'Bien', 'Mauvais_high', etc.).
- `year_decade` : Décennie de construction (ex: '2010s').
- `usage_...` : Colonnes pivotées représentant la part de chaque type d'usage dans la GFA.

note :compliance_status_mapped, year_decade et usage_Type_* sont des features dérivées produites par create_features() au moment de l'entraînement / de la prédiction. Elles ne sont pas stockées en BDD.

### `MODEL_METRICS` (Métriques de performance)
Cette table stocke les résultats des évaluations de performance (validation croisée et test) pour chaque modèle entraîné.

- **Colonnes** :
    - `target` (string) : La variable cible (ex: `site_energy_use_wn_kbtu`).
    - `r2_train` / `r2_train_std` : Coefficient de détermination et son écart-type sur l'ensemble d'entraînement.
    - `rmse_train` / `rmse_train_std` : Erreur quadratique moyenne et son écart-type sur l'ensemble d'entraînement.
    - `mae_train` / `mae_train_std` : Erreur absolue moyenne et son écart-type sur l'ensemble d'entraînement.
    - `r2_test` : Coefficient de détermination sur l'ensemble de test.
    - `rmse_test` : Erreur quadratique moyenne sur l'ensemble de test.
    - `mae_test` : Erreur absolue moyenne sur l'ensemble de test.
    - `timestamp` : Date et heure de l'enregistrement des métriques.

### `PREDICTION_HISTORY` (Historique des prédictions)
Cette table stocke l'historique des prédictions effectuées par l'API.

- **Colonnes** :
    - `prediction_id` (int) : Identifiant unique de la prédiction. SERIAL PK
    - `predicted_value` (float) : La valeur prédite.
      (input_data JSONB, uncertainty_std FLOAT)
    - `timestamp` (timestamp) : Date et heure de la prédiction.
