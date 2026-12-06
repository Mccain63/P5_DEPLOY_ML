# API ConsoBat — Endpoints

**Base URL** : `http://localhost:8080`
**Auth** : JWT Bearer (60 min) — voir [auth.md](auth.md)
**Swagger UI** : `http://localhost:8080/docs`

---

## Table récapitulative

| Méthode | Route | Rôle | Bloquant ? | Description |
|---|---|---|---|---|
| `GET` | `/` | — | Oui | Health-check + état des modèles |
| `POST` | `/token` | — | Oui | Renvoie un JWT |
| `POST` | `/register` | — | Oui | Auto-inscription (rôle `user`, reset obligatoire) |
| `POST` | `/change-password` | `user` *(light)* | Oui | Change le mot de passe (débloque l'API) |
| `POST` | `/predict` | `user` | Oui | Prédiction simultanée (2 cibles) |
| `POST` | `/train_all` | `developer` | **Oui** (min.) | Entraîne les 2 modèles |
| `POST` | `/upload-csv/` | `developer` | Non (bg) | Upload CSV → staging → upsert → nettoyage |
| `GET` | `/metrics/{target}` | `developer` | Oui | Dernières métriques d'une cible |
| `GET` | `/errors/` | `developer` | Oui | Logs d'erreurs en tâche de fond |
| `POST` | `/admin/create-user` | `admin` | Oui | Créer un user (rôle configurable) |
| `POST` | `/admin/reset-password` | `admin` | Oui | Réinitialiser le mdp d'un user |

---
---
## 1. Health-check — `GET /`

```json
{ "status": "API Active",
  "models_loaded": { "site_energy_use_wn_kbtu": true, "total_ghg_emissions": false } }
```
---
## 2. Authentification
**POST /token**
Body : form-urlencoded → username, password Réponse : { "access_token": "eyJ…", "token_type": "bearer" }

**POST /register**
Body : { "username": "jean", "password": "…" } Crée un user rôle user, password_reset_required = true.

**POST /change-password**
Body : { "new_password": "…" } Utilise get_current_user_allow_reset (ne bloque pas sur le flag).

**POST /admin/create-user?role=developer**
Body : { "username": "dev1", "password": "…" } Crée un user avec password_reset_required = false.

**POST /admin/reset-password?target_username=dev1**
Body : { "new_password": "…" }
---
## 3. Prédiction — POST /predict
Rôle : user minimum.

Requête
```json
{
  "buildings": [
    {
      "ose_building_id": 12345,
      "data_year": 2023,
      "building_type": "Office",
      "primary_property_type": "Office",
      "neighborhood": "Downtown",
      "compliance_status": "Compliant",
      "year_built": 1995,
      "number_of_floors": 5,
      "property_gfa_total": 15000,
      "property_gfa_parking": 5000,
      "property_gfa_buildings": 15000,
      "list_of_all_property_use_types": "office,retail,parking",
      "largest_property_use_type": "Office",
      "largest_property_use_type_gfa": 12000,
      "electricity_kbtu": 4000,
      "natural_gas_kbtu": 2000,
      "steam_use_kbtu": 0
    }
  ]
}
```
Réponse (DoublePredictionResponse)
```json
{
  "predictions": {
    "site_energy_use_wn_kbtu": {
      "target": "site_energy_use_wn_kbtu",
      "prediction": 18432.5,
      "unit": "kBtu",
      "uncertainty_std": 1245.3,
      "confidence_interval_95": { "min": 15985.7, "max": 20879.3 }
    },
    "total_ghg_emissions": {
      "target": "total_ghg_emissions",
      "prediction": 214.7,
      "unit": "metric tons CO2e",
      "uncertainty_std": 18.4,
      "confidence_interval_95": { "min": 178.7, "max": 250.7 }
    }
  }
}
```
---
## 4. Entraînement — POST /train_all
Rôle : developer. Bloquant (plusieurs minutes).

Pipeline par cible : consobat_cleaned → create_features() → train_test_split → KFold(5) → fit → sauvegarde .joblib + model_metrics (SQL).

Réponse : { "message": "Pipeline d'entraînement terminé. Les deux modèles ont été entraînés et chargés." }

## 5. Upload CSV — POST /upload-csv/?table_name=donnees_batiment
Rôle : developer. Asynchrone (BackgroundTasks).

|Paramètre	|Type|	Description|
|---    |---    |---    |
|table_name|	query string	|donnees_batiment (seule autorisée)|
|file	|multipart/form-data	|Fichier CSV|
Réponse immédiate : { "message": "Traitement lancé en arrière-plan.", "target_table": "donnees_batiment" }

En fond : process_csv_with_schema() → run_pipeline() → consobat_cleaned. Éventuelles erreurs → error_logs + fichier errors_{filename}.csv.

## 6. Métriques — GET /metrics/{target}
Rôle : developer.

target ∈ {site_energy_use_wn_kbtu, total_ghg_emissions}
```json
{
  "target": "site_energy_use_wn_kbtu",
  "train_metrics": { "r2": 0.9, "r2_std": 0.01, "rmse": 10.0, "rmse_std": 0.5, "mae": 8.0, "mae_std": 0.4 },
  "test_metrics":  { "r2": 0.85, "rmse": 12.0, "mae": 9.0 }
}
```
## 7. Erreurs — GET /errors/
Rôle : developer. Retourne list[ErrorLogEntry] (trié par timestamp DESC).

|Champ	|Type|
|---    |---    |
|id|	int|
|timestamp	|string|
|task_name|	string|
|error_message|	string|
|traceback|	string|
|target_table	|string / null|

## Codes HTTP
|Code	|Signification|
|---    |---    |
|200	|Succès|
|400	|Table non autorisée / payload invalide|
|401	|Token absent / expiré / credentials erronées|
|403	|Rôle insuffisant|
|422	|Validation Pydantic échouée|
|423	|password_reset_required = true → appeler /change-password|
|500	|Erreur serveur (voir /errors/)|
|503	|Aucun modèle chargé|
