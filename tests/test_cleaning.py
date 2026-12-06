import os
import sys
import unittest
from unittest.mock import MagicMock, patch

import pandas as pd

# --- Chemins ---
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for _d in (_ROOT,
           os.path.join(_ROOT, "Load_CSV_to_SQL", "src"),
           os.path.join(_ROOT, "Modeling_Train_Predict", "src"),
           os.path.join(_ROOT, "API_FastAPI", "src")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

from Load_CSV_to_SQL.src.clean_consobat_data import clean_data


class TestCleaningPipeline(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "ose_building_id": [1, 2, 3, 4],
            "data_year": [2020, 2020, 2020, 2020],
            "building_type": [
                "Nonresidential", "Campus",
                "Residential", "Nonresidential",
            ],
            "list_of_all_property_use_types": [
                "Office", "Campus", "Office", "Office, Retail",
            ],
            "address": ["Addr1", "Addr2", "Addr3", "Addr4"],
            "city": ["Seattle", "Seattle", "Portland", "Portland"],
            "state": ["WA", "WA", "OR", "OR"],
            "site_energy_use_wn_kbtu": [100.0, 200.0, 300.0, 400.0],
            "site_energy_use_kbtu": [110.0, 210.0, 310.0, 410.0],
            "electricity_kbtu": [50.0, 100.0, 150.0, 200.0],
            "natural_gas_kbtu": [10.0, 20.0, 30.0, 40.0],
            "steam_use_kbtu": [0.0, 0.0, 0.0, 0.0],
            "number_of_buildings": [1.0, 1.0, 1.0, 1.0],
            "number_of_floors": [1, 1, 1, 1],
            "largest_property_use_type": [
                "Office", "Campus", "Office", "Office",
            ],
            "total_ghg_emissions": [10.0, 20.0, 30.0, 40.0],
            "compliance_status": [
                "Compliant", "Compliant", "Compliant", "Compliant",
            ],
            "site_eui_wn_kbtu_sf": [50.0, 60.0, 70.0, 80.0],
        })
        self.mock_engine = MagicMock()

    # ──────────────────────────────────────────────────────────────
    #  Utilitaire : le mock doit PERMETTRE au DataFrame déjà
    #  transformé (filtré, mono_multi_usage calculé, …) de
    #  traverser handle_outliers_and_negatives intact.
    # ──────────────────────────────────────────────────────────────
    @staticmethod
    def _passthrough(df, *args, **kwargs):
        """Retourne le DataFrame entrant sans modification (simule
        un handle_outliers_and_negatives qui ne supprime rien)."""
        return df.copy()

    @patch("Load_CSV_to_SQL.src.clean_consobat_data.handle_outliers_and_negatives")
    def test_column_drop(self, mock_outliers):
        # ✅ Le mock laisse passer le DataFrame déjà nettoyé
        mock_outliers.side_effect = self._passthrough

        cleaned_df = clean_data(self.data, self.mock_engine)

        self.assertNotIn("address", cleaned_df.columns)
        self.assertNotIn("city", cleaned_df.columns)
        self.assertNotIn("state", cleaned_df.columns)
        self.assertNotIn("building_type", cleaned_df.columns)

    @patch("Load_CSV_to_SQL.src.clean_consobat_data.handle_outliers_and_negatives")
    def test_row_count(self, mock_outliers):
        mock_outliers.side_effect = self._passthrough

        cleaned_df = clean_data(self.data, self.mock_engine)

        self.assertGreater(len(cleaned_df), 0)
        # 2 Nonresidential + 1 Campus conservés, Residential exclu
        self.assertEqual(len(cleaned_df), 3)

    @patch("Load_CSV_to_SQL.src.clean_consobat_data.handle_outliers_and_negatives")
    def test_mono_multi_usage_calculation(self, mock_outliers):
        mock_outliers.side_effect = self._passthrough

        cleaned_df = clean_data(self.data, self.mock_engine)

        # ✅ La normalisation a tout mis en minuscules → chercher "retail"
        multi = cleaned_df[
            cleaned_df["list_of_all_property_use_types"]
            .str.contains("retail", case=False, na=False)
        ]
        self.assertFalse(multi.empty,
                         "Aucun multi-usage 'retail' trouvé après nettoyage")
        self.assertEqual(int(multi["mono_multi_usage"].iloc[0]), 2)


if __name__ == "__main__":
    unittest.main()
