"""
Routeur pour l'authentification et la gestion des utilisateurs.

Ce module contient les endpoints pour:
- Inscription et connexion par email/mot de passe
- OAuth (Google, GitHub)
- Validation des codes d'invitation

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from datetime import datetime, timezone, timedelta
from typing import Optional
import uuid
import secrets
import httpx

from passlib.context import CryptContext
from jose import jwt, JWTError

from database import db
from settings import settings
from models import User, UserCreate, UserLogin, Token, InviteCodeValidate

# Création du routeur
router = APIRouter(prefix="/auth", tags=["Authentification"])

# Configuration du hachage de mots de passe
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Configuration de la sécurité HTTP Bearer
security = HTTPBearer(auto_error=False)

# Stockage temporaire des états OAuth (en production, utiliser Redis)
oauth_states = {}


# =============================================================================
# FONCTIONS UTILITAIRES
# =============================================================================

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Vérifier si un mot de passe correspond au hash stocké."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Générer un hash sécurisé pour un mot de passe."""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Créer un token JWT.
    
    Args:
        data: Données à encoder dans le token
        expires_delta: Durée de validité du token
        
    Returns:
        Token JWT encodé
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, 
        settings.JWT_SECRET_KEY, 
        algorithm=settings.JWT_ALGORITHM
    )
    return encoded_jwt


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> User:
    """
    Dépendance FastAPI pour récupérer l'utilisateur courant.
    
    Valide le token JWT et retourne l'utilisateur correspondant.
    
    Raises:
        HTTPException: Si le token est invalide ou l'utilisateur n'existe pas
    """
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Identifiants invalides",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = credentials.credentials
    try:
        payload = jwt.decode(
            token, 
            settings.JWT_SECRET_KEY, 
            algorithms=[settings.JWT_ALGORITHM]
        )
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=401, detail="Identifiants invalides")
    except JWTError:
        raise HTTPException(status_code=401, detail="Identifiants invalides")
    
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if user is None:
        raise HTTPException(status_code=401, detail="Utilisateur non trouvé")
    
    return User(**user)


# =============================================================================
# ENDPOINTS AUTHENTIFICATION EMAIL/MOT DE PASSE
# =============================================================================

@router.post("/register", response_model=User, status_code=201)
async def register(user_input: UserCreate):
    """
    Inscrire un nouvel utilisateur.
    
    Args:
        user_input: Email, mot de passe et nom (optionnel)
        
    Returns:
        L'utilisateur créé
        
    Raises:
        HTTPException: Si l'email est déjà utilisé
    """
    # Vérifier si l'utilisateur existe déjà
    existing_user = await db.users.find_one({"email": user_input.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email déjà enregistré")
    
    now = datetime.now(timezone.utc).isoformat()
    hashed_password = get_password_hash(user_input.password)
    
    user_doc = {
        "id": str(uuid.uuid4()),
        "email": user_input.email,
        "name": user_input.name or user_input.email.split('@')[0],
        "hashed_password": hashed_password,
        "provider": "email",
        "provider_id": None,
        "avatar": None,
        "access_granted": False,  # Nécessite un code d'invitation
        "created_at": now,
        "updated_at": now
    }
    
    await db.users.insert_one(user_doc)
    return User(**user_doc)


@router.post("/login", response_model=Token)
async def login(user_input: UserLogin):
    """
    Connecter un utilisateur.
    
    Args:
        user_input: Email et mot de passe
        
    Returns:
        Token JWT d'accès
        
    Raises:
        HTTPException: Si les identifiants sont incorrects
    """
    user = await db.users.find_one({"email": user_input.email})
    
    if not user or not user.get("hashed_password"):
        raise HTTPException(
            status_code=401,
            detail="Email ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not verify_password(user_input.password, user["hashed_password"]):
        raise HTTPException(
            status_code=401,
            detail="Email ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["email"]}, 
        expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=User)
async def read_users_me(current_user: User = Depends(get_current_user)):
    """
    Récupérer les informations de l'utilisateur connecté.
    
    Returns:
        Profil de l'utilisateur courant
    """
    return current_user


# =============================================================================
# ENDPOINTS OAUTH GOOGLE
# =============================================================================

@router.get("/google")
async def google_auth():
    """
    Initier le flux OAuth Google.
    
    Returns:
        URL de redirection vers Google
        
    Raises:
        HTTPException: Si OAuth Google n'est pas configuré
    """
    if not settings.google_oauth_enabled:
        raise HTTPException(status_code=500, detail="OAuth Google non configuré")
    
    # Générer un état unique pour sécuriser le flux
    state = secrets.token_urlsafe(32)
    oauth_states[state] = {"provider": "google", "created_at": datetime.now(timezone.utc)}
    
    redirect_uri = f"{settings.FRONTEND_URL}/auth/callback"
    google_auth_url = (
        f"https://accounts.google.com/o/oauth2/v2/auth?"
        f"client_id={settings.GOOGLE_CLIENT_ID}&"
        f"redirect_uri={redirect_uri}&"
        f"response_type=code&"
        f"scope=openid%20email%20profile&"
        f"state={state}"
    )
    return {"auth_url": google_auth_url}


@router.get("/google/callback")
async def google_callback(code: str, state: str):
    """
    Callback OAuth Google.
    
    Échange le code contre un token et crée/met à jour l'utilisateur.
    
    Args:
        code: Code d'autorisation de Google
        state: État pour validation CSRF
        
    Returns:
        Token JWT et informations utilisateur
    """
    # Valider l'état
    if state not in oauth_states or oauth_states[state]["provider"] != "google":
        raise HTTPException(status_code=400, detail="État OAuth invalide")
    
    del oauth_states[state]
    
    # Échanger le code contre des tokens
    redirect_uri = f"{settings.FRONTEND_URL}/auth/callback"
    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code"
            }
        )
        
        if token_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Échec d'échange du code")
        
        tokens = token_response.json()
        
        # Récupérer les infos utilisateur
        user_response = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {tokens['access_token']}"}
        )
        
        if user_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Échec de récupération du profil")
        
        google_user = user_response.json()
    
    # Créer ou mettre à jour l'utilisateur
    email = google_user["email"]
    existing_user = await db.users.find_one({"email": email})
    now = datetime.now(timezone.utc).isoformat()
    
    if existing_user:
        await db.users.update_one(
            {"email": email},
            {"$set": {
                "provider": "google",
                "provider_id": google_user["id"],
                "avatar": google_user.get("picture"),
                "name": google_user.get("name", existing_user.get("name")),
                "updated_at": now
            }}
        )
        user = await db.users.find_one({"email": email}, {"_id": 0})
    else:
        user = {
            "id": str(uuid.uuid4()),
            "email": email,
            "name": google_user.get("name", email.split('@')[0]),
            "hashed_password": None,
            "provider": "google",
            "provider_id": google_user["id"],
            "avatar": google_user.get("picture"),
            "access_granted": False,
            "created_at": now,
            "updated_at": now
        }
        await db.users.insert_one(user)
    
    # Générer le JWT
    access_token_expires = timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": email}, 
        expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer", "user": User(**user)}


# =============================================================================
# ENDPOINTS OAUTH GITHUB
# =============================================================================

@router.get("/github")
async def github_auth():
    """
    Initier le flux OAuth GitHub.
    
    Returns:
        URL de redirection vers GitHub
    """
    if not settings.github_oauth_enabled:
        raise HTTPException(status_code=500, detail="OAuth GitHub non configuré")
    
    state = secrets.token_urlsafe(32)
    oauth_states[state] = {"provider": "github", "created_at": datetime.now(timezone.utc)}
    
    redirect_uri = f"{settings.FRONTEND_URL}/auth/callback"
    github_auth_url = (
        f"https://github.com/login/oauth/authorize?"
        f"client_id={settings.GITHUB_CLIENT_ID}&"
        f"redirect_uri={redirect_uri}&"
        f"scope=user:email&"
        f"state={state}"
    )
    return {"auth_url": github_auth_url}


@router.get("/github/callback")
async def github_callback(code: str, state: str):
    """
    Callback OAuth GitHub.
    
    Args:
        code: Code d'autorisation de GitHub
        state: État pour validation CSRF
        
    Returns:
        Token JWT et informations utilisateur
    """
    if state not in oauth_states or oauth_states[state]["provider"] != "github":
        raise HTTPException(status_code=400, detail="État OAuth invalide")
    
    del oauth_states[state]
    
    async with httpx.AsyncClient() as client:
        # Échanger le code
        token_response = await client.post(
            "https://github.com/login/oauth/access_token",
            data={
                "code": code,
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
            },
            headers={"Accept": "application/json"}
        )
        
        if token_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Échec d'échange du code")
        
        tokens = token_response.json()
        access_token = tokens.get("access_token")
        
        if not access_token:
            raise HTTPException(status_code=400, detail="Pas de token reçu")
        
        # Récupérer les infos utilisateur
        user_response = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        
        if user_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Échec de récupération du profil")
        
        github_user = user_response.json()
        
        # Récupérer l'email (peut nécessiter un appel séparé)
        email = github_user.get("email")
        if not email:
            emails_response = await client.get(
                "https://api.github.com/user/emails",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            if emails_response.status_code == 200:
                emails = emails_response.json()
                primary_email = next((e for e in emails if e.get("primary")), None)
                email = primary_email["email"] if primary_email else emails[0]["email"]
    
    if not email:
        raise HTTPException(status_code=400, detail="Impossible de récupérer l'email")
    
    # Créer ou mettre à jour l'utilisateur
    existing_user = await db.users.find_one({"email": email})
    now = datetime.now(timezone.utc).isoformat()
    
    if existing_user:
        await db.users.update_one(
            {"email": email},
            {"$set": {
                "provider": "github",
                "provider_id": str(github_user["id"]),
                "avatar": github_user.get("avatar_url"),
                "name": github_user.get("name") or github_user.get("login") or existing_user.get("name"),
                "updated_at": now
            }}
        )
        user = await db.users.find_one({"email": email}, {"_id": 0})
    else:
        user = {
            "id": str(uuid.uuid4()),
            "email": email,
            "name": github_user.get("name") or github_user.get("login") or email.split('@')[0],
            "hashed_password": None,
            "provider": "github",
            "provider_id": str(github_user["id"]),
            "avatar": github_user.get("avatar_url"),
            "access_granted": False,
            "created_at": now,
            "updated_at": now
        }
        await db.users.insert_one(user)
    
    # Générer le JWT
    access_token_expires = timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    jwt_token = create_access_token(
        data={"sub": email}, 
        expires_delta=access_token_expires
    )
    
    return {"access_token": jwt_token, "token_type": "bearer", "user": User(**user)}


# =============================================================================
# ENDPOINTS CODE D'INVITATION
# =============================================================================

@router.post("/validate-invite")
async def validate_invite_code(
    input: InviteCodeValidate, 
    current_user: User = Depends(get_current_user)
):
    """
    Valider et utiliser un code d'invitation.
    
    Le code accorde l'accès complet à l'application.
    
    Args:
        input: Code d'invitation à valider
        current_user: Utilisateur connecté
        
    Returns:
        Message de succès
        
    Raises:
        HTTPException: Si le code est invalide ou déjà utilisé
    """
    # Vérifier si l'utilisateur a déjà accès
    user = await db.users.find_one({"email": current_user.email}, {"_id": 0})
    if user and user.get("access_granted"):
        return {"success": True, "message": "Accès déjà accordé"}
    
    # Chercher le code d'invitation
    invite_code = await db.invite_codes.find_one(
        {"code": input.code.upper()}, {"_id": 0}
    )
    
    if not invite_code:
        raise HTTPException(status_code=400, detail="Code d'invitation invalide")
    
    if invite_code.get("is_used"):
        raise HTTPException(status_code=400, detail="Ce code a déjà été utilisé")
    
    # Marquer le code comme utilisé et accorder l'accès
    now = datetime.now(timezone.utc).isoformat()
    
    await db.invite_codes.update_one(
        {"code": input.code.upper()},
        {"$set": {"is_used": True, "used_by": current_user.id, "used_at": now}}
    )
    
    await db.users.update_one(
        {"email": current_user.email},
        {"$set": {"access_granted": True, "updated_at": now}}
    )
    
    return {"success": True, "message": "Accès accordé avec succès"}
