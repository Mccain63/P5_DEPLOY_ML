import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch
import io

# Import de l'application
# Note : Assure-toi que le chemin est correct selon ta structure
from API_FastAPI.src.main import app, MODELS

client = TestClient(app)


# --- TESTS DES ROUTES ---

def test_read_root():
    """Teste le endpoint racine (status de l'API)."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "API Active"
    assert isinstance(data["models_loaded"], dict)


def test_predict_no_model_error():
    """Teste la réponse 503 si on essaie de prédire sans modèle chargé."""
    # On force le dictionnaire MODELS à être vide pour le test
    with patch("API_FastAPI.src.main.MODELS", {"site_energy_use_wn_kbtu": None}):
        payload = {"property_gfa_total": 1000.0}
        response = client.post(
            "/predict?target=site_energy_use_wn_kbtu",
            json=payload
        )
        assert response.status_code == 503
        assert "n'est pas disponible" in response.json()["detail"]


@patch("API_FastAPI.src.main.create_features")
def test_predict_success(mock_create_features):
    """Teste une prédiction réussie avec un modèle simulé."""

    # 1. Création d'un faux modèle qui simule la méthode .predict()
    mock_model = MagicMock()
    mock_model.predict.return_value = [5500.5]

    # 2. Simulation du comportement de create_features
    # On simule le retour de X, y, preprocessor
    mock_create_features.return_value = (MagicMock(), None, MagicMock())

    # 3. Injection du faux modèle dans l'API via le patch de MODELS
    with patch("API_FastAPI.src.main.MODELS", {"site_energy_use_wn_kbtu": mock_model}):
        payload = {
            "property_gfa_total": 1500.0,
            "year_built": 1995,
            "number_of_floors": 3,
            "latitude": 40.7,
            "longitude": -74.0,
            "building_type": "Office"
        }

        response = client.post(
            "/predict?target=site_energy_use_wn_kbtu",
            json=payload
        )

        assert response.status_code == 200
        data = response.json()
        assert data["target"] == "site_energy_use_wn_kbtu"
        assert data["prediction"] == 5500.5


def test_upload_csv_invalid_table():
    """Teste la protection contre l'upload vers une table non autorisée."""
    # Simulation d'un fichier CSV
    file_content = b"col1,col2\nval1,val2"
    file = io.BytesIO(file_content)

    # On tente d'uploader vers une table qui n'est pas dans ALLOWED_TABLES
    response = client.post(
        "/upload-csv/?table_name=ma_table_pirate",
        files={"file": ("test.csv", file, "text/csv")}
    )

    assert response.status_code == 400
    assert "Table non autorisée" in response.json()["detail"]


def test_upload_csv_success_endpoint():
    """Teste que l'endpoint d'upload renvoie bien un message de succès."""
    file_content = b"OSEBuildingID,DataYear,BuildingType\n1,2020,Office"
    file = io.BytesIO(file_content)

    # On utilise une table autorisée
    response = client.post(
        "/upload-csv/?table_name=donnees_batiment",
        files={"file": ("test.csv", file, "text/csv")}
    )

    # On attend 200 car l'upload est envoyé en background (BackgroundTasks)
    assert response.status_code == 200
    assert "Traitement lancé en arrière-plan" in response.json()["message"]
