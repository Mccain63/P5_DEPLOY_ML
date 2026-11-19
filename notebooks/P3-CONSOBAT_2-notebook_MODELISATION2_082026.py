# %% [markdown]
# # Modélisation
# %% [markdown]
# ### Import des modules
# %%
import pandas as pd
from narwhals import read_csv

pd.set_option('display.max_columns', None) #affichage de toutes les colonnes
import matplotlib.pyplot as plt

import seaborn as sns
import numpy as np
sns.set_style("whitegrid")
# %%

# %% [markdown]
# ### Import des modules sklearn
# %%
#Selection
from sklearn.model_selection import (
    train_test_split,
    GridSearchCV, 
    cross_validate,
)
from sklearn.metrics import r2_score, mean_absolute_error, root_mean_squared_error, mean_squared_error
from sklearn.inspection import permutation_importance

#Preprocess
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline

#Modèles
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression
from sklearn.linear_model import Ridge
from sklearn.svm import SVR
from sklearn.ensemble import RandomForestRegressor

# %% [markdown]
# ### Chargement du csv étape 1
# %%
df_building_conso_nettoye=pd.read_csv('./data/building_conso_nettoye.csv')
df_building_conso_nettoye.info()
# %% [markdown]
# 
# %% [markdown]
# ### Feature Engineering
# %% [markdown]
# A réaliser : Enrichir le jeu de données actuel avec de nouvelles features issues de celles existantes.
# %% [markdown]
# En règle générale : On utilise la méthode .apply() de Pandas pour créer une nouvelle colonne à partir d'une colonne existante. N'hésitez pas à regarder les exemples dans les chapitres de cours donnés en ressource
# %%
# CODE FEATURE ENGINEERING

# %% [markdown]
# #### Mono_multi_usage : feature recréée mise à jour : nb d'usages déclarés par propriété , ordinale de 1 à 11 usages
# %%
#1. Création du DataFrame avec les colonnes nécessaires
df_usage = df_building_conso_nettoye[['OSEBuildingID', 'ListOfAllPropertyUseTypes']].copy()
# 2. Calcul de la colonne Mono_multi_usage
df_usage['Mono_multi_usage'] = df_usage['ListOfAllPropertyUseTypes'].str.count(',') + 1
# 3. Supprimer la colonne source pour ne garder que le résultat final demandé
df_usage = df_usage[['OSEBuildingID', 'Mono_multi_usage']]
#Effacement Mono_multi_usage
df_building_conso_nettoye = df_building_conso_nettoye.drop(columns=['Mono_multi_usage'])

df_building_conso_nettoye = df_building_conso_nettoye.merge(
    df_usage[['OSEBuildingID', 'Mono_multi_usage']],
    on='OSEBuildingID',
    how='left'
)
df_building_conso_nettoye = df_building_conso_nettoye.drop(columns=['ListOfAllPropertyUseTypes'])
print(df_building_conso_nettoye['Mono_multi_usage'].value_counts())
df_building_conso_nettoye.shape
# %% [markdown]
# #### Création features proportion d'énergie par type
# %%
# Identification des colonnes d'énergie contenant 'kbtu'
energy_cols = [col for col in df_building_conso_nettoye.columns if '(kBtu)' in col and 'Site' not in col]

for col in energy_cols:
    energy_type = col.replace('(kBtu)', '')
   # 1. Construction du dénominateur dynamique (Fallback logic)
    # Si WN != 0 -> utiliser WN, sinon si SiteEnergyUse(kBtu) != 0 -> utiliser celui-ci, sinon 0
    denom = np.where(
        df_building_conso_nettoye['SiteEnergyUseWN(kBtu)'] != 0,
        df_building_conso_nettoye['SiteEnergyUseWN(kBtu)'],
        0                
    )

    # 2. Calcul de la proportion avec protection contre la division par zéro
    # On ne divise que là où le dénominateur calculé est différent de 0
    df_building_conso_nettoye[f'prop_{energy_type}'] = np.where(
        denom != 0,
        (df_building_conso_nettoye[col] / denom).round(3),
        0.0
    )
    
df_building_conso_nettoye.drop(energy_cols, axis=1, inplace=True)

print(df_building_conso_nettoye.filter(like='prop_').head())
df_building_conso_nettoye.describe()
# %%
numeric_cols = ['YearBuilt','NumberofBuildings','NumberofFloors','prop_SteamUse','prop_Electricity','prop_NaturalGas']

for col in numeric_cols:
    plt.figure(figsize=(8, 4))
    sns.histplot(df_building_conso_nettoye[col], kde=True, color='skyblue')
    plt.title(f'Distribution de {col}')
    plt.xlabel(col)
    plt.ylabel('Fréquence')
    plt.show()

# %% [markdown]
# #### Test corrélations de Spearman valeurs numériques
# %%
# 1. Sélection automatique des colonnes numériques uniquement
df_numeric = df_building_conso_nettoye.select_dtypes(include=['number'])

# 2. Calcul de la matrice de corrélation de Spearman
corr_matrix = df_numeric.corr(method='spearman')

# 3. Visualisation par Heatmap
plt.figure(figsize=(14, 10))
sns.heatmap(
    corr_matrix,
    annot=True,  # Affiche les valeurs numériques dans les cases
    fmt=".2f",  # Formatage à 2 décimales
    cmap='coolwarm',  # Palette de couleurs (Rouge = Positif, Bleu = Négatif)
    linewidths=0.5,  # Séparation entre les cellules
    vmin=-1, vmax=1  # Échelle fixe de -1 à 1
)

plt.title("Matrice de Corrélation de Spearman des variables numériques", fontsize=16)
plt.show()
# %% [markdown]
# #### On supprime les colonnes GFATotal, GFAParking, GFABuilding que l'on retrouve corrélées aux Largest Property Use Type GFA
# %%
# Identification des colonnes 'PropertyGFA'#
Prop_gfa_cols = [col for col in df_building_conso_nettoye.columns if 'PropertyGFA' in col]
#Effacement
df_building_conso_nettoye.drop(Prop_gfa_cols, axis=1, inplace=True)
df_building_conso_nettoye.shape
# %% [markdown]
# #### Test de la répartition des données surfaciques foncieres GFA en echelle logarythmique
# %%
# 1. Identification des colonnes contenant 'GFA'
gfa_cols = [col for col in df_building_conso_nettoye.columns if 'GFA' in col]


gfa_cols = [col for col in df_building_conso_nettoye.columns if 'GFA' in col]

for col in gfa_cols:
    plt.figure(figsize=(6, 4))
    sns.stripplot(y=df_building_conso_nettoye[col], jitter=True, alpha=0.5)

    # Application de l'échelle logarithmique sur l'axe Y
    plt.yscale('log')

    plt.title(f"Distribution (Échelle Log) : {col}")
    plt.ylabel("Valeur (Log Scale)")
    plt.show()

# %% [markdown]
# #### Applique un ln(1+x) aux colonnes de données de surface GFA
# %%
# Application de la transformation logarithmique (log1p pour gérer les zéros)
for col in gfa_cols:
    df_building_conso_nettoye[col] = np.log1p(df_building_conso_nettoye[col])

# %%
for col in gfa_cols:
    print(df_building_conso_nettoye[col].describe())
# %% [markdown]
# #### Test relation conso d'énergie / surface largest usage
# %%
target_col = 'LargestPropertyUseTypeGFA'

plt.figure(figsize=(10, 6))

# Création du scatter plot
sns.scatterplot(
    data=df_building_conso_nettoye,
    x=target_col,
    y='SiteEnergyUseWN(kBtu)',
    alpha=0.5
)

plt.title("Relation : Consommation d'énergie vs GFA (Usage Principal)", fontsize=14)
plt.xlabel("GFA du type d'usage principal (échelle Log appliquée)")
plt.ylabel("Site Energy Use WN (kBtu)")
plt.grid(True, linestyle='--', alpha=0.6)

plt.show()

# %%
df_building_conso_nettoye['SiteEnergyUseWN(kBtu)'].describe()
# %% [markdown]
# #### Passage feature SiteEnergyUseWN(kBtu) en ln(1+x) et test graphique
# %%
df_building_conso_nettoye['SiteEnergyUseWN(kBtu)'] = np.log1p(df_building_conso_nettoye['SiteEnergyUseWN(kBtu)'])
# %%
target_col = 'LargestPropertyUseTypeGFA'

plt.figure(figsize=(10, 6))

# Création du scatter plot
sns.scatterplot(
    data=df_building_conso_nettoye,
    x=target_col,
    y='SiteEnergyUseWN(kBtu)',
    alpha=0.5
)

plt.title("Relation : Consommation d'énergie vs GFA (Usage Principal)", fontsize=14)
plt.xlabel("GFA du type d'usage principal (échelle Log appliquée)")
plt.ylabel("Site Energy Use WN (kBtu)")
plt.grid(True, linestyle='--', alpha=0.6)

plt.show()

# %% [markdown]
# En bas des consos à 0
# %% [markdown]
# #### Relation TotalGHGEmissions par rapport LargestPropertyUseTypeGFA
# %%
target_col = 'LargestPropertyUseTypeGFA'

plt.figure(figsize=(10, 6))

# Création du scatter plot
sns.scatterplot(
    data=df_building_conso_nettoye,
    x=target_col,
    y='TotalGHGEmissions',
    alpha=0.5
)

plt.title("Relation : Emissions vs GFA (Usage Principal)", fontsize=14)
plt.xlabel("GFA du type d'usage principal (échelle Log appliquée)")
plt.ylabel("TotalGHGEmissions")
plt.grid(True, linestyle='--', alpha=0.6)

plt.show()

# %% [markdown]
# #### Application transformation ln(1+x) sur données émissions Gaz effet de serre
# %%
df_building_conso_nettoye['TotalGHGEmissions'] = np.log1p(df_building_conso_nettoye['TotalGHGEmissions'])
# %%
target_col = 'LargestPropertyUseTypeGFA'

plt.figure(figsize=(10, 6))

# Création du scatter plot
sns.scatterplot(
    data=df_building_conso_nettoye,
    x=target_col,
    y='TotalGHGEmissions',
    alpha=0.5
)

plt.title("Relation : Emissions vs GFA (Usage Principal)", fontsize=14)
plt.xlabel("GFA du type d'usage principal (échelle Log appliquée)")
plt.ylabel("TotalGHGEmissions")
plt.grid(True, linestyle='--', alpha=0.6)

plt.show()
# %% [markdown]
# #### Visualisation liste des types pour les 3 colonnes LargestPropertyUseType : 64 à réduire
# %%
# Sélection des 3 colonnes de types d'usage
use_type_cols = ['LargestPropertyUseType', 'SecondLargestPropertyUseType', 'ThirdLargestPropertyUseType']

# Agrégation et comptage des valeurs uniques
nb_uniques_agreges = df_building_conso_nettoye[use_type_cols].stack().unique()

print(f"Nombre de valeurs uniques pour les 3 colonnes agrégées : {nb_uniques_agreges}")
# %% [markdown]
# #### Filtrage réduction des types d'usages pour création features onehot par usages : les plus représentées intersectent les plus energivores <=20 types
# %%
# 1. Passage au format long pour une analyse unifiée
df_melted = df_building_conso_nettoye.melt(
    id_vars=['SiteEnergyUseWN(kBtu)'],
    value_vars=use_type_cols,
    var_name='Rank',
    value_name='Usage_Code'
)

# 2. Identification des 20 codes les plus fréquents (Volume)
top_20_freq = df_melted['Usage_Code'].value_counts().head(20).index

# 3. Identification des 20 codes les plus énergivores (Consommation totale)
top_20_energy = df_melted.groupby('Usage_Code')['SiteEnergyUseWN(kBtu)'].sum().nlargest(20).index

# 4. Recoupement (Intersection)
impact_codes = list(set(top_20_freq).intersection(set(top_20_energy)))
print(f"Nombre de catégories à impact : {len(impact_codes)}")
print(f"Catégories à fort impact  : {impact_codes}")
# %% [markdown]
# | Usage Type |
# | :--- |
# | Office |
# | Retail Store |
# | Laboratory |
# | Worship Facility |
# | Hotel |
# | Fitness Center/Health Club/Gym |
# | Self-Storage Facility |
# | Distribution Center |
# | Data Center |
# | Multifamily Housing |
# | Other |
# | Supermarket/Grocery Store |
# | Parking |
# | K-12 School |
# | Other - Recreation |
# | Medical Office |
# | Restaurant |
# | Non-Refrigerated Warehouse |
# | Other - Entertainment/Public Assembly |
# %% [markdown]
# #### Encodage "one hot" manuel des features types d'usages
# %%
# 1. Mise à jour des colonnes d'usage avec la catégorisation (Impact vs Regroupe)
for col in use_type_cols:
    df_building_conso_nettoye[col] = df_building_conso_nettoye[col].apply(
        lambda x: x if pd.isna(x) else (f"Type_{x}" if x in impact_codes else 'Type_Regroupe')
    )

# 2. Création des features One-Hot pondérées par le GFA
all_weighted_features = []
gfa_cols = [col for col in df_building_conso_nettoye.columns if 'GFA' in col]

# On associe chaque colonne d'usage à sa colonne GFA correspondante
for u_col, g_col in zip(use_type_cols, gfa_cols):
    # Création d'un pivot pour ce rang spécifique
    # On utilise l'index du DF original pour garantir l'alignement
    temp_df = df_building_conso_nettoye[[u_col, g_col]].copy()
    temp_df.columns = ['Category', 'GFA_Value']
    temp_df.index = df_building_conso_nettoye.index

    # Pivot : transforme les catégories en colonnes et injecte la valeur GFA
    pivot_rank = temp_df.pivot(columns='Category', values='GFA_Value')
    all_weighted_features.append(pivot_rank)

# 3. Fusion de tous les rangs et intégration au DataFrame principal
df_onehot_weighted = pd.concat(all_weighted_features, axis=1).fillna(0)
# On transpose (T), on groupe par l'index (les noms de colonnes), on somme, et on re-transpose (T)
df_onehot_weighted = df_onehot_weighted.T.groupby(level=0).sum().T

df_building_conso_nettoye = df_building_conso_nettoye.join(df_onehot_weighted)
print(f"Nouvelles colonnes ajoutées : {list(df_onehot_weighted.columns)}")

# %% [markdown]
# #### Suppression des colonnes largest type et valeurs pour garder les features
# %%
# On cherche toutes les colonnes qui contiennent l'un des noms de la liste use_type_cols
cols_to_drop = [col for col in df_building_conso_nettoye.columns if any(u in col for u in use_type_cols)]

# 2. Suppression du DataFrame original
df_building_conso_nettoye.drop(columns=cols_to_drop, inplace=True)

print(f"Colonnes supprimées (Redondantes) : {cols_to_drop}")
print(f"Nouvelle forme du DataFrame : {df_building_conso_nettoye.shape}")
display(df_building_conso_nettoye.head())
# %% [markdown]
# #### Suppression PrimaryPropertyType trop corrélée avec ci-dessus
# %%
df_building_conso_nettoye.drop('PrimaryPropertyType', axis=1, inplace=True)
# %%
display(df_building_conso_nettoye.shape)
# %% [markdown]
# #### Suppression données latitude longitude non exploitables / climat pour une feature et données Weather Normalized utilisées
# %%
display(df_building_conso_nettoye['Latitude'].describe())
display(df_building_conso_nettoye['Longitude'].describe())
# %%
df_building_conso_nettoye.drop(['Latitude','Longitude'], axis=1, inplace=True)
df_building_conso_nettoye.shape
# %% [markdown]
# #### Feature donnée géographique Neighborhood : encodage de 19 catégories OneHot pour garder une donnée de répartition géographique
# %%
display(df_building_conso_nettoye['Neighborhood'].unique())

# %%
# 1. Conversion en string pour traiter les IDs comme des catégories distinctes
neighborhood_series = df_building_conso_nettoye[['Neighborhood']].astype(str)

# 2. Initialisation et application de l'encodeur Scikit-Learn
encoder = OneHotEncoder(sparse_output=False, handle_unknown='ignore')
encoded_data = encoder.fit_transform(neighborhood_series)

# 3. Création du DataFrame encodé avec des noms de colonnes explicites
df_neighborhood_onehot = pd.DataFrame(
    encoded_data,
    columns=encoder.get_feature_names_out(['Neighborhood']),
    index=df_building_conso_nettoye.index
)

# 4. Fusion avec le DataFrame principal et suppression de la colonne originale
df_building_conso_nettoye = df_building_conso_nettoye.join(df_neighborhood_onehot).drop('Neighborhood', axis=1)

print(f"Nouvelles colonnes Neighborhood ajoutées : {list(df_neighborhood_onehot.columns)}")
display(df_building_conso_nettoye.head())

# %%
display(df_building_conso_nettoye.shape)
# %% [markdown]
# #### Création feature de tranches d'années méthode cut par tranches de 20 ans , arbitraire pas trouvé de données de changement de règles d'évaluation pour créer les regroupements
# %%
display(df_building_conso_nettoye['YearBuilt'].describe())

# %%
# 1. Calculer les bornes arrondies aux décennies pour avoir des intervalles propres
start = (df_building_conso_nettoye['YearBuilt'].min() // 20) * 20
end = (df_building_conso_nettoye['YearBuilt'].max() // 20 + 1) * 20

# Générer les bornes : [start, start+20, ..., end]
bin_edges = np.arange(start, end + 20, 20)

# 2. Création des tranches avec pd.cut
df_building_conso_nettoye['YearBuilt_decades'] = pd.cut(
    df_building_conso_nettoye['YearBuilt'],
    bins=bin_edges,
    include_lowest=True
)

# 3. Encodage One-Hot pour la modélisation
df_building_conso_nettoye = pd.get_dummies(
    df_building_conso_nettoye,
    columns=['YearBuilt_decades'],
    prefix='year_decade'
)

print(f"Bornes créées : {bin_edges}")
display(df_building_conso_nettoye.head(1))
# %%
df_building_conso_nettoye.drop('YearBuilt', axis=1, inplace=True)
df_building_conso_nettoye.shape
# %% [markdown]
# #### Test Exploitation donnée complianceStatus affichage des valeurs
# %%
display(df_building_conso_nettoye['ComplianceStatus'].unique())
display(df_building_conso_nettoye['Outlier'].unique())
display(len(df_building_conso_nettoye.loc[
    df_building_conso_nettoye['ComplianceStatus'] == 'Error - Correct Default Data',
    ['ComplianceStatus', 'Outlier']
]))
# %% [markdown]
# #### Création feature catégorie compliance_status composée de
# - compliant si données conso WN
# - compliant ancien si données conso non WN
# - non compliant avec Outlier ampleur de la non compliance
# 
# les lignes missing data seront sorties du jeu Train
# %%
# 1. Création de la feature (Logique définie précédemment)
def define_compliance_status(row):
    if row['ComplianceStatus'] == 'Error - Correct Default Data':
        return 'erreur'
    elif row['ComplianceStatus'] == 'Compliant'and row['SiteEnergyUseWN(kBtu)'] == 0:
        return 'Bien_ancien'
    elif row['ComplianceStatus'] == 'Compliant' and pd.isna(row['Outlier']):
        return 'Bien'
    elif row['ComplianceStatus'] == 'Non-Compliant'and row['Outlier'] == 'High outlier':
        return 'Mauvais_high'
    elif row['ComplianceStatus'] == 'Non-Compliant'and row['Outlier'] == 'Low outlier':
        return 'Mauvais_low'
    else:
        return 'autre'

df_building_conso_nettoye['Compliance_Status'] = df_building_conso_nettoye.apply(define_compliance_status, axis=1)
df_building_conso_nettoye.drop(['ComplianceStatus','Outlier'], axis=1, inplace=True)
df_building_conso_nettoye.shape

display(df_building_conso_nettoye.head())
# %% [markdown]
# #### Test proportion des valeurs colonne Compliance_Status
# %%
# 1. Calcul des effectifs par catégorie
counts = df_building_conso_nettoye['Compliance_Status'].value_counts()

# 2. Calcul des pourcentages (normalize=True donne la proportion entre 0 et 1)
percentages = df_building_conso_nettoye['Compliance_Status'].value_counts(normalize=True) * 100

# 3. Construction du DataFrame de distribution
distribution_df = pd.DataFrame({
    'Count': counts,
    'Percentage (%)': percentages
})

print("Répartition des catégories de Compliance Status :")
display(distribution_df)
# %% [markdown]
# #### Test des proportions de Compliance_status par tranches de 20 ans
# %%
# 1. Identification des colonnes One-Hot
status_cols = ['Compliance_Status']
decade_cols = [col for col in df_building_conso_nettoye.columns if col.startswith('year_decade_')]

# 2. Reconstruction d'un DataFrame agrégé pour le plotting
plot_data = []

for d_col in decade_cols:
    # On extrait les lignes appartenant à cette décennie (où la colonne est à 1)
    decade_subset = df_building_conso_nettoye[df_building_conso_nettoye[d_col] == 1]

    if not decade_subset.empty:
        # On calcule le nombre d'occurrences pour chaque statut dans cette décennie
        counts = decade_subset[status_cols].value_counts()
        
        for status_val, count in counts.items():
            plot_data.append({
                'Decade': d_col.replace('year_decade_', ''), 
                'Status': status_val,                      
                'Count': count                             # Maintenant un entier (int)
            })

df_plot = pd.DataFrame(plot_data)

# 3. Pivot pour préparer le format "Stacked Bar" (Index=Décennie, Colonnes=Statuts)
pivot_df = df_plot.pivot(index='Decade', columns='Status', values='Count').fillna(0)

# 4. Visualisation
ax = pivot_df.plot(kind='bar', stacked=True, figsize=(12, 7), colormap='viridis')

plt.title("Répartition des statuts de conformité par 20 ans", fontsize=15)
plt.xlabel("Décennie (Année de construction)", fontsize=12)
plt.ylabel("Nombre de bâtiments", fontsize=12)
plt.legend(title="Statut", bbox_to_anchor=(1.05, 1), loc='upper left')
plt.xticks(rotation=45)
plt.grid(axis='y', linestyle='--', alpha=0.6)

plt.tight_layout()
plt.show()
# %% [markdown]
# #### -> Suppression feature Compliant_Status
# %%
df_building_conso_nettoye.drop(columns=['Compliance_Status'], inplace=True)
# %%
df_building_conso_nettoye.shape
# %%
null_counts = df_building_conso_nettoye.isnull().sum()
null_percentages = df_building_conso_nettoye.isnull().mean() * 100

# 2. Création du tableau récapitulatif
df_null_audit = pd.DataFrame({
    'Nombre de Nuls': null_counts,
    '% de Nuls': null_percentages
}).sort_values(by='Nombre de Nuls', ascending=False)

# 3. Affichage uniquement des colonnes qui présentent des valeurs manquantes
print("Audit des valeurs manquantes (colonnes concernées uniquement) :")
display(df_null_audit[df_null_audit['Nombre de Nuls'] > 0])
df_rows_with_nulls = df_building_conso_nettoye[df_building_conso_nettoye.isnull().any(axis=1)]

# 2. Affichage des statistiques et des données pour inspection
print(f"Nombre total de lignes contenant au moins un nul : {len(df_rows_with_nulls)}")
print(f"Sur un total de {len(df_building_conso_nettoye)} lignes.")

display(df_rows_with_nulls)
# %% [markdown]
# #### Test corrélation des features
# %%
# 1. Sélection automatique des colonnes numériques uniquement
df_numeric = df_building_conso_nettoye.select_dtypes(include=['number'])

# 2. Calcul de la matrice de corrélation de Spearman
corr_matrix = df_numeric.corr(method='spearman')

# 3. Visualisation par Heatmap
plt.figure(figsize=(20, 16))
sns.heatmap(
    corr_matrix,
    annot=True,            # Garde les valeurs
    fmt=".1f",             # Réduit à 1 décimale pour gagner de la place
    cmap='coolwarm',
    linewidths=0.1,        # Réduit l'épaisseur des lignes pour libérer de l'espace
    vmin=-1, vmax=1,
    square=True,           # Force des cellules carrées pour un meilleur rendu visuel
    annot_kws={'size': 7}  # RÉDUIT LA TAILLE DE LA POLICE DES VALEURS (Crucial)
)

plt.title("Matrice de Corrélation de Spearman des variables numériques", fontsize=16)
plt.show()
# %%

# %% [markdown]
# ### Préparation des features pour la modélisation
# %% [markdown]
# 
# %% [markdown]
# A réaliser :
# * Si ce n'est pas déjà fait, supprimer toutes les colonnes peu pertinentes pour la modélisation.
# * Tracer la distribution de la cible pour vous familiariser avec l'ordre de grandeur. En cas d'outliers, mettez en place une démarche pour les supprimer.
# * Débarrassez-vous des features redondantes en utilisant une matrice de corrélation de Pearson. Pour cela, utiisez la méthode corr() de Pandas, couplé d'un graphique Heatmap de la librairie Seaborn 
# * Réalisez différents graphiques pour comprendre le lien entre vos features et la target (boxplots, scatterplots, pairplot si votre nombre de features numériques n'est pas très élevé).
# *  Séparez votre jeu de données en un Pandas DataFrame X (ensemble de feautures) et Pandas Series y (votre target).
# * Si vous avez des features catégorielles, il faut les encoder pour que votre modèle fonctionne. Les deux méthodes d'encodage à connaitre sont le OneHotEncoder et le LabelEncoder
# %% [markdown]
# ### Dataset pour target GHGEmissions
# %%
 # Suppressions trois lignes atypiques
ids_to_remove = [49967, 775, 198] # 49967 Campus 111 bat , 775 76 etages , 198 Hopital general

# Suppression des lignes où OSEBuildingID est présent dans la liste
df_building_conso_sans_atypique = df_building_conso_nettoye[~df_building_conso_nettoye['OSEBuildingID'].isin(ids_to_remove)]

 #1. Définition de la variable cible
target_col = 'TotalGHGEmissions'

# 2. Création de y (Pandas Series)
y_GHGE = df_building_conso_sans_atypique[target_col]

# 3. Création de X (Pandas DataFrame) en supprimant la cible ET la deuxième cible et 'SiteEnergyUseWN(kBtu)','OSEBuildingID'
# On utilise .drop avec l'argument columns pour cibler les étiquettes à retirer
X_GHGE = df_building_conso_sans_atypique.drop(columns=[target_col, 'SiteEnergyUseWN(kBtu)','OSEBuildingID'])

# 4. Vérification des types et des dimensions
print(f"Type de X: {type(X_GHGE)} | Shape: {X_GHGE.shape}")
print(f"Type de y: {type(y_GHGE)} | Shape: {y_GHGE.shape}")
# %% [markdown]
# #### Fonction test validation croisée avec retour moyenne et ecart type
# %%
def perform_cross_validation(
    X: pd.DataFrame,
    y: pd.Series,
    model,
    cross_val_type, # La variante de validation croisée que nous souhaitons utiliser
    scoring_metrics: tuple, # Metriques de notre choix
    return_estimator=False, # Si nous souhaitons stocker les modèles de chaque fold
    groups=None, # Nous verrons l’utilité de cet argument juste après
):
    scores = cross_validate(
        model,
        X.to_numpy(),
        y.to_numpy(),
        cv=cross_val_type,
        return_train_score=True,
        return_estimator=return_estimator,
        scoring=scoring_metrics,
        groups=groups,
    )
    return scores
# %% [markdown]
# #### Comparaison de différents modèles supervisés
# %% [markdown]
# A réaliser :
# * Pour chaque algorithme que vous allez tester, vous devez :
#     * Réaliser au préalable une séparation en jeu d'apprentissage et jeu de test via une validation croisée.
#     * Si les features quantitatives que vous souhaitez utiliser ont des ordres de grandeur très différents les uns des autres, et que vous utilisez un algorithme de regression qui est sensible à cette différence, alors il faut réaliser un scaling (normalisation) de la donnée au préalable.
#     * Entrainer le modèle sur le jeu de Train
#     * Prédire la cible sur la donnée de test (nous appelons cette étape, l'inférence).
#     * Calculer les métriques de performance R2, MAE et RMSE sur le jeu de train et de test.
#     * Interpréter les résultats pour juger de la fiabilité de l'algorithme.
# * Vous pouvez choisir par exemple de tester un modèle linéaire, un modèle à base d'arbres et un modèle de type SVM
# * Déterminer le modèle le plus performant parmi ceux testés.
# %% [markdown]
# #### Test validation croisée sur modèles de base
# %%
from sklearn.ensemble import GradientBoostingRegressor

# Définition des modèles et de leurs grilles respectives
models_config = {
    "DummyRegressor": (DummyRegressor(), {}),
    "Linear Regression": (LinearRegression(), {}),
    "Random Forest": (RandomForestRegressor(random_state=42), {'max_depth': [3]}),
    "SVR": (SVR(), {}),
    "Gradient Boosting Regression": (GradientBoostingRegressor(random_state=42),{})
}

comparison_results = []

for name, (model, params) in models_config.items():
    #Évaluation de la robustesse via cross_validate (sur le Train set)
    # 1. Création du pipeline (Scaler + Modèle)
    pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('regressor', model)
    ])

    cv_metrics = perform_cross_validation(X_GHGE,y_GHGE,pipeline,5,('r2','neg_mean_absolute_error','neg_root_mean_squared_error'))

    comparison_results.append({
        "Modèle": name,
        "CV R2 train(Mean)": cv_metrics['train_r2'].mean(),#proportion de variance expliquée par les variables independantes. indication de la qualité de l'entrainement
        "CV R2 train(StD)": cv_metrics['train_r2'].std(),
        "CV R2 test(Mean)": cv_metrics['test_r2'].mean(),
        "CV R2 test(StD)": cv_metrics['test_r2'].std(),
        "CV MAE train(Mean)": -cv_metrics['train_neg_mean_absolute_error'].mean(),#robuste aux outliers Median absolute error (ypred -y)
        "CV MAE train(StD)": cv_metrics['train_neg_mean_absolute_error'].std(),
        "CV MAE test(Mean)": -cv_metrics['test_neg_mean_absolute_error'].mean(),
        "CV MAE test(StD)": cv_metrics['test_neg_mean_absolute_error'].std(),
        "CV RMSE train(Mean)": -cv_metrics['train_neg_root_mean_squared_error'].mean(),# racine de la moyenne des ecarts quadratiques, dans l'unité de départ
        "CV RMSE train(StD)": cv_metrics['train_neg_root_mean_squared_error'].std(),
        "CV RMSE test(Mean)": -cv_metrics['test_neg_root_mean_squared_error'].mean(),
        "CV RMSE test(StD)": cv_metrics['test_neg_root_mean_squared_error'].std(),
    })

# 4. Affichage du tableau comparatif final

display(pd.DataFrame(comparison_results).sort_values(by="CV R2 test(Mean)", ascending=False))
# %% [markdown]
# il y a présence d'overfit sur tous les modèles
# %% [markdown]
# ### Optimisation et interprétation du modèle
# %% [markdown]
# A réaliser :
# * Reprennez le meilleur algorithme que vous avez sécurisé via l'étape précédente, et réalisez une GridSearch de petite taille sur au moins 3 hyperparamètres.
# * Si le meilleur modèle fait partie de la famille des modèles à arbres (RandomForest, GradientBoosting) alors utilisez la fonctionnalité feature importance pour identifier les features les plus impactantes sur la performance du modèle. Sinon, utilisez la méthode Permutation Importance de sklearn.
# %% [markdown]
# #### Test optimisation de l'hyperparamètre max Depth sur Random forest Regressor
# %%
# 1. Séparation Train/Test (via train_test_split)
X_train, X_test, y_train, y_test = train_test_split(X_GHGE, y_GHGE, test_size=0.2, random_state=42)


# 2. Définition du modèle
models_config = {
    "DummyRegressor": (DummyRegressor(), {}),
    "Random Forest": (RandomForestRegressor(random_state=42), {'regressor__max_depth': np.arange(2, 30, 2)})
}

comparison_results = []

for name, (model, params) in models_config.items():
    # A. Optimisation via GridSearchCV si des paramètres sont fournis
    pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('regressor', model)
    ])

    if params:
        grid = GridSearchCV(pipeline, params, cv=5, scoring='r2')
        grid.fit(X_train, y_train)
        best_model = grid.best_estimator_
    else:
        best_model = pipeline.fit(X_train, y_train)

    # B. Évaluation de la robustesse via cross_validate (sur le Train set)
    cv_metrics = cross_validate(best_model, X_train, y_train, cv=5,
                                scoring=['r2', 'neg_mean_absolute_error', 'neg_root_mean_squared_error'])

    # C. Inférence finale sur le Test set (pour la comparaison réelle)
    y_pred = best_model.predict(X_test)

    comparison_results.append({
        "Modèle": name,
        "CV R2 (Mean)": cv_metrics['test_r2'].mean(),
        "CV R2 (Std)": cv_metrics['test_r2'].std(),
        "Test R2": r2_score(y_test, y_pred),
        "Test MAE": mean_absolute_error(y_test, y_pred),
        "Test RMSE": root_mean_squared_error(y_test, y_pred)
    })

display(pd.DataFrame(comparison_results).sort_values(by="Test R2", ascending=False))

# %%
print (grid.best_estimator_)
# %% [markdown]
# #### Apprentissage d'ensemble : Représentation des différences R2 test - R2 train suivant le nb d'arbres
# %%
# 1. Séparation Train/Test (via train_test_split)
X_train, X_test, y_train, y_test = train_test_split(X_GHGE, y_GHGE, test_size=0.2, random_state=42)

# 1. Configuration des paramètres
n_estimators_range = np.arange(1, 100, 5)  # Plage de 1 à 100 arbres
train_r2_list = []
test_r2_list = []

# 2. Boucle d'entraînement et d'évaluation
for n in n_estimators_range:
    rf = RandomForestRegressor(
        n_estimators=n,
        max_depth=None,
        max_features=None,
        random_state=42
    )
    rf.fit(X_train, y_train)

    # Calcul R2 Train
    y_train_pred = rf.predict(X_train)
    train_r2_list.append(r2_score(y_train, y_train_pred))

    # Calcul R2 Test
    y_test_pred = rf.predict(X_test)
    test_r2_list.append(r2_score(y_test, y_test_pred))

# Conversion en arrays pour les calculs mathématiques
train_r2 = np.array(train_r2_list)
test_r2 = np.array(test_r2_list)
diff_r2 = test_r2 - train_r2

# 3. Visualisation
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 12))

# Graphique 1 : R2 Train vs Test
ax1.plot(n_estimators_range, train_r2, label='Train $R^2$', marker='o', linestyle='--')
ax1.plot(n_estimators_range, test_r2, label='Test $R^2$', marker='s', linestyle='-')
ax1.set_title('Évolution du $R^2$ (Train vs Test) en fonction de n_estimators', fontsize=14)
ax1.set_xlabel('n_estimators')
ax1.set_ylabel('$R^2$ Score')
ax1.legend()
ax1.grid(True, alpha=0.3)

# Graphique 2 : Écart Test - Train
ax2.plot(n_estimators_range, diff_r2, color='red', marker='x', label='Test $R^2$ - Train $R^2$')
ax2.axhline(0, color='black', linewidth=1) # Ligne de référence à 0
ax2.set_title('Écart de performance (Généralisation)', fontsize=14)
ax2.set_xlabel('n_estimators')
ax2.set_ylabel('Différence $R^2$')
ax2.legend()
ax2.grid(True, alpha=0.3)

plt.tight_layout()
plt.show()
# %% [markdown]
# #### Apprentissage d'ensemble : Optimisation GridsearchCV du nombre d'arbres et du max_features
# %%
# 1. Séparation Train/Test (via train_test_split)
X_train, X_test, y_train, y_test = train_test_split(X_GHGE, y_GHGE, test_size=0.2, random_state=42)

# 2. Définition du modèle
models_config = {
    "DummyRegressor": (DummyRegressor(), {}),
    "Random Forest": (RandomForestRegressor(random_state=42),
                      {'max_depth': [28], 'max_features': np.arange(0.25, 1, 0.25),
                       'n_estimators': np.arange(50, 100, 10)})
}

comparison_results = []

for name, (model, params) in models_config.items():
    # A. Optimisation via GridSearchCV si des paramètres sont fournis
    if params:
        grid = GridSearchCV(model, params, cv=5, scoring='r2')
        grid.fit(X_train, y_train)
        best_model = grid.best_estimator_
    else:
        best_model = model.fit(X_train, y_train)

    # B. Évaluation de la robustesse via cross_validate (sur le Train set)
    cv_metrics = cross_validate(best_model, X_train, y_train, cv=5,
                                scoring=['r2', 'neg_mean_absolute_error', 'neg_root_mean_squared_error'])

    # C. Inférence finale sur le Test set (pour la comparaison réelle)
    y_pred = best_model.predict(X_test)

    comparison_results.append({
        "Modèle": name,
        "CV R2 (Mean)": cv_metrics['test_r2'].mean(),
        "CV R2 (Std)": cv_metrics['test_r2'].std(),
        "Test R2": r2_score(y_test, y_pred),
        "Test MAE": mean_absolute_error(y_test, y_pred),
        "Test RMSE": root_mean_squared_error(y_test, y_pred)
    })

display(pd.DataFrame(comparison_results).sort_values(by="Test R2", ascending=False))

# %%
print(grid.best_estimator_)
# %% [markdown]
# ### Test des paramètres du modèle optimisé et indicateurs MAE RMSE en valeurs réelles (t eqCO2)
# %%
X_train, X_test, y_train, y_test = train_test_split(X_GHGE, y_GHGE, test_size=0.2, random_state=42)

# 2. Définition du modèle
random_forest= RandomForestRegressor(
    random_state=42,
    max_depth= 28,
    max_features=0.5,
    n_estimators=90
)

random_forest.fit(X_train, y_train)
y_pred = random_forest.predict(X_test)

y_true_orig = np.round(np.expm1(y_test),0)
y_pred_orig = np.round(np.expm1(y_pred),0)

results= [{
    "Test R2": r2_score(y_test, y_pred),
    "Test MAE": mean_absolute_error(y_test, y_pred),
    "Test MAE unités (t eqCO2)": mean_absolute_error(y_true_orig, y_pred_orig),
    "Test RMSE": root_mean_squared_error(y_test, y_pred),
    "Test RMSE unités (t eqCO2)": root_mean_squared_error(y_true_orig, y_pred_orig),
}]

display(pd.DataFrame(results).sort_values(by="Test R2", ascending=False))
# %%
def plot_regression_performance(y_true, y_pred, title="Performance de la Régression"):
    """
    y_true et y_pred doivent être dans les unités originales (après inversion)
    """
    # 1. Calcul du RMSE
    mae = mean_absolute_error(y_true, y_pred)

    plt.figure(figsize=(8, 6))

    # 2. Nuage de points (Test Cloud)
    sns.scatterplot(x=y_true, y=y_pred, alpha=0.6, label='Données de test')

    # 3. Droite d'identité (Ligne parfaite y = x)
    # C'est la référence pour évaluer l'erreur
    lims = [np.min([y_true.min(), y_pred.min()]), np.max([y_true.max(), y_pred.max()])]
    plt.plot(lims, lims, color='red', linestyle='--', label='Idéal (y = x)')

    # 4. Mise en forme
    plt.xscale('log')
    plt.yscale('log')
    plt.xlabel('Valeurs Réelles (Log Scale)')
    plt.ylabel('Valeurs Prédites (Log Scale)')
    plt.title(f"{title}\nMAE = {mae:.0f}")
    plt.legend()
    plt.grid(True, linestyle=':', alpha=0.7)

    plt.show()


# Utilisation :
plot_regression_performance(y_true_orig, y_pred_orig)

# %% [markdown]
# #### Feature importance GHGE
# %%
# 1. Extraction des importances et des noms de colonnes
# On utilise 'best_model' qui contient le meilleur estimateur issu de la GridSearchCV
importances = random_forest.feature_importances_
feature_names = X_train.columns

# 2. Création d'un DataFrame pour l'organisation et le tri
feat_importances = pd.DataFrame({
    'Feature': feature_names,
    'Importance': importances
}).sort_values(by='Importance', ascending=False)

# 3. Visualisation graphique (Top 15 des features les plus impactantes)
plt.figure(figsize=(12, 8))
sns.barplot(
    x='Importance',
    y='Feature',
    data=feat_importances.head(15),
    hue='Feature',
    palette='viridis',
    legend=False
)

plt.title('Top 15 des variables les plus impactantes (Feature Importance)', fontsize=15)
plt.xlabel('Score d\'importance relative', fontsize=12)
plt.ylabel('Features', fontsize=12)
plt.grid(axis='x', linestyle='--', alpha=0.6)
plt.tight_layout()
plt.show()

# %% [markdown]
# #### Liste des features représentant 80% des importances
# %%
# 1. Calcul de l'importance cumulée sur le DataFrame existant
feat_importances['Cumulative'] = feat_importances['Importance'].cumsum()

# 2. Trouver la position (index entier) où le seuil de 80% est atteint
# On utilise np.where pour trouver les positions, puis [0][0] pour le premier match
idx_80 = np.where(feat_importances['Cumulative'] >= 0.8)[0][0]

# 3. Extraire la liste des noms de features jusqu'à cet index (inclus)
# On utilise .iloc pour un slicing basé sur la position (0 à idx_80)
features_80 = feat_importances.iloc[:idx_80 + 1]['Feature'].tolist()

print(f"Features représentant ~80% de l'importance ({len(features_80)}) :")
print(features_80)
# %% [markdown]
# ####Test sur hopital OSEBID 198 et tour 76 etages OSEBID 775
# %%
# 1. Liste des identifiants à tester
ids_to_test = [49784, 775, 198]

# 2. Extraction des lignes depuis le dataframe original (avant suppression)
df_atypique = df_building_conso_nettoye[df_building_conso_nettoye['OSEBuildingID'].isin(ids_to_test)]
target_col='TotalGHGEmissions'

X_atypique=df_atypique.drop(columns=[target_col,'SiteEnergyUseWN(kBtu)','OSEBuildingID'])

# 4. Inférence (Prédiction)
predictions = random_forest.predict(X_atypique)

# 5. Création d'un tableau de comparaison pour analyse
resultats_test = pd.DataFrame({
    'OSEBuildingID': df_atypique['OSEBuildingID'].values,
    'Valeur_Réelle_GHGE': np.expm1(df_atypique[target_col].values),
    'Prédiction_GHGE': np.expm1(predictions)
})

print(resultats_test)
# %% [markdown]
# ### Dataset pour target SiteEnergyUseWN
# %%
 #1. Définition de la variable cible
target_col = 'SiteEnergyUseWN(kBtu)'

# 2. Création de y (Pandas Series)
y_EnergyWN = df_building_conso_sans_atypique[target_col]

# 3. Création de X (Pandas DataFrame) en supprimant la cible ET la deuxième cible et 'SiteEnergyUseWN(kBtu)','OSEBuildingID'
# On utilise .drop avec l'argument columns pour cibler les étiquettes à retirer
X_EnergyWN = df_building_conso_sans_atypique.drop(columns=[target_col, 'TotalGHGEmissions', 'OSEBuildingID'])

# 4. Vérification des types et des dimensions
print(f"Type de X: {type(X_EnergyWN)} | Shape: {X_EnergyWN.shape}")
print(f"Type de y: {type(y_EnergyWN)} | Shape: {y_EnergyWN.shape}")
# %% [markdown]
# #### Comparaison de différents modèles supervisés
# %%
from sklearn.ensemble import GradientBoostingRegressor

# Définition des modèles et de leurs grilles respectives
models_config = {
    "DummyRegressor": (DummyRegressor(), {}),
    "Linear Regression": (LinearRegression(), {}),
    "Random Forest": (RandomForestRegressor(random_state=42), {'max_depth': [3]}),
    "SVR": (SVR(), {}),
    "Gradient Boosting Regression": (GradientBoostingRegressor(random_state=42),{'regressor__max_depth': [3],
                                                                                 'regressor__learning_rate': [0.1]})
}

comparison_results = []

for name, (model, params) in models_config.items():
    #Évaluation de la robustesse via cross_validate (sur le Train set)
    # 1. Création du pipeline (Scaler + Modèle)
    pipeline = Pipeline([
        ('scaler_energyWN', StandardScaler()),
        ('regressor', model)
    ])

    cv_metrics = perform_cross_validation(X_EnergyWN,y_EnergyWN,pipeline,5,('r2','neg_mean_absolute_error','neg_root_mean_squared_error'))

    comparison_results.append({
        "Modèle": name,
        "CV R2 train(Mean)": cv_metrics['train_r2'].mean(),#proportion de variance expliquée par les variables independantes. indication de la qualité de l'entrainement
        "CV R2 train(StD)": cv_metrics['train_r2'].std(),
        "CV R2 test(Mean)": cv_metrics['test_r2'].mean(),
        "CV R2 test(StD)": cv_metrics['test_r2'].std(),
        "CV MAE train(Mean)": -cv_metrics['train_neg_mean_absolute_error'].mean(),#robuste aux outliers Median absolute error (ypred -y)
        "CV MAE train(StD)": cv_metrics['train_neg_mean_absolute_error'].std(),
        "CV MAE test(Mean)": -cv_metrics['test_neg_mean_absolute_error'].mean(),
        "CV MAE test(StD)": cv_metrics['test_neg_mean_absolute_error'].std(),
        "CV RMSE train(Mean)": -cv_metrics['train_neg_root_mean_squared_error'].mean(),# racine de la moyenne des ecarts quadratiques, dans l'unité de départ
        "CV RMSE train(StD)": cv_metrics['train_neg_root_mean_squared_error'].std(),
        "CV RMSE test(Mean)": -cv_metrics['test_neg_root_mean_squared_error'].mean(),
        "CV RMSE test(StD)": cv_metrics['test_neg_root_mean_squared_error'].std()
    })

# 4. Affichage du tableau comparatif final

display(pd.DataFrame(comparison_results).sort_values(by="CV R2 test(Mean)", ascending=False))
# %% [markdown]
# #### Optimisation nombre d'arbres n_estimators
# %%
# 1. Séparation Train/Test (via train_test_split)
X_train, X_test, y_train, y_test = train_test_split(X_EnergyWN, y_EnergyWN, test_size=0.2, random_state=42)

# 2. Définition du modèle
models_config = {
    "DummyRegressor": (DummyRegressor(), {}),
    "Gradient Boosting Regression": (GradientBoostingRegressor(random_state=42),{
                                                                                 'regressor__learning_rate': [0.1],
                                                                                 'regressor__max_depth': [3],
                                                                                 'regressor__n_estimators': np.arange(10, 200, 20)
                                                              })
}

comparison_results =[]

for name, (model, params) in models_config.items():
    # A. Optimisation via GridSearchCV si des paramètres sont fournis
    pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('regressor', model)
    ])

    if params:
        grid = GridSearchCV(pipeline, params, cv=5, scoring='r2')
        grid.fit(X_train, y_train)
        best_model = grid.best_estimator_
    else:
        best_model = pipeline.fit(X_train, y_train)

    # B. Évaluation de la robustesse via cross_validate (sur le Train set)
    cv_metrics = perform_cross_validation(X_EnergyWN, y_EnergyWN, best_model, 5,
                                      ('r2', 'neg_mean_absolute_error', 'neg_root_mean_squared_error')
                                      )

    # C. Inférence finale sur le Test set (pour la comparaison réelle)
    y_pred = best_model.predict(X_test)

    comparison_results.append({
        "Modèle": name,
        "CV R2 train(Mean)": cv_metrics['train_r2'].mean(),
        #proportion de variance expliquée par les variables independantes. indication de la qualité de l'entrainement
        "CV R2 train(StD)": cv_metrics['train_r2'].std(),
        "CV R2 test(Mean)": cv_metrics['test_r2'].mean(),
        "CV R2 test(StD)": cv_metrics['test_r2'].std(),
        "CV MAE train(Mean)": -cv_metrics['train_neg_mean_absolute_error'].mean(),
        #robuste aux outliers Median absolute error (ypred -y)
        "CV MAE train(StD)": cv_metrics['train_neg_mean_absolute_error'].std(),
        "CV MAE test(Mean)": -cv_metrics['test_neg_mean_absolute_error'].mean(),
        "CV MAE test(StD)": cv_metrics['test_neg_mean_absolute_error'].std(),
        "CV RMSE train(Mean)": -cv_metrics['train_neg_root_mean_squared_error'].mean(),
        # racine de la moyenne des ecarts quadratiques, dans l'unité de départ
        "CV RMSE train(StD)": cv_metrics['train_neg_root_mean_squared_error'].std(),
        "CV RMSE test(Mean)": -cv_metrics['test_neg_root_mean_squared_error'].mean(),
        "CV RMSE test(StD)": cv_metrics['test_neg_root_mean_squared_error'].std()
    })

display(pd.DataFrame(comparison_results).sort_values(by="CV R2 test(Mean)", ascending=False))

# %%
print(grid.best_estimator_)
# %% [markdown]
# #### Optimisation learning rate
# %%
# 1. Séparation Train/Test (via train_test_split)
X_train, X_test, y_train, y_test = train_test_split(X_EnergyWN,y_EnergyWN, test_size=0.2, random_state=42)

# 2. Définition du modèle
models_config = {
    "DummyRegressor": (DummyRegressor(), {}),
    "Gradient Boosting Regression": (GradientBoostingRegressor(random_state=42),{'regressor__max_depth': [3],
                                                                                 'regressor__n_estimators': [190],
                                                                                 'regressor__learning_rate': np.arange(0.1,0.8, 0.1)
                                                                                 })
}

comparison_results = []
for name, (model, params) in models_config.items():
    # A. Optimisation via GridSearchCV si des paramètres sont fournis
    pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('regressor', model)
    ])

    if params:
        grid = GridSearchCV(pipeline, params, cv=5, scoring='r2')
        grid.fit(X_train, y_train)
        best_model = grid.best_estimator_
    else:
        best_model = pipeline.fit(X_train, y_train)

    # B. Évaluation de la robustesse via cross_validate (sur le Train set)
    cv_metrics = perform_cross_validation(X_EnergyWN,y_EnergyWN,best_model,5,
                                         ('r2','neg_mean_absolute_error','neg_root_mean_squared_error')
                                         )

    # C. Inférence finale sur le Test set (pour la comparaison réelle)
    y_pred = best_model.predict(X_test)

    comparison_results.append({
        "Modèle": name,
        "CV R2 train(Mean)": cv_metrics['train_r2'].mean(),#proportion de variance expliquée par les variables independantes. indication de la qualité de l'entrainement
        "CV R2 train(StD)": cv_metrics['train_r2'].std(),
        "CV R2 test(Mean)": cv_metrics['test_r2'].mean(),
        "CV R2 test(StD)": cv_metrics['test_r2'].std(),
        "CV MAE train(Mean)": -cv_metrics['train_neg_mean_absolute_error'].mean(),#robuste aux outliers Median absolute error (ypred -y)
        "CV MAE train(StD)": cv_metrics['train_neg_mean_absolute_error'].std(),
        "CV MAE test(Mean)": -cv_metrics['test_neg_mean_absolute_error'].mean(),
        "CV MAE test(StD)": cv_metrics['test_neg_mean_absolute_error'].std(),
        "CV RMSE train(Mean)": -cv_metrics['train_neg_root_mean_squared_error'].mean(),# racine de la moyenne des ecarts quadratiques, dans l'unité de départ
        "CV RMSE train(StD)": cv_metrics['train_neg_root_mean_squared_error'].std(),
        "CV RMSE test(Mean)": -cv_metrics['test_neg_root_mean_squared_error'].mean(),
        "CV RMSE test(StD)": cv_metrics['test_neg_root_mean_squared_error'].std()
    })

display(pd.DataFrame(comparison_results).sort_values(by="CV R2 test(Mean)", ascending=False))

# %%
print(grid.best_estimator_)
# %% [markdown]
# #### Test sur unités réelles
# %%
X_train, X_test, y_train, y_test = train_test_split(X_EnergyWN,y_EnergyWN, test_size=0.2, random_state=42)

# 2. Définition du modèle
GradientBoosting_Energy = GradientBoostingRegressor(
    random_state=42,
    max_depth=3,
    learning_rate=0.2,
    n_estimators=190
)

GradientBoosting_Energy.fit(X_train, y_train)
y_pred = GradientBoosting_Energy.predict(X_test)

y_true_orig = np.expm1(y_test)
y_pred_orig = np.expm1(y_pred)

results = [{
    "Test R2": r2_score(y_test, y_pred),
    "Test MAE": mean_absolute_error(y_test, y_pred),
    "Test MAE unités réelles": mean_absolute_error(y_true_orig, y_pred_orig),
    "Test RMSE": root_mean_squared_error(y_test, y_pred),
    "Test RMSE unités réelles": root_mean_squared_error(y_true_orig, y_pred_orig),
}]

display(pd.DataFrame(results).sort_values(by="Test R2", ascending=False))
# %%
def plot_regression_performance(y_true, y_pred, title="Performance de la Régression"):
    """
    y_true et y_pred doivent être dans les unités originales (après inversion)
    """
    # 1. Calcul du MAE
    mae = mean_absolute_error(y_true, y_pred)

    plt.figure(figsize=(8, 6))

    # 2. Nuage de points (Test Cloud)
    sns.scatterplot(x=y_true, y=y_pred, alpha=0.6, label='Données de test')

    # 3. Droite d'identité (Ligne parfaite y = x)
    # C'est la référence pour évaluer l'erreur
    lims = [np.min([y_true.min(), y_pred.min()]), np.max([y_true.max(), y_pred.max()])]
    plt.plot(lims, lims, color='red', linestyle='--', label='Idéal (y = x)')

    # 4. Mise en forme
    plt.xscale('log')
    plt.yscale('log')
    plt.xlabel('Valeurs Réelles (Log Scale)')
    plt.ylabel('Valeurs Prédites (Log Scale)')
    plt.title(f"{title}\nMAE = {mae:.2f}")
    plt.legend()
    plt.grid(True, linestyle=':', alpha=0.7)

    plt.show()

# Utilisation :
plot_regression_performance(y_true_orig, y_pred_orig)

# %%
def plot_performance_gap_percent(y_true, y_pred, title="Distribution de l'Écart de Performance (%)"):
    """
    Affiche la distribution des erreurs relatives (en %).
    """
    # 1. Calcul de l'écart en % pour chaque point : |(Réel - Prédit) / Réel| * 100
    # On ajoute une petite constante (epsilon) pour éviter la division par zéro si nécessaire
    percentage_errors = np.abs((y_true - y_pred) / y_true) * 100

    # 2. Calcul du MAPE (Mean Absolute Percentage Error)
    mape = np.mean(percentage_errors)

    plt.figure(figsize=(10, 6))

    # 3. Histogramme de la distribution des écarts
    sns.histplot(percentage_errors, kde=True, color='salmon', bins=50)

    # 4. Ajout de la moyenne (MAPE)
    plt.axvline(mape, color='darkred', linestyle='--', label=f'MAPE (Moyenne) = {mape:.2f}%')

    # 5. Mise en forme
    plt.title(title, fontsize=15)
    plt.xlabel('Écart de performance (%)', fontsize=12)
    plt.ylabel('Nombre de bâtiments', fontsize=12)
    plt.legend()
    plt.grid(True, linestyle=':', alpha=0.6)

    plt.show()

# Utilisation :
plot_performance_gap_percent(y_true_orig, y_pred_orig)

# %% [markdown]
# #### Feature importance
# %%
# 1. Extraction des importances et des noms de colonnes
# On utilise 'best_model' qui contient le meilleur estimateur issu de la GridSearchCV
importances = GradientBoosting_Energy.feature_importances_
feature_names = X_train.columns

# 2. Création d'un DataFrame pour l'organisation et le tri
feat_importances = pd.DataFrame({
    'Feature': feature_names,
    'Importance': importances
}).sort_values(by='Importance', ascending=False)

# 3. Visualisation graphique (Top 15 des features les plus impactantes)
plt.figure(figsize=(12, 8))
sns.barplot(
    x='Importance',
    y='Feature',
    data=feat_importances.head(15),
    hue='Feature',
    palette='viridis',
    legend=False
)

plt.title('Top 15 des variables les plus impactantes (Feature Importance)', fontsize=15)
plt.xlabel('Score d\'importance relative', fontsize=12)
plt.ylabel('Features', fontsize=12)
plt.grid(axis='x', linestyle='--', alpha=0.6)
plt.tight_layout()
plt.show()
# %%
# 1. Calcul de l'importance cumulée sur le DataFrame existant
feat_importances['Cumulative'] = feat_importances['Importance'].cumsum()

# 2. Trouver la position (index entier) où le seuil de 80% est atteint
# On utilise np.where pour trouver les positions, puis [0][0] pour le premier match
idx_80 = np.where(feat_importances['Cumulative'] >= 0.8)[0][0]

# 3. Extraire la liste des noms de features jusqu'à cet index (inclus)
# On utilise .iloc pour un slicing basé sur la position (0 à idx_80)
features_80 = feat_importances.iloc[:idx_80 + 1]['Feature'].tolist()

print(f"Features représentant ~80% de l'importance ({len(features_80)}) :")
print(features_80)