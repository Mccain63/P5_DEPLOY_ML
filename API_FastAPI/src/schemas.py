
from pydantic import BaseModel, ConfigDict, Field


class BuildingSchema(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        coerce_numbers_to_str=True
    )

    # Les champs obligatoires
    ose_building_id: int = Field(alias="OSEBuildingID")
    data_year: int = Field(alias="DataYear")

    # TOUS les autres doivent être Optional avec default=None
    building_type: str | None = Field(default=None, alias="BuildingType")
    primary_property_type: str | None = Field(default=None, alias="PrimaryPropertyType")
    property_name: str | None = Field(default=None, alias="PropertyName")
    address: str | None = Field(default=None, alias="Address")
    city: str | None = Field(default=None, alias="City")
    state: str | None = Field(default=None, alias="State")
    zip_code: str | None = Field(default=None, alias="ZipCode")
    tax_parcel_id: str | None = Field(default=None, alias="TaxParcelIdentificationNumber")
    council_district_code: int | None = Field(default=None, alias="CouncilDistrictCode")
    neighborhood: str | None = Field(default=None, alias="Neighborhood")
    latitude: float | None = Field(default=None, alias="Latitude")
    longitude: float | None = Field(default=None, alias="Longitude")
    year_built: int | None = Field(default=None, alias="YearBuilt")
    number_of_buildings: float | None = Field(default=None, alias="NumberofBuildings")
    number_of_floors: int | None = Field(default=None, alias="NumberofFloors")
    property_gfa_total: float | None = Field(default=None, alias="PropertyGFATotal")
    property_gfa_parking: float | None = Field(default=None, alias="PropertyGFAParking")
    property_gfa_buildings: float | None = Field(default=None, alias="PropertyGFABuilding(s)")
    compliance_status: str | None = Field(default=None, alias="ComplianceStatus")
    list_of_all_property_use_types: str | None = Field(default=None, alias="ListOfAllPropertyUseTypes")
    largest_property_use_type: str | None = Field(default=None, alias="LargestPropertyUseType")
    largest_property_use_type_gfa: float | None = Field(default=None, alias="LargestPropertyUseTypeGFA")
    second_largest_property_use_type: str | None = Field(default=None, alias="SecondLargestPropertyUseType")
    second_largest_property_use_type_gfa: float | None = Field(default=None, alias="SecondLargestPropertyUseTypeGFA")
    third_largest_property_use_type: str | None = Field(default=None, alias="ThirdLargestPropertyUseType")
    third_largest_property_use_type_gfa: float | None = Field(default=None, alias="ThirdLargestPropertyUseTypeGFA")
    years_energy_star_certified: str | None = Field(default=None, alias="YearsENERGYSTARCertified")
    energy_star_score: float | None = Field(default=None, alias="ENERGYSTARScore")
    site_eui_kBtu_sf: float | None = Field(default=None, alias="SiteEUI(kBtu/sf)")
    site_eui_wn_kBtu_sf: float | None = Field(default=None, alias="SiteEUIWN(kBtu/sf)")
    source_eui_kBtu_sf: float | None = Field(default=None, alias="SourceEUI(kBtu/sf)")
    source_eui_wn_kBtu_sf: float | None = Field(default=None, alias="SourceEUIWN(kBtu/sf)")
    site_energy_use_kBtu: float | None = Field(default=None, alias="SiteEnergyUse(kBtu)")
    site_energy_use_wn_kBtu: float | None = Field(default=None, alias="SiteEnergyUseWN(kBtu)")
    steam_use_kBtu: float | None = Field(default=None, alias="SteamUse(kBtu)")
    electricity_kWh: float | None = Field(default=None, alias="Electricity(kWh)")
    electricity_kBtu: float | None = Field(default=None, alias="Electricity(kBtu)")
    natural_gas_therms: float | None = Field(default=None, alias="NaturalGas(therms)")
    natural_gas_kBtu: float | None = Field(default=None, alias="NaturalGas(kBtu)")
    default_data: bool | None = Field(default=None, alias="DefaultData")
    comments: str | None = Field(default=None, alias="Comments")
    outlier: str | None = Field(default=None, alias="Outlier")
    total_ghg_emissions: float | None = Field(default=None, alias="TotalGHGEmissions")
    ghg_emissions_intensity: float | None = Field(default=None, alias="GHGEmissionsIntensity")