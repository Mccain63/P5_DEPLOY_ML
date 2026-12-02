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
  - `table_name` (string, query) : ex. `donnees_batiment`
- **Corps** : `multipart/form-data`
  - `file` (file, requis) : le CSV à uploader


---

### 4. Prédire
**`POST /predict`**

Fournit une prédiction **simultanée** pour les deux cibles
(`site_energy_use_wn_kbtu` et `total_ghg_emissions`).

- **Corps de la requête** (`BuildingPredictionInput`, JSON) :
  - `buildings` (list, requis) : Liste d'objets `BuildingFeatures`.

- **Corps de la réponse** (`DoublePredictionResponse`) :
  - `predictions` (object) : Dictionnaire `{target: SinglePrediction}`.
    - `target` (string) : Nom de la cible.
    - `prediction` (float) : Valeur prédite.
    - `unit` (string) : Unité (`"kBtu"` ou `"metric tons CO2e"`).
    - `uncertainty_std` (float) : Écart-type (incertitude).
    - `confidence_interval_95` (object) : `{ "min": float, "max": float }`

- **Codes HTTP supplémentaires** :
  - **`503 Service Unavailable`** : Aucun modèle n'est chargé sur le disque.

### 5. Entraîner les modèles
**`POST /train_all`**

Orchestre le pipeline complet : nettoyage → entraînement des deux
modèles → rechargement en mémoire.

- **Corps de la réponse** (`MessageResponse`) :
  - `message` (string)

- **Note** : Bloquant (synchronous). Peut prendre plusieurs minutes.

### 6. Récupérer les logs d'erreur
**`GET /errors/`**

- **Corps de la réponse** : `list[ErrorLogEntry]`
  - `id`, `timestamp`, `task_name`, `error_message`, `traceback`, `target_table`


## Gestion des erreurs
- **`200 OK`**
- **`400 Bad Request`**
- **`404 Not Found`** : Aucune métrique / cible inconnue.
- **`500 Internal Server Error`**
- **`503 Service Unavailable`** : Aucun modèle chargé (pas de `.joblib`).

