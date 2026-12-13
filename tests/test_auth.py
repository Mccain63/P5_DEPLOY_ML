"""Tests pour le module auth.py : token, password, user."""
import os
import sys
from datetime import timedelta
from unittest.mock import MagicMock, patch

import pytest

# Ajout du path pour les imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from API_FastAPI.src.auth import (
    create_access_token,
    verify_password,
    get_current_user,
    get_current_user_allow_reset,
    get_user_by_username,
    role_required,
    pwd_context,
    User,
    UserRole,
)


class TestVerifyPassword:
    """Tests pour verify_password()."""

    def test_verify_password_correct(self):
        """Un mot de passe correct doit être vérifié."""
        password = "my_secure_password_123"
        hashed = pwd_context.hash(password)

        result = verify_password(password, hashed)

        assert result is True

    def test_verify_password_incorrect(self):
        """Un mot de passe incorrect doit échouer."""
        hashed = pwd_context.hash("correct_password")

        result = verify_password("wrong_password", hashed)

        assert result is False

    def test_verify_password_empty_string(self):
        """Un mot de passe vide doit échouer."""
        hashed = pwd_context.hash("some_password")

        result = verify_password("", hashed)

        assert result is False


class TestCreateAccessToken:
    """Tests pour create_access_token()."""

    def test_create_access_token_returns_string(self):
        """Le token doit être une chaîne."""
        data = {"sub": "test_user"}

        token = create_access_token(data)

        assert isinstance(token, str)
        assert len(token) > 0

    def test_create_access_token_with_expires_delta(self):
        """Le token doit accepter un délai d'expiration personnalisé."""
        data = {"sub": "test_user"}
        expires = timedelta(minutes=30)

        token = create_access_token(data, expires_delta=expires)

        assert isinstance(token, str)

    def test_create_access_token_contains_sub(self):
        """Le token doit contenir le claim 'sub'."""
        from jose import jwt

        data = {"sub": "test_user"}
        token = create_access_token(data)

        # Décoder le token pour vérifier le contenu
        from API_FastAPI.src.auth import SECRET_KEY
        decoded = jwt.decode(token, SECRET_KEY, options={"verify_signature": False})

        assert "sub" in decoded
        assert decoded["sub"] == "test_user"

    def test_create_access_token_contains_exp(self):
        """Le token doit contenir une expiration."""
        from jose import jwt

        data = {"sub": "test_user"}
        token = create_access_token(data)

        from API_FastAPI.src.auth import SECRET_KEY
        decoded = jwt.decode(token, SECRET_KEY, options={"verify_signature": False})

        assert "exp" in decoded


class TestGetUserByUsername:
    """Tests pour get_user_by_username()."""

    def test_get_user_by_username_found(self):
        """Un utilisateur existant doit être retourné."""
        mock_db = MagicMock()
        mock_db.execute.return_value.fetchone.return_value = (
            1,  # id
            "test_user",  # username
            "hashed_password",  # hashed_password
            True,  # is_active
            "admin",  # role
            False,  # password_reset_required
        )

        result = get_user_by_username(mock_db, "test_user")

        assert result is not None
        assert result["id"] == 1
        assert result["username"] == "test_user"
        assert result["is_active"] is True
        assert result["role"] == "admin"

    def test_get_user_by_username_not_found(self):
        """Un utilisateur inexistant doit retourner None."""
        mock_db = MagicMock()
        mock_db.execute.return_value.fetchone.return_value = None

        result = get_user_by_username(mock_db, "nonexistent_user")

        assert result is None


class TestGetCurrentUser:
    """Tests pour get_current_user()."""

    def test_get_current_user_valid_token(self):
        """Un token valide doit retourner un utilisateur."""
        mock_db = MagicMock()
        mock_db.execute.return_value.fetchone.return_value = (
            1, "test_user", "hashed", True, "user", False
        )

        # Créer un token valide
        token = create_access_token({"sub": "test_user"})

        # Mock oauth2_scheme pour retourner notre token
        with patch("API_FastAPI.src.auth.oauth2_scheme") as mock_oauth:
            mock_oauth.return_value = token

            result = get_current_user(token=token, db=mock_db)

            assert result is not None
            assert result.username == "test_user"
            assert result.id == 1

    def test_get_current_user_invalid_token(self):
        """Un token invalide doit lever une exception."""
        from fastapi import HTTPException

        mock_db = MagicMock()

        with pytest.raises(HTTPException) as exc_info:
            get_current_user(token="invalid_token", db=mock_db)

        assert exc_info.value.status_code == 401

    def test_get_current_user_inactive_user(self):
        """Un utilisateur inactif doit être rejeté."""
        from fastapi import HTTPException

        mock_db = MagicMock()
        mock_db.execute.return_value.fetchone.return_value = (
            1, "test_user", "hashed", False, "user", False  # is_active = False
        )

        token = create_access_token({"sub": "test_user"})

        with pytest.raises(HTTPException) as exc_info:
            get_current_user(token=token, db=mock_db)

        assert exc_info.value.status_code == 401

    def test_get_current_user_password_reset_required(self):
        """Un utilisateur avec reset requis doit être bloqué (423)."""
        from fastapi import HTTPException

        mock_db = MagicMock()
        mock_db.execute.return_value.fetchone.return_value = (
            1, "test_user", "hashed", True, "user", True  # password_reset_required = True
        )

        token = create_access_token({"sub": "test_user"})

        with pytest.raises(HTTPException) as exc_info:
            get_current_user(token=token, db=mock_db)

        assert exc_info.value.status_code == 423


class TestGetCurrentUserAllowReset:
    """Tests pour get_current_user_allow_reset()."""

    def test_get_current_user_allow_reset_with_reset_required(self):
        """Même avec reset requis, cette version ne bloque pas."""
        mock_db = MagicMock()
        mock_db.execute.return_value.fetchone.return_value = (
            1, "test_user", "hashed", True, "user", True  # password_reset_required = True
        )

        token = create_access_token({"sub": "test_user"})

        result = get_current_user_allow_reset(token=token, db=mock_db)

        assert result is not None
        assert result.username == "test_user"
        # Ne lève pas d'exception même si password_reset_required = True


class TestRoleRequired:
    """Tests pour role_required()."""

    def test_role_required_admin(self):
        """Un admin doit passer le check."""
        mock_user = User(
            id=1,
            username="admin",
            is_active=True,
            role=UserRole.ADMIN,
            password_reset_required=False,
        )

        # role_required retourne une fonction
        role_checker = role_required(UserRole.ADMIN)

        # On simule l'appel de la dépendance
        result = role_checker(current_user=mock_user)

        assert result == mock_user

    def test_role_required_user_insufficient(self):
        """Un user simple ne doit pas passer le check admin."""
        from fastapi import HTTPException

        mock_user = User(
            id=2,
            username="user",
            is_active=True,
            role=UserRole.USER,
            password_reset_required=False,
        )

        role_checker = role_required(UserRole.ADMIN)

        with pytest.raises(HTTPException) as exc_info:
            role_checker(current_user=mock_user)

        assert exc_info.value.status_code == 403

    def test_role_required_developer(self):
        """Un developer doit passer le check developer."""
        mock_user = User(
            id=3,
            username="dev",
            is_active=True,
            role=UserRole.DEVELOPER,
            password_reset_required=False,
        )

        role_checker = role_required(UserRole.DEVELOPER)

        result = role_checker(current_user=mock_user)

        assert result == mock_user
