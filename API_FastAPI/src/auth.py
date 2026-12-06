from datetime import datetime, timedelta
from typing import Annotated
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import text
from sqlalchemy.orm import Session
from enum import Enum
from pydantic import BaseModel
from datetime import datetime, timedelta, timezone


# Import de l'engine depuis votre module de base de données
from Load_CSV_to_SQL.src.database import engine

# --- CONFIGURATION ---
# En production, utilisez une variable d'environnement pour la SECRET_KEY
SECRET_KEY = "votre_cle_secrete_ultra_securisee_a_changer"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

# Configuration du hachage des mots de passe
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
# Définition du schéma OAuth2 (le client enverra le token via le header 'Authorization: Bearer <token>')
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

class Token(BaseModel):
    access_token: str
    token_type: str

class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"
    DEVELOPER = "developer"

class User(BaseModel):
    id: int
    username: str
    is_active: bool
    role: UserRole
    password_reset_required: bool

class UserCreate(BaseModel):
    username: str
    password: str

class PasswordResetRequest(BaseModel):
    new_password: str


# --- FONCTIONS DE BASE DE DONNÉES ---
def get_db():
    db = Session(engine)
    try:
        yield db
    finally:
        db.close()

def get_user_by_username(db: Session, username: str):
    result = db.execute(
        text("SELECT id, username, hashed_password, is_active, role, password_reset_required FROM users WHERE username = :username"),
        {"username": username}
    ).fetchone()
    if result:
        return {
            "id": result[0],
            "username": result[1],
            "hashed_password": result[2],
            "is_active": result[3],
            "role": result[4],
            "password_reset_required": result[5],
        }
    return None

ROLE_HIERARCHY = {
    UserRole.ADMIN:     3,
    UserRole.DEVELOPER: 2,
    UserRole.USER:      1,
}

def role_required(required_role: UserRole):
    """
    Dépendance qui vérifie si l'utilisateur a le rôle spécifié.
    """
    def role_checker(current_user: User = Depends(get_current_user)):
        user_level    = ROLE_HIERARCHY.get(current_user.role, 0)
        required_level = ROLE_HIERARCHY[required_role]
        if user_level < required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Accès refusé. Rôle requis : {required_role.value}",
            )
        return current_user
    return role_checker

# --- LOGIQUE DE TOKEN ---
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

# --- DÉPENDANCE DE SÉCURITÉ ---
def get_current_user(token: Annotated[str, oauth2_scheme], db: Session = Depends(get_db)):
    """
    Dépendance à injecter dans les routes FastAPI pour vérifier le token.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user_data = get_user_by_username(db, username)
    if user_data is None or not user_data["is_active"]:
        raise credentials_exception

    user = User(                                    # ← instance (minuscule)
        id=user_data["id"],
        username=user_data["username"],
        is_active=user_data["is_active"],
        role=user_data["role"],
        password_reset_required=user_data["password_reset_required"],
    )

    # Bloquer tout sauf /change-password si reset requis
    if user.password_reset_required:
        from fastapi import Request
        # on vérifie le path courant via request (voir étape 2)
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Mot de passe à réinitialiser. Appelez d'abord POST /change-password",
            headers={"X-Required-Action": "change-password"},
        )

    return user

# auth.py — une version "légère" qui ne bloque pas le reset
def get_current_user_allow_reset(token: Annotated[str, oauth2_scheme], db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user_data = get_user_by_username(db, username)
    if user_data is None or not user_data["is_active"]:
        raise credentials_exception

    return User(
        id=user_data["id"],
        username=user_data["username"],
        is_active=user_data["is_active"],
        role=user_data["role"],
        password_reset_required=user_data["password_reset_required"],
    )

