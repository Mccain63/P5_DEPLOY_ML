import os
import sys
import joblib
import pandas as pd
import numpy as np
import logging
from pathlib import Path
from sklearn.metrics import r2_score  # Importé en haut pour la performance

# Importations de votre projet
from Load_CSV_to_SQL.src.database import get_db_engine
from Modeling_Train_Predict.src.feature_engineering import create_features

# 1. Configuration du chemin racine du projet
# On remonte de deux niveaux pour atteindre la racine depuis le dossier 'src'
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 2. Configuration du Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("model_validation")

# 3. Configuration des constantes
MODEL_DIR = PROJECT_ROOT / "models"
R2_THRESHOLD = 0.40


def validate_model(target: str):
    """
    Valide le modèle pour une cible donnée en comparant le score R2
    obtenu sur les données réelles avec un seuil prédéfini.
    """
    logger.info(f"--- Début de la validation pour la cible : {target} ---")

    # Définition du chemin du modèle pour cette cible spécifique
    # On suppose que vos modèles sont nommés : model_site_energy_use_wn_kbtu.joblib
    model_path = MODEL_DIR / f"consobat_model_{target}.joblib"

    if not model_path.exists():
        logger.error(f"❌ Fichier modèle introuvable : {model_path}")
        return False

    try:
        # 4. Connexion à la base de données via la fonction robuste
        engine = get_db_engine()

        # 5. Chargement du modèle
        model_pipeline = joblib.load(model_path)
        logger.info(f"✅ Modèle chargé : {model_path.name}")

        # 6. Chargement des données de validation
        # On utilise l'engine sécurisé ici
        query = "SELECT * FROM consobat_cleaned"
        df = pd.read_sql(query, engine)
        logger.info(f"✅ {len(df)} lignes chargées depuis la base de données.")

        # 7. Préparation des données (Feature Engineering)
        # On suppose que create_features retourne X (features) et y (target)
        X, y, _, _, _ = create_features(df, target=target)

        # 8. Prédiction
        y_pred_log = model_pipeline.predict(X)
        y_original = np.expm1(y)
        y_pred_original = np.expm1(y_pred_log)
        current_r2 = r2_score(y_original, y_pred_original)

        logger.info(f"📊 Score R2 actuel pour {target} : {current_r2:.4f}")

        # 9. Vérification du seuil
        if current_r2 >= R2_THRESHOLD:
            logger.info(f"🚀 VALIDATION RÉUSSIE : {current_r2:.4f} >= {R2_THRESHOLD}")
            return True
        else:
            logger.error(f"❌ VALIDATION ÉCHOUÉE : {current_r2:.4f} < {R2_THRESHOLD}")
            return False

    except Exception as e:
        # On log l'erreur mais on ne fait pas sys.exit(1) ici pour laisser le loop continuer
        logger.error(f"❌ Erreur critique lors de la validation de {target} : {e}")
        return False


if __name__ == "__main__":
    # Liste des cibles à valider
    targets = ['site_energy_use_wn_kbtu', 'total_ghg_emissions']
    all_passed = True

    for t in targets:
        if not validate_model(t):
            all_passed = False

    # Résultat final
    if not all_passed:
        logger.error("🛑 ÉCHEC : Le pipeline de validation a échoué pour l'une des cibles.")
        sys.exit(1)  # On quitte avec un code d'erreur pour le CI/CD
    else:
        logger.info("✨ SUCCÈS : Toutes les validations sont passées !")
        sys.exit(0)  # On quitte avec succès
