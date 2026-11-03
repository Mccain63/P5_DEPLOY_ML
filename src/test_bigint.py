import pandas as pd
import numpy as np

# 1. CONFIGURATION
file_path = "../2016_Building_Energy_Benchmarking.csv"  # <--- METTEZ LE BON NOM ICI

# Colonnes suspectes (celles qui sont des entiers dans votre SQL)
bigint_columns = [
    'OSEBuildingID', 'DataYear', 'CouncilDistrictCode',
    'YearBuilt', 'NumberofBuildings', 'NumberofFloors',
    'YearsENERGYSTARCertified'
]

# Limites de sécurité
LIMIT_INTEGER = 2_147_483_647  # Max d'un INTEGER (32-bit)
LIMIT_BIGINT = 9_223_372_036_854_775_807  # Max d'un BIGINT (64-bit)

print(f"🔍 Analyse approfondie du fichier : {file_path}")
print("-" * 50)

try:
    # Lecture avec low_memory=False pour éviter les avertissements de type
    df = pd.read_csv(file_path, low_memory=False)

    found_error = False

    for col in bigint_columns:
        if col in df.columns:
            # Conversion en numérique (les textes deviennent NaN)
            numeric_col = pd.to_numeric(df[col], errors='coerce')

            # CAS 1 : On cherche les valeurs qui dépassent le BIGINT (très rare mais possible)
            extreme_outliers = df[numeric_col > LIMIT_BIGINT]

            # CAS 2 : On cherche les valeurs qui dépassent l'INTEGER (très probable !)
            # Si votre colonne SQL est un INTEGER, c'est là que ça plante
            integer_outliers = df[(numeric_col > LIMIT_INTEGER) & (numeric_col <= LIMIT_BIGINT)]

            # CAS 3 : On cherche les valeurs infinies (NaN/Inf) qui corrompent les calculs
            inf_outliers = df[np.isinf(numeric_col)]

            if not extreme_outliers.empty:
                print(f"\n🚨 ALERTE CRITIQUE : Colonne '{col}' dépasse le limite BIGINT !")
                print(extreme_outliers[[col]])
                found_error = True

            if not integer_outliers.empty:
                print(f"\n⚠️ ALERTE : Colonne '{col}' dépasse la limite INTEGER (mais est dans le BIGINT).")
                print("Si votre table SQL utilise 'INTEGER' au lieu de 'BIGINT', c'est l'erreur !")
                print(integer_outliers[[col]])
                found_error = True

            if not inf_outliers.empty:
                print(f"\n🚨 ALERTE : Colonne '{col}' contient des valeurs INFINIES !")
                print(df[np.isinf(numeric_col.values)][[col]])
                found_error = True
        else:
            print(f"ℹ️ Colonne '{col}' non trouvée dans le CSV (ignorée).")

    if not found_error:
        print("\n✅ Aucune valeur démesurée détectée.")
        print(
            "Si l'erreur SQL persiste, vérifiez si une colonne est définie en INTEGER dans SQL alors qu'elle contient des nombres > 2 milliards.")
    else:
        print("\n👉 CORRIGEZ les lignes affichées ci-dessus dans votre CSV avant de relancer l'import.")

except FileNotFoundError:
    print(f"❌ Erreur : Le fichier '{file_path}' est introuvable.")
except Exception as e:
    print(f"❌ Erreur lors de l'analyse : {e}")
