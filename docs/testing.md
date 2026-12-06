# Suite de tests

## Structure

tests/ ├── conftest.py ← sys.path + fixture ensure_cleaned_table ├── test_api.py ← 12 tests : endpoints FastAPI ├── test_cleaning.py ← 3 tests : pipeline ETL ├── test_features.py ← 3 tests : create_features() ├── test_import.py ← 3 tests : ingestion CSV ├── test_training.py ← 2 tests : train_and_save() └── test_database.py ← 2 tests : get_db_engine()


Total : **25 tests**.

---

## Exécuter

```bash
# Rapide
make test
# ou
python -m pytest tests/ -v

# Avec couverture
make coverage
# ou
python -m pytest tests/ \
  --cov=Load_CSV_to_SQL \
  --cov=Modeling_Train_Predict \
  --cov=API_FastAPI \
  --cov-report=html \
  --cov-report=term-missing

# Réplique CI locale
make ci_local
# Équivalent : ruff + pytest --cov --cov-report=xml
Windows PowerShell :

python -m pytest tests/ -v
python -m pytest tests/ --cov --cov-report=html
```

# Fixtures
|Fixture	|Fichier	|Scope	|Rôle|
|---    |---    |---    |---    |
|ensure_cleaned_table	|conftest.py	   |session, autouse	|Crée consobat_cleaned (5 lignes minimales) si absente|
|_fake_user	|test_api.py	|module	|Bypass auth : rôle admin, password_reset_required=false|
|_valid_payload()	|test_api.py	|helper	|Payload BuildingPredictionInput valide|
|sample_df	|test_features.py	|function	|DataFrame minimal simulant consobat_cleaned|

# Conventions
- Les tests utilisent @patch / MagicMock pour isoler les dépendances (BDD, joblib, create_features, pd.read_sql).
- Le mock create_features retourne 5 valeurs : (X, y, preprocessor, numeric_features, categorical_features).
- Les tests d'entraînement utilisent setUp / tearDown avec un tmpdir pour ne pas polluer le dossier models/.
- Le seuil de couverture recommandé est ≥ 80 %.
- conftest.py est chargé automatiquement par pytest avant tout import.
- pyproject.toml définit ```pythonpath``` pour les imports package-style.

# Détail des tests par fichier
## test_api.py (12 tests)
| #   |	Test	| Scenario  |
|--- |---        |---           |
| 1	| test_read_root | GET / → 200, status == "API Active"|
|2	| test_predict_no_model_error	| Modèles None → 503|
|3	| test_predict_success	| Mock complet → 200, DoublePredictionResponse|
|4	| test_predict_error	| create_features lève → 503 (pas 500)|
|5	| test_upload_csv_invalid_table	| Table non autorisée → 400|
|6	| test_upload_csv_success_endpoint	| Table autorisée → 200 (background)|
|7	| test_get_metrics_success	| pd.read_sql mocké → 200|
|8	| test_get_metrics_not_found	| DataFrame vide → 404|
|9	| test_get_metrics_error	| Exception SQL → 500|
|10	| test_upload_csv_error	| shutil.copyfileobj lève → 500|
|11	| test_train_all_error	| train_and_save lève → 500|
|12	| test_train_all_success	| 2 cibles entraînées → 200|

## test_cleaning.py (3 tests) 
|# |	Test	| Vérifie |
|---    |---    |--- |
|1|	test_column_drop	|address, city, state, building_type supprimés|
|2|	test_row_count	|3 lignes conservées (Residential exclu)|
|3|	test_mono_multi_usage_calculation	|"office, retail" → mono_multi_usage = 2|

## test_features.py (3 tests)
|#| Test	|Vérifie|
|---    |---    |--- |
|1|	test_create_features_structure |Exclusions, features calculées, log transforms|
|2|	test_feature_alignment	 |usage_columns_to_align → colonnes présentes|
|3|	test_create_features_with_real_data	|Skip si fichier absent|

## test_training.py (2 tests)
|#|	Test	|Vérifie|
|---    |---    |--- |
|1	|test_train_and_save_outputs	|Artefacts .joblib + métriques pour 2 cibles|

## test_import.py (3 tests)
|#|Test	|Vérifie|
|---    |---    |---    |
|1|	test_sanitize_value	|NaN, None, strip, float→int|
|2|	test_validate_and_collect	|3 valides, 1 erreur|
|3|	test_process_csv_with_schema	|Import complet sans exception|

## test_database.py (2 tests)
|#	|Test	|Vérifie|
|---    |---    |---    |
|1	|test_database_connection_logic	|create_engine appelé avec URL postgresql://|
|2	|test_engine_is_valid_object	|Engine non-None|
