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
# 1. Cloner le projet
git clone <url_du_depot>
cd P5_DEPLOY_ML

# 2. Installation des dépendances
make install

# 3. Initialisation de la base de données
make db_init

# 4. Lancer l'API
make run
```

## 🧪 Tests
Pour exécuter les tests:
```bash
make test
```
Pour générer le rapport de couverture de code:
```bash
make coverage
```

## 🔧 Cibles Makefile

| Commande | Rôle |
|---|---|
| `make install` | venv + dépendances |
| `make db_init` | Créer les tables PostgreSQL |
| `make run` | Lancer l'API (port 8080) |
| `make train` | Entraîner les 2 modèles |
| `make test` | pytest rapide |
| `make coverage` | Couverture HTML + terminal |
| `make ci_local` | Réplique du CI en local (lint + test + coverage) |
| `make help` | Liste toutes les cibles |
