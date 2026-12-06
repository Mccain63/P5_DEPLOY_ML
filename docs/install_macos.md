# 🍎 Installation sous macOS

> Testé sous **macOS 14+ (Sonoma / Sequoia)**, **Terminal.app** ou **iTerm2**, **zsh** (shell par défaut depuis Catalina).

---

## 0. Prérequis (une seule fois)

### 0.1 Homebrew

```bash
# Si non installé
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Ajouter le binaire aux PATH (ARM64)
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zshrc
source ~/.zshrc
```
### 0.2 PostgreSQL
```bash
brew install postgresql@16
brew services start postgresql@16
# Vérifier
psql --version   # → psql (PostgreSQL 16.x)
```
Créer la base :
```
createdb P5_DEPLOY_ML
```
ou via psql :
```
psql -U postgres -c "CREATE DATABASE P5_DEPLOY_ML OWNER postgres;"
```

### 0.3 Python 3.12+
```
brew install python@3.12
python3.12 --version
0.4 uv (recommandé)
brew install uv
```
ou
```
curl -LsSf https://astral.sh/uv/install.sh | sh
uv --version
```
### 0.5 Git
Déjà préinstallé sur macOS. Vérifier :
```
git --version
```
1. Cloner le projet
```
cd ~/Projets          # ou n'importe quel dossier
git clone <url_du_depot>
cd P5_DEPLOY_ML
```
2. Environnement virtuel
Avec uv (recommandé)
```
make install-uv
```
Équivalent :
``` 
uv venv .venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
uv pip install -e .
```
Avec pip / venv
```
make install
```
Équivalent :
```
 python3.12 -m venv .venv
 source .venv/bin/activate
 pip install --upgrade pip
 pip install -r requirements.txt
 pip install -e .
```
Activer / désactiver l'env
```
source .venv/bin/activate      # activer
deactivate                     # désactiver
```
3. Fichier .env
```
cp .env.example .env   # si un template existe
```
ou créer manuellement :
```
cat > .env <<'EOF'
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/P5_DEPLOY_ML
SEED_ADMIN_USERNAME=admin
SEED_ADMIN_PASSWORD=MonPassSecret123!
API_URL=http://127.0.0.1:8080
EOF
```
⚠️ Ne jamais committer .env. Vérifier qu'il est dans .gitignore.

4. Initialiser la BDD + seeder l'admin
```
make db_init          # crée les tables (setup_everything)
python seed_users.py  # crée l'utilisateur admin
```
Vérifier :
```
psql -U postgres -d P5_DEPLOY_ML -c "\dt"

Tables : donnees_batiment, consobat_cleaned, model_metrics,
           prediction_logs, error_logs, users, Outliers
```
5. Lancer l'API
```
make run
 → uvicorn 127.0.0.1:8080 --reload
```
Dans un deuxième terminal :

 Health check
```
curl http://127.0.0.1:8080/
```
 Obtenir un token
```
curl -X POST http://127.0.0.1:8080/token \
  -d "username=admin&password=MonPassSecret123!"
 → {"access_token":"…","token_type":"bearer"}
```
Prédire
```
curl -X POST http://127.0.0.1:8080/predict \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"buildings":[{...}]}'
```
6. Entraîner les modèles
```
make train
```
ou
```
curl -X POST http://127.0.0.1:8080/train_all \
  -H "Authorization: Bearer <TOKEN_ADMIN>"
```
Vérifier les artefacts :
```
ls -lh models/
 consobat_model_site_energy_use_wn_kbtu.joblib
 consobat_model_total_ghg_emissions.joblib
 feature_cols_*.joblib / col_types_*.joblib / final_features_*.txt
```
7. Lancer les tests
```
make test              # pytest rapide
make coverage          # HTML report (htmlcov/index.html)
make ci_local          # flake8 + pytest + coverage (réplique CI)
```
8. Documentation locale (optionnel)
```
pip install mkdocs-material
mkdocs serve
 → http://127.0.0.1:8000
```
### Dépannage fréquent (macOS)
|Symptôme	|Cause	|Solution|
|--- |--- |--- |
|command not found: uv	|uv non dans le PATH	|source ~/.zshrc ou brew link uv|
|psql: could not connect	|PostgreSQL non démarré	|brew services start postgresql@16|
|OSError: DATABASE_URL manquante	|.env absent ou mauvais chemin	|Vérifier que .env est à la racine du projet|
|Port 8080 déjà utilisé	|Un autre service tourne	|lsof -i :8080 puis tuer le processus|
|ImportError: Load_CSV_to_SQL	|sys.path non configuré	|S'assurer que conftest.py est bien à la racine ; utiliser make (qui ajuste le PATH)|
|brew refuse d'installer	|sudo requis	|Lancer le script d'install Homebrew dans un terminal avec droits admin|
