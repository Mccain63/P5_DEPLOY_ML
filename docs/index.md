# ConsoBat : Prédiction de la consommation d'énergie

ConsoBat est un projet d'apprentissage automatique conçu pour prédire la consommation d'énergie et les émissions de gaz à effet de serre pour les bâtiments non résidentiels de la ville de Seattle (WA). Le projet comprend un pipeline d'ingestion de données, un entraînement de modèle et un service web basé sur FastAPI pour des prédictions en temps réel et la récupération de métriques.

## 🚀 Aperçu du projet

Le projet est organisé en plusieurs modules spécialisés :

- **`API_FastAPI`** : Une application FastAPI fournissant des points de terminaison pour les prédictions des modèles, la récupération des métriques et le téléchargement de données.
- **`Load_CSV_to_SQL`** : Un pipeline d'ingestion de données qui charge les données CSV dans une base de données PostgreSQL et effectue le nettoyage des données.
- **`Modeling_Train_Predict`** : Contient la logique pour l'ingénierie des caractéristiques (feature engineering), l'entraînement et la validation des modèles.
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
