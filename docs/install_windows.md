# 🪟 Installation sous Windows — PowerShell

> Testé sous **Windows 11 (23H2+)**, **PowerShell 7+** (recommandé) ou **PowerShell 5.1**, **Terminal Windows** ou **VS Code**.
>
> ⚠️ Les commandes ci-dessous sont écrites pour **PowerShell**.
> Si vous utilisez **CMD**, remplacez les séparateurs par `;` et adaptez les variables.

---

## 0. Prérequis (une seule fois)

### 0.1 PostgreSQL 16

1. Télécharger : [https://www.postgresql.org/download/windows/](https://www.postgresql.org/download/windows/)
2. Installer en choisissant **port 5432** et un mot de passe pour l'admin `postgres`.
3. Vérifier dans PowerShell :

powershell
```
psql --version
# psql (PostgreSQL 16.x)
```
Démarrer le service (si non auto-start) :
```
Start-Service postgresql-x64-16
Get-Service postgresql-x64-16   # Status : Running
```
Créer la base (optionnel) :

psql -U postgres -c "CREATE DATABASE P5_DEPLOY_ML OWNER postgres;"
### 0.2 Python 3.12+
Télécharger :
```
https://www.python.org/downloads/windows/
```

Cochez ✅ "Add python.exe to PATH" lors de l'installation.

Vérifier :
```
python --version
# Python 3.12.x
```
⚠️ Si python ouvre le Store Microsoft, exécuter :
```
py --version
```
puis utiliser py à la place de python partout dans ce guide.

### 0.3 uv (recommandé)
```
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
uv --version
```
Ou via pip :
```
pip install uv
```
### 0.4 Git
Déjà présent sur Windows 11. Vérifier :
```
git --version
```
### 0.5 ExecutionPolicy (PowerShell 5.1 uniquement)
Si vous obtenez "Script running is disabled" :
```
# Une fois, en tant qu'Administrateur
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```
1. Cloner le projet
```
cd C:\Users\<votre_user>\Projets
git clone <url_du_depot>
cd P5_DEPLOY_ML
```
2. Environnement virtuel
Avec uv (recommandé)
```
make install-uv
# Équivalent PowerShell :
# uv venv .venv --python 3.12
# .\.venv\Scripts\Activate.ps1
# uv pip install -r requirements.txt
# uv pip install -e .
```
Avec pip / venv
```make install
# Équivalent PowerShell :
# python -m venv .venv
# .\.venv\Scripts\Activate.ps1
# python -m pip install --upgrade pip
# python -m pip install -r requirements.txt
# python -m pip install -e .
```
Activer / désactiver l'env
```
.\.venv\Scripts\Activate.ps1   # activer (préfixe "(.venv)" apparaît)
deactivate                     # désactiver
```
Raccourci VS Code : Ctrl+Shift+P → "Python: Select Interpreter" → choisir .venv.

3. Fichier .env
```
# Copier le template
Copy-Item .env.example .env
```
```
# Ou créer manuellement
@"
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/P5_DEPLOY_ML
SEED_ADMIN_USERNAME=admin
SEED_ADMIN_PASSWORD=MonPassSecret123!
API_URL=http://127.0.0.1:8080
"@ | Set-Content -Path .env -Encoding UTF8
```
⚠️ Vérifier que .env est dans .gitignore (jamais committer).

4. Initialiser la BDD + seeder l'admin
```
make db_init
python seed_users.py
```
Vérifier les tables :
```
psql -U postgres -d P5_DEPLOY_ML -c "\dt"
```
5. Lancer l'API
```
make run
# → uvicorn 127.0.0.1:8080 --reload
```
Dans un deuxième PowerShell (env activé) :
```
# Health check
Invoke-RestMethod -Uri http://127.0.0.1:8080/

# Token
$body = "username=admin&password=MonPassSecret123!"
$resp = Invoke-WebRequest -Uri http://127.0.0.1:8080/token -Method POST -Body $body -ContentType "application/x-www-form-urlencoded"
$token = ($resp.Content | ConvertFrom-Json).access_token
```
Prédire
```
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
    }
  )
} | ConvertTo-Json
```
```
Invoke-RestMethod -Uri http://127.0.0.1:8080/predict `
  -Method POST `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body $payload
```
💡 Alternative curl.exe (préinstallé sur Win 10 1803+ / Win 11) :
```
curl.exe -s http://127.0.0.1:8080/
curl.exe -s -X POST http://127.0.0.1:8080/token `
  -d "username=admin&password=MonPassSecret123!"
```
6. Entraîner les modèles
```
make train
```
ou
```
$token = ...   # comme ci-dessus
curl.exe -s -X POST http://127.0.0.1:8080/train_all `
  -H "Authorization: Bearer $token"
```
Vérifier les artefacts :

Get-ChildItem models\
```
# consobat_model_site_energy_use_wn_kbtu.joblib
# consobat_model_total_ghg_emissions.joblib
# feature_cols_*.joblib / col_types_*.joblib / final_features_*.txt
```
7. Lancer les tests
```
make test
```
ou
```
python -m pytest tests/ -v
```
---
```
make coverage
```
ou
```
python -m pytest tests/ --cov=API_FastAPI --cov=Load_CSV_to_SQL --cov=Modeling_Train_Predict --cov-report=html
```
---
```
make ci_local
```
8. Documentation locale (optionnel)
```
pip install mkdocs-material
mkdocs serve
# → http://127.0.0.1:8000
```
## Dépannage fréquent (Windows / PowerShell)

|Symptôme	|Cause	|Solution|
|---    |--- |--- |
|Activate.ps1 cannot be loaded	|ExecutionPolicy	|Set-ExecutionPolicy -Scope CurrentUser RemoteSigned|
|python → ouvre le Store	|Symlink Microsoft Store	|Utiliser py ou ajouter le vrai chemin Python au PATH|
|psql: FATAL: role "postgres" does not exist	|Service PG pas démarré	|Start-Service postgresql-x64-16|
|OSError: DATABASE_URL manquante|	.env absent	|Vérifier que .env est à la racine du projet|
|Port 8080 déjà utilisé	|Un autre service	|`netstat -ano|
|make: command not found	|Make absent|	Installer Gnu Make pour Windows ou utiliser les commandes équivalentes|
|ImportError: Load_CSV_to_SQL	|sys.path|	Lancer via make (qui ajuste le PATH) ou ajouter les dossiers src dans conftest.py|
|uv non reconnu	|Non au PATH	|Redémarrer PowerShell après install, ou ajouter %USERPROFILE%\.local\bin au PATH|
|Erreur psycopg (binary)	|Missing DLL|	pip install psycopg[binary] (déjà dans requirements.txt)|

### Astuce : profil PowerShell (activation auto)

Ajouter à $PROFILE (créer le fichier s'il n'existe pas) :
```
# ~/.config/powershell/Microsoft.PowerShell_profile.ps1  (WSL)
# $PROFILE  →  C:\Users\<user>\Documents\PowerShell\Microsoft.PowerShell_profile.ps1
```
Auto-activer le venv quand on entre dans le dossier projet
```
function Enter-P5Dir {
    Push-Location $args[0]
    if (Test-Path .venv\Scripts\Activate.ps1) {
        . .\.venv\Scripts\Activate.ps1
    }
}
```