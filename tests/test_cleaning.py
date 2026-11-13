import unittest
import pandas as pd
import sys
import os

# Ajout de la racine pour les imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from Load_CSV_to_SQL.src.clean_consobat_data import clean_data

class TestCleaningPipeline(unittest.TestCase):

    def setUp(self):
        """Prépare un faux DataFrame pour les tests."""
        # On crée un DataFrame qui contient TOUTES les colonnes nécessaires pour éviter les KeyError
        # On s'assure que les types de bâtiments permettent de passer le filtre (Nonresidential ou Campus)
        self.data = pd.DataFrame({
            'ose_building_id': [1, 2, 3, 4],
            'building_type': ['Nonresidential', 'Campus', 'Residential', 'Nonresidential'],
            'list_of_all_property_use_types': ['Office', 'Campus', 'Office', 'Office, Retail'],
            'address': ['Addr1', 'Addr2', 'Addr3', 'Addr4'],
            'site_energy_use_wn_kbtu': [100, 200, 300, 400],
            'site_energy_use_kbtu': [110, 210, 310, 410],
            'electricity_kbtu': [50, 100, 150, 200],
            'number_of_buildings': [1, 1, 1, 1],
            'largest_property_use_type': ['Office', 'Campus', 'Office', 'Office'],
            'total_ghg_emissions': [10, 20, 30, 40],
            'compliance_status': ['Compliant', 'Compliant', 'Compliant', 'Compliant'],
            'number_of_floors': [1, 1, 1, 1]
        })

    def test_column_drop(self):
        """Vérifie que la colonne 'address' est bien supprimée (elle est dans la liste to_remove)."""
        cleaned_df, _ = clean_data(self.data)
        self.assertNotIn('address', cleaned_df.columns)

    def test_row_count(self):
        """Vérifie que le nettoyage ne supprime pas accidentellement tout le monde."""
        cleaned_df, _ = clean_data(self.data)
        self.assertGreater(len(cleaned_df), 0)

    def test_mono_multi_usage_calculation(self):
        """Vérifie le calcul de la colonne mono_multi_usage sur une ligne multi-usage."""
        cleaned_df, _ = clean_data(self.data)
        # L'ID 4 est 'Nonresidential', donc il est conservé par le filtre.
        # Sa valeur 'Office, Retail' doit donner 2 usages via le calcul : count(',') + 1
        multi_usage_row = cleaned_df[cleaned_df['list_of_all_property_use_types'].str.contains('Retail', na=False)]

        self.assertFalse(multi_usage_row.empty, "La ligne multi-usage a été supprimée par erreur")
        self.assertEqual(multi_usage_row['mono_multi_usage'].iloc[0], 2)
if __name__ == '__main__':
    unittest.main()