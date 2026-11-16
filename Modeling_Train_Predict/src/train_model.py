import joblib
import pandas as pd
from sqlalchemy import create_engine
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, r2_score
from feature_engineering import create_features
import os

# Config DB
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:pass@localhost:5432/votre_bdd")

def train_and_save(target):
    engine = create_engine(DATABASE_URL)

    # 1. Charger les données nettoyées
    df = pd.read_sql("SELECT * FROM consobat_cleaned", engine)

    # 2. Préparer les features
    X, y, preprocessor = create_features(df,target=target)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    # 3. Créer le pipeline complet (Preprocessing + Modèle)
    from sklearn.pipeline import Pipeline
    model_pipeline = Pipeline(steps=[
        ('preprocessor', preprocessor),
        ('regressor', RandomForestRegressor(n_estimators=100, random_state=42))
    ])

    # 4. Entraînement
    print("Entraînement du modèle en cours...")
    model_pipeline.fit(X_train, y_train)

    # 5. Évaluation
    y_pred = model_pipeline.predict(X_test)
    metrics = {
        'rmse': mean_squared_error(y_test, y_pred, squared=False),
        'r2': r2_score(y_test, y_pred),
        'test_size': len(y_test)
    }

    # 6. Sauvegarde du modèle (pour FastAPI)
    os.makedirs('models', exist_ok=True)
    model_filename = f'models/consobat_model_{target}.joblib'
    joblib.dump(model_pipeline, model_filename)
    print(f"✅ Modèle ({target}) sauvegardé dans {model_filename}")

    # 7. Stockage des métriques dans PostgreSQL
    metrics_df = pd.DataFrame([metrics])
    metrics_df['target'] = target
    metrics_df['timestamp'] = pd.Timestamp.now()
    metrics_df.to_sql('model_metrics', engine, if_exists='append', index=False)
    print("✅ Métriques enregistrées dans la table 'model_metrics' SQL.")

if __name__ == "__main__":
    # Exemple pour entraîner les deux modèles
    print("--- Entraînement du modèle ÉNERGIE ---")
    train_and_save(target='site_energy_use_wn_kbtu')

    print("\n--- Entraînement du modèle ÉMISSIONS ---")
    train_and_save(target='total_ghg_emissions')