def test_model_training_pipeline_completes():
    # Vérifie que le code ne crash pas et produit un fichier .pkl ou .joblib
    model = train_model(df_features)
    assert model is not None
    assert os.path.exists("models/model_output.pkl")