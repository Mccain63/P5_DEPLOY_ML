# Installation et Configuration

## ⚙️ Installation et Configuration

### 1. Cloner le dépôt
```bash
git clone <url_du_depot>
cd P5_DEPLOY_ML
```

### 2. Configurer l'environnement

Il est recommandé d'utiliser un environnement virtuel.

**Option A : Utilisation de `uv` (recommandé)**
```bash
uv sync
```

**Option B : Utilisation de `pip` et `venv`**
```bash
python -m venv venv
source venv/bin/activate  # Sur Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configurer la base de données

Assurez-vous qu'une instance PostgreSQL est en cours d'exécution et définissez les variables d'environnement suivantes :
- `DATABASE_URL`: La chaîne de connexion pour votre base de données PostgreSQL.
- `PG_USER`, `PG_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME` (optionnel, si vous n'utilisez pas `DATABASE_URL`).

**Initialisation de la base de données :**
Une fois la configuration terminée, initialisez la base de données et les tables (incluant `model_metrics` et `error_logs`) en exécutant :
```bash
python API_FastAPI/src/setup_database.py
```

- Dans votre fichier `.env` :
```markdown
**Deux formats acceptés** (détectés automatiquement) :**

- URL directe :
  `DATABASE_URL=postgresql://user:pass@localhost:5432/db`

- JSON :
  `DATABASE_URL={"PG_USER":"user","PG_PASSWORD":"pass","DB_HOST":"localhost","DB_PORT":"5432","DB_NAME":"db"}`
```
### 4. Lancer l'API

```bash
cd API_FastAPI/src
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
```
### 5. Entraîner les modèles (obligatoire avant /predict)

```bash
# Option A : via l'API (après un upload CSV + nettoyage)
curl -X POST http://127.0.0.1:8080/train_all

# Option B : en script
cd Modeling_Train_Predict/src
python train_model.py

Cela génère les fichiers models/consobat_model_*.joblib, models/feature_cols_*.joblib et models/col_types_*.joblib.