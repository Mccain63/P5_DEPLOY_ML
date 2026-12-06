import os
from sqlalchemy import text
from passlib.context import CryptContext
from Load_CSV_to_SQL.src.database import engine
from dotenv import load_dotenv  # Nécessite : pip install python-dotenv

# Charger les variables depuis un fichier .env
load_dotenv()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def create_test_user(username, password):
    if not password:
        print(f"❌ Erreur : Le mot de passe pour '{username}' n'est pas défini dans les variables d'environnement.")
        return

    hashed_password = pwd_context.hash(password)

    try:
        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO users (username, hashed_password, is_active, role, password_reset_required )
                    VALUES (:username, :password, :is_active, :role, :password_reset_required)
                    ON CONFLICT (username) DO NOTHING;
                """),
                {"username": username,
                 "password": hashed_password,
                 "is_active": True,
                 "role": "admin",
                 "password_reset_required": False
                 }
            )
        print(f"✅ Utilisateur '{username}' créé avec succès !")
    except Exception as e:
        print(f"❌ Erreur : {e}")


if __name__ == "__main__":
    # On récupère les valeurs depuis l'environnement
    # Si la variable n'existe pas, on utilise None
    admin_user = os.getenv("SEED_ADMIN_USERNAME", "admin")
    admin_pass = os.getenv("SEED_ADMIN_PASSWORD")

    create_test_user(admin_user, admin_pass)
