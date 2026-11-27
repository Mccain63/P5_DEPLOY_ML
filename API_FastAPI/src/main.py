import os
import sys
import logging
import shutil
import tempfile
import joblib
import numpy as np
import pandas as pd
import json
from sqlalchemy import text
from typing import Dict, Any, Literal, Annotated
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, status, APIRouter
from pydantic import BaseModel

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

app = FastAPI(title="ConsoBat Prédiction conso d'énergie")

# Mapping des unités pour l'affichage
UNIT_MAP = {
    "site_energy_use_wn_kbtu": "kBtu",
    "total_ghg_emissions": "metric tons CO2e"
}

# --- SCHÉMAS PYDANTIC (Pour la validation des réponses) ---
class PredictionResponse(BaseModel):
    target: str
    prediction: float
    unit: str
    uncertainty_std: float  # "Probabilité" représentée par l'écart-type de la prédiction
    confidence_interval_95: dict  # [min, max]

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

import json  # Assure-toi que json est importé en haut du fichier

from sqlalchemy import text  # Assure-toi que text est bien importé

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

# --- ROUTES ---

@app.get("/", response_model=StatusResponse)
def read_root():
    return {
        "status": "API Active",
        "models_loaded": {k: (v is not None) for k, v in MODELS.items()}
    }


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

@app.post("/predict", response_model=PredictionResponse)
async def predict(
    data: BuildingPredictionInput,
    target: Literal["site_energy_use_wn_kbtu", "total_ghg_emissions"],
    background_tasks: BackgroundTasks
):
    """
    Prédit la cible choisie à partir de données brutes fournies par l'utilisateur.
    """
    if MODELS[target] is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Le modèle pour {target} n'est pas disponible. Lancez /train_all d'abord."
        )

    try:
        # 1. Transformer l'entrée en DataFrame
        input_df = data.to_dataframe()

        # --- NOUVEAU : Charger les colonnes de pivot pour l'alignement ---
        usage_cols_path = os.path.join(MODEL_DIR, f"usage_cols_{target}.joblib")
        usage_cols = None
        if os.path.exists(usage_cols_path):
            usage_cols = joblib.load(usage_cols_path)
        # ----------------------------------------------------------------

        # 2 Appliquer le Feature Engineering avec l'alignement
        X, _, _ = create_features(
            input_df,
            target=target,
            usage_columns_to_align=usage_cols  # <--- On passe la liste ici
        )

        # 3. Prédiction
        prediction = MODELS[target].predict(X)[0]

        # 3.1 Calcul de l'incertitude (Probabilité)
        regressor = MODELS[target].named_steps['regressor']

        # Pour obtenir les prédictions de chaque arbre, on doit transformer X via le preprocessor d'abord
        X_transformed = MODELS[target].named_steps['preprocessor'].transform(X)

        # Récupération des prédictions individuelles de chaque arbre
        per_tree_preds = np.array([tree.predict(X_transformed) for tree in regressor.estimators_]).flatten()
        std_dev = float(np.std(per_tree_preds))

        # Intervalle de confiance à 95% (environ +/- 1.96 * std)
        conf_interval = {
            "min": float(prediction - (1.96 * std_dev)),
            "max": float(prediction + (1.96 * std_dev))
        }

        # On passe les données au logger sans bloquer la réponse HTTP
        background_tasks.add_task(
            log_prediction_to_db,
            target=target,
            input_data=data.model_dump(), # On convertit le Pydantic en dict
            prediction=float(prediction),
            std_dev=float(std_dev)
        )

        return {
            "target": target,
            "prediction": float(prediction),
            "unit": UNIT_MAP.get(target, ""),
            "uncertainty_std": std_dev,
            "confidence_interval_95": conf_interval
        }

    except Exception as e:
        logger.error(f"Erreur de prédiction : {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# --- ROUTER POUR L'UPLOAD CSV ---
router = APIRouter()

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
        def process_and_clean(path, filename, t_name, sch):
            # 1. Charger le CSV dans la table SQL (donnees_batiment)
            process_csv_with_schema(path, filename, t_name, sch)

            # 2. Si la table est donnees_batiment, lancer le nettoyage vers consobat_cleaned
            if t_name == "donnees_batiment":
                logger.info("🚀 Lancement du nettoyage automatique vers consobat_cleaned...")
                run_pipeline(t_name, CLEANED_TABLE)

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