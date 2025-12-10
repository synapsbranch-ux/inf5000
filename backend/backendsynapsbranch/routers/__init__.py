"""
Package des routeurs de l'API SynapsBranch.

Ce package contient tous les routeurs FastAPI organisés par domaine.

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from .workspaces import router as workspaces_router
from .conversations import router as conversations_router
from .messages import router as messages_router
from .auth import router as auth_router
from .chat import router as chat_router
from .files import router as files_router
from .canvas import router as canvas_router

__all__ = [
    "workspaces_router",
    "conversations_router",
    "messages_router",
    "auth_router",
    "chat_router",
    "files_router",
    "canvas_router",
]
