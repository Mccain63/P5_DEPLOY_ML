import os
import json
from sqlalchemy import create_engine
from dotenv import load_dotenv
from urllib.parse import quote_plus

# Charger les variables du fichier .env
load_dotenv()

def get_db_engine():
    # 1. Récupérer la valeur de la variable d'environnement
    db_value = os.getenv("DATABASE_URL")

    if not db_value:
        raise EnvironmentError(
            "❌ La variable d'environnement 'DATABASE_URL' est manquante. "
            "Assurez-vous que le secret est bien configuré dans Codespaces ou dans votre .env."
        )

    # 2. Détection du format : URL directe ou JSON ?
    if db_value.startswith("postgresql://") or db_value.startswith("postgres://"):
        # CAS A : C'est une URL directe (ex: postgresql://user:pass@localhost:5432/db)
        print("✅ Format détecté : URL de connexion directe.")
        connection_url = db_value
    else:
        # CAS B : On tente de parser un JSON
        try:
            print("🔍 Format détecté : Tentative de lecture JSON...")
            config = json.loads(db_value)

            # Extraction avec les clés que vous avez choisies
            user = config.get("PG_USER")
            password = config.get("PG_PASSWORD")
            host = config.get("DB_HOST")
            port = config.get("DB_PORT")
            dbname = config.get("DB_NAME")

            if not user or not password:
                raise ValueError("Le JSON doit contenir 'PG_USER' et 'PG_PASSWORD'.")

            # On utilise quote_plus pour sécuriser le mot de passe (caractères spéciaux)
            connection_url = f"postgresql://{user}:{quote_plus(password)}@{host}:{port}/{dbname}"
            print(f"Connexion à la base de données '{dbname}' sur '{host}'...")

        except json.JSONDecodeError:
            raise ValueError(
                f"Format inconnu. La variable 'DATABASE_URL' doit être soit une URL "
                f"commençant par 'postgresql://', soit un JSON valide. "
                f"Valeur reçue : {db_value[:30]}..."
            )
        except Exception as e:
            raise Exception(f"Erreur lors du parsing du JSON : {e}")

    # 3. Création de l'engine et test de connexion
    try:
        new_engine = create_engine(connection_url, pool_pre_ping=True)
        # Test de connexion immédiat
        with new_engine.connect() as conn:
            pass
        return new_engine

    except Exception as e:
        raise Exception(f"Erreur lors de la création de l'engine : {e}")

# --- INITIALISATION GLOBALE ---
engine = get_db_engine()

#Utilisation
if __name__ == "__main__":
    # Ce bloc ne s'exécute que si vous lancez ce fichier directement
    try:
        # On teste l'engine créé globalement
        print("Test de l'instance globale...")
        with engine.connect() as conn:
            print("✅ Connexion réussie !")
    except Exception as e:
        print(f"❌ Échec : {e}")
