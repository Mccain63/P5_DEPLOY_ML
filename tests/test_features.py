import pytest
import pandas as pd
import numpy as np
import os
import sys

# On s'assure que le dossier src est dans le path pour les tests
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../Modeling_Train_Predict/src')))

from Modeling_Train_Predict.src.feature_engineering import create_features

@pytest.fixture
def sample_df():
    """Fournit un DataFrame de test minimal qui simule la structure SQL."""
    data = {
        'ose_building_id': [1, 2],
        'data_year': [2016, 2017],
        'primary_property_type': ['Office', 'Retail'],
        'city': ['CityA', 'CityB'],
        'state': ['StateX', 'StateY'],
        'neighborhood': ['N1', 'N2'],
        'latitude': [40.0, 41.0],
        'longitude': [-74.0, -73.0],
        'year_built': [1990, 2005],
        'number_of_floors': [5, 2],
        'property_gfa_total': [1000.0, 500.0],
        'property_gfa_parking': [100.0, 50.0],
        'property_gfa_buildings': [900.0, 450.0],
        'compliance_status': ['Compliant', 'Non-Compliant'],
        'number_of_buildings': [1.0, 1.0],
        'list_of_all_property_use_types': ['Office,Retail', 'Retail'],
        'largest_property_use_type': ['Office', 'Retail'],
        'largest_property_use_type_gfa': [800.0, 400.0],
        'second_largest_property_use_type': ['Retail', 'None'],
        'second_largest_property_use_type_gfa': [200.0, 100.0],
        'third_largest_property_use_type': [None, None],
        'third_largest_property_use_type_gfa': [0.0, 0.0],
        'site_energy_use_wn_kbtu': [5000.0, 2000.0],
        'steam_use_kbtu': [1000.0, 0.0],
        'electricity_kbtu': [3000.0, 1500.0],
        'natural_gas_kbtu': [1000.0, 500.0],
        'outlier': ['None', 'high'],
        'total_ghg_emissions': [100.0, 50.0],
        'mono_multi_usage': [2.0, 1.0]
    }
    return pd.DataFrame(data)

def test_create_features_structure(sample_df):
    """Vérifie que la structure de sortie est correcte."""
    target = 'site_energy_use_wn_kbtu'
    X, y, preprocessor = create_features(sample_df, target)

    # 1. Vérification de la forme
    assert X.shape[0] == sample_df.shape[0]
    assert len(y) == len(sample_df)

    # 2. Vérification de l'exclusion des colonnes sensibles
    assert target not in X.columns
    assert 'site_energy_use_wn_kbtu' not in X.columns
    assert 'total_ghg_emissions' not in X.columns

    # 3. Vérification des nouvelles features calculées
    assert 'mono_multi_usage' in X.columns

    # 4. Vérification des transformations Log (GFA)
    assert 'property_gfa_total' in X.columns
    assert 'electricity_kbtu' in X.columns
    assert 'steam_use_kbtu' in X.columns
    assert 'natural_gas_kbtu' in X.columns

    # 5. Vérification que les colonnes ont été supprimées
    assert 'ose_building_id' not in X.columns
    assert 'ghg_emissions_intensity' not in X.columns
    assert 'latitude' not in X.columns
    assert 'longitude' not in X.columns
    assert 'largest_property_use_type_gfa' not in X.columns
    assert 'second_largest_property_use_type_gfa' not in X.columns
    assert 'third_largest_property_use_type_gfa' not in X.columns

def test_feature_alignment():
    # 1. Simuler les colonnes connues lors de l'entraînement
    known_columns = ['usage_Type_Office', 'usage_Type_Retail']
    # 2. Créer un DF de prédiction qui n'a QUE l'Office
    df_predict = pd.DataFrame({
        'largest_property_use_type': ['Office'],
        'largest_property_use_type_gfa': [100.0],
        # ... autres colonnes nécessaires ...
    })
    # 3. Appeler avec usage_columns_to_align
    X, y, _ = create_features(df_predict, usage_columns_to_align=known_columns)
    # 4. Vérifier que 'usage_Type_Retail' existe bien (rempli de 0)
    assert 'usage_Type_Retail' in X.columns

def test_create_features_with_real_data():
    """Test avec le fichier réel si disponible."""
    file_path = './references/test_consobat.csv'
    if os.path.exists(file_path):
        df = pd.read_csv(file_path)
        target_col = 'site_energy_use_wn_kbtu'
        df[target_col] = pd.to_numeric(df[target_col], errors='coerce')
        X, y, preprocessor = create_features(df, target=target_col)

        # 90. Vérifications pour valider que le test est utile
        assert X is not None
        assert y is not None
        assert target_col not in X.columns

        # Vérification améliorée des NaN pour le débogage
        nan_counts = X.isnull().sum()
        nan_cols = nan_counts[nan_counts > 0]

        if not nan_cols.empty:
            pytest.fail(f"NaN détectés dans les colonnes suivantes :\n{nan_cols}")
    else:
        pytest.skip("Fichier test_consobat.csv non trouvé pour le test réel.")
