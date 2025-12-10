"""
Application principale FastAPI pour SynapsBranch.

Ce module configure l'application FastAPI avec:
- Configuration CORS
- Inclusion de tous les routeurs
- Endpoints de santé

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
import logging

from settings import settings
from database import client
from routers import (
    workspaces_router,
    conversations_router,
    messages_router,
    auth_router,
    chat_router,
    files_router,
    canvas_router,
)

# Configuration du logging
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Création de l'application FastAPI
app = FastAPI(
    title="SynapsBranch API",
    description="API pour l'assistant IA avec gestion de branches de conversation",
    version="2.0.0"
)


# =============================================================================
# CONFIGURATION CORS
# =============================================================================

# Déterminer si on autorise toutes les origines
_cors_allow_all = settings.CORS_ORIGINS == "*"
logger.info(f"CORS Configuration: origins={settings.cors_origins_list}, allow_all={_cors_allow_all}")

# Ajouter le middleware CORS AVANT d'inclure les routeurs
# Cela garantit que les requêtes OPTIONS preflight sont gérées
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=not _cors_allow_all,  # Credentials seulement avec origines spécifiques
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["*"],
)


# =============================================================================
# INCLUSION DES ROUTEURS
# =============================================================================

# Tous les routeurs sont montés sous le préfixe /api
app.include_router(workspaces_router, prefix="/api")
app.include_router(conversations_router, prefix="/api")
app.include_router(messages_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(files_router, prefix="/api")
app.include_router(canvas_router, prefix="/api")


# =============================================================================
# ENDPOINTS DE BASE
# =============================================================================

@app.get("/api/")
async def root():
    """Point d'entrée de l'API."""
    return {"message": "SynapsBranch API"}


@app.get("/api/health")
async def health():
    """Vérification de l'état de santé de l'API."""
    return {"status": "healthy"}


# =============================================================================
# ÉVÉNEMENTS DU CYCLE DE VIE
# =============================================================================

@app.on_event("shutdown")
async def shutdown_db_client():
    """Fermer proprement la connexion MongoDB à l'arrêt."""
    client.close()
    logger.info("Connexion MongoDB fermée")
