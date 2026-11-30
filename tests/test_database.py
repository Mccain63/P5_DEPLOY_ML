import sys
import os
import pytest
from unittest.mock import patch, MagicMock
from sqlalchemy.engine import Engine

# 1. AJOUT DU CHEMIN
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

def test_database_connection_logic():
    """
    On vérifie que create_engine est appelé avec une URL de type postgresql,
    peu importe laquelle, pour valider que le module utilise bien l'environnement.
    """
    module_path = "Load_CSV_to_SQL.src.database"

    # Nettoyage du cache pour forcer le rechargement
    if module_path in sys.modules:
        del sys.modules[module_path]

    with patch("sqlalchemy.create_engine") as mock_create:
        from Load_CSV_to_SQL.src.database import get_db_engine
        
        # Configuration du mock AVANT l'appel à la fonction
        fake_engine = MagicMock(spec=Engine)
        mock_create.return_value = fake_engine
        
        engine = get_db_engine()

        # VÉRIFICATION FLEXIBLE :
        # On ne vérifie pas l'URL exacte (qui change selon l'ordinateur),
        # on vérifie que create_engine a été appelé AU MOINS une fois
        # avec une URL qui commence par 'postgresql://'
        assert mock_create.called
        args, kwargs = mock_create.call_args
        url_used = args[0]

        assert url_used.startswith("postgresql://"), f"L'URL utilisée '{url_used}' n'est pas du un postgresql"
        assert engine == fake_engine

def test_engine_is_valid_object():
    """Vérifie que get_db_engine retourne un objet valide."""
    with patch("sqlalchemy.create_engine") as mock_create:
        from Load_CSV_to_SQL.src.database import get_db_engine
        mock_create.return_value = MagicMock(spec=Engine)
        engine = get_db_engine()
        assert engine is not None
