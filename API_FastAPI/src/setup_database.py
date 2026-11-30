# --- scripts/setup_database.py ---
import os
import sys
import logging
from sqlalchemy import create_engine, text

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

# On importe l'engine directement (ce que fait votre database.py)
from Load_CSV_to_SQL.src.database import engine

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

def setup_everything():
    try:
        # 1. Récupérer l'URL de connexion depuis l'engine (on la déduit de l'engine existant)
        target_url = engine.url
        target_db = target_url.database
        user = target_url.username
        password = target_url.password
        host = target_url.host
        port = target_url.port

        # 2. Connexion à la base 'postgres' pour créer la nouvelle DB
        # On reconstruit l'URL système (postgres est la DB par défaut pour créer des DB)
        sys_url = f"postgresql://{user}:{password}@{host}:{port}/postgres"
        logger.info(f"🛠️ Connexion au système pour préparer la base '{target_db}'...")
        sys_engine = create_engine(sys_url)

        with sys_engine.connect() as conn:
            # Vérifier si la base existe
            result = conn.execute(text(f"SELECT 1 FROM pg_database WHERE datname = '{target_db}'"))
            if not result.fetchone():
                conn.execute(text(f"CREATE DATABASE {target_db} OWNER {user}"))
                logger.info(f"✅ Base de données '{target_db}' créée.")
            else:
                logger.info(f"ℹ️ La base '{target_db}' existe déjà.")
            conn.commit()

        # 3. Connexion à la base cible pour créer les tables
        logger.info(f"🏗️ Initialisation des tables dans '{target_db}'...")
        # On utilise l'engine importé (qui est déjà celui de la base cible)
        with engine.connect() as conn:

            # Création Table Metrics
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS model_metrics (
                    target VARCHAR(50) PRIMARY KEY,
                    r2_train FLOAT, r2_train_std FLOAT,
                    rmse_train FLOAT, rmse_train_std FLOAT,
                    mae_train FLOAT, mae_train_std FLOAT,
                    r2_test FLOAT, rmse_test FLOAT, mae_test FLOAT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))

            # Création table error_logs
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS error_logs (
                    id SERIAL PRIMARY KEY,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    task_name VARCHAR(255),
                    error_message TEXT,
                    traceback TEXT,
                    target_table VARCHAR(255)
                );
            """))
            logger.info("✅ Table 'error_logs' prête.")

            conn.commit()
            logger.info("✅ Initialisation et permissions terminées !")

    except Exception as e:
        logger.error(f"❌ ÉCHEC CRITIQUE : {e}")
        raise e

if __name__ == "__main__":
    setup_everything()