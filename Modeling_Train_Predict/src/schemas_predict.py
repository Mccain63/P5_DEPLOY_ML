# --- File: Modeling_Train_Predict/src/schemas_predict.py ---

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field


class BuildingFeatures(BaseModel):
    """
    Représente les caractéristiques (features) d'un bâtiment nécessaires
    pour générer une prédiction. On n'inclut PAS les colonnes cibles (targets).
    """
    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        coerce_numbers_to_str=False  # Important pour garder les types numériques
    )

    # Identifiants et Temps
    ose_building_id: int = Field(..., alias="ose_building_id")
    data_year: int = Field(..., alias="data_year")

    # Caractéristiques Catégorielles (Strings)
    building_type: str = Field(default="unknown", alias="building_type")
    primary_property_type: str | None = Field(default=None, alias="primary_property_type")
    neighborhood: str | None = Field(default=None, alias="neighborhood")
    compliance_status: str | None = Field(default=None, alias="compliance_status")
    outlier: str | None = Field(default=None, alias="outlier")

    # Caractéristiques de Taille et Structure (Numériques)
    year_built: int = Field(default=0, alias="year_built")
    number_of_floors: int = Field(default=0, alias="number_of_floors")
    number_of_buildings: float = Field(default=0.0, alias="number_of_buildings")
    property_gfa_total: float = Field(default=0.0, alias="property_gfa_total")
    property_gfa_parking: float = Field(default=0.0, alias="property_gfa_parking")
    property_gfa_buildings: float = Field(default=0.0, alias="property_gfa_buildings")

    # Caractéristiques d'Usage (C'est ici que la gestion des listes est cruciale)
    # On attend une chaîne de caractères (ex: "office, retail")
    list_of_all_property_use_types: str | None = Field(default="other", alias="list_of_all_property_use_types")

    largest_property_use_type: str | None = Field(default="other", alias="largest_property_use_type")
    largest_property_use_type_gfa: float | None = Field(default=0.0, alias="largest_property_use_type_gfa")

    second_largest_property_use_type: str | None = Field(default="other", alias="second_largest_property_use_type")
    second_largest_property_use_type_gfa: float | None = Field(default=0.0,
                                                                  alias="second_largest_property_use_type_gfa")

    third_largest_property_use_type: str | None = Field(default="other", alias="third_largest_property_use_type")
    third_largest_property_use_type_gfa: float | None = Field(default=0.0,
                                                                 alias="third_largest_property_use_type_gfa")

    electricity_kBtu: float | None = Field(default=0.0, alias="Electricity(kBtu)")
    natural_gas_kBtu: float | None = Field(default=0.0, alias="NaturalGas(kBtu)")
    steam_use_kBtu: float | None = Field(default=0.0, alias="SteamUse(kBtu)")


class BuildingPredictionInput(BaseModel):
    """
    Conteneur pour permettre la prédiction en masse (Batch Prediction).
    L'utilisateur envoie une liste de bâtiments.
    """
    buildings: list[BuildingFeatures]

    def to_dataframe(self) -> pd.DataFrame:
        """
        Convertit la liste de bâtiments en DataFrame pour le traitement par le modèle.
        """
        # On convertit chaque objet BuildingFeatures en dictionnaire
        data = [b.model_dump() for b in self.buildings]
        return pd.DataFrame(data)
