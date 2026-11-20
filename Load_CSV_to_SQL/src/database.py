import os
from sqlalchemy import create_engine
from dotenv import load_dotenv

load_dotenv()

# Priorité absolue à la variable d'environnement injectée par GitHub Actions
# Si elle n'existe pas (en local), on cherche les variables séparées
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    user = os.getenv("PG_USER", "default_user")
    password = os.getenv("PG_PASSWORD", "default_password")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "P5_DEPLOY_ML")
    DATABASE_URL = f"postgresql://{user}:{password}@{host}:{port}/{name}"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)