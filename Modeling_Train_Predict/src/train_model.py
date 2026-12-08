import logging
import os

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline

from Modeling_Train_Predict.src.feature_engineering import create_features

# Configuration du logging (identique à main.py pour la cohérence)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("training_pipeline")

# 1. Calculer la racine du projet (2 niveaux au dessus de ce fichier)
# src/train_model.py -> src/ -> Modeling_Train_Predict/ -> [ROOT]
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))

# 2. Définir le dossier des modèles à la racine du projet
MODEL_DIR = os.path.join(PROJECT_ROOT, "models")

# Config DB
from Load_CSV_to_SQL.src.database import get_db_engine

engine = get_db_engine()

# HYPERPARAMÈTRES GridSearchCV

BEST_RF_PARAMS = {
    'n_estimators': 200,          # Augmenté pour la stabilité
    'max_depth': 20,              # Évite le surapprentissage (overfitting)
    'min_samples_split': 5,       # Plus élevé pour généraliser
    'min_samples_leaf': 2,        # Évite de créer des feuilles trop spécifiques
    'max_features': 'sqrt',       # Réduit la corrélation entre les arbres
    'bootstrap': True,
    'random_state': 42,
    'n_jobs': -1                  # Utilise tous les processeurs pour aller plus vite
}

def train_and_save(target: str):
    """
    Entraîne un modèle de régression sur les données nettoyées et sauvegarde le pipeline.
    """
    try:
        logger.info(f"🚀 Début de l'entraînement pour la cible : {target}")
        df = pd.read_sql("SELECT * FROM consobat_cleaned", engine)
        if df.empty: raise ValueError("La table 'consobat_cleaned' est vide.")

        # 1. Créer les features
        X, y, preprocessor, numeric_features, categorical_features = create_features(
            df, target=target
        )
        # On entraîne le modèle sur le log de la cible pour stabiliser les prédictions
        y = np.log1p(y)

        # 2. Sauvegarder colonnes + TYPES
        os.makedirs(MODEL_DIR, exist_ok=True)

        feature_cols_path = os.path.join(MODEL_DIR, f"feature_cols_{target}.joblib")
        joblib.dump(X.columns.tolist(), feature_cols_path)

        col_types_path = os.path.join(MODEL_DIR, f"col_types_{target}.joblib")
        joblib.dump({
            "numeric_features": numeric_features,
            "categorical_features": categorical_features,
        }, col_types_path)
        logger.info(f"✅ Colonnes + types sauvegardés : {col_types_path}")

       # 3. Split / CV / Entraînement

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        # Créer le pipeline complet (Preprocessing + Modèle)
        model_pipeline = Pipeline(steps=[
            ('preprocessor', preprocessor),
            ('regressor', RandomForestRegressor(**BEST_RF_PARAMS))
        ])
        # 3.1 CALCUL DES MÉTRIQUES VIA CROSS-VALIDATION (Pour le Train + STD) ---
        logger.info(f"⏳ Calcul de la Cross-Validation pour {target}...")
        cv = KFold(n_splits=5, shuffle=True, random_state=42)

        # 3.2 On définit les scores à calculer
        scoring = ['r2', 'neg_root_mean_squared_error', 'neg_mean_absolute_error']
        cv_results = cross_validate(model_pipeline, X_train, y_train, cv=cv, scoring=scoring)

        # 3.3 Extraction des moyennes et std (on inverse les signes des erreurs car sklearn utilise des 'neg_')
        metrics_train = {
            'r2_train': round(float(np.mean(cv_results['test_r2'])), 2),
            'r2_train_std': round(float(np.std(cv_results['test_r2'])), 2),
            'rmse_train': round(-float(np.mean(cv_results['test_neg_root_mean_squared_error'])), 2),
            'rmse_train_std': round(float(np.std(cv_results['test_neg_root_mean_squared_error'])), 2),
            'mae_train': round(-float(np.mean(cv_results['test_neg_mean_absolute_error'])), 2),
            'mae_train_std': round(float(np.std(cv_results['test_neg_mean_absolute_error'])), 2),
        }

        # 4. Entraînement
        logger.info(f"⏳ Entraînement du modèle {target} en cours...")
        print("Entraînement du modèle en cours...")
        model_pipeline.fit(X_train, y_train)

        # On récupère les noms des colonnes après le passage dans le ColumnTransformer
        final_feature_names = model_pipeline.named_steps['preprocessor'].get_feature_names_out()

        print("\n--- 🚀 VÉRIFICATION FINALE (COLONNES REÇUES PAR LE MODÈLE) ---")
        print(f"Nombre total de features après transformation : {len(final_feature_names)}")
        for i, name in enumerate(final_feature_names):
            print(f"{i}: {name}")
        print("------------------------------------------------------------\n")
        # Sauvegarder cette liste dans un fichier texte pour l'audit
        with open(os.path.join(MODEL_DIR, f"final_features_{target}.txt"), "w") as f:
            for name in final_feature_names:
                f.write(f"{name}\n")

        # 5. Évaluation
        y_pred_log = model_pipeline.predict(X_test)
        # On limite les valeurs log pour éviter que expm1 ne crée des "infinités"
        # On clip entre -700 et 700 (valeurs sûres pour float64)
        y_pred_log = np.clip(y_pred_log, a_min=-700, a_max=700)

        # On revient à l'échelle originale (kBtu) ---
        # On utilise l'inverse de np.log1p, qui est np.expm1
        y_test_original = np.expm1(y_test)
        y_pred_original = np.expm1(y_pred_log)

        metrics_test = {
            'r2_test': round(float(r2_score(y_test_original, y_pred_original)),2),
            'rmse_test': int(round(float(np.sqrt(mean_squared_error(y_test_original, y_pred_original))))),
            'mae_test': int(round(float(mean_absolute_error(y_test_original, y_pred_original)))),
        }

        final_metrics  = {
            'target': target,
            **metrics_train,
            **metrics_test,
            'timestamp': pd.Timestamp.now()
        }

        # 6. Sauvegarde du modèle (pour FastAPI)
        os.makedirs(MODEL_DIR, exist_ok=True)
        model_filename = os.path.join(MODEL_DIR, f'consobat_model_{target}.joblib')
        joblib.dump(model_pipeline, model_filename)

        # 7. Stockage des métriques dans PostgreSQL
        pd.DataFrame([final_metrics]).to_sql('model_metrics', engine, if_exists='append', index=False)

        return final_metrics

    except Exception as e:
        logger.error(f"❌ Erreur lors de l'entraînement de {target} : {e!s}")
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
