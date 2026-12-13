import io
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from API_FastAPI.src.main import app
from API_FastAPI.src.auth import (
    get_current_user, User, UserRole,
)

client = TestClient(app)

# ─── BYPASS AUTH POUR LES TESTS ───────────────────────────────
_fake_user = User(
    id=1,
    username="test_user",
    is_active=True,
    role=UserRole.ADMIN,              # admin → passe tous les role_required
    password_reset_required=False,
)
app.dependency_overrides[get_current_user] = lambda: _fake_user
# ───────────────────────────────────────────────────────────────

# ------------------------------------------------------------------
# Helper : construire un payload valide pour BuildingPredictionInput
# ------------------------------------------------------------------
def _valid_payload():
    return {
        "buildings": [
            {
                "ose_building_id": 1,
                "data_year": 2023,
                "building_type": "Office",
                "primary_property_type": "Office",
                "neighborhood": "Downtown",
                "compliance_status": "Compliant",
                "year_built": 1995,
                "number_of_floors": 5,
                "property_gfa_total": 15000.0,
                "property_gfa_parking": 5000.0,
                "property_gfa_buildings": 15000.0,
            }
        ]
    }


# ------------------------------------------------------------------
# 1. Health check
# ------------------------------------------------------------------
def test_read_root():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "API Active"
    assert isinstance(data["models_loaded"], dict)


# ------------------------------------------------------------------
# 2. Prédiction sans modèle  →  503
# ------------------------------------------------------------------
def test_predict_no_model_error():
    with patch("API_FastAPI.src.main.MODELS", {
        "site_energy_use_wn_kbtu": None,
        "total_ghg_emissions": None,
    }):
        response = client.post("/predict", json=_valid_payload())

    assert response.status_code == 503
    assert "Aucun modèle" in response.json()["detail"]


# ------------------------------------------------------------------
# 3. Prédiction réussie  →  200  (DoublePredictionResponse)
# ------------------------------------------------------------------
@patch("API_FastAPI.src.main.create_features")
def test_predict_success(mock_cf):
    # --- create_features retourne 5 valeurs ---
    fake_X = pd.DataFrame({
        # GFA
        "property_gfa_parking": [5000.0],
        "property_gfa_buildings": [15000.0],
        # KBTU
        "electricity_kbtu": [3000.0],
        "natural_gas_kbtu": [1000.0],
        # Number of floors
        "number_of_floors": [5.0],
        # Usage (pivot)
        "usage_Type_Office": [800.0],
        "usage_Type_Retail": [200.0],
        # Mono/multi
        "mono_multi_usage": [2.0],
        # Year decade
        "year_decade": ["1990s"],
        # Compliance
        "compliance_status_mapped": ["compliant"],
    })

    mock_cf.return_value = (
        fake_X,
        None,
        MagicMock(),
        ["property_gfa_total"],
        ["compliance_status_mapped"],
    )

    # --- joblib.load : feature_cols puis col_types ---
    def _fake_joblib_load(path):
        if "feature_cols" in path:
            return ["property_gfa_parking", "property_gfa_buildings","electricity_kbtu",
                    "natural_gas_kbtu","number_of_floors","usage_Type_Office",
                    "usage_Type_Retail","mono_multi_usage","year_decade",
                    "compliance_status_mapped"]
        if "col_types" in path:
            return {
                "numeric_features": ["property_gfa_parking", "property_gfa_buildings","electricity_kbtu",
                    "natural_gas_kbtu","number_of_floors","usage_Type_Office",
                    "usage_Type_Retail","mono_multi_usage"],
                "categorical_features": ["year_decade","compliance_status_mapped"],
            }
        return []

    # --- modèle fake avec named_steps ---
    fake_tree = MagicMock()
    fake_tree.predict.return_value = np.array([5500.5])

    fake_regressor = MagicMock()
    fake_regressor.estimators_ = [fake_tree]

    fake_preprocessor = MagicMock()
    fake_preprocessor.transform.return_value = np.array([[0.0]])

    fake_model = MagicMock()
    fake_model.predict.return_value = [np.log1p(5500.5)]
    fake_model.named_steps = {
        "regressor": fake_regressor,
        "preprocessor": fake_preprocessor,
    }

    with patch("API_FastAPI.src.main.MODELS", {
        "site_energy_use_wn_kbtu": fake_model,
        "total_ghg_emissions": None,
    }), patch("os.path.exists", return_value=True), \
       patch("API_FastAPI.src.main.joblib.load", side_effect=_fake_joblib_load):

        response = client.post("/predict", json=_valid_payload())

    assert response.status_code == 200
    data = response.json()

    # Structure DoublePredictionResponse
    assert "predictions" in data
    pred = data["predictions"]["site_energy_use_wn_kbtu"]
    assert pred["target"] == "site_energy_use_wn_kbtu"
    assert pred["prediction"] == 5500.5
    assert pred["unit"] == "kBtu"
    assert "uncertainty_std" in pred
    assert "confidence_interval_95" in pred


# ------------------------------------------------------------------
# 4. Prédiction avec erreur dans create_features  →  503
# ------------------------------------------------------------------
@patch("API_FastAPI.src.main.create_features")
def test_predict_error(mock_cf):
    mock_cf.side_effect = Exception("Erreur feature engineering")

    with patch("API_FastAPI.src.main.MODELS", {
        "site_energy_use_wn_kbtu": MagicMock(),
        "total_ghg_emissions": MagicMock(),
    }), patch("os.path.exists", return_value=False):

        response = client.post("/predict", json=_valid_payload())

    # Le except fait continue → results vide → 503 (pas 500)
    assert response.status_code == 503
    assert "Aucun modèle" in response.json()["detail"]


# ------------------------------------------------------------------
# 5. Upload CSV : table interdite  →  400
# ------------------------------------------------------------------
def test_upload_csv_invalid_table():
    file = io.BytesIO(b"col1,col2\nval1,val2")
    response = client.post(
        "/upload-csv/?table_name=ma_table_pirate",
        files={"file": ("test.csv", file, "text/csv")},
    )
    assert response.status_code == 400
    assert "Table non autorisée" in response.json()["detail"]


# ------------------------------------------------------------------
# 6. Upload CSV : table autorisée  →  200  (background)
# ------------------------------------------------------------------
def test_upload_csv_success_endpoint():
    file = io.BytesIO(b"OSEBuildingID,DataYear,BuildingType\n1,2020,Office")
    response = client.post(
        "/upload-csv/?table_name=donnees_batiment",
        files={"file": ("test.csv", file, "text/csv")},
    )
    assert response.status_code == 200
    assert "arriere-plan" in response.json()["message"].lower() or \
           "arrière" in response.json()["message"].lower()


# ------------------------------------------------------------------
# 7. Métriques : succès
# ------------------------------------------------------------------
@patch("pandas.read_sql")
def test_get_metrics_success(mock_read_sql):
    mock_df = pd.DataFrame([{
        "r2_train": 0.9, "r2_train_std": 0.01,
        "rmse_train": 10.0, "rmse_train_std": 0.5,
        "mae_train": 8.0, "mae_train_std": 0.4,
        "r2_test": 0.85, "rmse_test": 12.0, "mae_test": 9.0,
    }])
    mock_read_sql.return_value = mock_df

    response = client.get("/metrics/site_energy_use_wn_kbtu")
    assert response.status_code == 200
    data = response.json()
    assert data["target"] == "site_energy_use_wn_kbtu"
    assert data["train_metrics"]["r2"] == 0.9


# ------------------------------------------------------------------
# 8. Métriques : non trouvée  →  404
# ------------------------------------------------------------------
@patch("pandas.read_sql")
def test_get_metrics_not_found(mock_read_sql):
    mock_read_sql.return_value = pd.DataFrame()

    response = client.get("/metrics/site_energy_use_wn_kbtu")
    assert response.status_code == 404
    assert "Aucune métrique" in response.json()["detail"]


# ------------------------------------------------------------------
# 9. Métriques : erreur SQL  →  500
# ------------------------------------------------------------------
@patch("pandas.read_sql")
def test_get_metrics_error(mock_read_sql):
    mock_read_sql.side_effect = Exception("Erreur SQL")

    response = client.get("/metrics/site_energy_use_wn_kbtu")
    assert response.status_code == 500
    assert "Erreur SQL" in response.json()["detail"]


# ------------------------------------------------------------------
# 10. Upload CSV : erreur copie fichier  →  500
# ------------------------------------------------------------------
@patch("shutil.copyfileobj", side_effect=Exception("Erreur copie fichier"))
def test_upload_csv_error(_mock):
    file = io.BytesIO(b"col1,col2\nval1,val2")
    response = client.post(
        "/upload-csv/?table_name=donnees_batiment",
        files={"file": ("test.csv", file, "text/csv")},
    )
    assert response.status_code == 500
    assert "Erreur copie" in response.json()["detail"]


# ------------------------------------------------------------------
# 11. Entraînement : erreur  →  500
# ------------------------------------------------------------------
@patch("API_FastAPI.src.main.train_and_save", side_effect=Exception("Erreur entraînement"))
def test_train_all_error(_mock):
    response = client.post("/train_all")
    assert response.status_code == 500
    assert "Erreur entraînement" in response.json()["detail"]


# ------------------------------------------------------------------
# 12. Entraînement : succès  →  200  (2 appels)
# ------------------------------------------------------------------
@patch("API_FastAPI.src.main.load_models_if_exists")
@patch("API_FastAPI.src.main.train_and_save", return_value={})
def test_train_all_success(_mock_train, _mock_load):
    response = client.post("/train_all")
    assert response.status_code == 200
    assert "entraînés" in response.json()["message"].lower()
    # Les deux cibles doivent être entraînées
    assert _mock_train.call_count == 2
