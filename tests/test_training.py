import os
import sys
import unittest
import tempfile
import shutil
from unittest.mock import patch
from pathlib import Path

import numpy as np          # ← AJOUT
import pandas as pd
import joblib

# --- Chemins ---
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for _d in (_ROOT,
           os.path.join(_ROOT, "Load_CSV_to_SQL", "src"),
           os.path.join(_ROOT, "Modeling_Train_Predict", "src"),
           os.path.join(_ROOT, "API_FastAPI", "src")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

from Modeling_Train_Predict.src.train_model import train_and_save


class TestTrainingPipeline(unittest.TestCase):

    @staticmethod
    def _make_synthetic_df(n: int = 200) -> pd.DataFrame:
        rng = np.random.default_rng(42)          # ← CORRIGÉ
        return pd.DataFrame({
            "ose_building_id":                range(1, n + 1),
            "data_year":                      2020,
            "mono_multi_usage":               rng.integers(1, 4, size=n),
            "building_type":                  "Nonresidential",
            "list_of_all_property_use_types": "Office",
            "largest_property_use_type":      "Office",
            "site_energy_use_wn_kbtu":        rng.uniform(100, 5000, size=n),
            "site_energy_use_kbtu":           rng.uniform(80, 4000, size=n),
            "electricity_kbtu":               rng.uniform(10, 2000, size=n),
            "natural_gas_kbtu":               rng.uniform(0, 500, size=n),
            "steam_use_kbtu":                 0.0,
            "number_of_buildings":            1.0,
            "number_of_floors":               rng.integers(1, 20, size=n),
            "total_ghg_emissions":            rng.uniform(1, 500, size=n),
            "compliance_status":              "Compliant",
            "site_eui_wn_kbtu_sf":            rng.uniform(20, 150, size=n),
            "year_built":                     rng.integers(1900, 2015, size=n),
            "property_gfa_total":             rng.uniform(1000, 500_000, size=n),
            "property_gfa_parking":           0.0,
            "property_gfa_buildings":         rng.uniform(500, 400_000, size=n),
            "neighborhood":                   "Downtown",
        })

    def setUp(self):
        self._tmp_dir = tempfile.mkdtemp()
        self._saved_mdl_dir = None

    def tearDown(self):
        if self._saved_mdl_dir is not None:
            import Modeling_Train_Predict.src.train_model as tm
            tm.MODEL_DIR = self._saved_mdl_dir
        shutil.rmtree(self._tmp_dir, ignore_errors=True)

    @patch("Modeling_Train_Predict.src.train_model.pd.read_sql",
           side_effect=lambda *a, **kw: TestTrainingPipeline._make_synthetic_df())
    def test_train_and_save_outputs(self, mock_read_sql):
        import Modeling_Train_Predict.src.train_model as tm
        self._saved_mdl_dir = tm.MODEL_DIR
        tm.MODEL_DIR = self._tmp_dir

        for target in ("site_energy_use_wn_kbtu", "total_ghg_emissions"):
            with self.subTest(target=target):
                metrics = train_and_save(target=target)

                self.assertIn("r2_train", metrics)
                self.assertIn("r2_test", metrics)
                self.assertEqual(metrics["target"], target)

                model_path = os.path.join(
                    self._tmp_dir, f"consobat_model_{target}.joblib"
                )
                self.assertTrue(
                    os.path.exists(model_path),
                    f"Modèle {target} non sauvegardé"
                )


if __name__ == "__main__":
    unittest.main()
