import requests

url = "http://127.0.0.1:8080/predict"

# Le payload respecte strictement le schéma BuildingPredictionInput
payload = {
    "ose_building_id": 12345,
    "year_built": 1995,
    "neighborhood": "Downtown",
    "data_year": 2023,
    "building_type": "Office",
    "primary_property_type": "Office",
    "number_of_floors": 5,
    "number_of_buildings": 1.0,
    "property_gfa_total": 15000.0,
    "property_gfa_buildings": 15000.0,
    # Section Usages (Crucial pour le modèle)
    "largest_property_use_type": "Office",
    "largest_property_use_type_gfa": 12000.0,
    "second_largest_property_use_type": "Retail",
    "second_largest_property_use_type_gfa": 3000.0,
}

# La cible est passée en paramètre d'URL (query param)
params = {
    "target": "site_energy_use_wn_kbtu",
    "target": "total_ghg_emissions"
}

try:
    response = requests.post(url, json=payload, params=params)
    response.raise_for_status()

    result = response.json()
    print("✅ Succès !")
    print(f"Prédiction : {result['prediction']} {result['unit']}")
    print(f"Intervalle de confiance 95% : [{result['confidence_interval_95']['min']:.2f} - {result['confidence_interval_95']['max']:.2f}]")
    print(f"Incertitude (std) : {result['uncertainty_std']:.4f}")

except requests.exceptions.HTTPError as e:
    print(f"❌ Erreur API : {e.response.json()}")
except Exception as e:
    print(f"❌ Erreur : {e}")