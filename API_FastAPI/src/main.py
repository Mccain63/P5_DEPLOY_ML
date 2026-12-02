import os
from pickle import NONE

import sys
import logging
import traceback
import shutil
import tempfile
import joblib
import numpy as np
import pandas as pd
import json
from typing import Dict, Any, Literal, Annotated
from contextlib import asynccontextmanager

from sqlalchemy import text
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, status, APIRouter
from pydantic import BaseModel

from setup_database import setup_everything

# Ajout de la racine du projet au sys.path
# Cela permet à Python de trouver le dossier "Load_CSV_to_SQL"
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))

# Imports charger csv dans PostgreSQL suivant schema et nettoyage données
from Load_CSV_to_SQL.src.Charge_csv_to_sql import process_csv_with_schema
from Load_CSV_to_SQL.src.clean_consobat_data import run_pipeline
from Load_CSV_to_SQL.src.database import get_db_engine
engine = get_db_engine()

from Modeling_Train_Predict.src.feature_engineering import create_features
from Modeling_Train_Predict.src.train_model import train_and_save

# Imports de la logique métier et des schémas
from API_FastAPI.src.schemas import BuildingSchema

# Import schemas minimal données bâtiment pour prédiction
from Modeling_Train_Predict.src.schemas_predict import BuildingPredictionInput

# Configuration du logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("uvicorn.error")

# --- GESTION DU CYCLE DE VIE (LIFESPAN) ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Ce bloc s'exécute au démarrage de l'application.
    """
    try:
        logger.info("🚀 Démarrage de l'application... Initialisation de la base de données...")
        setup_everything()
        logger.info("✅ Initialisation terminée avec succès.")
    except Exception as e:
        logger.error(f"❌ ÉCHEC CRITIQUE lors de l'initialisation : {e}")
        # On peut choisir de stopper l'application si la DB n'est pas prête
        # raise e

    yield  # L'application tourne ici (elle attend les requêtes)

    # --- Ce qui est après le 'yield' s'exécute à la fermeture de l'API ---
    logger.info("🛑 Fermeture de l'application...")


app = FastAPI(title="ConsoBat Prédiction conso d'énergie", lifespan=lifespan) # <--- AJOUTER lifespan=lifespan

# Mapping des unités pour l'affichage
UNIT_MAP = {
    "site_energy_use_wn_kbtu": "kBtu",
    "total_ghg_emissions": "metric tons CO2e"
}

# --- SCHÉMAS PYDANTIC (Pour la validation des réponses) ---
class SinglePrediction(BaseModel):
    target: str
    prediction: float
    unit: str
    uncertainty_std: float
    confidence_interval_95: dict

class DoublePredictionResponse(BaseModel):
    predictions: Dict[str, SinglePrediction]

class MetricsResponse(BaseModel):
    target: str
    train_metrics: Dict[str, float]
    test_metrics: Dict[str, float]

class MessageResponse(BaseModel):
    message: str
    target_table: str | None = None

class StatusResponse(BaseModel):
    status: str
    models_loaded: Dict[str, bool]

class ErrorDetail(BaseModel):
    detail: str

class ErrorLogEntry(BaseModel):
    id: int
    timestamp: str
    task_name: str
    error_message: str
    traceback: str
    target_table: str | None

# Fonction utilitaire pour écrire l'erreur en base
def log_error_to_db(task_name: str, error_msg: str, traceback_str: str, target_table: str = None):
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO error_logs (task_name, error_message, traceback, target_table)
                VALUES (:task, :msg, :tb, :target)
            """), {"task": task_name, "msg": error_msg, "tb": traceback_str, "target": target_table})
    except Exception as e:
        logger.error(f"Impossible d'écrire l'erreur en base : {e}")


# Dictionnaire pour stocker les deux modèles chargés
MODEL_DIR = os.path.join(PROJECT_ROOT, "models")
MODELS = {
    "site_energy_use_wn_kbtu": None,
    "total_ghg_emissions": None
}

def load_models_if_exists():
    """Charge les modèles en mémoire s'ils sont présents sur le disque."""
    for target in MODELS.keys():
        path = os.path.join(MODEL_DIR, f"consobat_model_{target}.joblib")
        if os.path.exists(path):
            MODELS[target] = joblib.load(path)
            logger.info(f"✅ Modèle {target} chargé.")
        else:
            MODELS[target] = None
            logger.warning(f"⚠️ Modèle {target} non trouvé.")

# Charger les modèles au démarrage de l'API
load_models_if_exists()

# --- CONFIGURATION DES TABLES ---
ALLOWED_TABLES = {"donnees_batiment": BuildingSchema}
CLEANED_TABLE = "consobat_cleaned"

# CsvFile type pour l'upload
CsvFile = Annotated[UploadFile, File(...)]

def log_prediction_to_db(target: str, input_data: Dict[str, Any], prediction: float, std_dev: float):
    """
    Enregistre la prédiction dans la table prediction_logs en utilisant
    la fonction CAST pour éviter les erreurs de syntaxe avec les paramètres.
    """
    try:
        with engine.connect() as conn:
            # Utilisation de CAST(:param AS jsonb) pour éviter l'ambiguïté du double ":"
            query = text("""
                INSERT INTO prediction_logs (target, input_data, prediction, uncertainty_std)
                VALUES (:target, CAST(:input_data AS jsonb), :prediction, :uncertainty_std)
            """)

            # On transforme le dictionnaire en string JSON
            input_json_str = json.dumps(input_data)

            conn.execute(query, {
                "target": target,
                "input_data": input_json_str,
                "prediction": prediction,
                "uncertainty_std": std_dev
            })
            conn.commit()
            logger.info(f"💾 Prédiction logguée avec succès pour la cible: {target}")

    except Exception as e:
        # On log l'erreur mais on ne lève pas d'exception pour ne pas bloquer l'API
        logger.error(f"❌ ERREUR CRITIQUE lors du log de la prédiction : {e}")

# CONFIGURATION DU ROUTER ---
router = APIRouter()

# --- ROUTES ---

@app.get("/", response_model=StatusResponse)
def read_root():
    return {
        "status": "API Active",
        "models_loaded": {k: (v is not None) for k, v in MODELS.items()}
    }

@router.get("/errors/", response_model=list[ErrorLogEntry])
async def get_error_logs():
    """Récupère l'historique des erreurs survenues en arrière-plan."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT id, timestamp, task_name, error_message, traceback, target_table FROM error_logs ORDER BY timestamp DESC"))
            return [dict(row._mapping) for row in result]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération des logs : {str(e)}")

@app.get("/metrics/{target}", response_model=MetricsResponse)
async def get_metrics(target: Literal["site_energy_use_wn_kbtu", "total_ghg_emissions"]):
    """Récupère les dernières métriques stockées en BDD."""
    try:
        query = f"SELECT * FROM model_metrics WHERE target = '{target}' ORDER BY timestamp DESC LIMIT 1"
        metrics_df = pd.read_sql(query, engine)

        if metrics_df.empty:
            raise HTTPException(status_code=404, detail="Aucune métrique trouvée.")

        m = metrics_df.iloc[0]

        return {
            "target": target,
            "train_metrics": {
                "r2": m['r2_train'], "r2_std": m['r2_train_std'],
                "rmse": m['rmse_train'], "rmse_std": m['rmse_train_std'],
                "mae": m['mae_train'], "mae_std": m['mae_train_std']
            },
            "test_metrics": {
                "r2": m['r2_test'],
                "rmse": m['rmse_test'],
                "mae": m['mae_test']
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/train_all", response_model=MessageResponse)
async def train_all_models():
    """
    Orchestre le pipeline complet :
    1. Utilise les données nettoyées (consobat_cleaned)
    2. Entraîne les deux modèles (Énergie et Émissions)
    """
    try:
        logger.info("🚀 Lancement du pipeline de nettoyage des données...")
        # On lance l'entraînement pour les deux cibles
        train_and_save(target='site_energy_use_wn_kbtu')
        train_and_save(target='total_ghg_emissions')

        # ÉTAPE 3 : Rafraîchir les modèles en mémoire
        load_models_if_exists()

        return {"message": "Pipeline d'entraînement terminé. Les deux modèles ont été entraînés et chargés."}

    except Exception as e:
        logger.exception(f"Erreur lors de l'entraînement : {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/predict", response_model=DoublePredictionResponse)
async def predict_all(
    data: BuildingPredictionInput,
    background_tasks: BackgroundTasks
):
    """
    Prédit simultanément l'énergie ET les émissions pour les données fournies.
    """
    results = {}
    input_df = data.to_dataframe()

    for target in MODELS:
        if MODELS[target] is None:
            continue

        try:
            # ---------- 1. Feature Engineering (types déjà corrects) ----------
            X, _, _, _, _ = create_features(
                input_df,
                target=target,
                usage_columns_to_align=None,
            )

            # ---------- 2. Reindexation sur les colonnes de l'entraînement ----------
            feature_cols_path = os.path.join(
                MODEL_DIR, f"feature_cols_{target}.joblib"
            )
            col_types_path = os.path.join(
                MODEL_DIR, f"col_types_{target}.joblib"
            )

            if os.path.exists(feature_cols_path):
                expected_cols = joblib.load(feature_cols_path)
                X = X.reindex(columns=expected_cols)

            # ---------- 3. Typage PAR LA LISTE SAUVÉEE (plus de mots-clés) ----------
            if os.path.exists(col_types_path):
                col_types = joblib.load(col_types_path)
                numeric_cols = col_types["numeric_features"]
                categorical_cols = col_types["categorical_features"]

                for col in numeric_cols:
                    if col in X.columns:
                        X[col] = pd.to_numeric(X[col], errors="coerce").fillna(0.0)

                for col in categorical_cols:
                    if col in X.columns:
                        X[col] = (
                            X[col]
                            .astype(str)
                            .str.strip()
                            .str.lower()
                            .replace({"nan": "unknown", "none": "unknown",
                                      "NaN": "unknown", "None": "unknown",
                                      "": "unknown"})
                            .fillna("unknown")
                        )

                print(f"✅ Typage par liste sauveée terminé pour {target}")

            # 4. Prédiction de base
            prediction = float(MODELS[target].predict(X)[0])

            # 5. Calcul de l'incertitude
            regressor = MODELS[target].named_steps['regressor']
            X_trans = MODELS[target].named_steps['preprocessor'].transform(X)
            per_tree   = np.array(
                [t.predict(X_trans) for t in regressor.estimators_]
            ).flatten().astype(float)

            std_dev = float(np.std(per_tree))
            conf_interval = {
                "min": float(prediction - 1.96 * std_dev),
                "max": float(prediction + 1.96 * std_dev),
            }

            # 6. Stockage du résultat
            results[target] = SinglePrediction(
                target=target,
                prediction=float(prediction),
                unit=UNIT_MAP.get(target, ""),
                uncertainty_std=std_dev,
                confidence_interval_95=conf_interval
            )

            # 7. Log en tâche de fond
            background_tasks.add_task(
                log_prediction_to_db,
                target=target,
                input_data=data.model_dump(),
                prediction=float(prediction),
                std_dev=float(std_dev)
            )

        except Exception as e:
            logger.error(f"Erreur sur la cible {target}: {e}", exc_info=True)
            continue

    if not results:
        raise HTTPException(status_code=503, detail="Aucun modèle disponible pour la prédiction.")

    return DoublePredictionResponse(predictions=results)

@router.post(
    "/upload-csv/",
    # On utilise les modèles Pydantic pour documenter les réponses
    response_model=MessageResponse,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorDetail},
        status.HTTP_500_INTERNAL_SERVER_ERROR: {"model": ErrorDetail},
    },
)

async def upload_csv(background_tasks: BackgroundTasks, table_name: str, file: CsvFile):
    if table_name not in ALLOWED_TABLES:
        logger.warning(f"Tentative d'accès non autorisé à la table : {table_name}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Table non autorisée ou schéma non défini."
        )

    schema = ALLOWED_TABLES[table_name]
    # Création du fichier temporaire sécurisé
    fd, temp_path = tempfile.mkstemp(suffix=".csv")

    try:
        with os.fdopen(fd, 'wb') as tmp:
            shutil.copyfileobj(file.file, tmp)

        # Définition des tâches de traitement
        async def process_and_clean(path, filename, t_name, sch):
            try:
                # 1. Charger le CSV dans la table SQL (donnees_batiment)
                process_csv_with_schema(path, filename, t_name, sch)

                # 2. Si la table est donnees_batiment, lancer le nettoyage vers consobat_cleaned
                if t_name == "donnees_batiment":
                    logger.info("🚀 Lancement du nettoyage automatique vers consobat_cleaned...")
                    run_pipeline(t_name, CLEANED_TABLE)

            except Exception as e:
                # On récupère la trace complète de l'erreur (le "stacktrace")
                error_traceback = traceback.format_exc()

                # On log l'erreur en base de données pour qu'elle soit visible dans Swagger
                log_error_to_db(
                    task_name="process_and_clean",
                    error_msg=str(e),
                    traceback_str=error_traceback,
                    target_table=t_name
                )

                # On log aussi dans la console pour le développeur
                logger.error(f"❌ Erreur critique en tâche de fond : {e}\n{error_traceback}")

        # Appel de la tâche de fond
        background_tasks.add_task(
            process_and_clean,
            temp_path,
            file.filename,
            table_name,
            schema
        )

        return {"message": "Traitement lancé en arrière-plan.", "target_table": table_name}

    except Exception as e:
        logger.exception(f"Erreur lors de l'upload : {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

# Inclusion du router
app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8080, reload=True)