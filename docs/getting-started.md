# Installation et Configuration

## 🚀 Workflow de développement

Pour assurer la cohérence du projet et faciliter le travail collaboratif, utilisez les commandes `make` pour automatiser les tâches courantes.

### Cycle de développement standard
1. **Installation** : `make install` (crée l'environnement et installe les dépendances).
2. **Base de données** : `make db_init` (initialise les tables PostgreSQL).
3. **Développement** : `make run` (lance l'API en mode reload).
4. **Validation** : `make ci_local` (exécute le linting, les tests et vérifie la couverture de code).

---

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
make install-uv
```

**Option B : Utilisation de `pip` et `venv`**
```bash
make install
```

### 3. Configurer la base de données

Assurez-vous qu'une instance PostgreSQL est en cours d'exécution et définissez les variables d'environnement suivantes :
- `DATABASE_URL`: La chaîne de connexion pour votre base de données PostgreSQL.
- `PG_USER`, `PG_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME` (optionnel, si vous n'utilisez pas `DATABASE_URL`).

**Initialisation de la base de données :**
Une fois la configuration terminée, initialisez la base de données et les tables en exécutant :
```bash
make db_init
```

- Dans votre fichier `.env` :
**Deux formats acceptés** (détectés automatiquement) :

- URL directe:
  `DATABASE_URL=postgresql://user:pass@localhost:5432/db`

- JSON:
  `DATABASE_URL={"PG_USER":"user","PG_PASSWORD":"pass","DB_HOST":"localhost","DB_PORT":"5432","DB_NAME":"db"}`

### 4. Lancer l'API

```bash
make run
```

### 5. Entraîner les modèles (obligatoire avant /predict)

```bash
# Via l'API
curl -X POST http://127.0.0.1:8080/train_all

# Ou via le Makefile
make train
```

Cela génère les fichiers `models/consobat_model_*.joblib`, `models/feature_cols_*.joblib` et `models/col_types_*.joblib`.
