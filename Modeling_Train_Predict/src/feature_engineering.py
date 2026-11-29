import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler, OneHotEncoder


def create_features(df, target=None, impact_codes=None, usage_columns_to_align=None):
    """
    Transforme le DataFrame en matrice de features.
    usage_columns_to_align: Liste des noms de colonnes 'usage_...' à conserver (pour la prédiction).
    """
    df = df.copy()
    df.columns = df.columns.str.strip().str.lower()

    # --- 1. Feature Engineering : Mono_multi_usage ---
    if 'list_of_all_property_use_types' in df.columns:
        df['mono_multi_usage'] = df['list_of_all_property_use_types'].apply(
            lambda x: str(x).count(',') + 1 if pd.notna(x) and str(x) != 'None' else 1
        )
        df = df.drop(columns=['list_of_all_property_use_types'])

    # --- 2. Transformations Log ---
    gfa_cols = [col for col in df.columns if 'gfa' in col]
    for col in gfa_cols:
        df[col] = np.log1p(df[col].astype(float))

    energy_cols = [col for col in df.columns if '_kbtu' in col or '_kwh' in col or '_therms' in col or 'total_ghg' in col]
    for col in energy_cols:
        df[col] = np.log1p(df[col].astype(float))

    # --- 3. Weighted One-Hot Encoding (PIVOT) ---
    use_type_cols = ['largest_property_use_type', 'second_largest_property_use_type', 'third_largest_property_use_type']
    available_use_cols = [c for c in use_type_cols if c in df.columns]
    available_gfa_cols = [c for c in df.columns if 'gfa' in c]

    if available_use_cols and len(available_use_cols) == len(available_gfa_cols):
        if impact_codes is None:
            impact_codes = []

        for u_col, g_col in zip(available_use_cols, available_gfa_cols):
            temp_df = df[[u_col, g_col]].copy()
            temp_df.columns = ['Category', 'GFA_Value']

            def clean_cat(x):
                if pd.isna(x) or x == 'None' or x == '' or str(x).lower() == 'nan':
                    return 'Unknown'
                return str(x)

            temp_df['Category'] = temp_df['Category'].apply(clean_cat)
            temp_df['Category'] = temp_df['Category'].apply(
                lambda x: f'Type_{x}' if x != 'Unknown' else 'Unknown'
            )

            pivot_rank = temp_df.pivot(columns='Category', values='GFA_Value')
            pivot_rank = pivot_rank.fillna(0)
            pivot_rank.columns = [f'usage_{c}' for c in pivot_rank.columns]

            # --- LA CORRECTION EST ICI ---
            if usage_columns_to_align is not None:
                # On force le pivot à avoir les mêmes colonnes que l'entraînement
                pivot_rank = pivot_rank.reindex(columns=usage_columns_to_align, fill_value=0)

            df = pd.concat([df, pivot_rank], axis=1)

    # --- 4. Neighborhood (On ne fait PAS de get_dummies ici, on laisse le preprocessor) ---
    if 'neighborhood' in df.columns:
        df['neighborhood'] = df['neighborhood'].astype(str).replace(['nan', 'None', 'nan'], 'Unknown')

    # --- 5. Compliance Status ---
    if all(col in df.columns for col in ['compliance_status', 'outlier']):
        def define_compliance_status(row):
            status = str(row['compliance_status']).strip()
            outlier = str(row['outlier']).strip() if pd.notna(row['outlier']) else 'None'
            if status in ['Error - Correct Default Data', 'Error']:
                return 'erreur'
            elif status == 'Compliant' and row.get(target, 0) == 0:
                return 'Bien_ancien'
            elif status == 'Compliant' and outlier in ['None', 'nan']:
                return 'Bien'
            elif status == 'Non-Compliant' and 'high' in outlier.lower():
                return 'Mauvais_high'
            elif status == 'Non-Compliant' and 'low' in outlier.lower():
                return 'Mauvais_low'
            else:
                return 'autre'

        df['compliance_status_mapped'] = df.apply(define_compliance_status, axis=1)
        df = df.drop(columns=['compliance_status', 'outlier'])

    # --- 6. YearBuilt Decades ---
    if 'year_built' in df.columns:
        df['year_built'] = pd.to_numeric(df['year_built'], errors='coerce')
        df['year_built'] = df['year_built'].fillna(df['year_built'].median() if not df['year_built'].empty else 2000)
        df['year_decade'] = (df['year_built'] // 10 * 10).astype(int).astype(str) + "s"
        df = df.drop(columns=['year_built'])

    # --- 7. Préparation finale ---
    possible_targets = ['site_energy_use_wn_kbtu', 'total_ghg_emissions']
    exclude = [
        'ose_building_id',
        'ghg_emissions_intensity',
        'latitude',
        'longitude',
        'largest_property_use_type_gfa',
        'second_largest_property_use_type_gfa',
        'third_largest_property_use_type_gfa'
    ]
    exclude.extend(possible_targets)

    df_final = df.copy()

    # On supprime les lignes où la cible est manquante
    if target is not None and target in df_final.columns:
        initial_len = len(df_final)
        df_final = df_final.dropna(subset=[target])
        dropped = initial_len - len(df_final)
        if dropped > 0:
            print(f"⚠️ [Feature Engineering] Suppression de {dropped} lignes car la cible '{target}' est NaN.")

    # On définit les colonnes à utiliser pour X
    cols_to_use = [c for c in df_final.columns if c not in exclude]

    # On extrait X et y à partir du dataframe nettoyé
    X = df_final[cols_to_use].copy()
    y = df_final[target] if target in df_final.columns else None

    # --- Remplissage des NaN restants dans les FEATURES (X)
    for col in X.columns:
        if X[col].dtype in [np.float64, np.int64, np.float32, np.int32]:
            X[col] = X[col].fillna(0)
        else:
            X[col] = X[col].fillna('Unknown')

    # --- Configuration du Preprocessor ---
    numeric_features = X.select_dtypes(include=['number']).columns.tolist()
    categorical_features = X.select_dtypes(include=['object', 'category']).columns.tolist()

    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), numeric_features),
            ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical_features)
        ]
    )

    return X, y, preprocessor
