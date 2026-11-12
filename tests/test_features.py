def test_feature_generation_no_nan():
    df_features = create_features(df_cleaned)
    assert df_features['new_feature'].isna().sum() == 0