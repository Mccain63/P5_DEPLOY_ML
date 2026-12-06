import logging
import os
import sys

# Ajout de la racine du projet au sys.path pour les imports
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

from Load_CSV_to_SQL.src.Charge_csv_to_sql import process_csv_with_schema
from Load_CSV_to_SQL.src.clean_consobat_data import run_pipeline
from Load_CSV_to_SQL.src.database import get_db_engine
from API_FastAPI.src.schemas import BuildingSchema  # Le schéma de la table brute

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def main():
    # CONFIGURATION : Change ces valeurs selon ton projet
    CSV_FILE_PATH = "data/raw"
    TARGET_RAW_TABLE = "donnees_batiment"
    TARGET_CLEANED_TABLE = "consobat_cleaned"

    if not os.path.exists(CSV_FILE_PATH):
        logger.error(f"❌ Fichier CSV introuvable : {CSV_FILE_PATH}")
        sys.exit(1)

    try:
        logger.info("🚀 [CI] Début du processus d'ingestion automatique...")
        csv_files = [f for f in os.listdir(CSV_FILE_PATH) if f.endswith(".csv")]
        if not csv_files:
            logger.warning(f"⚠️ Aucun fichier CSV trouvé dans {CSV_FILE_PATH}")
        else:
            logger.info(f"Trouvé {len(csv_files)} fichier(s) CSV dans {CSV_FILE_PATH}")
            for filename in csv_files:
                file_path = os.path.join(CSV_FILE_PATH, filename)

                # ÉTAPE 1 : Chargement du CSV vers la table brute (donnees_batiment)
                logger.info(f"Étape 1 : Importation du CSV vers '{TARGET_RAW_TABLE}'")
                process_csv_with_schema(
                    temp_file_path=file_path,
                    filename=filename,
                    table_name=TARGET_RAW_TABLE,
                    schema_model=BuildingSchema
                )

        # ÉTAPE 2 : Lancement du pipeline de nettoyage (vers consobat_cleaned)
        logger.info(f"Étape 2 : Nettoyage et transformation vers '{TARGET_CLEANED_TABLE}'")
        run_pipeline(TARGET_RAW_TABLE, TARGET_CLEANED_TABLE)

        logger.info("✅ [CI] Ingestion et nettoyage terminés avec succès !")

    except Exception as e:
        logger.error(f"❌ [CI] ÉCHEC CRITIQUE de l'ingestion : {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
