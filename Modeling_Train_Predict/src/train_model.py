import joblib
import pandas as pd
import logging
import os
from sqlalchemy import create_engine
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from feature_engineering import create_features

# Configuration du logging (identique à main.py pour la cohérence)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("training_pipeline")

# 1. Calculer la racine du projet (2 niveaux au dessus de ce fichier)
# src/train_model.py -> src/ -> Modeling_Train_Predict/ -> [ROOT]
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))

# 2. Définir le dossier des modèles à la racine du projet
MODEL_DIR = os.path.join(PROJECT_ROOT, "models")

# Config DB
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:pass@localhost:5432/P5_DEPLOY_ML")

def train_and_save(target: str):
    """
    Entraîne un modèle de régression sur les données nettoyées et sauvegarde le pipeline.
    """
    try:
        engine = create_engine(DATABASE_URL)
        logger.info(f"🚀 Début de l'entraînement pour la cible : {target}")

        # 1. Charger les données nettoyées
        df = pd.read_sql("SELECT * FROM consobat_cleaned", engine)
        if df.empty:
            raise ValueError("La table 'consobat_cleaned' est vide.")

        # 2. Préparer les features
        X, y, preprocessor = create_features(df,target=target)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        # 3. Créer le pipeline complet (Preprocessing + Modèle)
        model_pipeline = Pipeline(steps=[
            ('preprocessor', preprocessor),
            ('regressor', RandomForestRegressor(n_estimators=100, random_state=42))
        ])

        # 4. Entraînement
        logger.info(f"⏳ Entraînement du modèle {target} en cours...")
        print("Entraînement du modèle en cours...")
        model_pipeline.fit(X_train, y_train)

        # 5. Évaluation
        y_pred = model_pipeline.predict(X_test)
        metrics = {
            'target': target,
            'rmse': float(mean_squared_error(y_test, y_pred, squared=False)),
            'r2': float(r2_score(y_test, y_pred)),
            'test_size': int(len(y_test)),
            'timestamp': pd.Timestamp.now()
        }


        # 6. Sauvegarde du modèle (pour FastAPI)
        os.makedirs(MODEL_DIR, exist_ok=True)
        model_filename = os.path.join(MODEL_DIR,f'consobat_model_{target}.joblib')
        joblib.dump(model_pipeline, model_filename)
        logger.info(f"✅ Modèle ({target}) sauvegardé dans {model_filename}")

        # 7. Stockage des métriques dans PostgreSQL
        metrics_df = pd.DataFrame([metrics])
        metrics_df.to_sql('model_metrics', engine, if_exists='append', index=False)
        logger.info(f"✅ Métriques pour {target} enregistrées dans 'model_metrics'.")
        return metrics

    except Exception as e:
        logger.error(f"❌ Erreur lors de l'entraînement de {target} : {str(e)}")
        raise e

if __name__ == "__main__":
    # Mode script pour test local
    try:
        logger.info("--- DÉMARRAGE DU SCRIPT D'ENTRAÎNEMENT ---")
        train_and_save(target='site_energy_use_wn_kbtu')
        train_and_save(target='total_ghg_emissions')
        logger.info("--- TOUS LES MODÈLES ONT ÉTÉ ENTRAÎNÉS AVEC SUCCÈS ---")
    except Exception as e:
        logger.critical(f"Échec critique du pipeline d'entraînement : {e}")
