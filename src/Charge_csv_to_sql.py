from dotenv import load_dotenv
load_dotenv()  # Cette ligne charge les variables du fichier .env dans os.environ

import io
import os
import shutil
import tempfile
import traceback
import logging
import pandas as pd
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ValidationError, ConfigDict
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from sqlalchemy import create_engine

# --- CONFIGURATION ---
# Utilisation de .get() pour éviter l'erreur KeyError si la variable est absente
user = os.environ.get("PG_USER", "default_user")
password = os.environ.get("PG_PASSWORD", "default_password")
DB_URL = f"postgresql://{user}:{password}@localhost:5432/P5_DEPLOY_ML"
engine = create_engine(DB_URL)
app = FastAPI()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ==========================================
# 1. DÉFINITION DU SCHÉMA
# ==========================================

class BuildingSchema(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        coerce_numbers_to_str=True # <--- Aide à convertir les nombres en strings
    )


    # --- COLONNES STRICTES (On suppose qu'elles sont toujours présentes) ---
    ose_building_id: int = Field(alias="OSEBuildingID")
    data_year: int = Field(alias="DataYear")
    building_type: str = Field(alias="BuildingType")
    primary_property_type: str = Field(alias="PrimaryPropertyType")
    property_name: str = Field(alias="PropertyName")
    address: str = Field(alias="Address")
    city: str = Field(alias="City")
    state: str = Field(alias="State")
    tax_parcel_id: str = Field(alias="TaxParcelIdentificationNumber")
    council_district_code: int = Field(alias="CouncilDistrictCode")
    neighborhood: str = Field(alias="Neighborhood")
    latitude: float = Field(alias="Latitude")
    longitude: float = Field(alias="Longitude")
    year_built: int = Field(alias="YearBuilt")
    number_of_floors: int = Field(alias="NumberofFloors")
    property_gfa_total: float = Field(alias="PropertyGFATotal")
    property_gfa_parking: float = Field(alias="PropertyGFAParking")
    property_gfa_buildings: float = Field(alias="PropertyGFABuilding(s)")

    compliance_status: str = Field(alias="ComplianceStatus")

    # --- COLONNES OPTIONNELLES (Celles qui posaient problème dans vos logs) ---
    # On ajoute Optional[...] et on met un default=None

    zip_code: Optional[str] = Field(default=None, alias="ZipCode")
    number_of_buildings: Optional[float] = Field(default=None, alias="NumberofBuildings")
    list_of_all_property_use_types: Optional[str] = Field(default=None, alias="ListOfAllPropertyUseTypes")
    largest_property_use_type: Optional[str] = Field(default=None, alias="LargestPropertyUseType")
    largest_property_use_type_gfa: Optional[float] = Field(default=None, alias="LargestPropertyUseTypeGFA")
    second_largest_property_use_type: Optional[str] = Field(default=None, alias="SecondLargestPropertyUseType")
    second_largest_property_use_type_gfa: Optional[float] = Field(default=None, alias="SecondLargestPropertyUseTypeGFA")
    third_largest_property_use_type: Optional[str] = Field(default=None, alias="ThirdLargestPropertyUseType")
    third_largest_property_use_type_gfa: Optional[float] = Field(default=None, alias="ThirdLargestPropertyUseTypeGFA")
    years_energy_star_certified: Optional[str] = Field(default=None, alias="YearsENERGYSTARCertified")
    energy_star_score: Optional[float] = Field(default=None, alias="ENERGYSTARScore")
    site_eui_kBtu_sf: Optional[float] = Field(default=None, alias="SiteEUI(kBtu/sf)")
    site_eui_wn_kBtu_sf: Optional[float] = Field(default=None, alias="SiteEUIWN(kBtu/sf)")
    source_eui_kBtu_sf: Optional[float] = Field(default=None, alias="SourceEUI(kBtu/sf)")
    source_eui_wn_kBtu_sf: Optional[float] = Field(default=None, alias="SourceEUIWN(kBtu/sf)")
    site_energy_use_kBtu: Optional[float] = Field(default=None, alias="SiteEnergyUse(kBtu)")
    site_energy_use_wn_kBtu: Optional[float] = Field(default=None, alias="SiteEnergyUseWN(kBtu)")
    steam_use_kBtu: Optional[float] = Field(default=None, alias="SteamUse(kBtu)")
    electricity_kWh: Optional[float] = Field(default=None, alias="Electricity(kWh)")
    electricity_kBtu: Optional[float] = Field(default=None, alias="Electricity(kBtu)")
    natural_gas_therms: Optional[float] = Field(default=None, alias="NaturalGas(therms)")
    natural_gas_kBtu: Optional[float] = Field(default=None, alias="NaturalGas(kBtu)")
    default_data: Optional[bool] = Field(default=None, alias="DefaultData")
    comments: Optional[str] = Field(default=None, alias="Comments")
    outlier: Optional[str] = Field(default=None, alias="Outlier")
    total_ghg_emissions: Optional[float] = Field(default=None, alias="TotalGHGEmissions")
    ghg_emissions_intensity: Optional[float] = Field(default=None, alias="GHGEmissionsIntensity")

# --- SÉCURITÉ : WHITELIST DES TABLES ---
# Empêche l'injection SQL via le paramètre table_name
ALLOWED_TABLES = {
        "donnees_batiment": BuildingSchema
}

    # ==========================================
    # 2. LOGIQUE DE TRAITEMENT (DÉCOUPÉE)
    # ==========================================


def sanitize_value(val: Any) -> Any:
    """
    Nettoie une valeur individuelle pour la rendre compatible avec Pydantic.
    """
    # 1. Gestion des NaN de Pandas et des strings "nan"
    if pd.isna(val) or str(val).lower() == 'nan':
        return None

    # 2. Conversion cruciale : Float qui est un entier (98101.0 -> 98101)
    # Cela permet à Pydantic de convertir l'int en str plus tard sans erreur.
    if isinstance(val, float) and val.is_integer():
        return int(val)

    # 3. Nettoyage des strings
    if isinstance(val, str):
        val = val.strip()
        if val.lower() == 'nan':
            return None

    return val


def validate_and_collect(records: List[Dict[str, Any]], schema_model: Any) -> tuple[
    List[Dict[str, Any]], List[Dict[str, Any]]]:
    valid, errors = [], []

    for record in records:
        try:
            # --- ÉTAPE 1 : NETTOYAGE TOTAL DU DICTIONNAIRE ---
            # On nettoie chaque valeur du dictionnaire brut
            ultra_clean_record = {k: sanitize_value(v) for k, v in record.items()}

            # --- ÉTAPE 2 : CONSTRUCTION DU PAYLOAD ---
            # On construit le dictionnaire en utilisant les ALIAS du schéma
            # (C'est ici qu'on fait le lien entre 'ZipCode' du CSV et 'zip_code' du schéma)
            final_payload = {}
            field_info = schema_model.model_fields

            for field_name, field in field_info.items():
                alias = field.alias
                # On cherche la valeur sous l'alias (ex: ZipCode) ou sous le nom du champ (ex: zip_code)
                val = ultra_clean_record.get(alias) if (
                            alias and alias in ultra_clean_record) else ultra_clean_record.get(field_name)

                # On injecte la valeur (déjà nettoyée) dans le payload
                final_payload[field_name] = val

            # --- ÉTAPE 3 : VALIDATION ---
            # On laisse Pydantic faire le travail de conversion final (casting)
            # Puisqu'on a transformé 98101.0 en 98101 (int),
            # Pydantic convertira l'int en str automatiquement.
            validated = schema_model.model_validate(final_payload)
            valid.append(validated.model_dump())

        except ValidationError as ve:
            # On récupère l'erreur précise de Pydantic
            record['error_detail'] = ve.json()
            errors.append(record)
        except Exception as e:
            record['error_detail'] = str(e)
            errors.append(record)

    return valid, errors


def process_csv_with_schema(temp_file_path: str, filename: str, table_name: str, schema_model: Any):
    """Fonction principale orchestratrice (Background Task)."""
    try:
        logger.info(f"🚀 DÉBUT IMPORTATION : {filename} vers {table_name}")
        chunk_size = 5000
        first_chunk = True
        total_success , total_errors = 0, 0

        # Lecture par morceaux pour la mémoire
        for chunk in pd.read_csv(temp_file_path, chunksize=chunk_size, low_memory=False):
            # Nettoyage des noms de colonnes (espaces invisibles)
            chunk.columns = [c.strip() for c in chunk.columns]

            records = chunk.to_dict('records')
            valid_records, error_records = validate_and_collect(records, schema_model)

            # Insertion des données valides
            if valid_records:
                df_valid = pd.DataFrame(valid_records)

                # --- ÉTAPE 1 : FORCER LES TYPES FLOAT (déjà présent) ---
                cols_to_float = [
                    'site_eui_kBtu_sf', 'site_eui_wn_kBtu_sf', 'source_eui_kBtu_sf',
                    'source_eui_wn_kBtu_sf', 'site_energy_use_kBtu', 'site_energy_use_wn_kBtu',
                    'steam_use_kBtu', 'electricity_kWh', 'electricity_kBtu',
                    'natural_gas_therms', 'natural_gas_kBtu', 'total_ghg_emissions',
                    'ghg_emissions_intensity', 'property_gfa_total', 'property_gfa_parking',
                    'property_gfa_buildings', 'largest_property_use_type_gfa',
                    'second_largest_property_use_type_gfa', 'third_largest_property_use_type_gfa'
                ]
                for col in cols_to_float:
                    if col in df_valid.columns:
                        df_valid[col] = pd.to_numeric(df_valid[col], errors='coerce')

                # --- ÉTAPE 2 : FORCER LES TYPES BOOLEAN (LA CORRECTION) ---
                # On regarde dans le schéma Pydantic quelles colonnes sont de type bool
                # On utilise le type 'boolean' de Pandas (qui supporte les NaN/None)
                bool_fields = [
                    name for name, field in schema_model.model_fields.items()
                    if field.annotation is bool
                ]

                for col in bool_fields:
                    if col in df_valid.columns:
                        # 'boolean' (avec B majuscule) est le type nullable de Pandas
                        # 'bool' (avec b minuscule) est le type numpy qui ne supporte pas les None
                        df_valid[col] = df_valid[col].astype("boolean")

                # --- ÉTAPE 3 : INSERTION ---
                if_exists_param = 'replace' if first_chunk else 'append'
                df_valid.to_sql(name=table_name, con=engine, if_exists=if_exists_param, index=False)

                first_chunk = False
                total_success += len(valid_records)

            # Gestion des erreurs
            if error_records:
                total_errors += len(error_records)
                err_df = pd.DataFrame(error_records)
                err_filename = f"errors_{filename}"
                # On n'écrase pas le fichier si plusieurs chunks d'erreurs existent
                err_df.to_csv(err_filename, index=False)
                logger.warning(f"⚠️ {len(error_records)} lignes invalides. Voir {err_filename}")

        logger.info(f"✅ TERMINÉ. Succès: {total_success}, Erreurs: {total_errors}")

    except Exception:
        logger.exception("❌ ERREUR FATALE lors du traitement du CSV")
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)


# ==========================================
# 3. ROUTES API
# ==========================================

@app.post(
    "/upload-csv/",
    # --- CORRECTION : Documentation de l'erreur 400 ---
    responses={
        400: {
            "description": "Table non autorisée ou schéma non défini.",
            "content": {
                "application/json": {
                    "example": {"detail": "Table non autorisée ou schéma non défini."}
                }
            },
        },
        500: {
            "description": "Erreur interne du serveur lors de l'upload.",
        }
    },
)

async def upload_csv(background_tasks: BackgroundTasks, table_name: str, file: UploadFile = File(...)):
    # Votre logique reste la même...
    if table_name not in ALLOWED_TABLES:
        logger.warning(f"Tentative d'accès non autorisé à la table : {table_name}")
        raise HTTPException(status_code=400, detail="Table non autorisée ou schéma non défini.")

    schema = ALLOWED_TABLES[table_name]

    # Création du fichier temporaire sécurisé
    fd, temp_path = tempfile.mkstemp(suffix=".csv")
    try:
        with os.fdopen(fd, 'wb') as tmp:
            shutil.copyfileobj(file.file, tmp)

        background_tasks.add_task(
            process_csv_with_schema,
            temp_path,
            file.filename,
            table_name,
            schema
        )

        return {"message": "Traitement lancé en arrière-plan.", "target_table": table_name}

    except Exception as e:
        # --- SÉCURITÉ : On ne renvoie pas l'erreur brute au client ---
        logger.exception(f"Erreur lors de l'upload : {str(e)}")
        raise HTTPException(status_code=500, detail="Erreur interne lors de la réception du fichier.")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8080)