from pydantic import BaseModel, Field
from typing import Optional
import pandas as pd

class BuildingPredictionInput(BaseModel):
    """
    Schéma complet des données brutes nécessaires pour la prédiction.
    Ce schéma est épuré de toute dépendance à la cible ou aux ratios.
    """
    # Identifiants (Optionnel, pour vos logs)
    ose_building_id: Optional[int] = None

    # Localisation & Temps (Sources pour year_decade et OneHot)
    year_built: Optional[int] = Field(default=2000)
    neighborhood: Optional[str] = Field(default="Unknown")
    # Note: city et state sont supprimés dans le nettoyage et non utilisés
    data_year: Optional[int] = Field(default=2016)

    # Caractéristiques (Sources pour OneHot)
    building_type: Optional[str] = Field(default="Unknown")
    primary_property_type: Optional[str] = Field(default="Unknown")
    number_of_floors: Optional[int] = Field(default=1)
    number_of_buildings: Optional[float] = Field(default=1.0)

    # Surface (Sources pour le log1p)
    property_gfa_total: Optional[float] = Field(default=0.0)
    property_gfa_parking: Optional[float] = Field(default=0.0)
    property_gfa_buildings: Optional[float] = Field(default=0.0)

    # Usages (Sources pour le Pivot/Weighted One-Hot)
    largest_property_use_type: Optional[str] = Field(default="Unknown")
    largest_property_use_type_gfa: Optional[float] = Field(default=0.0)
    second_largest_property_use_type: Optional[str] = Field(default="Unknown")
    second_largest_property_use_type_gfa: Optional[float] = Field(default=0.0)
    third_largest_property_use_type: Optional[str] = Field(default="Unknown")
    third_largest_property_use_type_gfa: Optional[float] = Field(default=0.0)
    list_of_all_property_use_types: Optional[str] = Field(default="", description="Séparés par des virgules")

    # Consommations (Sources pour le log1p)
    steam_use_kBtu: Optional[float] = Field(default=0.0)
    electricity_kBtu: Optional[float] = Field(default=0.0)
    natural_gas_kBtu: Optional[float] = Field(default=0.0)

    # Statut (Sources pour compliance_status_mapped)
    compliance_status: Optional[str] = Field(default="Compliant")
    outlier: Optional[str] = Field(default="None")

    def to_dataframe(self) -> pd.DataFrame:
        """
        Convertit l'objet Pydantic en DataFrame compatible avec create_features.
        """
        # On transforme le modèle en dictionnaire, en gérant les valeurs None
        data = self.model_dump()
        # On remplace les None par NaN pour que pandas les traite correctement
        df = pd.DataFrame([data]).replace({None: pd.NA})
        return df

