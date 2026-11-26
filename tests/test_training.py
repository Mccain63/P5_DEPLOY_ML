import unittest
import os
import joblib
from Modeling_Train_Predict.src.train_model import train_and_save, MODEL_DIR

class TestTrainingPipeline(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Configuration avant le lancement des tests."""
        cls.targets = ['site_energy_use_wn_kbtu', 'total_ghg_emissions']

    def test_train_and_save_outputs(self):
        """Vérifie que l'entraînement produit des fichiers et des métriques valides."""
        for target in self.targets:
            with self.subTest(target=target):
                # 1. Lancer l'entraînement
                metrics = train_and_save(target=target)
    
                # 2. Vérifier le type de retour
                self.assertIsInstance(metrics, dict, "Les métriques doivent être un dictionnaire")
                
                # Vérification des clés de métriques (Train et Test)
                self.assertIn('r2_train', metrics)
                self.assertIn('r2_test', metrics)
                self.assertIn('rmse_train', metrics)
                self.assertIn('rmse_test', metrics)
                self.assertIn('mae_train', metrics)
                self.assertIn('mae_test', metrics)
    
                # 3. Vérifier la persistance du modèle
                model_path = os.path.join(MODEL_DIR, f'consobat_model_{target}.joblib')
                self.assertTrue(os.path.exists(model_path), f"Modèle non trouvé pour {target}")
    
                # 4. Vérifier que le modèle est chargé correctement (test de lecture)
                loaded_model = joblib.load(model_path)
                self.assertIsNotNone(loaded_model, "Le modèle chargé est None")
    
    def test_model_file_integrity(self):
        """Vérifie que les fichiers modèles ne sont pas corrompus."""
        for target in self.targets:
            model_path = os.path.join(MODEL_DIR, f'consobat_model_{target}.joblib')
            if os.path.exists(model_path):
                size = os.path.getsize(model_path)
                self.assertGreater(size, 100, f"Le fichier modèle {target} semble trop petit/vide")

if __name__ == "__main__":
    unittest.main()
