import logging
import os
import sys
from typing import Any

from sqlalchemy import create_engine, text

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

from API_FastAPI.src.schemas import BuildingSchema
from Load_CSV_to_SQL.src.database import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def get_sql_type(python_type):
    mapping = {
        int: "BIGINT",
        float: "DOUBLE PRECISION",
        str: "TEXT",
        bool: "BOOLEAN"
    }
    return mapping.get(python_type, "TEXT")

def create_table_from_pydantic(conn, table_name: str, pydantic_model: Any):
    columns_sql = []

    for field_name, field_info in pydantic_model.model_fields.items():
        python_type = field_info.annotation
        if hasattr(python_type, "__args__"):
            python_type = python_type.__args__[0]

        sql_type = get_sql_type(python_type)

        # --- CORRECTION DE LA LOGIQUE DE NULLITÉ ---
        if field_name == "ose_building_id":
            constraint = "NOT NULL PRIMARY KEY"
        else:
            # Si le champ a une valeur par défaut (ex: default=None ou default=0)
            # ou s'il est Optional, on autorise le NULL en SQL.
            is_optional = (field_info.default is None) or (
                        hasattr(python_type, "__args__") and python_type.__args__[0] is type(None))
            constraint = "NULL" if is_optional else "NOT NULL"
        columns_sql.append(f'"{field_name}" {sql_type} {constraint}')

    create_stmt = f"CREATE TABLE IF NOT EXISTS {table_name} (\n  {',\n  '.join(columns_sql)}\n);"
    logger.info(f"Exécution de la création de la table : {table_name}")
    conn.execute(text(create_stmt))

def setup_everything():
    try:
        target_url = engine.url
        target_db = target_url.database
        user = target_url.username
        password = target_url.password
        host = target_url.host
        port = target_url.port

        sys_url = f"postgresql://{user}:{password}@{host}:{port}/postgres"
        sys_engine = create_engine(sys_url)

        with sys_engine.connect() as conn:
            result = conn.execute(text(f"SELECT 1 FROM pg_database WHERE datname = '{target_db}'"))
            if not result.fetchone():
                conn.execute(text(f"CREATE DATABASE {target_db} OWNER {user}"))
                logger.info(f"✅ Base de données '{target_db}' créée.")
            conn.commit()

        logger.info(f"🏗️ Initialisation des tables dans '{target_db}'...")
        with engine.begin() as conn:
            # A. Création de la table SOURCE (donnees_batiment)
            create_table_from_pydantic(conn, "donnees_batiment", BuildingSchema)
            logger.info("✅ Table 'donnees_batiment' créée/vérifiée.")

            # B. Création de la table DESTINATION (Version complète pour l'Upsert)
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS consobat_cleaned (
                    ose_building_id BIGINT PRIMARY KEY,
                    data_year INTEGER,
                    primary_property_type TEXT,
                    neighborhood TEXT,
                    latitude DOUBLE PRECISION,
                    longitude DOUBLE PRECISION,
                    year_built INTEGER,
                    number_of_buildings DOUBLE PRECISION,
                    number_of_floors INTEGER,
                    property_gfa_total DOUBLE PRECISION,
                    property_gfa_parking DOUBLE PRECISION,
                    property_gfa_buildings DOUBLE PRECISION,
                    compliance_status TEXT,
                    list_of_all_property_use_types TEXT,
                    largest_property_use_type TEXT,
                    largest_property_use_type_gfa DOUBLE PRECISION,
                    second_largest_property_use_type TEXT,
                    second_largest_property_use_type_gfa DOUBLE PRECISION,
                    third_largest_property_use_type TEXT,
                    third_largest_property_use_type_gfa DOUBLE PRECISION,
                    site_energy_use_wn_kbtu DOUBLE PRECISION,
                    steam_use_kbtu DOUBLE PRECISION,
                    electricity_kbtu DOUBLE PRECISION,
                    natural_gas_kbtu DOUBLE PRECISION,
                    outlier TEXT,
                    total_ghg_emissions DOUBLE PRECISION,
                    mono_multi_usage INTEGER
                );
            """))
            logger.info("✅ Table 'consobat_cleaned' créée avec la structure complète.")

            # C. Tables de logs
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
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS prediction_logs (
                    id SERIAL PRIMARY KEY,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    target VARCHAR(50),
                    input_data JSONB,
                    prediction FLOAT,
                    uncertainty_std FLOAT,
                    user_id INTEGER
                );
            """))
            logger.info("✅ Tables de logs initialisées.")

            # C. Tables des scores entrainement
            conn.execute(text("""
                 CREATE TABLE IF NOT EXISTS model_metrics (
                    target VARCHAR(50),
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    r2_train FLOAT, r2_train_std FLOAT,
                    rmse_train FLOAT, rmse_train_std FLOAT,
                    mae_train FLOAT, mae_train_std FLOAT,
                    r2_test FLOAT, rmse_test FLOAT, mae_test FLOAT,
                    PRIMARY KEY (target, timestamp) -- <--- La clé est maintenant le couple (cible + moment)
                 );
             """))
            logger.info("✅ Tables des metrics initialisées.")

            # --- Table des utilisateurs ---
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    role VARCHAR(20) DEFAULT 'user',  -- <--- AJOUT : 'admin', 'user', 'developer', etc.
                    password_reset_required BOOLEAN DEFAULT TRUE  -- <--- LE FLAG
                );
            """))
            logger.info("✅ Table 'users' créée/vérifiée.")
    except Exception as e:
        logger.error(f"❌ ÉCHEC CRITIQUE : {e}")
        raise e


if __name__ == "__main__":
    setup_everything()
