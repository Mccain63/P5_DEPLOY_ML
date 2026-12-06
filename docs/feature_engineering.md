# Documentation du Feature Engineering

Ce document décrit le processus de transformation des données brutes en caractéristiques (features) prêtes pour l'entraînement et la prédiction.

## 1. Variables d'Entrée (Raw Data)

Pour générer les caractéristiques, le module `create_features` nécessite les colonnes suivantes issues de la table `consobat_cleaned` :

| Colonne | Type | Description |
| :--- | :--- | :--- |
| `list_of_all_property_use_types` | string | Liste des usages (séparés par des virgules) |
| `*_kbtu` | float | Consommations énergétiques (steam, electricity, natural_gas) |
| `property_gfa_total` | float | Surface totale (GFA) |
| `property_gfa_parking` | float | Surface parking (GFA) |
| `property_gfa_buildings` | float | Surface bâtiments (GFA) |
| `largest_property_use_type` | string | Type d'usage principal |
| `second_largest_property_use_type` | string | Deuxième type d'usage |
| `third_largest_property_use_type` | string | Troisième type d'usage |
| `neighborhood` | string | Quartier |
| `compliance_status` | string | Statut de conformité |
| `outlier` | string | Indicateur d'anomalie |
| `year_built` | int | Année de construction |

## 2. Transformations Appliquées

### A. Feature Engineering (Nouvelles colonnes)

| Colonne | Type | Description |
| :--- | :--- | :--- |
| `mono_multi_usage` | string | Compte le nombre d'usages (basé sur le nombre de virgules dans `list_of_all_property_use_types`). |
| `usage_Type_{Catégorie}` | float | Valeur de la surface (GFA) pour un type d'usage spécifique (ex: `usage_Type_Residential`). usage_unknown (catégorie par défaut)|
| `compliance_status_mapped` | string | Mapping métier de la conformité : <br> - `Bien` : Compliant & sans anomalie. <br> - `Bien_ancien` : Compliant & sans anomalie (cas spécifique). <br> - `Mauvais_high` : Non-Compliant & anomalie élevée. <br> - `Mauvais_low` : Non-Compliant & anomalie faible. <br> - `erreur` : Statut d'erreur détecté. <br> - `autre` : Autres cas. |
| `year_decade` | string | Décennie de construction (ex: `1990s`). |

### B. Transformations Mathématiques
* **Log Transformation (`np.log1p`)** : Appliquée sur :
    * Toutes les colonnes contenant `gfa` (ex: `property_gfa_total`).
    * Toutes les colonnes d'énergie (`_kbtu`, `_kwh`, `_therms`, `total_ghg`).
* **One-Hot Encoding** :
    * `neighborhood`
    * `year_decade`
    * `compliance_status_mapped`
    * `usage_Type_*` (via le pivotage des usages)

## 3. Variables de Sortie (Model Features)

Le modèle reçoit un vecteur de caractéristiques après l'application du `ColumnTransformer`. Les colonnes suivantes sont utilisées (après exclusion des IDs, des targets et des colonnes brutes supprimées) :

* **Numériques (Standardized) :**
    * `mono_multi_usage`
    * `usage_Type_{Catégorie}`
    * `property_gfa_total` (log)
    * `property_gfa_parking` (log)
    * `property_gfa_buildings` (log)
    * `*_kbtu` (log)
* **Catégorielles (One-Hot) :**
    * `neighborhood_*`
    * `year_decade_*`
    * `compliance_status_mapped_*`

La fonction `create_features()` retourne maintenant **5 valeurs** :

| # | Nom | Type | Description |
|---|---|---|---|
| 1 | `X` | DataFrame | Features typées |
| 2 | `y` | Series / None | Cible |
| 3 | `preprocessor` | ColumnTransformer | Scaler + OneHot |
| 4 | `numeric_features` | list[str] | Colonnes → StandardScaler |
| 5 | `categorical_features` | list[str] | Colonnes → OneHotEncoder |

## 4. Artefacts produits par `train_and_save()`

| Fichier | Contenu |
|---|---|
| `models/consobat_model_{target}.joblib` | Pipeline sklearn (preprocessor + RF) |
| `models/feature_cols_{target}.joblib` | `X.columns.tolist()` (ordre exact) |
| `models/col_types_{target}.joblib` | `{"numeric_features": [...], "categorical_features": [...]}` |
| `models/final_features_{target}.txt` | Noms post-`get_feature_names_out()` (audit) |
| `model_metrics` (BDD) | R², RMSE, MAE (train CV + test) |
