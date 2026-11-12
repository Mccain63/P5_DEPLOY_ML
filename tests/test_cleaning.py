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
        self.data = pd.DataFrame({
            'BuildingType': ['Residential', 'Nonresidential', 'Campus'],
            'PropertyGFATotal': [100, 200, 300],
            'UnnecessaryCol': [1, 2, 3]
        })

    def test_column_drop(self):
        """Vérifie que la colonne inutile est bien supprimée."""
        cleaned_df = clean_data(self.data)
        self.assertNotIn('UnnecessaryCol', cleaned_df.columns)

    def test_row_count(self):
        """Vérifie que le nettoyage ne supprime pas accidentellement tout le monde."""
        cleaned_df = clean_data(self.data)
        self.assertGreater(len(cleaned_df), 0)

if __name__ == '__main__':
    unittest.main()