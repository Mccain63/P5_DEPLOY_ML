# ConsoBat : Prédiction de la consommation d'énergie

ConsoBat est un projet d'apprentissage automatique conçu pour prédire la consommation d'énergie et les émissions de gaz à effet de serre pour les bâtiments. Le projet comprend un pipeline d'ingestion de données, un entraînement de modèle et un service web basé sur FastAPI pour des prédictions en temps réel et la récupération de métriques.

## 🚀 Aperçu du projet

Le projet est organisé en plusieurs modules spécialisés :

- **`API_FastAPI`** : Une application FastAPI fournissant des points de terminaison pour les prédictions des modèles, la récupération des métriques et le téléchargement de données.
- **`Load_CSV_to_SQL`** : Un pipeline d'ingestion de données qui charge les données CSV dans une base de données PostgreSQL et effectue le nettoyage des données.
- **`Modeling_Train_Predict`** : Contient la logique pour l'ingénierie des caractéristiques (feature engineering) et la validation des modèles.
- **`Train_Model`** : Module dédié à l'entraînement des modèles.
- **`models`** : Stocke les modèles d'apprentissage automatique entraînés (sérialisés via `joblib`).
- **`notebooks`** : Notebooks Jupyter pour l'analyse exploratoire des données (EDA) et la modélisation initiale.
- **`tests`** : Suite de tests complète pour tous les modules.

## 🛠️ Technologies utilisées

- **Langage** : Python 3.x
- **Framework Web** : FastAPI
- **Base de données** : PostgreSQL
- **Apprentissage automatique** : Scikit-learn, Joblib, NumPy, Pandas
- **Traitement de données** : Pandas, SQLAlchemy
- **Gestion de l'environnement** : Poetry/Pip (via `pyproject.toml` et `requirements.txt`)
- **Documentation** : MkDocs

## 📂 Structure du projet

```text
.
├── API_FastAPI/          # Service web FastAPI
├── Load_CSV_to_SQL/      # Pipeline d'ingestion et de nettoyage des données
├── Modeling_Train_Predict/# Ingénierie des caractéristiques et validation
├── Train_Model/          # Logique d'entraînement des modèles
├── models/               # Modèles .joblib entraînés
├── notebooks/            # Notebooks Jupyter pour l'EDA
├── tests/                # Tests unitaires et d'intégration
├── docs/                 # Documentation du projet
└── requirements.txt      # Dépendances du projet
```

## ⚙️ Installation et Configuration

1. **Cloner le dépôt :**
   ```bash
   git clone <url_du_depot>
   cd P5_DEPLOY_ML
   ```

2. **Configurer l'environnement :**
   Il est recommandé d'utiliser un environnement virtuel.
   ```bash
   python -m venv venv
   source venv/bin/activate  # Sur Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Configurer la base de données :**
   Assurez-vous qu'une instance PostgreSQL est en cours d'exécution et définissez les variables d'environnement suivantes :
   - `DATABASE_URL`: La chaîne de connexion pour votre base de données PostgreSQL.
   - `PG_USER`, `PG_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME` (optionnel, si vous n'utilisez pas `DATABASE_URL`).

4. **Lancer l'API :**
   ```bash
   cd API_FastAPI/src
   uvicorn main:app --host 127.0.0.1 --port 8080 --reload
   ```

## 📊 Utilisation de l'API

L'API fournit plusieurs points de terminaison pour interagir avec les modèles et les données :

- `GET /` : Vérifier l'état de l'API et les modèles chargés.
- `GET /metrics/{target}` : Récupérer les dernières métriques d'entraînement et de test pour une cible spécifique.
- `POST /upload-csv/` : Télécharger un fichier CSV pour l'ingestion et le nettoyage des données.
- `POST /predict/{target}` : Obtenir des prédictions de consommation d'énergie ou d'émissions de GES.

## 🧪 Tests

Pour lancer les tests unitaires :
```bash
make test
```
Pour générer le rapport de couverture de code :
```bash
make coverage
```