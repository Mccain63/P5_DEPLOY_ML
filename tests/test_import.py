def test_data_cleaning_columns():
    df_cleaned = run_cleaning_process(raw_data)
    # Vérifie que le nombre de colonnes est correct
    assert len(df_cleaned.columns) == expected_count
    # Vérifie que les colonnes sont bien en minuscules
    assert all(c.islower() for c in df_cleaned.columns)