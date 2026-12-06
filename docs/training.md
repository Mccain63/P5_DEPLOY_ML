# Entraînement & Validation des modèles

## Vue d'ensemble

Le pipeline d'entraînement est orchestré par `Modeling_Train_Predict/src/train_model.py`
et produit **un modèle par cible** :

| Cible | Unité | Description |
|---|---|---|
| `site_energy_use_wn_kbtu` | kBtu | Consommation énergétique du site |
| `total_ghg_emissions` | tonnes CO₂e | Émissions de gaz à effet de serre |

---

## Architecture du pipeline

consobat_cleaned (PostgreSQL) │ ▼ pd.read_sql() create_features() │ ├── X (DataFrame typé) ├── y (Series cible) ├── preprocessor (ColumnTransformer: StandardScaler + OneHotEncoder) ├── numeric_features: list[str] └── categorical_features: list[str] │ ▼ train_test_split (80/20, seed=42) │ ▼ KFold(5, shuffle=True, seed=42) cross_validate(scoring=['r2','neg_rmse','neg_mae']) │ ▼ moyennes + std → metrics_train Pipeline.fit(X_train, y_train) Pipeline.predict(X_test) → np.expm1 → metrics_test │ ▼ Sauvegarde : models/consobat_model_{target}.joblib ← Pipeline sklearn models/feature_cols_{target}.joblib ← X.columns.tolist() models/col_types_{target}.joblib ← {numeric, categorical} models/final_features_{target}.txt ← get_feature_names_out() model_metrics (SQL) ← r2, rmse, mae (+ std)


---

## Hyperparamètres du Random Forest

```python
BEST_RF_PARAMS = {
    'n_estimators':      200,
    'max_depth':         20,
    'min_samples_split': 5,
    'min_samples_leaf':  2,
    'max_features':      'sqrt',
    'bootstrap':         True,
    'random_state':      42,
    'n_jobs':            -1,
}
```
### Incertitude & intervalle de confiance
Après la prédiction, l'API calcule :
```
per_tree = np.array([t.predict(X_trans) for t in regressor.estimators_])
std_dev  = np.std(per_tree)
ci_95    = (prediction - 1.96 * std_dev, prediction + 1.96 * std_dev)
200 arbres → 200 prédictions → σ empirique.
```
### Validation (seuil R²)
R2_THRESHOLD = 0.40

### Le script validate_model.py :

1. Charge le .joblib correspondant.
2. Relit consobat_cleaned depuis la BDD.
3. Applique create_features() + prédiction.
4. Compare r2_score(y_true, y_pred) au seuil. 
5. Renvoie exit 0 (OK) ou exit 1 (échec) → bloquant pour le CD.

### Artefacts produits
|Fichier	|Format	|Contenu|
|---    |---    |---    |
|consobat_model_{target}.joblib|	Joblib	|Pipeline(preprocessor + RandomForestRegressor)|
|feature_cols_{target}.joblib	|Joblib	|X.columns.tolist() — ordre exact|
|col_types_{target}.joblib	|Joblib|	{"numeric_features": […], "categorical_features": […]}|
|final_features_{target}.txt	|Texte	|Noms post-get_feature_names_out() (audit)
|model_metrics (SQL)	|Ligne	|r2_train, r2_train_std, rmse_train, rmse_train_std, mae_train, mae_train_std, r2_test, rmse_test, mae_test, timestamp

### Commandes
|Commande	|Rôle|
|---    |---    |
|make train	|Entraîne les 2 modèles via train_and_save()|

python
```
Modeling_Train_Predict/src/train_model.py
```
Idem, en script
```
curl -X POST http://127.0.0.1:8080/train_all -H "Auth: Bearer <tok>"	Via l'API (bloquant)
```
python
```
Modeling_Train_Predict/src/validate_model.py
```
Validation R² ≥ 0.40

