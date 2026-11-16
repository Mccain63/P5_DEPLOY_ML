import os
import sys
import joblib
import pandas as pd
import logging
from sqlalchemy import create_engine

# Configuration pour pouvoir importer les autres modules
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
sys.path.append(PROJECT_ROOT)

from Modeling_Train_Predict.src.feature_engineering import create_features

# Configuration Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("model_validation")

# Configuration (Doit correspondre à train_model.py)
MODEL_DIR = os.path.join(PROJECT_ROOT, "models")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:pass@localhost:5432/P5_DEPLOY_ML")
# On définit un seuil minimal de R2 pour valider le modèle
R2_THRESHOLD = 0.70

def validate_model(target: str):
    """
    Charge le modèle, charge les données et vérifie si le score est acceptable.
    """
    model_path = os.path.join(MODEL_DIR, f"consobat_model_{target}.joblib")

    if not os.path.exists(model_path):
        logger.error(f"❌ Modèle introuvable : {model_path}")
        sys.exit(1)

    try:
        # 1. Charger le modèle
        model_pipeline = joblib.load(model_path)
        logger.info(f"✅ Modèle {target} chargé avec succès.")

        # 2. Charger les données (on utilise la table nettoyée pour valider)
        # Note: Dans un vrai pipeline, on utiliserait un dataset de validation séparé

        engine = create_engine(DATABASE_URL)
        df = pd.read_sql("SELECT * FROM consobat_cleaned", engine)

        # 3. Préparer les données pour la validation
        X, y, _ = create_features(df, target=target)

        # On fait une prédiction sur l'ensemble (ou un split test)
        y_pred = model_pipeline.predict(X)

        # 4. Calculer le score
        from sklearn.metrics import r2_score
        current_r2 = r2_score(y, y_pred)

        logger.info(f"📊 Score R2 actuel pour {target} : {current_r2:.4f}")

        # 5. Vérification du seuil
        if current_r2 >= R2_THRESHOLD:
            logger.info(f"🚀 VALIDATION RÉUSSIE : Le modèle dépasse le seuil de {R2_THRESHOLD}")
            return True
        else:
            logger.error(f"❌ VALIDATION ÉCHOUÉE : Le score {current_r2:.4f} est inférieur au seuil {R2_THRESHOLD}")
            return False

    except Exception as e:
        logging.exception(f"❌ Erreur lors de la validation : {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    # On peut tester sur les deux cibles par défaut
    targets = ['site_energy_use_wn_kbtu', 'total_ghg_emissions']
    all_passed = True

    for t in targets:
        if not validate_model(t):
            all_passed = False

    if not all_passed:
        logger.error("Le pipeline de validation a échoué pour l'une des cibles.")
        sys.exit(1)
    else:
        logger.info("Toutes les validations sont passées !")
        sys.exit(0)