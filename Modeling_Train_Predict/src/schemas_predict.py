from pydantic import BaseModel, Field
from typing import Optional
import pandas as pd

class BuildingPredictionInput(BaseModel):
    """
    Schéma minimal des données brutes nécessaires pour la prédiction.
    Ces champs correspondent aux colonnes requises par create_features().
    """
    # Identifiants (optionnels pour la prédiction)
    ose_building_id: Optional[int] = None
    
    # Localisation & Temps
    year_built: int = Field(..., description="Année de construction")
    neighborhood: str = Field(..., description="Quartier")
    
    # Caractéristiques du bâtiment
    property_gfa_total: float = Field(..., description="Surface totale (GFA)")
    property_gfa_parking: float = Field(..., description="Surface parking (GFA)")
    property_gfa_buildings: float = Field(..., description="Surface bâtiments (GFA)")
    
    # Usages (pour le Weighted One-Hot Encoding)
    largest_property_use_type: str = Field(..., description="Type d'usage principal")
    second_largest_property_use_type: Optional[str] = None
    third_largest_property_use_type: Optional[str] = None
    list_of_all_property_use_types: str = Field(..., description="Liste des usages séparés par des virgules")
    
    # Consommations (pour le calcul des ratios)
    steam_use_kbtu: float = Field(default=0.0, description="Consommation vapeur")
    electricity_kbtu: float = Field(default=0.0, description="Consommation électricité")
    natural_gas_kbtu: float = Field(default=0.0, description="Consommation gaz naturel")
    
    # Statut & Anomalies (pour le mapping compliance)
    compliance_status: str = Field(..., description="Statut de conformité")
    outlier: str = Field(default="None", description="Indicateur d'anomalie")

    def to_dataframe(self) -> pd.DataFrame:
        """
        Convertit l'objet Pydantic en DataFrame compatible avec create_features.
        """
        # On transforme le modèle en dictionnaire, en gérant les valeurs None
        data = self.model_dump()
        # On remplace les None par NaN pour que pandas les traite correctement
        df = pd.DataFrame([data]).replace({None: pd.NA})
        return df
