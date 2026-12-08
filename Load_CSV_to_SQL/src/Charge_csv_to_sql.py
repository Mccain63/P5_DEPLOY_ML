import re
import os
import random
import typing
import logging
from typing import Any

import pandas as pd
from sqlalchemy import text

from Load_CSV_to_SQL.src.database import get_db_engine

engine = get_db_engine()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# MAPPING DES VARIANTES DE NOMS DE COLONNES
# ──────────────────────────────────────────────────────────────────────────────
COLUMN_ALIASES = {
    "PropertyGFABuildings": "PropertyGFABuilding(s)",
    "BuildingName": "PropertyName",
}

# ──────────────────────────────────────────────────────────────────────────────
# NETTOYAGE SÉPARATEURS DE MILLE  ('88,434' → '88434', '16,927.4' → '16927.4')
# ──────────────────────────────────────────────────────────────────────────────
_THOUSANDS_RE = re.compile(r'^\s*-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\s*$')


def strip_thousands(series: pd.Series) -> pd.Series:
    """
    Retire les séparateurs de milliers (virgules entre groupes de 3 chiffres).
    Sûr : ne modifie que les valeurs qui matchent le pattern numérique.
    """
    s_str = series.astype(str)
    mask = s_str.str.match(_THOUSANDS_RE)
    if not mask.any():
        return series
    out = series.copy()
    out.loc[mask] = s_str.loc[mask].str.replace(",", "", regex=False)
    return out


# ──────────────────────────────────────────────────────────────────────────────
# UTILITAIRES
# ──────────────────────────────────────────────────────────────────────────────
def is_numeric_type(tp) -> bool:
    if tp in (int, float):
        return True
    origin = typing.get_origin(tp)
    if origin is typing.Union or (hasattr(typing, "UnionType") and origin is typing.UnionType):
        return any(is_numeric_type(a) for a in typing.get_args(tp))
    return False


def sanitize_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, float):
        if pd.isna(val) or val != val:
            return None
        if val.is_integer():
            return int(val)
        return val
    if isinstance(val, str):
        v = val.strip()
        if v.lower() in ("", "nan", "na", "none", "null"):
            return None
        return v
    return val


def validate_and_collect(records, schema_model):
    from pydantic import ValidationError
    valid, errors = [], []
    for record in records:
        try:
            clean = {str(k).strip(): sanitize_value(v) for k, v in record.items()}
            validated = schema_model.model_validate(clean)
            valid.append(validated.model_dump())
        except ValidationError as ve:
            record["error_detail"] = ve.json()
            errors.append(record)
        except Exception as e:
            record["error_detail"] = str(e)
            errors.append(record)
    return valid, errors


# ──────────────────────────────────────────────────────────────────────────────
# PIPELINE D'IMPORTATION + SAMPLING 1%
# ──────────────────────────────────────────────────────────────────────────────
def process_csv_with_schema(
    temp_file_path: str,
    filename: str,
    table_name: str,
    schema_model: Any,
    sampling_rate: float = 0.01,  # ← 1% par défaut
) -> bool:
    """
    - Importe le CSV dans la table PostgreSQL (upsert).
    - Sauvegarde un échantillon de `sampling_rate` (défaut 1%) dans data/processed/.
    Retourne True si ≥ 1 ligne insérée, lève Exception sinon.
    """
    total_success = 0
    total_errors = 0
    staging_table = f"staging_{table_name}"
    first_chunk = True
    chunk_size = 5000

    # ✅ FIX #1 : accumulation de toutes les lignes valides pour le sampling
    all_valid_records: list[dict] = []

    try:
        logger.info(f"🚀 DÉBUT IMPORTATION : {filename} → {table_name}")

        # ═══ LECTURE CSV ═══
        df_raw = pd.read_csv(temp_file_path, low_memory=False)
        logger.info(f"   📄 CSV lu : {df_raw.shape[0]} lignes × {df_raw.shape[1]} colonnes")

        if df_raw.empty:
            raise ValueError("Le fichier CSV est vide (0 ligne de données).")

        # ═══ NORMALISATION COLONNES ═══
        df_raw.columns = [c.strip() for c in df_raw.columns]
        rename_map = {k: v for k, v in COLUMN_ALIASES.items() if k in df_raw.columns}
        if rename_map:
            logger.info(f"   🔄 Rename colonnes: {rename_map}")
            df_raw = df_raw.rename(columns=rename_map)

        # ═══ ✅ FIX #3 : NETTOYAGE SÉPARATEURS DE MILLE ═══
        # Compat pandas ≥ 2.0 (dtype 'str' ET 'object')
        for col in df_raw.columns:
            if not pd.api.types.is_numeric_dtype(df_raw[col]) and not pd.api.types.is_bool_dtype(df_raw[col]):
                df_raw[col] = strip_thousands(df_raw[col])

        # ═══ VALIDATION PYDANTIC ═══
        records = df_raw.to_dict("records")
        valid_records, error_records = validate_and_collect(records, schema_model)
        total_success = len(valid_records)
        total_errors = len(error_records)

        if total_errors > 0:
            logger.warning(f"   ⚠️ {total_errors} lignes invalides.")
            if error_records:
                first_err = error_records[0].get("error_detail", "N/A")
                logger.warning(f"   🔍 1re erreur: {str(first_err)[:500]}")

        if total_success == 0:
            raise ValueError(f"Toutes les {len(records)} lignes ont échoué la validation Pydantic.")

        logger.info(f"   ✅ {total_success} lignes valides, {total_errors} rejetées.")

        # ═══ ✅ FIX #1 : accumulation pour le sampling ═══
        all_valid_records.extend(valid_records)

        # ═══ ÉCRITURE STAGING + UPSERT ═══
        df_valid = pd.DataFrame(valid_records)
        # ✅ Dédoublonner : garder la dernière année par bâtiment
        if 'data_year' in df_valid.columns:
            df_valid = df_valid.sort_values('data_year', ascending=False)
            before = len(df_valid)
            df_valid = df_valid.drop_duplicates(subset=['ose_building_id'], keep='first')
            after = len(df_valid)
            if before != after:
                logger.info(f"   🔄 Dédoublonnage: {before} → {after} lignes (dernière année gardée par bâtiment)")

        df_valid = df_valid.where(pd.notnull(df_valid), None)
        df_valid.to_sql(name=staging_table, con=engine, if_exists="replace", index=False)

        with engine.begin() as conn:
            target_exists = conn.execute(
                text("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = :t)"),
                {"t": table_name}
            ).scalar()

            if not target_exists:
                logger.info(f"   📦 Table '{table_name}' inexistante → création...")
                df_valid.to_sql(name=table_name, con=conn, if_exists="replace", index=False)
                conn.execute(text(
                    f"ALTER TABLE {table_name} ADD CONSTRAINT uq_{table_name}_ose UNIQUE (ose_building_id)"
                ))
            else:
                cols = [
                    row[0] for row in conn.execute(text(
                        f"SELECT column_name FROM information_schema.columns "
                        f"WHERE table_name = '{staging_table}'"
                    ))
                ]
                cols_str = ", ".join(f'"{c}"' for c in cols)

                # Types réels de la table cible
                target_col_types = dict(conn.execute(text(
                    f"SELECT column_name, data_type FROM information_schema.columns "
                    f"WHERE table_name = '{table_name}'"
                )).fetchall())

                # CAST boolean uniquement si la cible l'exige
                select_exprs = [
                    f'CAST("{c}" AS boolean) AS "{c}"' if target_col_types.get(c) == "boolean" else f'"{c}"'
                    for c in cols
                ]
                select_str = ", ".join(select_exprs)

                update_cols = ", ".join(
                    f'"{c}" = EXCLUDED."{c}"' for c in cols if c != "ose_building_id"
                )

                conn.execute(text(f"""
                    INSERT INTO {table_name} ({cols_str})
                    SELECT {select_str}
                    FROM {staging_table}
                    ON CONFLICT (ose_building_id)
                    DO UPDATE SET {update_cols}
                """))

            conn.execute(text(f"DROP TABLE IF EXISTS {staging_table}"))

        logger.info(f"   ✅ Importation réussie dans {table_name}")

    except Exception as e:
        logger.exception(f"❌ ERREUR FATALE lors du traitement du CSV : {e}")
        try:
            with engine.begin() as conn:
                conn.execute(text(f"DROP TABLE IF EXISTS {staging_table}"))
        except Exception:
            pass
        raise

    finally:
        # ═══ ✅ FIX #2 (import random) + SAMPLING 1% ═══
        if all_valid_records and sampling_rate < 1.0:
            try:
                sample_size = max(1, int(len(all_valid_records) * sampling_rate))
                sample = random.sample(all_valid_records, sample_size)
                sample_df = pd.DataFrame(sample)
                sample_df = sample_df.where(pd.notnull(sample_df), None)

                sample_dir = "data/processed"
                os.makedirs(sample_dir, exist_ok=True)
                sample_path = os.path.join(sample_dir, f"valid_{filename}")
                sample_df.to_csv(sample_path, index=False)
                logger.info(f"📊 Échantillon {sampling_rate*100:.0f}% ({sample_size} lignes) → {sample_path}")
            except Exception as e:
                logger.warning(f"⚠️ Échec du sampling (non bloquant) : {e}")

        # Nettoyage fichier temporaire
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)

    return True
