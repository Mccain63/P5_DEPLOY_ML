import os
import sys
import logging
import shutil
import tempfile
import joblib
import pandas as pd
from typing import Annotated
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, status
from pydantic import BaseModel

# Imports de la logique métier et des schémas
from API_FastAPI.src.schemas import BuildingSchema

# Ajout de la racine du projet au sys.path
# Cela permet à Python de trouver le dossier "Load_CSV_to_SQL"
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

# Imports des modules métier (maintenant que le sys.path est mis à jour)from Load_CSV_to_SQL.src.Charge_csv_to_sql import process_csv_with_schema
from Load_CSV_to_SQL.src.Charge_csv_to_sql import process_csv_with_schema
from Load_CSV_to_SQL.src.clean_consobat_data import run_pipeline

# Configuration du logging
logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="ConsoBat Energy Predictor")

# Charger le modèle au démarrage de l'API
# Note: Assurez-vous que le chemin vers le modèle est correct par rapport à l'endroit où vous lancez uvicorn
MODEL_PATH = "models/consobat_model.joblib"
if os.path.exists(MODEL_PATH):
    model = joblib.load(MODEL_PATH)
else:
    model = None
    logger.warning(f"Modèle non trouvé à l'emplacement : {MODEL_PATH}")

# --- CONFIGURATION DES TABLES ---
ALLOWED_TABLES = {"donnees_batiment": BuildingSchema}
CLEANED_TABLE = "consobat_cleaned"

# Schéma de données reçu de l'interface utilisateur pour la prédiction
class BuildingInput(BaseModel):
    NumberofBuildings: int
    NumberofFloors: int
    PropertyGFATotal: float
    Mono_multi_usage: int
    LargestPropertyUseType: str

@app.get("/")
def read_root():
    return {"status": "API Active", "model_loaded": model is not None}

@app.post("/predict")
def predict_energy(data: BuildingInput):
    if model is None:
        raise HTTPException(status_code=503, detail="Modèle non chargé sur le serveur.")

    # Transformer l'entrée en DataFrame pour le pipeline
    input_df = pd.DataFrame([data.dict()])

    # Prédiction
    prediction = model.predict(input_df)

    return {
        "predicted_site_energy_kBtu": float(prediction[0]),
        "unit": "kBtu"
    }

router = APIRouter()

# 1. Définition des schémas de réponse (Outputs) via Pydantic
class ErrorDetail(BaseModel):
    detail: str

# 2. Définition des types d'entrées réutilisables (Inputs) via Annotated
# Cela permet de nettoyer la signature de la fonction
CsvFile = Annotated[UploadFile, File(...)]

@router.post(
    "/upload-csv/",
    # On utilise les modèles Pydantic pour documenter les réponses
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorDetail,
            "description": "Table non autorisée ou schéma non défini.",
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "description": "Erreur interne du serveur lors de l'upload.",
        },
    },
)

def upload_csv(background_tasks: BackgroundTasks, table_name: str, file: CsvFile):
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
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8080, reload=True)