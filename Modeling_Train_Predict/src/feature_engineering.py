import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def create_features(df, target=None, impact_codes=None, usage_columns_to_align=None):
    """
    Transforme le DataFrame en matrice de features de manière ultra-robuste.
    """
    df = df.copy()
    df.columns = df.columns.str.strip().str.lower()

    # --- 0. RECONSTRUCTION DE SÉCURITÉ (IMPORTANT POUR L'API) ---
    # Si la colonne d'usage global est vide/null, on la reconstruit à partir des 3 largest types
    use_cols = ['largest_property_use_type', 'second_largest_property_use_type', 'third_largest_property_use_type']

    def _reconstruct_usage(row):
        parts = []
        for col in use_cols:
            val = row.get(col)
            if pd.notna(val) and str(val).strip().lower() not in ['', 'nan', 'none', 'null', 'unknown']:
                parts.append(str(val).strip())
        # On retourne la chaîne concaténée ou "unknown" si vraiment vide
        return ", ".join(parts) if parts else "unknown"

    # On vérifie si on doit reconstruire (si la colonne est absente ou remplie de nulls)
    if 'list_of_all_property_use_types' not in df.columns or \
            df['list_of_all_property_use_types'].isna().all() or \
            (df['list_of_all_property_use_types'].astype(str).str.lower() == 'none').all():
        df['list_of_all_property_use_types'] = df.apply(_reconstruct_usage, axis=1)

    # --- 1. NETTOYAGE DE LA CIBLE (CRUCIAL) ---
    # Si une cible est fournie, on force sa conversion en numérique.
    # Les valeurs comme 'Unknown' deviendront NaN.
    if target is not None and target in df.columns:
        df[target] = pd.to_numeric(df[target], errors='coerce')
        # On supprime les lignes où la cible est NaN (incluant les anciens 'Unknown')
        df = df.dropna(subset=[target])

    # --- 2. Conversion Numérique Préventive pour les Features ---
    numeric_keywords = ['gfa', '_kbtu', '_kwh', '_therms', 'total_ghg', 'year_built',
                        'number_of_floors', 'number_of_buildings', 'property_gfa_total',
                        'property_gfa_parking', 'property_gfa_buildings']

    for col in df.columns:
        if any(keyword in col for keyword in numeric_keywords):
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

    # --- 3. Feature Engineering : Mono_multi_usage ---
    if 'list_of_all_property_use_types' in df.columns:
        df['mono_multi_usage'] = df['list_of_all_property_use_types'].apply(
            lambda x: str(x).count(',') + 1 if pd.notna(x) and str(x) not in ['None', '', 'nan', 'Unknown'] else 1
        )
        df = df.drop(columns=['list_of_all_property_use_types'])

    # --- 4. Transformations Log (Sécurisées) ---
    for col in df.columns:
        if any(keyword in col for keyword in ['gfa', '_kbtu', '_kwh', '_therms', 'total_ghg']):
            # FORCE la conversion en numérique AVANT le clip et le log
            # On transforme tout ce qui n'est pas un nombre en NaN, puis en 0
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)

            # Maintenant qu'on est SÛR que c'est du numérique, on fait les calculs
            df[col] = df[col].clip(lower=0)
            df[col] = np.log1p(df[col])

    # --- 5. Weighted One-Hot Encoding (PIVOT) ---
    use_type_cols = ['largest_property_use_type', 'second_largest_property_use_type', 'third_largest_property_use_type']
    available_use_cols = [c for c in use_type_cols if c in df.columns]

    available_gfa_cols = []
    for u_col in available_use_cols:
        g_col = f"{u_col}_gfa"
        if g_col in df.columns:
            available_gfa_cols.append(g_col)

    if available_use_cols and len(available_use_cols) == len(available_gfa_cols):
        for u_col, g_col in zip(available_use_cols, available_gfa_cols):
            temp_df = df[[u_col, g_col]].copy()
            temp_df.columns = ['Category', 'GFA_Value']

            def clean_cat(x):
                if pd.isna(x) or str(x).lower() in ['none', 'nan', 'unknown', '', 'none']:
                    return 'Unknown'
                return str(x)

            temp_df['Category'] = temp_df['Category'].apply(clean_cat)
            temp_df['Category'] = temp_df['Category'].apply(
                lambda x: f'Type_{x}' if x != 'Unknown' else 'Unknown'
            )

            pivot_rank = temp_df.pivot(columns='Category', values='GFA_Value').fillna(0)
            pivot_rank.columns = [f'usage_{c}' for c in pivot_rank.columns]

            if usage_columns_to_align is not None:
                pivot_rank = pivot_rank.reindex(columns=usage_columns_to_align, fill_value=0)

            new_cols = [c for c in pivot_rank.columns if c not in df.columns]
            if new_cols:
                df = pd.concat([df, pivot_rank[new_cols]], axis=1)

    # --- 6. Neighborhood ---
    if 'neighborhood' in df.columns:
        df['neighborhood'] = df['neighborhood'].astype(str).replace(['nan', 'None', 'nan', 'Unknown'], 'Unknown')

    # ---- 7. Compliance Status (version safe pour prediction) ----
    target_in_df = target is not None and target in df.columns

    def define_compliance_status(row):
        status  = str(row.get("compliance_status", "Unknown")).strip()
        outlier = str(row.get("outlier", "None")).strip().lower()

        if status in ("Error - Correct Default Data", "Error"):
            return "erreur"

        if status == "Compliant":
            # En prediction la cible n'est pas dans le df → on saute ce test
            if target_in_df and row.get(target, None) == 0:
                return "Bien_ancien"
            if outlier in ("none", "nan", ""):
                return "Bien"

        if status == "Non-Compliant":
            if "high" in outlier:
                return "Mauvais_high"
            if "low" in outlier:
                return "Mauvais_low"

        return "autre"

    df["compliance_status_mapped"] = df.apply(define_compliance_status, axis=1)
    cols_to_drop = [c for c in ["compliance_status", "outlier"] if c in df.columns]
    df = df.drop(columns=cols_to_drop, errors="ignore")

    # --- 8. YearBuilt Decades ---
    if 'year_built' in df.columns:
        df['year_decade'] = (df['year_built'] // 10 * 10).astype(int).astype(str) + "s"
        df = df.drop(columns=['year_built'])

    # --- 9. Préparation finale (VERSION RECTIFIÉE ET COMPLÈTE) ---
    possible_targets = ['site_energy_use_wn_kbtu', 'total_ghg_emissions']
    exclude = [
        'ose_building_id',
        'ghg_emissions_intensity',
        'latitude',
        'longitude',
        'property_name',
        'address',
        'city',
        'state',
        'zip_code',
        'tax_parcel_id',
        'data_year',
        'primary_property_type',
        'property_gfa_total',
        'largest_property_use_type',
        'second_largest_property_use_type',
        'third_largest_property_use_type'
    ]
    for col in df.columns:
        if '_gfa' in col and col not in ['property_gfa_total', 'property_gfa_parking', 'property_gfa_buildings']:
            exclude.append(col)
    exclude.extend(possible_targets)

    # 1. Extraction de X et y
    cols_to_use = [c for c in df.columns if c not in exclude]
    X = df[cols_to_use].copy()
    y = df[target] if target in df.columns else None

    # 2. Définition des mots-clés pour la détection automatique
    numeric_keywords = ['gfa', '_kbtu', '_kwh', '_therms', 'total_ghg', 'year_built',
                        'number_of_floors', 'number_of_buildings', 'property_gfa_total',
                        'property_gfa_parking', 'property_gfa_buildings', 'eui', 'score']

    categorical_keywords = ['type', 'status', 'neighborhood', 'address', 'name', 'usage']

    # 3. Boucle de typage intelligent
    for col in X.columns:
        col_lower = col.lower()

        # 1. Priorité absolue : Les colonnes de poids (Pivot) sont NUMÉRIQUES
        is_usage_weight = col_lower.startswith('usage_')

        # 2. Détection des colonnes numériques par mots-clés
        is_numeric_feature = any(kw in col_lower for kw in numeric_keywords)

        if is_usage_weight or is_numeric_feature:
            # FORCE le numérique (important pour les poids GFA et les mesures)
            X[col] = pd.to_numeric(X[col], errors='coerce').fillna(0.0)
        else:
            # 3. TOUT le reste est considéré comme CATÉGORIEL (Text)
            # On force la conversion en minuscule pour garantir la cohérence Train/Predict
            X[col] = X[col].astype(str).str.strip().str.lower().replace(['nan', 'none', 'unknown'], 'unknown').fillna(
                'unknown')

    # 4. Sélection finale des types pour le ColumnTransformer
    numeric_features = X.select_dtypes(include=['number']).columns.tolist()
    categorical_features = X.select_dtypes(
        include=['object', 'category', 'str']
    ).columns.tolist()

    # DEBUG
    print(f"DEBUG: Nombre de features numériques: {len(numeric_features)}")
    print(f"DEBUG: Nombre de features catégorielles: {len(categorical_features)}")

    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), numeric_features),
            ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical_features)
        ]
    )

    return X, y, preprocessor, numeric_features, categorical_features
