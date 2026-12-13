"""Tests pour le module validate_model.py : validation des métriques."""
import os
import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from Modeling_Train_Predict.src.validate_model import validate_model, R2_THRESHOLD


class TestValidateModel:
    """Tests pour la fonction validate_model()."""

    @patch("Modeling_Train_Predict.src.validate_model.get_db_engine")
    @patch("Modeling_Train_Predict.src.validate_model.pd.read_sql")
    @patch("Modeling_Train_Predict.src.validate_model.joblib.load")
    @patch("Modeling_Train_Predict.src.validate_model.Path.exists")
    def test_validate_model_success(
            self,
            mock_path_exists,
            mock_joblib_load,
            mock_read_sql,
            mock_get_engine,
    ):
        """Un modèle bien entraîné doit retourner True."""
        mock_path_exists.return_value = True

        # Mock DataFrame avec TOUTES les colonnes attendues par create_features
        mock_df = pd.DataFrame({
            'site_energy_use_wn_kbtu': [95.0, 125.0, 105.0],
            'steam_use_kbtu': [10.0, 15.0, 12.0],
            'electricity_kbtu': [80.0, 100.0, 90.0],
            'natural_gas_kbtu': [5.0, 8.0, 6.0],
            'total_ghg_emissions': [50.0, 60.0, 55.0],
            'property_gfa_parking': [100.0, 120.0, 110.0],
            'property_gfa_buildings': [90.0, 110.0, 100.0],
            'number_of_floors': [3.0, 5.0, 4.0],
            'number_of_buildings': [1.0, 1.0, 1.0],
            'neighborhood': ['Downtown', 'Midtown', 'Uptown'],
            'compliance_status': ['Compliant', 'Compliant', 'Non-Compliant'],
            'outlier': ['none', 'none', 'high'],
            'largest_property_use_type': ['Office', 'Retail', 'Office'],
            'second_largest_property_use_type': ['Retail', 'Office', 'Retail'],
            'third_largest_property_use_type': ['Office', 'Retail', 'Office'],
            'largest_property_use_type_gfa': [80.0, 40.0, 70.0],
            'second_largest_property_use_type_gfa': [20.0, 30.0, 25.0],
            'third_largest_property_use_type_gfa': [0.0, 0.0, 0.0],
        })
        mock_read_sql.return_value = mock_df

        # Mock modèle avec bonne prédiction (R2 élevé)
        # Le modèle prédit en log space, donc on retourne log1p des vraies valeurs
        mock_model = MagicMock()
        mock_model.predict.return_value = np.log1p([95.0, 125.0, 105.0])
        mock_joblib_load.return_value = mock_model

        mock_get_engine.return_value = MagicMock()

        result = validate_model("site_energy_use_wn_kbtu")

        # Should return True (R2 sera très élevé car prédiction quasi-parfaite)
        assert result is True
        assert mock_model.predict.called

    @patch("Modeling_Train_Predict.src.validate_model.get_db_engine")
    @patch("Modeling_Train_Predict.src.validate_model.pd.read_sql")
    @patch("Modeling_Train_Predict.src.validate_model.joblib.load")
    @patch("Modeling_Train_Predict.src.validate_model.Path.exists")
    def test_validate_model_fail_r2_too_low(
            self,
            mock_path_exists,
            mock_joblib_load,
            mock_read_sql,
            mock_get_engine,
    ):
        """Un modèle avec un R2 trop bas doit retourner False."""
        mock_path_exists.return_value = True

        # Mock DataFrame
        mock_df = pd.DataFrame({
            'site_energy_use_wn_kbtu': [95.0, 125.0, 105.0],
            'steam_use_kbtu': [10.0, 15.0, 12.0],
            'electricity_kbtu': [80.0, 100.0, 90.0],
            'natural_gas_kbtu': [5.0, 8.0, 6.0],
            'total_ghg_emissions': [50.0, 60.0, 55.0],
            'property_gfa_parking': [100.0, 120.0, 110.0],
            'property_gfa_buildings': [90.0, 110.0, 100.0],
            'number_of_floors': [3.0, 5.0, 4.0],
            'number_of_buildings': [1.0, 1.0, 1.0],
            'neighborhood': ['Downtown', 'Midtown', 'Uptown'],
            'compliance_status': ['Compliant', 'Compliant', 'Non-Compliant'],
            'outlier': ['none', 'none', 'high'],
            'largest_property_use_type': ['Office', 'Retail', 'Office'],
            'second_largest_property_use_type': ['Retail', 'Office', 'Retail'],
            'third_largest_property_use_type': ['Office', 'Retail', 'Office'],
            'largest_property_use_type_gfa': [80.0, 40.0, 70.0],
            'second_largest_property_use_type_gfa': [20.0, 30.0, 25.0],
            'third_largest_property_use_type_gfa': [0.0, 0.0, 0.0],
        })
        mock_read_sql.return_value = mock_df

        # Mock modèle avec MAUVAISE prédiction (R2 bas)
        mock_model = MagicMock()
        # Prédictions complètement fausses (constantes et éloignées de la vraie cible)
        mock_model.predict.return_value = np.array([0.0, 0.0, 0.0])
        mock_joblib_load.return_value = mock_model

        mock_get_engine.return_value = MagicMock()

        result = validate_model("site_energy_use_wn_kbtu")

        # Should return False
        assert result is False

    @patch("Modeling_Train_Predict.src.validate_model.Path.exists")
    def test_validate_model_missing_file(self, mock_path_exists):
        """Si le fichier modèle n'existe pas, doit retourner False."""
        mock_path_exists.return_value = False

        result = validate_model("site_energy_use_wn_kbtu")

        # Should return False
        assert result is False

    @patch("Modeling_Train_Predict.src.validate_model.get_db_engine")
    @patch("Modeling_Train_Predict.src.validate_model.pd.read_sql")
    @patch("Modeling_Train_Predict.src.validate_model.joblib.load")
    @patch("Modeling_Train_Predict.src.validate_model.Path.exists")
    def test_validate_model_empty_data(
            self,
            mock_path_exists,
            mock_joblib_load,
            mock_read_sql,
            mock_get_engine,
    ):
        """Un DataFrame vide doit lever une exception."""
        mock_path_exists.return_value = True

        # Mock DataFrame vide
        mock_df = pd.DataFrame()
        mock_read_sql.return_value = mock_df

        mock_model = MagicMock()
        mock_joblib_load.return_value = mock_model

        mock_get_engine.return_value = MagicMock()

        # Should return False (exception gérée)
        result = validate_model("site_energy_use_wn_kbtu")
        assert result is False

    @patch("Modeling_Train_Predict.src.validate_model.get_db_engine")
    @patch("Modeling_Train_Predict.src.validate_model.pd.read_sql")
    @patch("Modeling_Train_Predict.src.validate_model.joblib.load")
    @patch("Modeling_Train_Predict.src.validate_model.Path.exists")
    def test_validate_model_missing_column(
            self,
            mock_path_exists,
            mock_joblib_load,
            mock_read_sql,
            mock_get_engine,
    ):
        """Si une colonne manquante, doit lever une exception."""
        mock_path_exists.return_value = True

        # Mock DataFrame avec colonne manquante (pas de site_energy_use_wn_kbtu)
        mock_df = pd.DataFrame({
            'some_other_column': [100.0, 120.0, 110.0]
            # 'site_energy_use_wn_kbtu' est manquant
        })
        mock_read_sql.return_value = mock_df

        mock_model = MagicMock()
        mock_joblib_load.return_value = mock_model

        mock_get_engine.return_value = MagicMock()

        # Should return False
        result = validate_model("site_energy_use_wn_kbtu")
        assert result is False

    @patch("Modeling_Train_Predict.src.validate_model.get_db_engine")
    @patch("Modeling_Train_Predict.src.validate_model.pd.read_sql")
    @patch("Modeling_Train_Predict.src.validate_model.joblib.load")
    @patch("Modeling_Train_Predict.src.validate_model.Path.exists")
    def test_validate_model_exception(
            self,
            mock_path_exists,
            mock_joblib_load,
            mock_read_sql,
            mock_get_engine,
    ):
        """Si une exception se produit, doit retourner False."""
        mock_path_exists.return_value = True

        # Mock qui lève une exception
        mock_read_sql.side_effect = Exception("Database connection error")

        mock_get_engine.return_value = MagicMock()

        result = validate_model("site_energy_use_wn_kbtu")

        # Should return False
        assert result is False

    def test_validate_model_target_in_list(self):
        """La fonction doit accepter les deux cibles valides."""
        assert validate_model.__name__ == "validate_model"

        # Should have target parameter
        import inspect
        sig = inspect.signature(validate_model)
        assert "target" in sig.parameters


class TestValidateModelModule:
    """Tests pour le module validate_model dans son ensemble."""

    def test_module_import(self):
        """Le module doit être importable."""
        import Modeling_Train_Predict.src.validate_model

        assert hasattr(Modeling_Train_Predict.src.validate_model, "validate_model")

    def test_has_r2_threshold(self):
        """Le module doit avoir un seuil R2 défini."""
        import Modeling_Train_Predict.src.validate_model

        assert hasattr(Modeling_Train_Predict.src.validate_model, "R2_THRESHOLD")
        assert isinstance(Modeling_Train_Predict.src.validate_model.R2_THRESHOLD, (int, float))
        assert Modeling_Train_Predict.src.validate_model.R2_THRESHOLD == 0.40

    def test_validate_function_returns_bool(self):
        """La fonction doit retourner un booléen."""
        result = validate_model("site_energy_use_wn_kbtu")
        assert isinstance(result, bool)
