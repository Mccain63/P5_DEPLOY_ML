import json
import logging
import os
import shutil
import tempfile
import traceback
import math
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal

import joblib
import numpy as np
import pandas as pd

import io


from fastapi import (
    APIRouter, BackgroundTasks, FastAPI, File,
    HTTPException, UploadFile, status, Depends,
)

from fastapi.security import OAuth2PasswordRequestForm  # utilisé dans /token
from sqlalchemy import text
from sqlalchemy.orm import Session
from pydantic import BaseModel

from API_FastAPI.src.auth import (
    pwd_context, oauth2_scheme, SECRET_KEY, ALGORITHM,
    create_access_token, verify_password, get_db,
    get_current_user, get_current_user_allow_reset, get_user_by_username,
    UserRole, User, UserCreate, Token, PasswordResetRequest,
    role_required,
)

# Ajout de la racine du projet au sys.path
# Cela permet à Python de trouver le dossier "Load_CSV_to_SQL"
#sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
#PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))

# Imports charger csv dans PostgreSQL suivant schema et nettoyage données
from Load_CSV_to_SQL.src.Charge_csv_to_sql import process_csv_with_schema
from Load_CSV_to_SQL.src.clean_consobat_data import run_pipeline
from Load_CSV_to_SQL.src.database import get_db_engine

engine = get_db_engine()

# Imports de la logique métier et des schémas
from API_FastAPI.src.schemas import BuildingSchema
from Modeling_Train_Predict.src.feature_engineering import create_features

# Import schemas minimal données bâtiment pour prédiction
from Modeling_Train_Predict.src.schemas_predict import BuildingPredictionInput
from Modeling_Train_Predict.src.train_model import train_and_save

from API_FastAPI.src.setup_database import setup_everything

# Utilisé pour localiser les modèles .joblib
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))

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
    predictions: dict[str, SinglePrediction]

class MetricsResponse(BaseModel):
    target: str
    train_metrics: dict[str, float]
    test_metrics: dict[str, float]

class MessageResponse(BaseModel):
    message: str
    target_table: str | None = None

class StatusResponse(BaseModel):
    status: str
    models_loaded: dict[str, bool]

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
    for target in MODELS:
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

def log_prediction_to_db(target: str, input_data: dict[str, Any], prediction: float, std_dev: float, user_id: int):
    """
    Enregistre la prédiction dans la table prediction_logs en utilisant
    la fonction CAST pour éviter les erreurs de syntaxe avec les paramètres.
    """
    import math

    def _json_safe_recursive(obj: Any) -> Any:
        """Nettoyage récursif pour transformer NaN/Inf en None (null en JSON)."""
        if isinstance(obj, dict):
            return {k: _json_safe_recursive(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [_json_safe_recursive(item) for item in obj]
        elif isinstance(obj, float):
            if math.isnan(obj) or math.isinf(obj):
                return None  # Sera converti en 'null' par json.dumps
            return obj
        elif hasattr(obj, 'item'):  # Gestion des types numpy (float64, etc.)
            val = obj.item()
            if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
                return None
            return val
        return obj

    try:
        # 1. Nettoyage profond de la structure de données
        clean_input = _json_safe_recursive(input_data)

        # 2. Sérialisation en chaîne de caractères JSON
        # 'default=str' permet de gérer les objets complexes (dates, etc.)
        # On utilise 'clean_input' (la version propre)
        input_json_str = json.dumps(clean_input, default=str)

        with engine.connect() as conn:
            # Utilisation de CAST(:param AS jsonb) pour éviter l'ambiguïté du double ":"
            query = text("""
                INSERT INTO prediction_logs (target, input_data, prediction, uncertainty_std, user_id)
                VALUES (:target, CAST(:input_data AS jsonb), :prediction, :uncertainty_std, :user_id)
            """)

            # ⚠️ LA LIGNE ERRONÉE "input_json_str = json.dumps(input_data)" A ÉTÉ SUPPRIMÉE ICI ⚠️

            conn.execute(query, {
                "target": target,
                "input_data": input_json_str, # On utilise la version propre créée à l'étape 2
                "prediction": prediction,
                "uncertainty_std": std_dev,
                "user_id": user_id
            })
            conn.commit()
            logger.info(f"💾 Prédiction loguée — cible: {target}, préd: {prediction}")

    except Exception as e:
        # On log l'erreur mais on ne lève pas d'exception pour ne pas bloquer l'API
        logger.error(f"❌ ERREUR CRITIQUE lors du log de la prédiction : {e}")


async def run_prediction_pipeline(
        input_df: pd.DataFrame,
        target: str
) -> list[SinglePrediction]:
    if MODELS.get(target) is None:
        return []

    try:
        # ---------- 0. RECONSTRUCTION DES FEATURES MANQUANTES ----------
        # On s'assure que 'list_of_all_property_use_types' est bien construit
        # avant de passer au feature engineering
        if 'largest_property_use_type' in input_df.columns:
            use_cols = [
                'largest_property_use_type',
                'second_largest_property_use_type',
                'third_largest_property_use_type'
            ]
            # On ne garde que les colonnes qui existent réellement dans le DF
            existing_use_cols = [c for c in use_cols if c in input_df.columns]

            def _build_usage_string(row):
                parts = []
                for col in existing_use_cols:
                    val = row[col]
                    # On vérifie que la valeur n'est pas nulle, NaN ou vide
                    if pd.notna(val) and str(val).strip().lower() not in ['', 'nan', 'none', 'null']:
                        parts.append(str(val).strip())
                return ', '.join(parts) if parts else "unknown"

            input_df['list_of_all_property_use_types'] = input_df.apply(_build_usage_string, axis=1)

        # ---------- 1. Feature Engineering ----------
        X, _, _, _, _ = create_features(
            input_df,
            target=target,
            usage_columns_to_align=None,
        )

        # ---------- 2. Reindexation ----------
        feature_cols_path = os.path.join(MODEL_DIR, f"feature_cols_{target}.joblib")
        col_types_path = os.path.join(MODEL_DIR, f"col_types_{target}.joblib")

        if os.path.exists(feature_cols_path):
            expected_cols = joblib.load(feature_cols_path)
            X = X.reindex(columns=expected_cols)

        # ---------- 3. Typage ----------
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

        # ---------- 4. Prediction ----------
        predictions_log = MODELS[target].predict(X)

        # ---------- 5. Uncertainty ----------
        regressor = MODELS[target].named_steps['regressor']
        X_trans = MODELS[target].named_steps['preprocessor'].transform(X)

        per_tree_real = np.expm1(
            np.array([t.predict(X_trans) for t in regressor.estimators_])
        )
        std_devs = np.std(per_tree_real, axis=0)
        predictions_real = np.expm1(predictions_log)

        results = []
        for i in range(len(X)):
            pred = float(predictions_real[i])
            std_dev = float(std_devs[i])

            # Calcul des bornes
            # On utilise un try/except ou un clip pour éviter l'Infini
            try:
                lower_val = np.expm1(predictions_log[i] - 1.96 * float(np.std(per_tree_real[:, i])))
                upper_val = np.expm1(predictions_log[i] + 1.96 * float(np.std(per_tree_real[:, i])))
            except OverflowError:
                lower_val = 0.0
                upper_val = 1e15  # Une valeur très grande mais finie

            # Sécurité supplémentaire contre l'Infini qui casse le JSON
            if math.isinf(lower_val): lower_val = 0.0
            if math.isinf(upper_val): upper_val = 1e15

            conf_interval = {
                "min": max(0.0, float(lower_val)),
                "max": float(upper_val),
            }

            results.append(SinglePrediction(
                target=target,
                prediction=round(pred, 2),
                unit=UNIT_MAP.get(target, ""),
                uncertainty_std=round(std_dev, 2),
                confidence_interval_95=conf_interval
            ))
        return results

    except Exception as e:
        logger.error(f"Erreur lors du pipeline de prédiction pour {target}: {e}", exc_info=True)
        return []

# CONFIGURATION DU ROUTER ---
router = APIRouter()

# --- ROUTES ---

@app.get("/", response_model=StatusResponse)
def read_root():
    return {
        "status": "API Active",
        "models_loaded": {k: (v is not None) for k, v in MODELS.items()}
    }

# --- ENDPOINT D'AUTHENTIFICATION ---
@router.post("/token", response_model=Token)
async def login_for_access_token(
        form_data: OAuth2PasswordRequestForm = Depends(),
        db: Session = Depends(get_db)
):
    user = get_user_by_username(db, form_data.username)
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user["username"]})
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/register")
async def register(user_in: UserCreate, db: Session = Depends(get_db)):
    # 1. Vérifier si l'utilisateur existe déjà
    existing_user = get_user_by_username(db, user_in.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")

    # 2. Hacher le mot de passe
    hashed_password = pwd_context.hash(user_in.password)

    # 3. Insérer en base de données
    db.execute(text("""
        INSERT INTO users (username, hashed_password, is_active, role, password_reset_required)
        VALUES (:username, :hashed_password, :is_active, :role, :password_reset_required)
    """),
            {
                "username": user_in.username,
                "hashed_password": hashed_password,
                "is_active": True,
                "role": "user",
                "password_reset_required": True,
            }
        )
    db.commit()

    return {"msg": "User created successfully"}

# /change-password utilise la version "légère"
@router.post("/change-password")
async def change_password(
    request: PasswordResetRequest,
    current_user: User = Depends(get_current_user_allow_reset),  # ← pas de blocage
    db: Session = Depends(get_db),
):
    new_hashed = pwd_context.hash(request.new_password)
    db.execute(text("""
        UPDATE users
        SET hashed_password = :h, password_reset_required = FALSE
        WHERE id = :uid
    """), {"h": new_hashed, "uid": current_user.id})
    db.commit()
    return {"message": "Mot de passe mis à jour. Vous pouvez maintenant utiliser l'API."}

# Créer des utilisateurs - Admin
@router.post("/admin/create-user", response_model=User)
async def admin_create_user(
    user_in: UserCreate,
    role: UserRole = UserRole.USER,
    current_user: User = Depends(role_required(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    db.execute(text("""
        INSERT INTO users (username, hashed_password, is_active, role, password_reset_required)
        VALUES (:u, :h, TRUE, :r, FALSE)
        ON CONFLICT (username) DO NOTHING
    """), {
        "u": user_in.username,
        "h": pwd_context.hash(user_in.password),
        "r": role.value,
    })
    db.commit()
    return User(id=0, username=user_in.username, is_active=True, role=role, password_reset_required=False)

# Gestion des mots de passe reset - Admin
@router.post("/admin/reset-password")
async def admin_reset_password(
    request: PasswordResetRequest,           # ← nouveau paramètre
    target_username: str,                    # ← qui on reset ?
    current_user: User = Depends(role_required(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    # 1. Vérifier que la cible existe
    target = get_user_by_username(db, target_username)
    if target is None:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")

    # 2. Hacher le nouveau mot de passe
    new_hashed = pwd_context.hash(request.new_password)

    # 3. Mise à jour
    db.execute(text("""
        UPDATE users
        SET hashed_password = :h, password_reset_required = FALSE
        WHERE id = :uid
    """), {"h": new_hashed, "uid": target["id"]})
    db.commit()

    return {"message": f"Mot de passe de '{target_username}' réinitialisé par {current_user.username}"}
@router.get("/errors/", response_model=list[ErrorLogEntry])
async def get_error_logs(
        current_user: User = Depends(role_required(UserRole.DEVELOPER))
):
    """Récupère l'historique des erreurs survenues en arrière-plan."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT id, timestamp, task_name, error_message, traceback, target_table FROM error_logs ORDER BY timestamp DESC"))
            return [dict(row._mapping) for row in result]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération des logs : {e!s}")

@app.get("/metrics/{target}", response_model=MetricsResponse)
async def get_metrics(
        target: Literal["site_energy_use_wn_kbtu", "total_ghg_emissions"],
        current_user: User = Depends(role_required(UserRole.DEVELOPER))
):
    """Récupère les dernières métriques stockées en BDD."""
    try:
        metrics_df = pd.read_sql(
            text("SELECT * FROM model_metrics WHERE target = :target ORDER BY timestamp DESC LIMIT 1"),
            engine,
            params={"target": target},
        )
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

# --- ENDPOINT D'ENTRAINEMENT ---
@router.post("/train_all", response_model=MessageResponse)
async def train_all_models(
        current_user: User = Depends(role_required(UserRole.DEVELOPER))
):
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
        logger.exception(f"Erreur lors de l'entraînement : {e!s}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/predict", response_model=DoublePredictionResponse)
async def predict_all(
    data: BuildingPredictionInput,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """
    Prédit simultanément l'énergie ET les émissions pour les données fournies.
    """
    results = {}
    input_df = data.to_dataframe()

    for target in MODELS:
        if MODELS[target] is None:
            continue

        # Use the centralized pipeline
        preds = await run_prediction_pipeline(input_df, target)
        if not preds:
            continue
        
        # Since BuildingPredictionInput is for a single building, we take the first result
        prediction_obj = preds[0]
        results[target] = prediction_obj

        # Log in background
        background_tasks.add_task(
            log_prediction_to_db,
            target=target,
            input_data=data.model_dump(),
            prediction=prediction_obj.prediction,
            std_dev=prediction_obj.uncertainty_std,
            user_id=current_user.id
        )

    if not results:
        raise HTTPException(status_code=503, detail="Aucun modèle disponible pour la prédiction.")

    return DoublePredictionResponse(predictions=results)

@router.post("/predict-csv", response_model=list[dict[str, Any]])
async def predict_csv(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """
    Lit un fichier CSV, effectue les prédictions pour chaque ligne, 
    et retourne les résultats.
    """
    try:
        # 1. Lire le CSV
        contents = await file.read()
        df = pd.read_csv(io.BytesIO(contents))

        if df.empty:
            raise HTTPException(status_code=400, detail="Le fichier CSV est vide.")

        # 2. Effectuer les prédictions pour chaque cible sur tout le DF d'un coup
        target_results = {}
        for target in MODELS:
            if MODELS[target] is not None:
                target_results[target] = await run_prediction_pipeline(df, target)

        # 3. Formater la réponse pour inclure les résultats par ligne
        final_results = []
        for i in range(len(df)):
            row_dict = df.iloc[i].to_dict()
            # Convert numpy types to python types for JSON serialization
            row_dict = {k: (v.item() if hasattr(v, 'item') else v) for k, v in row_dict.items()}
            
            row_preds = {}
            for target, preds in target_results.items():
                if i < len(preds):
                    row_preds[target] = preds[i].model_dump()
            
            final_results.append({
                "input_data": row_dict,
                "predictions": row_preds
            })

        # 4. Loguer les prédictions en arrière-plan
        for i in range(len(df)):
            row_dict = df.iloc[i].to_dict()
            row_dict = {k: (v.item() if hasattr(v, 'item') else v) for k, v in row_dict.items()}
            
            for target, preds in target_results.items():
                if i < len(preds):
                    pred_obj = preds[i]
                    background_tasks.add_task(
                        log_prediction_to_db,
                        target=target,
                        input_data=row_dict,
                        prediction=pred_obj.prediction,
                        std_dev=pred_obj.uncertainty_std,
                        user_id=current_user.id
                    )

        return final_results

    except Exception as e:
        logger.exception(f"Erreur lors de la prédiction CSV : {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/upload-csv/",
    # On utilise les modèles Pydantic pour documenter les réponses
    response_model=MessageResponse,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorDetail},
        status.HTTP_500_INTERNAL_SERVER_ERROR: {"model": ErrorDetail},
    },
)

async def upload_csv(
        background_tasks: BackgroundTasks,
        table_name: str,
        file: CsvFile,
        current_user: User = Depends(role_required(UserRole.DEVELOPER))
):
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
                success = process_csv_with_schema(path, filename, t_name, sch)

                # 2. Si la table est donnees_batiment ET qu'il y a des données → nettoyage
                if t_name == "donnees_batiment" and success:
                    with engine.connect() as conn:
                        row_count = conn.execute(
                            text("SELECT COUNT(*) FROM donnees_batiment")
                        ).scalar()
                    if row_count and row_count > 0:
                        logger.info(f"🚀 Lancement du nettoyage ({row_count} lignes)...")
                        run_pipeline(t_name, CLEANED_TABLE)
                    else:
                        raise ValueError("Table vide après import — pipeline annulé.")
                elif t_name == "donnees_batiment" and not success:
                    raise ValueError("Import CSV a échoué — pipeline annulé.")

            except Exception as e:
                error_traceback = traceback.format_exc()
                log_error_to_db(
                    task_name="process_and_clean",
                    error_msg=str(e),
                    traceback_str=error_traceback,
                    target_table=t_name
                )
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
        logger.exception(f"Erreur lors de l'upload : {e!s}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

# Inclusion du router
app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8080, reload=True)