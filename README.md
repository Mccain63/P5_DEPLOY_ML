# ConsoBat : Prédiction de la consommation d'énergie

ConsoBat est un projet d'apprentissage automatique conçu pour prédire la consommation d'énergie et les émissions de gaz à effet de serre pour les bâtiments non résidentiels de la ville de Seattle (WA).

## 🚀 Aperçu du projet

Le projet comprend un pipeline d'ingestion de données, un entraînement de modèle et un service web basé sur FastAPI pour des prédictions en temps réel et la récupération de métriques.

### Modules principaux
- **`API_FastAPI`** : Service web pour les prédictions et métriques.
- **`Load_CSV_to_SQL`** : Ingestion et nettoyage des données.
- **`Modeling_Train_Predict`** : Logique de modélisation.
- **`models`** : Modèles entraînés.
- **`notebooks`** : Notebooks Jupyter pour l'EDA.
- **`tests`** : Suite de tests complète.

## 🛠️ Technologies
- **Langage** : Python 3.x
- **Framework Web** : FastAPI
- **Base de données** : PostgreSQL
- **Machine Learning** : Scikit-learn, Joblib, NumPy, Pandas
- **Documentation** : MkDocs

## 📖 Documentation
Pour une documentation complète sur l'installation, la configuration et l'utilisation de l'API, veuillez consulter la documentation officielle du projet.

[Consulter la documentation complète](./docs/index.md)

## 🚀 Quick Start
```bash
# Cloner le projet
git clone <url_du_depot>
cd P5_DEPLOY_ML

# Installation rapide avec uv
uv sync

# Lancer l'API
cd API_FastAPI/src
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
```

## 🧪 Tests
```bash
make test
```
Pour générer le rapport de couverture de code :
```bash
make coverage
```