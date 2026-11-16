import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler, OneHotEncoder

def create_features(df, target, impact_codes=None):
    """
    Transforme le DataFrame nettoyé en matrice de features prête pour le ML
    en suivant fidèlement la logique du notebook de modélisation.
    """
    df = df.copy()

    # --- 1. Feature Engineering : Mono_multi_usage ---
    # Le nettoyage remplit par 'None' si vide, mais la colonne existe.
    if 'list_of_all_property_use_types' in df.columns:
        # On traite les cas où la valeur est 'None' (string) ou NaN
        df['mono_multi_usage'] = df['list_of_all_property_use_types'].apply(
            lambda x: x.count(',') + 1 if pd.notna(x) and x != 'None' else 1
        )
        df = df.drop(columns=['list_of_all_property_use_types'])

    # --- 2. Feature Engineering : Proportions d'énergie ---
    # On cherche toutes les colonnes d'énergie (ex: steam_use_kBtu -> steam_use_kBtu)
    # Après nettoyage, elles sont en minuscules et sans espaces.
    # On cherche les colonnes qui contiennent '_kBtu' mais qui ne sont pas le target.
    energy_cols = [col for col in df.columns if '_kbtu' in col and col != target]

    if target in df.columns and energy_cols:
        for col in energy_cols:
            # On crée un nom de feature propre, ex: 'prop_steam_use'
            base_name = col.replace('_kbtu', '').replace('_use', '').replace('_', ' ')
            denom = df[target]
            # On évite la division par zéro
            df[f'prop_{base_name.replace(" ", "_")}_use'] = np.where(
                (denom != 0) & pd.notna(denom),
                (df[col] / denom).round(3),
                0.0
            )
        # On ne garde pas les colonnes d'énergie brutes pour éviter la redondance (Data Leakage)
        df = df.drop(columns=energy_cols)

    # --- 3. Feature Engineering : Transformations Log (GFA) ---
    # Les colonnes GFA sont en minuscules (ex: property_gfa_total)
    gfa_cols = [col for col in df.columns if 'gfa' in col]
    for col in gfa_cols:
        # On applique log1p pour gérer les zéros
        df[col] = np.log1p(df[col].astype(float))

    # --- 4. Feature Engineering : Weighted One-Hot Encoding (Usages) ---
    use_type_cols = ['largest_property_use_type', 'second_largest_property_use_type', 'third_largest_property_use_type']
    available_use_cols = [c for c in use_type_cols if c in df.columns]
    available_gfa_cols = [c for c in df.columns if 'gfa' in c]

    if available_use_cols and len(available_use_cols) == len(available_gfa_cols):
        if impact_codes is None:
            impact_codes = []

        all_weighted_features = []
        for u_col, g_col in zip(available_use_cols, available_gfa_cols):
            temp_df = df[[u_col, g_col]].copy()
            temp_df.columns = ['Category', 'GFA_Value']

            # Nettoyage des catégories pour le pivot
            def clean_cat(x):
                if pd.isna(x) or x == 'None' or x == '':
                    return 'Unknown'
                return x

            temp_df['Category'] = temp_df['Category'].apply(clean_cat)

            # Application de la logique de regroupement (impact codes)
            temp_df['Category'] = temp_df['Category'].apply(
                lambda x: f'Type_{x}' if x != 'Unknown' and x in impact_codes else (f'Type_{x}' if x != 'Unknown' else 'Unknown')
            )

            pivot_rank = temp_df.pivot(columns='Category', values='GFA_Value')
            all_weighted_features.append(pivot_rank)

        if all_weighted_features:
            df_onehot_weighted = pd.concat(all_weighted_features, axis=1).fillna(0)
            # On agrège par catégorie si nécessaire
            df_onehot_weighted = df_onehot_weighted.T.groupby(level=0).sum().T
            df = df.join(df_onehot_weighted).fillna(0)

        # Suppression des colonnes d'usage originales
        df = df.drop(columns=available_use_cols)

    # --- 4.5 Feature Engineering : Neighborhood One-Hot Encoding ---
    if 'neighborhood' in df.columns:
        df['neighborhood'] = df['neighborhood'].astype(str).replace(['nan', 'None', 'nan'], 'Unknown')
        df = pd.get_dummies(df, columns=['neighborhood'], prefix='neighborhood')

    # --- 4.6 Feature Engineering : Compliance Status ---
    # On utilise les colonnes nettoyées : compliance_status et outlier
    if all(col in df.columns for col in ['compliance_status', 'outlier', target]):
        def define_compliance_status(row):
            status = str(row['compliance_status']).strip()
            outlier = str(row['outlier']).strip() if pd.notna(row['outlier']) else 'None'

            if status == 'Error - Correct Default Data' or status == 'Error':
                return 'erreur'
            elif status == 'Compliant' and row[target] == 0:
                return 'Bien_ancien'
            elif status == 'Compliant' and (outlier == 'None' or outlier == 'nan'):
                return 'Bien'
            elif status == 'Non-Compliant' and 'high' in outlier.lower():
                return 'Mauvais_high'
            elif status == 'Non-Compliant' and 'low' in outlier.lower():
                return 'Mauvais_low'
            else:
                return 'autre'

        df['compliance_status_mapped'] = df.apply(define_compliance_status, axis=1)
        df = df.drop(columns=['compliance_status', 'outlier'])

    # --- 5. Feature Engineering : YearBuilt Decades ---
    if 'year_built' in df.columns:
        # Conversion explicite en numérique
        df['year_built'] = pd.to_numeric(df['year_built'], errors='coerce')
        df = df.dropna(subset=['year_built'])

        start = (df['year_built'].min() // 20) * 20
        end = (df['year_built'].max() // 20 + 1) * 20
        bin_edges = np.arange(start, end + 20, 20)
        df['year_decade'] = pd.cut(df['year_built'], bins=bin_edges, include_lowest=True).astype(str)
        df = pd.get_dummies(df, columns=['year_decade'], prefix='year_decade')
        df = df.drop(columns=['year_built'])

    # --- 6. Préparation de X, y et du preprocessor ---
    # Exclusions : colonnes d'ID, de targets, de métriques ou de features déjà traitées
    possible_targets = ['site_energy_use_wn_kbtu', 'total_ghg_emissions']

    exclude = [
        'ose_building_id',
        'compliance_status_mapped',
        'ghg_emissions_intensity',
        'latitude',
        'longitude'
    ]
    exclude.extend(possible_targets)

    # On ne garde que ce qui est dans X
    cols_to_use = [c for c in df.columns if c not in exclude]

    X = df[cols_to_use].copy()
    for col in X.columns:
        if X[col].dtype in [np.float64, np.int64, np.float32, np.int32]:
            X[col] = X[col].fillna(0)
        else:
            X[col] = X[col].fillna('Unknown')

    # Si la target est présente (Mode Entraînement)
    if target in df.columns:
        y = df[target]
    else:
        # Si la target n'est pas présente (Mode Prédiction/Inférence)
        y = None

    # Séparation automatique des types pour le preprocessor
    numeric_features = X.select_dtypes(include=['number']).columns.tolist()
    categorical_features = X.select_dtypes(include=['object', 'category']).columns.tolist()

    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), numeric_features),
            ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical_features)
        ]
    )

    return X, y, preprocessor