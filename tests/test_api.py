import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch
import io
import pandas as pd

# Import de l'application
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

# --- NOUVEAUX TESTS POUR COUVERTURE ---

@patch("pandas.read_sql")
def test_get_metrics_success(mock_read_sql):
    """Teste la récupération réussie des métriques."""
    # Simulation des données retournées par SQL
    mock_df = pd.DataFrame([{
        'r2_train': 0.9, 'r2_train_std': 0.01,
        'rmse_train': 10.0, 'rmse_train_std': 0.5,
        'mae_train': 8.0, 'mae_train_std': 0.4,
        'r2_test': 0.85, 'rmse_test': 12.0, 'mae_test': 9.0
    }])
    mock_read_sql.return_value = mock_df
    
    response = client.get("/metrics/site_energy_use_wn_kbtu")
    assert response.status_code == 200
    data = response.json()
    assert data["target"] == "site_energy_use_wn_kbtu"
    assert data["train_metrics"]["r2"] == 0.9

@patch("pandas.read_sql")
def test_get_metrics_not_found(mock_read_sql):
    """Teste le cas où aucune métrique n'est trouvée (404)."""
    mock_read_sql.return_value = pd.DataFrame() # DataFrame vide
    
    response = client.get("/metrics/site_energy_use_wn_kbtu")
    assert response.status_code == 404
    assert "Aucune métrique trouvée" in response.json()["detail"]

@patch("pandas.read_sql")
def test_get_metrics_error(mock_read_sql):
    """Teste le cas d'erreur SQL (500)."""
    mock_read_sql.side_effect = Exception("Erreur SQL")
    
    response = client.get("/metrics/site_energy_use_wn_kbtu")
    assert response.status_code == 500
    assert "Erreur SQL" in response.json()["detail"]

@patch("API_FastAPI.src.main.create_features")
def test_predict_error(mock_create_features):
    """Teste la gestion d'erreur lors de la prédiction (500)."""
    mock_create_features.side_effect = Exception("Erreur feature engineering")
    
    with patch("API_FastAPI.src.main.MODELS", {"site_energy_use_wn_kbtu": MagicMock()}):
        payload = {"property_gfa_total": 1000.0}
        response = client.post("/predict?target=site_energy_use_wn_kbtu", json=payload)
        assert response.status_code == 500
        assert "Erreur feature engineering" in response.json()["detail"]

@patch("shutil.copyfileobj")
def test_upload_csv_error(mock_copyfileobj):
    """Teste la gestion d'erreur lors de l'upload (500)."""
    mock_copyfileobj.side_effect = Exception("Erreur copie fichier")
    
    file_content = b"col1,col2\nval1,val2"
    file = io.BytesIO(file_content)
    
    response = client.post(
        "/upload-csv/?table_name=donnees_batiment",
        files={"file": ("test.csv", file, "text/csv")}
    )
    assert response.status_code == 500
    assert "Erreur copie fichier" in response.json()["detail"]

@patch("API_FastAPI.src.main.train_and_save")
def test_train_all_error(mock_train_and_save):
    """Teste la gestion d'erreur lors de l'entraînement (500)."""
    mock_train_and_save.side_effect = Exception("Erreur entraînement")
    
    response = client.post("/train_all")
    assert response.status_code == 500
    assert "Erreur entraînement" in response.json()["detail"]
