# Authentification & Rôles

## Principe

L'API utilise **JWT (JSON Web Token)** via `python-jose` avec l'algorithme **HS256**.
Les mots de passe sont hachés avec **bcrypt** (via `passlib`).

| Paramètre | Valeur | Emplacement |
|---|---|---|
| `SECRET_KEY` | Variable d'env (à définir en prod) | `auth.py` |
| `ALGORITHM` | `HS256` | `auth.py` |
| Expire du token | **60 min** (défaut) | `ACCESS_TOKEN_EXPIRE_MINUTES` |

---

## Endpoints d'authentification

| Méthode | Route | Rôle requis | Description |
|---|---|---|---|
| `POST` | `/token` | — | Renvoie un JWT (OAuth2 password flow) |
| `POST` | `/register` | — | Auto-inscription (rôle `user`, `password_reset_required=true`) |
| `POST` | `/change-password` | `user` (light) | Changement de mot de passe (débloque l'API) |
| `POST` | `/admin/create-user` | `admin` | Créer un utilisateur (rôle configurable) |
| `POST` | `/admin/reset-password` | `admin` | Réinitialiser le mot de passe d'un utilisateur |

---

## Rôles et hiérarchie

admin (3) ──┐ │ Peut tout faire developer (2) ─┤ + train_all, upload-csv, metrics, errors │ user (1) ──┘ + predict uniquement


Implémenté via `role_required(UserRole.X)` : une dépendance FastAPI qui compare le niveau du rôle courant au niveau requis.

| Rôle | Endpoints accessibles |
|---|---|
| **user** | `/token`, `/register`, `/change-password`, `/predict`, `GET /` |
| **developer** | Tout ci-dessus + `/train_all`, `/upload-csv/`, `GET /metrics/{target}`, `GET /errors/` |
| **admin** | Tout ci-dessus + `/admin/create-user`, `/admin/reset-password` |

---

## Flux d'authentification

┌──────────┐ POST /token ┌──────────┐ │ CLIENT │ ───────────────────▶ │ API │ │ │ ◀─── {access_token} │ /token │ └──────────┘ └────┬─────┘ │ Bearer <token> │ ┌──────────┐ Authorization: ┌────────▼─────┐ │ CLIENT │ ───────────────▶ │ get_current │ │ │ ◀─── 200 / 401 │ _user() │ └──────────┘ └──────────────┘


### Comportement `password_reset_required`

- Si `true` : toutes les routes **sauf** `/change-password` renvoient **`423 Locked`** avec le header `X-Required-Action: change-password`.
- L'endpoint `/change-password` utilise la dépendance **légère** `get_current_user_allow_reset` qui **ne bloque pas**.
- Après changement, le flag passe à `false` et l'utilisateur retrouve l'accès complet.

---

## Exemples de requêtes

### Obtenir un token

```bash
curl -X POST http://127.0.0.1:8080/token \
  -d "username=admin&password=MonPassSecret123!"
# → {"access_token":"eyJhbGci…","token_type":"bearer"}
Utiliser le token
curl -X POST http://127.0.0.1:8080/predict \
  -H "Authorization: Bearer eyJhbGci…" \
  -H "Content-Type: application/json" \
  -d '{"buildings":[{…}]}'
Admin crée un développeur
curl -X POST "http://127.0.0.1:8080/admin/create-user?role=developer" \
  -H "Authorization: Bearer <token_admin>" \
  -H "Content-Type: application/json" \
  -d '{"username":"dev1","password":"PassDev123!"}'
Admin réinitialise un mot de passe
curl -X POST "http://127.0.0.1:8080/admin/reset-password?target_username=dev1" \
  -H "Authorization: Bearer <token_admin>" \
  -H "Content-Type: application/json" \
  -d '{"new_password":"NouveauPass456!"}'
Sécurité en production
À faire	Pourquoi
Définir SECRET_KEY via variable d'env / secret manager	Empêche le contrefaçon de tokens
Passer en HTTPS (reverse proxy : nginx, Caddy, Cloudflare)	Chiffrement du token en transit
Raccourcir ACCESS_TOKEN_EXPIRE_MINUTES	Limite la fenêtre d'exploitation d'un token volé
Activer is_active = false pour désactiver un user	Bloque immédiatement l'accès
Ne pas exposer /register en production	Évite la création de comptes non contrôlés
