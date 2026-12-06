# 👤 Workflow Utilisateur

Ce workflow s'adresse à un **utilisateur** (rôle `user`) qui souhaite :
- obtenir un token d'accès,
- envoyer des données de bâtiment pour une prédiction,
- interpréter les résultats.

> Pour les tâches d'ingestion, d'entraînement et de gestion des utilisateurs,
> consulter le [Workflow Développeur](developer-workflow.md) ou demander
> à un administrateur.

---

## 1. Obtenir un compte

### 1.1 Auto-inscription

```bash
# macOS / Linux
curl -X POST http://127.0.0.1:8080/register \
  -H "Content-Type: application/json" \
  -d '{"username":"jean.dupont","password":"MonMotDePasse123!"}'
```
```
# Windows PowerShell
$body = @{ username = "jean.dupont"; password = "MonMotDePasse123!" } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8080/register -Method POST
 -ContentType "application/json" -Body $body
```
L'utilisateur est créé avec le rôle user et password_reset_required = true. La première connexion sera bloquée tant que le mot de passe n'aura pas été changé.

### 1.2 Création par un admin
Un administrateur peut créer un compte prêt à l'emploi (password_reset_required = false) :

```
curl -X POST "http://127.0.0.1:8080/admin/create-user?role=user" \
  -H "Authorization: Bearer <token_admin>" \
  -H "Content-Type: application/json" \
  -d '{"username":"jean.dupont","password":"MonMotDePasse123!"}'
```
password_reset_required est false → accès immédiat.


## 2. Première connexion — changer le mot de passe
Si password_reset_required = true, toute requête autre que /change-password renvoie 423 Locked avec le header X-Required-Action: change-password.
```
# 1. Obtenir un token "léger"
curl -X POST http://127.0.0.1:8080/token \
  -d "username=jean.dupont&password=MonMotDePasse123!"
# → {"access_token":"…","token_type":"bearer"}

# 2. Changer le mot de passe
curl -X POST http://127.0.0.1:8080/change-password \
  -H "Authorization: Bearer <token_leger>" \
  -H "Content-Type: application/json" \
  -d '{"new_password":"NouveauMotDePasse456!"}'
# → {"message":"Mot de passe mis à jour. Vous pouvez maintenant utiliser l'API."
```
PowerShell :
```
$token = (Invoke-RestMethod -Uri "http://127.0.0.1:8080/token" `
  -Method POST -Body "username=jean.dupont&password=MonMotDePasse123!" `
  -ContentType "application/x-www-form-urlencoded").access_token

Invoke-RestMethod -Uri "http://127.0.0.1:8080/change-password" `
  -Method POST `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body '{"new_password":"NouveauMotDePasse456!"}'
```

## 3. Obtenir un token d'accès
```
curl -X POST http://127.0.0.1:8080/token \
  -d "username=jean.dupont&password=NouveauMotDePasse456!"
# → {"access_token":"eyJhbGciOi…","token_type":"bearer"}
```
Le token expire après 60 minutes. Le re-obltenir avant chaque session.

## 4. Enregistrer un historique de prédiction
Le tableau prediction_logs (SQL) est rempli automatiquement après chaque appel à /predict (via BackgroundTasks). Il contient :

|Colonne	|Type	|Description|
|---    |---    |---    |
|id|	SERIAL PK	|Identifiant unique|
|timestamp	|TIMESTAMP	|Date/heure|
|target	|VARCHAR(50)	|Cible prédite|
|input_data	|JSONB	|Payload complet envoyé|
|prediction	|FLOAT	|Valeur prédite|
|uncertainty_std	|FLOAT	|Écart-type (incertitude)|
|user_id	|INTEGER	|ID de l'utilisateur|

## 5. Envoyer une prédiction
### 5.1 Payload attendu
Le corps de la requête est un BuildingPredictionInput :
```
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
      "number_of_buildings": 1.0,
      "list_of_all_property_use_types": "office,retail,parking",
      "largest_property_use_type": "Office",
      "largest_property_use_type_gfa": 12000,
      "second_largest_property_use_type": "Retail",
      "second_largest_property_use_type_gfa": 5000,
      "third_largest_property_use_type": "Parking",
      "third_largest_property_use_type_gfa": 3000,
      "electricity_kbtu": 4000,
      "natural_gas_kbtu": 2000,
      "steam_use_kbtu": 0
    }
  ]
}
```
Les champs marqués sans | None sont obligatoires. list_of_all_property_use_types est une chaîne séparée par des virgules. Les valeurs de compliance_status attendues : "Compliant", "Non-Compliant", "Error".

### 5.2 Requête
macOS / Linux / curl :
```
curl -X POST http://127.0.0.1:8080/predict \
  -H "Authorization: Bearer <token_user>" \
  -H "Content-Type: application/json" \
  -d @payload.json
```
Windows PowerShell :
```
$token = ...  # obtenu via POST /token

$payload = @{
  buildings = @(
    @{
      ose_building_id = 12345
      data_year       = 2023
      building_type   = "Office"
      primary_property_type = "Office"
      neighborhood    = "Downtown"
      compliance_status = "Compliant"
      year_built      = 1995
      number_of_floors = 5
      property_gfa_total   = 15000
      property_gfa_parking = 5000
      property_gfa_buildings = 15000
      number_of_buildings = 1.0
      list_of_all_property_use_types = "office,retail,parking"
      largest_property_use_type = "Office"
      largest_property_use_type_gfa = 12000
      second_largest_property_use_type = "Retail"
      second_largest_property_use_type_gfa = 5000
      third_largest_property_use_type = "Parking"
      third_largest_property_use_type_gfa = 3000
      electricity_kbtu = 4000
      natural_gas_kbtu = 2000
      steam_use_kbtu   = 0
    }
  )
} | ConvertTo-Json -Depth 5

$result = Invoke-RestMethod -Uri "http://127.0.0.1:8080/predict" `
  -Method POST `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body $payload
```
### 5.3 Réponse attendue (DoublePredictionResponse)
```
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
### 5.4 Codes HTTP
|Code	|Signification|
|---  |---  |
|200	|Succès|
|401	|Token invalide / expiré|
|403	|Rôle insuffisant (pas user ou plus)|
|422	|Payload invalide (validation Pydantic)|
|423	|password_reset_required = true → appeler /change-password|
|503	|Aucun modèle chargé sur le disque → contacter le développeur|
## 6. Script client Python (prêt à l'emploi)
Fichier prediction_request.py à la racine du projet :
```
# Configurer les variables dans .env
SEED_ADMIN_USERNAME=admin
SEED_ADMIN_PASSWORD=password
API_URL=http://127.0.0.1:8080

# Exécuter
python prediction_request.py
```
Le script :

Obtient un token via POST /token.
- Construit un payload BuildingPredictionInput (bâtiment Office à Downtown, Seattle).
- Envoie POST /predict avec le header Authorization: Bearer <token>.
- Affiche les prédictions et les intervalles de confiance 95 %.

⚠️ Ce script utilise les identifiants admin comme exemple. En production, remplacer par les identifiants de l'utilisateur final.

## 7. Script client PowerShell (Windows)
```
── Configuration ──
$ApiUrl  = "http://127.0.0.1:8080"
$User    = "jean.dupont"
$Pass    = "NouveauMotDePasse456!"
```

```
── 1. Token ──
$token = (Invoke-RestMethod -Uri "$ApiUrl/token" -Method POST `
  -Body "username=$User&password=$Pass" `
  -ContentType "application/x-www-form-urlencoded").access_token
```
```
 ── 2. Payload ──
$body = @{
  buildings = @(
    @{
      ose_building_id = 12345
      data_year       = 2023
      building_type   = "Office"
      primary_property_type = "Office"
      neighborhood    = "Downtown"
      compliance_status = "Compliant"
      year_built      = 1995
      number_of_floors = 5
      property_gfa_total   = 15000
      property_gfa_parking = 5000
      property_gfa_buildings = 15000
      number_of_buildings = 1.0
      list_of_all_property_use_types = "office,retail,parking"
      largest_property_use_type = "Office"
      largest_property_use_type_gfa = 12000
      second_largest_property_use_type = "Retail"
      second_largest_property_use_type_gfa = 5000
      third_largest_property_use_type = "Parking"
      third_largest_property_use_type_gfa = 3000
      electricity_kbtu = 4000
      natural_gas_kbtu = 2000
      steam_use_kbtu   = 0
    }
  )
} | ConvertTo-Json -Depth 5
```
```
── 3. Prédiction ──
$result = Invoke-RestMethod -Uri "$ApiUrl/predict" -Method POST `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body $body
```
```
── 4. Affichage ──
$result.predictions | ForEach-Object {
  $t = $_.Key
  $p = $_.Value
  Write-Host "Cible : $($p.target)"
  Write-Host "  Prédiction : $($p.prediction) $($p.unit)"
  Write-Host "  IC 95% : [$($p.confidence_interval_95.min) – $($p.confidence_interval_95.max)]"
  Write-Host "  σ (incertitude) : $($p.uncertainty_std)"
  Write-Host ""
}
```
## 8. Interprétation des résultats
|Champ	|Sens|
|--- |--- |
|prediction	|Valeur prévue (échelle originale, non log)|
|unit	|"kBtu" pour l'énergie, "metric tons CO2e" pour les émissions|
|uncertainty_std	|Écart-type des prédictions des 200 arbres du Random Forest|
|confidence_interval_95	|[pred − 1.96σ, pred + 1.96σ] — intervalle à 95 %|

Les valeurs de sortie sont dé-loguées (np.expm1). Les inputs (*_kbtu, *_gfa) sont log-transformés (np.log1p) par le preprocessor intégré au pipeline.

## 9. FAQ utilisateur
|Question	|Réponse|
|--- |--- |
|Je reçois 503	|Les modèles ne sont pas chargés. Demander au développeur d'exécuter make train ou POST /train_all.|
|Je reçois 422	|Le payload est incomplet ou mal typé. Vérifier les champs obligatoires du schéma BuildingFeatures.|
|Je reçois 401	|Le token est expiré (60 min) ou invalide. Re-obtenir via POST /token.|
|Je reçois 423	|Appeler d'abord POST /change-password.|
|Puis-je prédire en masse ?	|Oui : envoyer une liste de bâtiments dans buildings.|
|Où sont stockées mes prédictions ?	|Table prediction_logs (SQL), colonne input_data en JSONB.|
