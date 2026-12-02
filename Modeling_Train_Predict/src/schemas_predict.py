# --- File: Modeling_Train_Predict/src/schemas_predict.py ---
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import pandas as pd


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
    building_type: str = Field(..., alias="building_type")
    primary_property_type: str = Field(..., alias="primary_property_type")
    neighborhood: str = Field(..., alias="neighborhood")
    compliance_status: str = Field(..., alias="compliance_status")

    # Caractéristiques de Taille et Structure (Numériques)
    latitude: float = Field(..., alias="latitude")
    longitude: float = Field(..., alias="longitude")
    year_built: int = Field(..., alias="year_built")
    number_of_floors: int = Field(..., alias="number_of_floors")
    property_gfa_total: float = Field(..., alias="property_gfa_total")
    property_gfa_parking: float = Field(..., alias="property_gfa_parking")
    property_gfa_buildings: float = Field(..., alias="property_gfa_buildings")
    number_of_buildings: Optional[float] = Field(default=0.0, alias="number_of_buildings")

    # Caractéristiques d'Usage (C'est ici que la gestion des listes est cruciale)
    # On attend une chaîne de caractères (ex: "office, retail")
    list_of_all_property_use_types: Optional[str] = Field(default="other", alias="list_of_all_property_use_types")
    largest_property_use_type: Optional[str] = Field(default="other", alias="largest_property_use_type")
    largest_property_use_type_gfa: Optional[float] = Field(default=0.0, alias="largest_property_use_type_gfa")

    second_largest_property_use_type: Optional[str] = Field(default="other", alias="second_largest_property_use_type")
    second_largest_property_use_type_gfa: Optional[float] = Field(default=0.0,
                                                                  alias="second_largest_property_use_type_gfa")

    third_largest_property_use_type: Optional[str] = Field(default="other", alias="third_largest_property_use_type")
    third_largest_property_use_type_gfa: Optional[float] = Field(default=0.0,
                                                                 alias="third_largest_property_use_type_gfa")


class BuildingPredictionInput(BaseModel):
    """
    Conteneur pour permettre la prédiction en masse (Batch Prediction).
    L'utilisateur envoie une liste de bâtiments.
    """
    buildings: List[BuildingFeatures]

    def to_dataframe(self) -> pd.DataFrame:
        """
        Convertit la liste de bâtiments en DataFrame pour le traitement par le modèle.
        """
        # On convertit chaque objet BuildingFeatures en dictionnaire
        data = [b.model_dump() for b in self.buildings]
        return pd.DataFrame(data)
