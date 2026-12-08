import os
import sys
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, RandomizedSearchCV
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score

# Add the project root to sys.path to import from Modeling_Train_Predict
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))

from Modeling_Train_Predict.src.feature_engineering import create_features

def optimize_hyperparameters(sample_size=500):
    """
    Performs hyperparameter optimization using RandomizedSearchCV.
    
    Args:
        sample_size (int): Number of rows to sample for optimization to save time.
    """
    data_path = os.path.abspath('../../data/raw/2016_Building_Energy_Benchmarking.csv')
    print(f"Loading data from: {data_path}")
    
    try:
        df = pd.read_csv(data_path)
    except Exception as e:
        print(f"Error loading CSV: {e}")
        return
    
    # Target name based on the CSV columns (lowercased by create_features)
    # The original is 'SiteEnergyUseWN(kBtu)', which becomes 'siteenergyusewn(kbtu)'
    target = 'siteenergyusewn(kbtu)'
    
    print(f"Creating features for target: {target}")
    try:
        # create_features returns X, y, preprocessor, numeric_features, categorical_features
        X, y, preprocessor, numeric_features, categorical_features = create_features(df, target=target)
    except Exception as e:
        print(f"Error in feature engineering: {e}")
        print(f"Columns in df: {df.columns.tolist()}")
        import traceback
        traceback.print_exc()
        return
    
    if y is None:
        print(f"Error: Target '{target}' not found in feature engineered columns.")
        print(f"Available columns: {X.columns.tolist()}")
        return
    
    # --- SAMPLING FOR SPEED ---
    if sample_size and len(X) > sample_size:
        print(f"Sampling {sample_size} rows for faster optimization...")
        # Use a fixed seed for reproducibility during sampling
        idx = np.random.RandomState(42).choice(len(X), sample_size, replace=False)
        X = X.iloc[idx]
        y = y.iloc[idx]
    # --------------------------
    
    print(f"Feature engineering complete. X shape: {X.shape}, y shape: {y.shape}")
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    # Preprocess the data
    print("Preprocessing data...")
    X_train_transformed = preprocessor.fit_transform(X_train)
    X_test_transformed = preprocessor.transform(X_test)
    
    # Define the model and hyperparameter search space
    rf = RandomForestRegressor(random_state=42)
    
    # Expanded search space for better optimization
    param_dist = {
        'n_estimators': [100, 200, 300, 400, 500],
        'max_depth': [None, 10, 20, 30],
        'min_samples_split': [2, 5, 10],
        'min_samples_leaf': [1, 2, 4],
        'max_features': ['sqrt', 'log2']
    }
    
    print("Starting RandomizedSearchCV...")
    # Increased n_iter and cv for better quality, using n_jobs=-1 for speed
    random_search = RandomizedSearchCV(
        estimator=rf,
        param_distributions=param_dist,
        n_iter=15,  
        cv=5,       
        scoring='neg_mean_squared_error',
        verbose=2,
        random_state=42,
        n_jobs=-1
    )
    
    random_search.fit(X_train_transformed, y_train)
    
    # Best parameters and score
    best_params = random_search.best_params_
    print("\n" + "="*50)
    print("🏆 BEST HYPERPARAMETERS FOUND")
    print("="*50)
    print(f"Copy these into train_model.py:")
    print(f"BEST_RF_PARAMS = {best_params}")
    print("="*50 + "\n")
    
    # Evaluate the best model
    best_model = random_search.best_estimator_
    y_pred = best_model.predict(X_test_transformed)
    
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)
    
    print(f"Performance on test set (sampled):")
    print(f"RMSE: {rmse:.4f}")
    print(f"R2 Score: {r2:.4f}")
    
    return best_params, rmse, r2

if __name__ == "__main__":
    # Increase sample size for more robust optimization
    optimize_hyperparameters(sample_size=500)
