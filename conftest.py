"""
conftest.py — chargé automatiquement par pytest AVANT tout import de test.
Il met les dossiers src/ de chaque module sur le sys.path.
"""
import os
import sys

_ROOT = os.path.dirname(__file__)

# Chaque module src/ doit être trouvable directement (import plat)
for _sub in ("API_FastAPI/src", "Modeling_Train_Predict/src", "Load_CSV_to_SQL/src"):
    _p = os.path.join(_ROOT, _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

# La racine du projet elle-même (pour les imports package-style
# comme "from Load_CSV_to_SQL.src.xxx import ...")
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# fixture session-scopé dans conftest.py qui crée et peuple consobat_cleaned avant les tests d'entraînement

import pytest
import pandas as pd

@pytest.fixture(scope="session", autouse=True)
def ensure_cleaned_table():
    """
    Garantit que la table consobat_cleaned existe et contient
    au moins quelques lignes AVANT les tests d'entraînement.
    S'exécute une seule fois par session pytest.
    """
    from Load_CSV_to_SQL.src.database import get_db_engine
    engine = get_db_engine()

    # Vérifier si la table existe
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    if "consobat_cleaned" not in inspector.get_table_names():
        # Créer la table avec un jeu de données minimal
        df_dummy = pd.DataFrame({
            "ose_building_id":              [1, 2, 3, 4, 5],
            "data_year":                    [2020]*5,
            "building_type":                ["Nonresidential"]*5,
            "list_of_all_property_use_types": ["Office"]*5,
            "mono_multi_usage":             [1]*5,
            "largest_property_use_type":    ["Office"]*5,
            "site_energy_use_wn_kbtu":      [100.0, 200.0, 300.0, 400.0, 500.0],
            "site_energy_use_kbtu":         [90.0, 190.0, 290.0, 390.0, 490.0],
            "electricity_kbtu":             [50.0, 60.0, 70.0, 80.0, 90.0],
            "natural_gas_kbtu":             [10.0, 12.0, 14.0, 16.0, 18.0],
            "steam_use_kbtu":               [0.0]*5,
            "number_of_buildings":          [1.0]*5,
            "number_of_floors":             [1, 2, 3, 4, 5],
            "total_ghg_emissions":          [10.0, 20.0, 30.0, 40.0, 50.0],
            "compliance_status":            ["Compliant"]*5,
            "site_eui_wn_kbtu_sf":          [30.0, 40.0, 50.0, 60.0, 70.0],
            "year_built":                   [1990, 2000, 2005, 2010, 2015],
            "property_gfa_total":           [5000.0]*5,
            "property_gfa_parking":         [0.0]*5,
            "property_gfa_buildings":       [4000.0]*5,
            "neighborhood":                 ["Downtown"]*5,
        })
        df_dummy.to_sql("consobat_cleaned", engine, if_exists="replace", index=False)
        print("✅ Table consobat_cleaned créée (données minimales pour les tests)")
    # yield n'est pas nécessaire : autouse=True, scope=session
