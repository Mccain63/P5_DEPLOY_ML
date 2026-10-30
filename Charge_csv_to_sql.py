import io
import os
import shutil
import tempfile
import traceback
import logging
import csv
from logging.handlers import RotatingFileHandler
import pandas as pd
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from sqlalchemy import create_engine

# --- CONFIGURATION DU LOGGING ---
LOG_FILENAME = "app_debug.log"
logger = logging.getLogger("csv_uploader")
logger.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

file_handler = RotatingFileHandler(LOG_FILENAME, maxBytes=5 * 1024 * 1024, backupCount=3, encoding='utf-8')
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

# --- CONFIGURATION DATABASE ---
DB_URL = "postgresql://Acces_ML_P5:Acces_ML_P5@localhost:5432/P5_DEPLOY_ML"
engine = create_engine(DB_URL)

app = FastAPI()


# --- FONCTION MAGIQUE : MÉTHODE COPY POUR POSTGRES (COMPATIBLE PSYCOPNG v3) ---
def psql_insert_copy(table, conn, keys, data_iter):
    """
    Méthode ultra-rapide utilisant COPY.
    Compatible avec psycopg (version 3).
    """
    dbapi_conn = conn.connection
    with dbapi_conn.cursor() as cur:
        s_buf = io.StringIO()
        writer = csv.writer(s_buf)

        for row in data_iter:
            clean_row = []
            for item in row:
                if item is None or (isinstance(item, float) and pd.isna(item)):
                    clean_row.append(None)
                elif hasattr(item, 'decode'):
                    try:
                        clean_row.append(item.decode('utf-8', errors='replace'))
                    except Exception:
                        clean_row.append(str(item))
                else:
                    clean_row.append(item)
            writer.writerow(clean_row)

        s_buf.seek(0)

        # Préparation de la requête SQL
        columns = ', '.join([f'"{k}"' for k in keys])
        table_name = f'"{table.schema}.{table.name}"' if table.schema else f'"{table.name}"'
        sql = f'COPY {table_name} ({columns}) FROM STDIN WITH CSV'

        # --- LA CORRECTION : Utilisation de copy() pour psycopg v3 ---
        # On passe l'objet s_buf directement
        cur.copy(sql, s_buf)


# --- LOGIQUE DE TRAITEMENT ---

def process_csv_task(temp_file_path: str, filename: str, table_name: str):
    try:
        logger.info(f"🚀 DEBUT DU TRAITEMENT : {filename}")

        chunk_size = 10000
        first_chunk = True

        for chunk in pd.read_csv(temp_file_path, low_memory=False, chunksize=chunk_size):
            # 1. Nettoyage colonnes
            chunk.columns = [c.replace(' ', '_').replace('-', '_').lower() for c in chunk.columns]

            # 2. Nettoyage des NaN
            chunk = chunk.where(pd.notnull(chunk), None)

            # 3. Nettoyage des types bytes (Prévient le Warning Pandas et l'erreur TypeError)
            # On utilise explicitement 'object' et 'str' pour éviter le warning
            for col in chunk.select_dtypes(include=['object', 'str']).columns:
                chunk[col] = chunk[col].apply(
                    lambda x: x.decode('utf-8', errors='replace') if hasattr(x, 'decode') else x
                )

            if_exists_param = 'replace' if first_chunk else 'append'

            logger.info(f"Insertion morceau ({len(chunk)} lignes) via COPY...")

            chunk.to_sql(
                name=table_name,
                con=engine,
                if_exists=if_exists_param,
                index=False,
                method=psql_insert_copy
            )

            first_chunk = False

        logger.info(f"✅ SUCCES : {filename} termine avec succès.")

    except Exception as e:
        logger.error("❌ --- ERREUR CRITIQUE DETECTEE ---")
        logger.error(traceback.format_exc())
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
            logger.info(f"🗑️ Fichier temporaire supprime.")


# --- ROUTES API ---

@app.post("/upload-csv/")
async def upload_csv(background_tasks: BackgroundTasks, table_name: str, file: UploadFile = File(...)):
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Le fichier doit etre un CSV.")

    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
    try:
        shutil.copyfileobj(file.file, temp_file)
        temp_file.close()
        background_tasks.add_task(process_csv_task, temp_file.name, file.filename, table_name)
        return {"status": "Processing started", "filename": file.filename}
    except Exception as e:
        if os.path.exists(temp_file.name): os.remove(temp_file.name)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8080)
