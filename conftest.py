"""
conftest.py — chargé automatiquement par pytest AVANT tout import de test.
Il met les dossiers src/ de chaque module sur le sys.path.
"""
import os
import sys

_ROOT = os.path.dirname(__file__)

# Chaque module src/ doit être trouvable directement (import plat)
for _sub in ("API_FastAPI/src", "Modeling_Train_Predict/src", "Load_CSV_to_SQL/src"):
    _p = os.path.join(_ROOT, _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

# La racine du projet elle-même (pour les imports package-style
# comme "from Load_CSV_to_SQL.src.xxx import ...")
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
