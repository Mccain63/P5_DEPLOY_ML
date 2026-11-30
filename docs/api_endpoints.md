# Documentation des endpoints de l'API

Ce document fournit une description détaillée des points de terminaison (endpoints) disponibles pour le projet ConsoBat.

## URL de base
L'API est accessible sur `http://localhost:8080`.

## Points de terminaison

### 1. Vérification de l'état (Health Check)
**`GET /`**

Retourne l'état actuel de l'API et les informations sur les modèles chargés.

- **Corps de la réponse** (`StatusResponse`) :
  - `status` (string) : État de l'API (ex: "API Active").
  - `models_loaded` (object) : Un dictionnaire où les clés sont les noms des cibles et les valeurs sont des booléens indiquant si le modèle est chargé.

---

### 2. Récupérer les métriques
**`GET /metrics/{target}`**

Récupère les dernières métriques d'entraînement et de test pour une cible spécifiée.

- **Paramètres de chemin** :
  - `target` (string, requis) : La variable cible pour laquelle récupérer les métriques.
    - `site_energy_use_wn_kbtu`
    - `total_ghg_emissions`

- **Corps de la réponse** (`MetricsResponse`) :
  - `target` (string) : Le nom de la variable cible.
  - `train_metrics` (object) : Dictionnaire des métriques d'entraînement.
  - `test_metrics` (object) : Dictionnaire des métriques de test.

---

### 3. Télécharger un CSV
**`POST /upload-csv/`**

Télécharge un fichier CSV pour qu'il soit traité et chargé dans la base de données.

- **Paramètres de requête** :
  - `table_name` (string, requis) : Le nom de la table cible (ex: `donnees_batiment`).
  - `file` (file, requis) : Le fichier CSV à télécharger.

- **Corps de la réponse** (`MessageResponse`) :
  - `message` (string) : Message de succès.
  - `target_table` (string, optionnel) : Le nom de la table en cours de traitement.

---

### 4. Prédire
**`POST /predict`**

Fournit une prédiction pour la cible spécifiée en se basant sur les modèles d'apprentissage automatique chargés.

- **Paramètres de requête** :
  - `target` (string, requis) : La variable cible pour la prédiction.
    - `site_energy_use_wn_kbtu`
    - `total_ghg_emissions`
  - `data` (JSON, requis) : Les données d'entrée pour la prédiction (BuildingPredictionInput).

- **Corps de la réponse** (`PredictionResponse`) :
  - `target` (string) : Le nom de la variable cible.
  - `prediction` (float) : La valeur prédite.
  - `unit` (string) : L'unité de la prédiction (ex: "kBtu", "metric tons CO2e").
  - `uncertainty_std` (float) : Écart-type de la prédiction (représentant l'incertitude).
  - `confidence_interval_95` (object) : Un dictionnaire contenant l'intervalle de confiance à 95% :
    - `min` (float) : Borne inférieure.
    - `max` (float) : Borne supérieure.

## Gestion des erreurs
L'API utilise les codes de statut HTTP standards:
- **`200 OK`** : La requête a réussi.
- **`400 Bad Request`** : Paramètres invalides (ex: table non autorisée, fichier CSV mal formé).
- **`500 Internal Server Error`** : Erreur lors du traitement (ex: erreur de prédiction, erreur de base de données).
