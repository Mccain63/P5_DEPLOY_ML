# --- scripts/setup_database.py ---
import logging
from sqlalchemy import create_engine, text
from Load_CSV_to_SQL.src.database import get_db_config

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)


def setup_everything():
    try:
        # 1. Récupérer la config cible (user, password, dbname, etc.)
        target_config, target_url = get_db_config()
        target_db = target_config["dbname"]
        user = target_config["user"]
        password = target_config["password"]
        host = target_config["host"]
        port = target_config["port"]

        # 2. Connexion à la base 'postgres' (système) pour créer la nouvelle DB
        # On utilise les identifiants de l'admin pour avoir les droits de création
        sys_url = f"postgresql://{user}:{password}@{host}:{port}/postgres"
        logger.info(f"🛠️ Connexion au système pour préparer la base '{target_db}'...")
        sys_engine = create_engine(sys_url)

        with sys_engine.connect() as conn:
            # Vérifier si la base existe, sinon la créer avec le bon OWNER
            result = conn.execute(text(f"SELECT 1 FROM pg_database WHERE datname = '{target_db}'"))
            if not result.fetchone():
                # IMPORTANT : On définit l'OWNER dès la création
                conn.execute(text(f"CREATE DATABASE {target_db} OWNER {user}"))
                logger.info(f"✅ Base de données '{target_db}' créée avec l'utilisateur '{user}' comme propriétaire.")
            else:
                logger.info(f"ℹ️ La base '{target_db}' existe déjà.")
            conn.commit()

        # 3. Connexion à la base cible pour créer les tables
        logger.info(f"🏗️ Initialisation des tables dans '{target_db}'...")
        target_engine = create_engine(target_url)

        with target_engine.connect() as conn:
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

            # Création Table Logs
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS prediction_logs (
                    id SERIAL PRIMARY KEY,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    target VARCHAR(50) NOT NULL,
                    input_data JSONB NOT NULL,
                    prediction FLOAT NOT NULL,
                    uncertainty_std FLOAT NOT NULL
                );
            """))

            # 4. SÉCURITÉ : On force l'attribution de tous les droits à l'utilisateur
            # Cela garantit que même si les tables ont été créées bizarrement, l'utilisateur peut les utiliser.
            logger.info(f"🔐 Attribution des droits (GRANT ALL) à l'utilisateur '{user}'...")
            conn.execute(text(f"GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO {user}"))
            conn.execute(text(f"GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO {user}"))

            conn.commit()
            logger.info("✅ Initialisation et permissions terminées avec succès !")

    except Exception as e:
        logger.error(f"❌ ÉCHEC CRITIQUE de l'initialisation : {e}")
        raise e


if __name__ == "__main__":
    setup_everything()
