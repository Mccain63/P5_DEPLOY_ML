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

        CLEANED_DATA {
        int ose_building_id PK
        int data_year
        string primary_property_type
        string city
        string state
        string neighborhood
        float latitude
        float longitude
        int year_built
        int number_of_floors
        float property_gfa_total
        float property_gfa_parking
        float property_gfa_buildings
        string compliance_status
        float number_of_buildings
        string largest_property_use_type
        float largest_property_use_type_gfa
        float site_energy_use_wn_kbtu
        float steam_use_kbtu
        float electricity_kbtu
        float natural_gas_kbtu
        float total_ghg_emissions
        string outlier
        float mono_multi_usage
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
        timestamp timestamp
    }
    
    PREDICTION_LOGS {
        int id PK
        timestamp timestamp
        string target
        jsonb input_data
        float prediction
        float uncertainty_std
    }
    BUILDING_DATA ||--|| CLEANED_DATA : "est nettoyée en"

    MODEL_METRICS ||--o{ PREDICTION_LOGS : "est suivie par"
```

## Description des tables

### `donnees_batiment` (Données brutes)
Cette table stocke les données brutes importées à partir de fichiers CSV. Elle contient tous les champs définis dans le `BuildingSchema`.

### `consobat_cleaned` (Données nettoyées)
Cette table contient les données traitées et nettoyées, spécifiquement préparées pour les modèles d'apprentissage automatique. Elle inclut les variables cibles :
- `site_energy_use_wn_kbtu`
- `total_ghg_emissions`

### `model_metrics` (Métriques de performance)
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

### `prediction_logs` (Historique des prédictions)
Cette table stocke chaque prédiction effectuée via l'API pour permettre un audit et une analyse de la dérive du modèle (drift).
- `target` : La variable prédite.
- `input_data` : Les données d'entrée de l'utilisateur (stockées en format JSON).
- `prediction` : La valeur retournée par le modèle.
- `uncertainty_std` : L'écart-type (incertitude) calculé.
