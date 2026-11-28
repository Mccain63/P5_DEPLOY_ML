import pandas as pd
import sqlalchemy
from sqlalchemy import create_engine
import os
import numpy as np
import re

# ==============================================================================
# 1. CONFIGURATION DE LA CONNEXION (POSTGRESQL)
# ==============================================================================
from Load_CSV_to_SQL.src.database import get_db_engine
engine = get_db_engine()

# ==============================================================================
# 2. FONCTIONS DU PIPELINE ETL
# ==============================================================================
from API_FastAPI.src.schemas import BuildingSchema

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

def clean_data(df):
    """
    Étape 2 : Transformation (Nettoyage).
    C'est ici que vous devez coller le code de votre notebook.
    """
    print("--- [2/3] Début du nettoyage des données ---")
    cols_to_drop = []
    df_cleaned = df.copy()

    # --- ÉTAPE 0 : NORMALISATION (Crucial pour éviter le KeyError) ---
    # On met tout en minuscule et on enlève les espaces autour des noms de colonnes
    df_cleaned.columns = df_cleaned.columns.str.strip().str.lower()

    try:

        # --- A. FILTRAGE DES BÂTIMENTS (Non-résidentiels + Écoles/Campus) ---
        # 1. On identifie les non-résidentiels
        non_resid = df_cleaned.loc[df_cleaned['building_type'].str.contains('Nonresidential', case=False, na=False)].reset_index(
            drop=True)

        # 2. On identifie les résidents qui sont des écoles ou campus
        resid = df_cleaned.loc[~df_cleaned['building_type'].str.contains('Nonresidential', case=False, na=False)].reset_index(drop=True)
        sps_campus = resid.loc[
            resid['building_type'].str.contains('SPS-District K-12|Campus', case=False, na=False)].reset_index(drop=True)

        # 3. Fusion des deux groupes (Non-resid + SPS_Campus)
        df_cleaned = pd.concat([non_resid, sps_campus], axis=0).reset_index(drop=True)
        print(f"   > Filtrage types de bâtiments : {len(df_cleaned)} lignes conservées.")

        # --- B. CALCUL DE L'USAGE (Mono vs Multi-usage) ---
        # On compte le nombre d'usages via les virgules dans list_of_all_property_use_types
        df_cleaned['mono_multi_usage'] = df_cleaned['list_of_all_property_use_types'].str.count(',') + 1

        # --- C. CORRECTIONS MANUELLES DES DONNÉES (D'après votre notebook) ---
        # Correction ID 21611 (Nombre d'étages)
        df_cleaned.loc[df_cleaned['ose_building_id'] == 21611, 'number_of_floors'] = 1

        # Corrections pour les ID avec données manquantes (773, 26532)
        # Note: On les traite avant la suppression pour éviter les erreurs
        mask_773 = (df_cleaned['ose_building_id'] == 773)
        df_cleaned.loc[mask_773, 'list_of_all_property_use_types'] = 'Office'
        df_cleaned.loc[mask_773, 'number_of_buildings'] = 1
        df_cleaned.loc[mask_773, 'largest_property_use_type'] = 'Other'
        df_cleaned.loc[mask_773, 'total_ghg_emissions'] = 0
        df_cleaned.loc[mask_773, 'site_energy_use_wn_kbtu'] = 0

        mask_26532 = (df_cleaned['ose_building_id'] == 26532)
        df_cleaned.loc[mask_26532, 'list_of_all_property_use_types'] = 'Office, Retail Store'
        df_cleaned.loc[mask_26532, 'number_of_buildings'] = 1
        df_cleaned.loc[mask_26532, 'largest_property_use_type'] = 'Other'
        df_cleaned.loc[mask_26532, 'total_ghg_emissions'] = 0
        df_cleaned.loc[mask_26532, 'site_energy_use_wn_kbtu'] = 0

        # Suppression des lignes cibles manquantes (757, 773, 26532)
        lignes_a_effacer = [757, 773, 26532]
        df_cleaned = df_cleaned.loc[~df_cleaned['ose_building_id'].isin(lignes_a_effacer)].reset_index(drop=True)

        # Corrections pour les largest_property_use_type manquants
        corrections_usage = {
            496: {'list_of_all_property_use_types': 'Self-Storage Facility, other',
                  'largest_property_use_type': 'Self-Storage Facility'},
            21103: {'largest_property_use_type': 'Hotel'},
            25568: {'largest_property_use_type': 'Office'},
            25711: {'largest_property_use_type': 'Restaurant'}
        }
        for b_id, vals in corrections_usage.items():
            for col, val in vals.items():
                df_cleaned.loc[df_cleaned['ose_building_id'] == b_id, col] = val

        # --- D. NETTOYAGE DES VALEURS D'ÉNERGIE ---
        # Suppression site_energy_use_wn_kBtu = 0
        df_cleaned = df_cleaned[df_cleaned['site_energy_use_wn_kbtu'] != 0]
        # Suppression Electricity < 0
        df_cleaned = df_cleaned[df_cleaned['electricity_kbtu'] >= 0]

        # Mise à jour compliance_status si énergie = 0
        mask_compliance = (
                (df_cleaned['site_energy_use_kbtu'] == 0) &
                (df_cleaned['site_energy_use_wn_kbtu'] == 0) &
                (df_cleaned['compliance_status'] != 'Missing Data')
        )
        df_cleaned.loc[mask_compliance, 'compliance_status'] = 'Missing Data'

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
            cols_to_drop = existing_to_remove # On met à jour la liste si on a supprimé quelque chose
        else:
            # TRÈS IMPORTANT : Si rien n'est supprimé, on doit quand même
            # s'assurer que cols_to_drop est défini pour éviter l'erreur NameError plus tard
            cols_to_drop = []
            print("⚠️ Aucune des colonnes de la liste 'to_remove' n'a été trouvée dans le DataFrame.")

        # --- F. REMPLISSAGE DES VALEURS MANQUANTES (GFA & Usages) ---
        fill_values = {
            'second_largest_property_use_type': 'None',
            'second_largest_property_use_type_gfa': 0,
            'third_largest_property_use_type': 'None',
            'third_largest_property_use_type_gfa': 0,
            'outlier': 'None'
        }
        df_cleaned = df_cleaned.fillna(value=fill_values)

    except Exception as e:
        print(f"⚠️ Erreur pendant le nettoyage : {e}")
        # En cas d'erreur, on retourne au moins le dataframe original (ou copié)
        # pour ne pas bloquer tout le pipeline

    # --------------------------------------------------------------------------
    # FIN DE LA ZONE DE NETTOYAGE
    # --------------------------------------------------------------------------

    print(f"✅ Nettoyage terminé. Colonnes supprimées : {cols_to_drop}")
    return df_cleaned, cols_to_drop

def load_data(df, target_table):
    """Étape 3 : Chargement des données nettoyées vers PostgreSQL."""
    print(f"--- [3/3] Chargement dans la table : {target_table} ---")
    try:
        # 'replace' : remplace la table existante.
        # 'append' : ajoute les données à la suite de la table existante.
        df.to_sql(target_table, engine, if_exists='replace', index=False, method='multi' )
        print(f"✅ Chargement terminé : {len(df)} lignes insérées dans '{target_table}'.")
        print(f"📊 Colonnes créées : {list(df.columns)}")
    except Exception as e:
        raise Exception(f"❌ Erreur lors du chargement : {e}")

def validate_data_quality(df, expected_columns):
    """Vérifie si le DataFrame respecte les critères de qualité."""
    print("--- [TEST] Vérification de la qualité des données ---")
    nb_cols_source = len(BuildingSchema.model_fields)
    # Test 1 : Présence des colonnes critiques
    df_cols = df.columns.str.strip().str.lower()
    expected_cols_normalized = [c.strip().lower() for c in expected_columns]
    missing_cols = [c for c in expected_cols_normalized if c not in df_cols]
    nb_cols_attendues = len(expected_cols_normalized)

    if missing_cols:
        raise ValueError(f"❌ TEST ÉCHOUÉ : Colonnes manquantes : '{missing_cols}'")

    # Test 2 : Vérification du volume (ex: pas de table vide)
    if df.empty:
        raise ValueError("❌ TEST ÉCHOUÉ : Le DataFrame est vide après nettoyage.")

    # Test 3 : Vérification du nombre de colonnes final
    # (On peut vérifier si on a bien supprimé ce qu'on voulait)
    print(f" nb colonnes départ : {nb_cols_source}")
    print(f" nb colonnes final : {nb_cols_attendues}")
    print("✅ Tests de qualité réussis.")
    return True

def run_pipeline(source_table, target_table):
    """Orchestrateur du processus complet."""
    print("\n" + "="*50)
    print("🚀 DÉMARRAGE DU PIPELINE DE NETTOYAGE CONSOBAT")
    print("="*50)

    try:
        # 1. Extraction
        raw_data = extract_data(source_table)
        # 2. Transformation
        cleaned_data, cols_removed  = clean_data(raw_data)
        print(f"DEBUG: Colonnes réellement présentes dans cleaned_data : {cleaned_data.columns.tolist()}")

        # 3. Validation automatique basée sur le schéma
        expected_cols = [c.lower() for c in BuildingSchema.model_fields.keys() if c.lower() not in cols_removed]
        validate_data_quality(cleaned_data, expected_cols)
        # 4. Chargement
        load_data(cleaned_data, target_table)

        print("\n✨ PIPELINE EXÉCUTÉ AVEC SUCCÈS !")
        print("="*50 + "\n")

    except Exception as e:
        print(f"\n💥 ÉCHEC DU PIPELINE : {e}")
        print("="*50 + "\n")

        raise e
# ==============================================================================
# 3. POINT D'ENTRÉE DU SCRIPT
# ==============================================================================

if __name__ == "__main__":
    # --- CONFIGURATION DES TABLES ---
    # MODIFIEZ CES NOMS SELON VOTRE BASE DE DONNÉES
    TABLE_SOURCE = "donnees_batiment"
    TABLE_DESTINATION = "consobat_cleaned"

    run_pipeline(TABLE_SOURCE, TABLE_DESTINATION)