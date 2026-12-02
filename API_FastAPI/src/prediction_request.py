import requests

url = "http://127.0.0.1:8080/predict"

# Le payload respecte strictement le schéma BuildingPredictionInput
building_data = {
    "ose_building_id": 12345,
    "year_built": 1995,
    "neighborhood": "Downtown",
    "data_year": 2023,
    "latitude": 0,
    "longitude": 0,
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
# 2. On respecte le schéma BuildingPredictionInput : une liste de bâtiments sous la clé "buildings"
payload = {
    "buildings": [building_data]
}

try:
    print(f"🚀 Envoi de la requête à {url}...")
    response = requests.post(url, json=payload)

    # Si l'erreur est 422, on affiche le détail de ce que Pydantic n'aime pas
    if response.status_code == 422:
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