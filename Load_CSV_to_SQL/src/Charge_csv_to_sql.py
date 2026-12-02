import os
import pandas as pd
import logging
import tempfile
import json
from typing import Any, List, Dict
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# ==============================================================================
# 1. CONFIGURATION DE LA CONNEXION (POSTGRESQL)
# ==============================================================================
from Load_CSV_to_SQL.src.database import get_db_engine
engine = get_db_engine()

# Configuration du logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__) # <--- Cette ligne est CRUCIALE

def sanitize_value(val: Any) -> Any:
    if pd.isna(val) or str(val).lower() == "nan":
        return None
    if isinstance(val, float) and val.is_integer():
        return int(val)
    if isinstance(val, str):
        val = val.strip()
        if val.lower() == "nan":
            return None
    return val

def validate_and_collect(records: List[Dict[str, Any]], schema_model: Any) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    from pydantic import ValidationError
    valid, errors = [], []

    for record in records:
        try:
            # 1. Nettoyage initial des valeurs (NaN -> None, etc.)
            ultra_clean_record = {k: sanitize_value(v) for k, v in record.items()}

            # 2. On ne normalise plus TOUTES les clés en minuscules ici,
            # car on veut garder les clés originales (comme "Value") pour que Pydantic
            # puisse les matcher avec ses alias.
            # On nettoie juste les espaces autour des clés.
            clean_record = {str(k).strip(): v for k, v in ultra_clean_record.items()}

            # 3. On laisse Pydantic gérer le mapping (nom du champ OU alias)
            validated = schema_model.model_validate(clean_record)
            valid.append(validated.model_dump())

        except ValidationError as ve:
            record["error_detail"] = ve.json()
            errors.append(record)
        except Exception as e:
            record["error_detail"] = str(e)
            errors.append(record)

    return valid, errors


def process_csv_with_schema(temp_file_path: str, filename: str, table_name: str, schema_model: Any):
    try:
        logger.info(f"🚀 DÉBUT IMPORTATION : {filename} vers {table_name}")
        chunk_size = 5000
        total_success, total_errors = 0, 0

        # On crée un nom de table temporaire
        staging_table = f"staging_{table_name}"

        # On s'assure que la table de staging est propre au départ
        # On utilise 'replace' ici car c'est une table de travail temporaire

        # On va accumuler les chunks dans une liste pour tout envoyer d'un coup
        # OU on les envoie dans la table de staging un par un

        first_chunk = True

        for chunk in pd.read_csv(temp_file_path, chunksize=chunk_size, low_memory=False):
            chunk.columns = [c.strip() for c in chunk.columns]

            records = chunk.to_dict("records")
            valid_records, error_records = validate_and_collect(records, schema_model)

            if valid_records:
                df_valid = pd.DataFrame(valid_records)

                # Conversion numérique
                cols_to_float = ['site_eui_kbtu_sf', 'site_eui_wn_kbtu_sf', 'source_eui_kbtu_sf',
                                 'source_eui_wn_kbtu_sf', 'site_energy_use_kbtu', 'site_energy_use_wn_kbtu',
                                 'steam_use_kbtu', 'electricity_kwh', 'electricity_kbtu', 'natural_gas_therms',
                                 'natural_gas_kbtu', 'total_ghg_emissions', 'ghg_emissions_intensity',
                                 'property_gfa_total', 'property_gfa_parking', 'property_gfa_buildings',
                                 'largest_property_use_type_gfa', 'second_largest_property_use_type_gfa',
                                 'third_largest_property_use_type_gfa']
                for col in cols_to_float:
                    if col in df_valid.columns:
                        df_valid[col] = pd.to_numeric(df_valid[col], errors="coerce")

                # IMPORTANT: On remplace les NaN par None (pour que SQL comprenne NULL)
                # ou par 0 si la colonne est NOT NULL
                df_valid = df_valid.where(pd.notnull(df_valid), None)

                # On écrit dans la table de STAGING (pas la table finale !)
                if_exists_param = "replace" if first_chunk else "append"
                df_valid.to_sql(name=staging_table, con=engine, if_exists=if_exists_param, index=False)

                first_chunk = False
                total_success += len(valid_records)

            if error_records:
                total_errors += len(error_records)
                err_df = pd.DataFrame(error_records)
                err_df.to_csv(f"errors_{filename}", index=False)
                logger.warning(f"⚠️ {len(error_records)} lignes invalides.")

        # --- ÉTAPE FINALE : TRANSFERT ATOMIQUE ---
        if total_success > 0:
            with engine.begin() as conn:
                logger.info(f"🔄 Transfert de la table staging vers {table_name}...")

                # On utilise un Upsert pour éviter les doublons et gérer les mises à jour
                # Note: On suppose que 'ose_building_id' est votre clé primaire

                # 1. On récupère les colonnes de la table de staging
                cols_query = conn.execute(
                    text(f"SELECT column_name FROM information_schema.columns WHERE table_name = '{staging_table}'"))
                cols = [row[0] for row in cols_query]
                cols_str = ", ".join([f'"{c}"' for c in cols])

                # 2. Construction de la requête d'Upsert
                update_cols = ", ".join([f'"{c}" = EXCLUDED."{c}"' for c in cols if c != 'ose_building_id'])

                upsert_sql = f"""
                    INSERT INTO {table_name} ({cols_str})
                    SELECT {cols_str} FROM {staging_table}
                    ON CONFLICT (ose_building_id) 
                    DO UPDATE SET {update_cols};
                """
                conn.execute(text(upsert_sql))

                # 3. On supprime la table de staging
                conn.execute(text(f"DROP TABLE {staging_table}"))
                logger.info(f"✅ Importation réussie dans {table_name}")

        logger.info(f"✅ TERMINÉ. Succès: {total_success}, Erreurs: {total_errors}")

    except Exception:
        logger.exception("❌ ERREUR FATALE lors du traitement du CSV")
        # On essaie de supprimer la table staging en cas d'échec pour ne pas polluer la DB
        try:
            engine.execute(text(f"DROP TABLE IF EXISTS staging_{table_name}"))
        except:
            pass
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
