import pandas as pd

from sqlalchemy import text
from datetime import datetime


# =============================================================================
# 1. CONFIGURATION DE LA CONNEXION (POSTGRESQL)
# =============================================================================
from Load_CSV_to_SQL.src.database import get_db_engine

engine = get_db_engine()

# =============================================================================
# 2. FONCTIONS DU PIPELINE ETL
# =============================================================================
from API_FastAPI.src.schemas import BuildingSchema


def handle_outliers_and_negatives(df, outlier_columns, negative_value_column, engine):
    """
    Identifie les outliers (IQR) et les valeurs négatives, les sauvegarde dans
    une table 'Outliers' (mode append) et retourne le DataFrame avec les valeurs corrigées (clipping).
    """
    df_cleaned = df.copy()
    df_outliers = pd.DataFrame()

    # 1. Gestion des valeurs négatives (Clipping au lieu de suppression)
    if negative_value_column in df_cleaned.columns:
        # On identifie les lignes qui ont des valeurs négatives
        neg_mask = df_cleaned[negative_value_column] < 0
        if neg_mask.any():
            # On sauvegarde les lignes avec leurs valeurs originales pour la traçabilité
            df_outliers = pd.concat([df_outliers, df_cleaned[neg_mask]]).drop_duplicates()
            # On ramène les valeurs négatives à 0 (clipping)
            df_cleaned[negative_value_column] = df_cleaned[negative_value_column].clip(lower=0)

    # 2. Gestion des outliers via la méthode IQR (Clipping au lieu de suppression)
    for col in outlier_columns:
        if col in df_cleaned.columns:
            Q1 = df_cleaned[col].quantile(0.25)
            Q3 = df_cleaned[col].quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - 3 * IQR
            upper_bound = Q3 + 3 * IQR

            # On identifie les lignes qui sont des outliers
            outlier_mask = (df_cleaned[col] < lower_bound) | (df_cleaned[col] > upper_bound)

            if outlier_mask.any():
                # On accumule les lignes qui sont des outliers
                df_outliers = pd.concat([df_outliers, df_cleaned[outlier_mask]]).drop_duplicates()
                # On les retire du dataframe principal
                df_cleaned = df_cleaned[~outlier_mask]
                # On sauvegarde les lignes qui sont des outliers pour la traçabilité
                #df_outliers = pd.concat([df_outliers, df_cleaned[outlier_mask]]).drop_duplicates()
                # On applique le clipping sur la colonne concernée (on limite la valeur aux bornes)
                #df_cleaned[col] = df_cleaned[col].drop(lower=lower_bound, upper=upper_bound)
        else:
            print(f"⚠️ Warning: La colonne '{col}' est introuvable pour le calcul des outliers.")

    # 3. Sauvegarde des données corrigées dans la table 'Outliers'
    if not df_outliers.empty:
        try:
            df_outliers['detection_date'] = datetime.now()
            df_outliers.to_sql('Outliers', engine, if_exists='append', index=False)
            print(
                f"📝 {len(df_outliers)} lignes avec valeurs aberrantes ont été corrigées (clipping) et sauvegardées dans 'Outliers'.")
        except Exception as e:
            print(f"❌ Erreur lors de la sauvegarde des outliers : {e}")

    return df_cleaned


def extract_data(table_name):
    """Étape 1 : Extraction des données depuis PostgreSQL."""
    print(f"--- [1/3] Extraction de la table : {table_name} ---")
    try:
        query = f"SELECT * FROM {table_name}"
        df = pd.read_sql(query, engine)
        print(f"✅ Extraction réussie : {len(df)} lignes récupérées.")
        return df
    except Exception as e:
        raise Exception(f"❌ Erreur lors de l'extraction : {e}")


def clean_data(df, engine):
    """
    Étape 2 : Transformation (Nettoyage).
    """
    print("--- [2/3] Début du nettoyage des données ---")
    df_cleaned = df.copy()

    # --- ÉTAPE 0 : NORMALISATION ---
    df_cleaned.columns = df_cleaned.columns.str.strip().str.lower()
    for col in df_cleaned.select_dtypes(include=['object']).columns:
        df_cleaned[col] = df_cleaned[col].astype(str).str.strip().str.lower()

    try:
        # --- A. FILTRAGE DES BÂTIMENTS (Non-résidentiels + Écoles/Campus) ---
        non_resid = df_cleaned.loc[
            df_cleaned['building_type'].str.contains('nonresidential', case=False, na=False)].reset_index(drop=True)
        resid = df_cleaned.loc[
            ~df_cleaned['building_type'].str.contains('nonresidential', case=False, na=False)].reset_index(drop=True)
        sps_campus = resid.loc[
            resid['building_type'].str.contains('sps-district k-12|campus', case=False, na=False)].reset_index(
            drop=True)
        df_cleaned = pd.concat([non_resid, sps_campus], axis=0).reset_index(drop=True)

        # --- B. CALCUL DE L'USAGE (Mono vs Multi-usage) ---
        df_cleaned['mono_multi_usage'] = df_cleaned['list_of_all_property_use_types'].str.count(',') + 1

        # --- C. CORRECTIONS MANUELLES DES DONNÉES (D'après votre notebook) ---
        # Les corrections s'appliquent uniquement pour l'année 2016
        mask_2016 = (df_cleaned['data_year'] == 2016)

        # Correction ID 21611 (Nombre d'étages)
        df_cleaned.loc[mask_2016 & (df_cleaned['ose_building_id'] == 21611), 'number_of_floors'] = 1

        # Corrections pour les ID avec données manquantes (773, 26532)
        # ID 773
        mask_773 = mask_2016 & (df_cleaned['ose_building_id'] == 773)
        df_cleaned.loc[mask_773, 'list_of_all_property_use_types'] = 'office'
        df_cleaned.loc[mask_773, 'number_of_buildings'] = 1
        df_cleaned.loc[mask_773, 'largest_property_use_type'] = 'other'
        df_cleaned.loc[mask_773, 'total_ghg_emissions'] = 0
        df_cleaned.loc[mask_773, 'site_eui_wn_kbtu_sf'] = 0

        # ID 26532
        mask_26532 = mask_2016 & (df_cleaned['ose_building_id'] == 26532)
        df_cleaned.loc[mask_26532, 'list_of_all_property_use_types'] = 'office, retail Store'
        df_cleaned.loc[mask_26532, 'number_of_buildings'] = 1
        df_cleaned.loc[mask_26532, 'largest_property_use_type'] = 'other'
        df_cleaned.loc[mask_26532, 'total_ghg_emissions'] = 0
        df_cleaned.loc[mask_26532, 'site_eui_wn_kbtu_sf'] = 0

        # --- D. SUPPRESSION DES OUTLIERS ET VALEURS NÉGATIVES ---
        # Colonnes identifiées via le schéma
        outlier_cols = [
            'number_of_buildings',
            'number_of_floors',
            'natural_gas_kbtu',
            'steam_use_kbtu',
            'electricity_kbtu'
        ]
        neg_col = 'electricity_kbtu'

        df_cleaned = handle_outliers_and_negatives(df_cleaned, outlier_cols, neg_col, engine)

        # --- E. SUPPRESSION DES COLONNES INUTILES (Data Leakage & Non-utiles) ---
        to_remove  = [
            'building_type', 'property_name', 'address', 'zip_code',
            'tax_parcel_id', 'council_district_code',
            'years_energy_star_certified', 'energy_star_score', 'default_data', 'comments',
            'electricity_kwh', 'natural_gas_therms','city','state'
        ]
        # Ajout automatique des colonnes d'intensité (kBtu/sf)
        cols_intensity = [col for col in df_cleaned.columns if '_kbtu_sf' in col or 'intensity' in col]
        to_remove  += cols_intensity + ['site_energy_use_kbtu']

        existing_to_remove = [c for c in to_remove if c in df_cleaned.columns]

        if existing_to_remove:
            df_cleaned = df_cleaned.drop(columns=existing_to_remove)
        else:
            # TRÈS IMPORTANT : Si rien n'est supprimé, on doit quand même
            # s'assurer que cols_to_drop est défini pour éviter l'erreur NameError plus tard
            print("⚠️ Aucune des colonnes de la liste 'to_remove' n'a été trouvée dans le DataFrame.")

    except Exception as e:
        print(f"❌ Erreur lors du nettoyage : {e}")
        raise e

    print(f"✅ Nettoyage terminé.")
    return df_cleaned


def load_data(df, target_table, engine):
    """Étape 3 : Chargement des données nettoyées vers PostgreSQL avec gestion des doublons (Upsert)."""
    print(f"--- [3/3] Chargement dans la table : {target_table} ---")
    if df.empty:
        print("⚠️ Le DataFrame est vide, aucun chargement effectué.")
        return

    try:
        # --- STRATÉGIE UPSERT (Delete-then-Insert) ---
        # 1. Création d'une table temporaire pour les nouvelles données
        temp_table = f"temp_{target_table}"
        df.to_sql(temp_table, engine, if_exists='replace', index=False)

        # 2. Suppression des lignes existantes dans la table cible qui ont le même couple (ose_building_id, data_year)
        # Cela garantit qu'on ne crée pas de doublons lors du mode 'append'
        delete_query = f"""
            DELETE FROM {target_table}
            WHERE (ose_building_id, data_year) IN (
                SELECT ose_building_id, data_year FROM {temp_table}
            );
        """
        with engine.begin() as conn:
            conn.execute(text(delete_query))
            # 3. Insertion des nouvelles données
            df.to_sql(target_table, engine, if_exists='append', index=False, method='multi')

        # 4. Suppression de la table temporaire
        with engine.begin() as conn:
            conn.execute(text(f"DROP TABLE {temp_table};"))

        print(f"✅ Chargement terminé : {len(df)} lignes traitées dans '{target_table}'.")
    except Exception as e:
        raise Exception(f"❌ Erreur lors du chargement (Upsert) : {e}")


def validate_data_quality(df, expected_columns):
    """Vérifie si le DataFrame respecte les critères de qualité."""
    print("--- [TEST] Vérification de la qualité des données ---")
    df_cols = df.columns.str.strip().str.lower()
    expected_cols_normalized = [c.strip().lower() for c in expected_columns]
    missing_cols = [c for c in expected_cols_normalized if c not in df_cols]

    if missing_cols:
        raise ValueError(f"❌ TEST ÉCHOUÉ : Colonnes manquantes : '{missing_cols}'")
    if df.empty:
        raise ValueError("❌ TEST ÉCHOUÉ : Le DataFrame est vide après nettoyage.")

    print("✅ Tests de qualité réussis.")
    return True


def run_pipeline(source_table, target_table):
    """Orchestrateur du processus complet."""
    print("\n" + "=" * 50)
    print("🚀 DÉMARRAGE DU PIPELINE DE NETTOYAGE CONSOBAT")
    print("=" * 50)

    try:
        # 1. Extraction
        raw_data = extract_data(source_table)

        # 2. Validation
        expected_cols = [c.lower() for c in BuildingSchema.model_fields.keys()]
        validate_data_quality(raw_data, expected_cols)

        # 3. Transformation
        cleaned_data = clean_data(raw_data, engine)

        # 4. Chargement
        load_data(cleaned_data, target_table, engine)

        print("\n✨ PIPELINE EXÉCUTÉ AVEC SUCCÈS !")
        print("=" * 50 + "\n")

    except Exception as e:
        print(f"\n💥 ÉCHEC DU PIPELINE : {e}")
        print("=" * 50 + "\n")
        raise e


if __name__ == "__main__":
    TABLE_SOURCE = "donnees_batiment"
    TABLE_DESTINATION = "consobat_cleaned"
    run_pipeline(TABLE_SOURCE, TABLE_DESTINATION)
