import os
import requests
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

URL_API = os.getenv("API_URL", "http://127.0.0.1:8080")
URL_TOKEN = f"{URL_API}/token"
URL_PREDICT = f"{URL_API}/predict"

# Identifiants récupérés de l'environnement
ADMIN_USER = os.getenv("SEED_ADMIN_USERNAME", "admin")
ADMIN_PASS = os.getenv("SEED_ADMIN_PASSWORD")

if not ADMIN_PASS:
    print("❌ Erreur : La variable d'environnement SEED_ADMIN_PASSWORD n'est pas définie.")
    exit(1)

auth_payload = {
    "username": ADMIN_USER,
    "password": ADMIN_PASS
}

try:
    print("🔑 Authentification en cours...")
    auth_response = requests.post(URL_TOKEN, data=auth_payload)
    auth_response.raise_for_status()
    token = auth_response.json()["access_token"]
    print("✅ Token obtenu avec succès.")
except requests.exceptions.RequestException as e:
    print(f"❌ Échec de l'authentification : {e}")
    exit(1)
except (KeyError, ValueError) as e:
    print(f"❌ Réponse malformée du serveur d'authentification : {e}")
    exit(1)

# payload de requete qui respecte strictement le schéma BuildingPredictionInput
building_data = {
    "ose_building_id": 12345,
    "year_built": 1995,
    "neighborhood": "Downtown",
    "data_year": 2023,
    "list_of_all_property_use_types":"office,retail,parking",
    "building_type": "Office",
    "primary_property_type": "Office",
    "number_of_floors": 5,
    "number_of_buildings": 1,
    "property_gfa_total": 15000,
    "property_gfa_buildings": 15000,
    "property_gfa_parking": 5000,
    "largest_property_use_type": "Office",
    "largest_property_use_type_gfa": 12000,
    "second_largest_property_use_type": "Retail",
    "second_largest_property_use_type_gfa": 5000,
    "third_largest_property_use_type": "Parking",
    "third_largest_property_use_type_gfa": 3000,
    "electricity_kbtu": 4000,
    "natural_gas_kbtu": 2000,
    "steam_use_kbtu": 0,
    "compliance_status": "compliant"
}
# Création d'une liste de bâtiments sous la clé "buildings"
payload = {
    "buildings": [building_data]
}
# Ajout du header Authorization
headers = {
    "Authorization": f"Bearer {token}"
}

try:
    print(f"🚀 Envoi de la requête protégée à {URL_PREDICT}...")
    response = requests.post(URL_PREDICT, json=payload, headers=headers)

    if response.status_code == 401:
        print("❌ Erreur : Non autorisé (Token invalide ou expiré).")
    # Si l'erreur est 422, on affiche le détail de ce que Pydantic n'aime pas
    elif response.status_code == 422:
        print("❌ Erreur de validation (422) !")
        print("Détails de l'erreur :", response.json())
    else:
        response.raise_for_status()
        result = response.json()

        print("\n--- ✅ Résultats de la prédiction ---")
        if "predictions" in result:
            for target, details in result["predictions"].items():
                prediction_val = details.get("prediction")
                unit = details.get("unit")
                print(f"Cible : {target}")
                print(f"  -> Prédiction : {prediction_val:.2f} {unit}")
                print(
                    f"  -> Intervalle 95% : [{details['confidence_interval_95']['min']:.2f} - {details['confidence_interval_95']['max']:.2f}]")
        else:
            print("Erreur : Format de réponse inattendu.")
            print(f"Réponse brute : {result}")

except requests.exceptions.RequestException as e:
    print(f"❌ Erreur lors de la requête : {e}")
    if e.response is not None:
        print(f"Détails : {e.response.text}")