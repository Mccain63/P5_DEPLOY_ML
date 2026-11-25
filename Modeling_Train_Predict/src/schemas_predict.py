from pydantic import BaseModel, Field
from typing import Optional
import pandas as pd

class BuildingPredictionInput(BaseModel):
    """
    Schéma complet des données brutes nécessaires pour la prédiction.
    Ce schéma est épuré de toute dépendance à la cible ou aux ratios.
    """
    # Identifiants
    ose_building_id: Optional[int] = None
    
    # Localisation & Temps
    year_built: Optional[int] = Field(default=2000, description="Année de construction")
    neighborhood: Optional[str] = Field(default="Unknown", description="Quartier")
    city: Optional[str] = Field(default="Unknown", description="Ville")
    state: Optional[str] = Field(default="Unknown", description="État")
    zip_code: Optional[str] = Field(default=None, description="Code postal")
    data_year: Optional[int] = Field(default=2023, description="Année des données")
    
    # Caractéristiques du bâtiment
    property_name: Optional[str] = Field(default="Unknown", description="Nom de la propriété")
    address: Optional[str] = Field(default="Unknown", description="Adresse")
    building_type: Optional[str] = Field(default="Unknown", description="Type de bâtiment")
    primary_property_type: Optional[str] = Field(default="Unknown", description="Type de propriété principal")
    number_of_floors: Optional[int] = Field(default=1, description="Nombre d'étages")
    number_of_buildings: Optional[float] = Field(default=1.0, description="Nombre de bâtiments")
    
    # Surface (GFA)
    property_gfa_total: Optional[float] = Field(default=0.0, description="Surface totale (GFA)")
    property_gfa_parking: Optional[float] = Field(default=0.0, description="Surface parking (GFA)")
    property_gfa_buildings: Optional[float] = Field(default=0.0, description="Surface bâtiments (GFA)")
    
    # Usages (pour le Weighted One-Hot Encoding)
    largest_property_use_type: Optional[str] = Field(default="Unknown", description="Type d'usage principal")
    largest_property_use_type_gfa: Optional[float] = Field(default=0.0)
    second_largest_property_use_type: Optional[str] = Field(default="Unknown", description="Deuxième type d'usage")
    second_largest_property_use_type_gfa: Optional[float] = Field(default=0.0)
    third_largest_property_use_type: Optional[str] = Field(default="Unknown", description="Troisième type d'usage")
    third_largest_property_use_type_gfa: Optional[float] = Field(default=0.0)
    list_of_all_property_use_types: Optional[str] = Field(default="", description="Liste des usages séparés par des virgules")
    
    # Consommations (brutes)
    steam_use_kBtu: Optional[float] = Field(default=0.0, description="Consommation vapeur (kBtu)")
    electricity_kWh: Optional[float] = Field(default=0.0, description="Consommation électricité (kWh)")
    electricity_kBtu: Optional[float] = Field(default=0.0, description="Consommation électricité (kBtu)")
    natural_gas_therms: Optional[float] = Field(default=0.0, description="Consommation gaz (therms)")
    natural_gas_kBtu: Optional[float] = Field(default=0.0, description="Consommation gaz (kBtu)")
    site_energy_use_kBtu: Optional[float] = Field(default=0.0, description="Consommation site (kBtu)")
    site_energy_use_wn_kBtu: Optional[float] = Field(default=0.0, description="Consommation siteWN (kBtu)")
    source_eui_kBtu_sf: Optional[float] = Field(default=0.0, description="Source EUI (kBtu/sf)")
    source_eui_wn_kBtu_sf: Optional[float] = Field(default=0.0, description="Source EUIWN (kBtu/sf)")
    site_eui_kBtu_sf: Optional[float] = Field(default=0.0, description="Site EUI (kBtu/sf)")
    site_eui_wn_kBtu_sf: Optional[float] = Field(default=0.0, description="Site EUIWN (kBtu/sf)")
    
    # Statut & Anomalies
    compliance_status: Optional[str] = Field(default="Compliant", description="Statut de conformité")
    outlier: Optional[str] = Field(default="None", description="Indicateur d'anomalie")
    
    def to_dataframe(self) -> pd.DataFrame:
        """
        Convertit l'objet Pydantic en DataFrame compatible avec create_features.
        """
        # On transforme le modèle en dictionnaire, en gérant les valeurs None
        data = self.model_dump()
        # On remplace les None par NaN pour que pandas les traite correctement
        df = pd.DataFrame([data]).replace({None: pd.NA})
        return df
