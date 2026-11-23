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
* **`mono_multi_usage`** : Compte le nombre d'usages (basé sur le nombre de virgules dans `list_of_all_property_use_types`).
* **`prop_*_use`** : Ratio de chaque source d'énergie par rapport à la cible (ex: `prop_steam_use`).
* **`compliance_status_mapped`** : Mapping catégoriel basé sur `compliance_status` et `outlier` (ex: `Bien`, `Mauvais_high`, `erreur`).
* **`year_decade`** : Binning de l'année de construction par décennies (ex: `1990`, `2000`).

### B. Transformations Mathématiques
* **Log Transformation** : Application de `log1p` sur toutes les colonnes de surface (`GFA`).
* **One-Hot Encoding** :
    * `neighborhood`
    * `year_decade`
    * `largest_property_use_type` (via Weighted One-Hot Encoding)
    * `compliance_status_mapped` (via mapping manuel)

## 3. Variables de Sortie (Model Features)
Le modèle reçoit un vecteur de caractéristiques après l'application du `ColumnTransformer`. Les colonnes suivantes sont utilisées (après exclusion des IDs et des targets) :

* **Numériques (Standardized) :**
    * `mono_multi_usage`
    * `prop_*_use`
    * `property_gfa_total` (log)
    * `property_gfa_parking` (log)
    * `property_gfa_buildings` (log)
    * `year_decade_*` (One-Hot)
* **Catégorielles (One-Hot) :**
    * `neighborhood_*`
    * `Type_*` (Usages)
    * `compliance_status_mapped_*`
