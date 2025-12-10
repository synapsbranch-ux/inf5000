"""
Modèles Pydantic pour l'API SynapsBranch.

Ce module contient toutes les définitions de modèles de données
utilisés pour la validation des requêtes et réponses de l'API.

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Dict, Any


# =============================================================================
# MODÈLES WORKSPACE
# =============================================================================

class WorkspaceCreate(BaseModel):
    """Modèle pour la création d'un workspace."""
    name: str
    description: Optional[str] = ""
    color: Optional[str] = "#6366f1"
    icon: Optional[str] = "folder"
    system_prompt: Optional[str] = "You are a helpful AI assistant."


class WorkspaceUpdate(BaseModel):
    """Modèle pour la mise à jour d'un workspace."""
    name: Optional[str] = None
    description: Optional[str] = None
    color: Optional[str] = None
    icon: Optional[str] = None
    system_prompt: Optional[str] = None


class Workspace(BaseModel):
    """Modèle de réponse pour un workspace."""
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    description: str
    color: str
    icon: str
    system_prompt: str
    created_at: str
    updated_at: str


# =============================================================================
# MODÈLES CONVERSATION
# =============================================================================

class ConversationCreate(BaseModel):
    """Modèle pour la création d'une conversation."""
    workspace_id: Optional[str] = None
    title: Optional[str] = "New Chat"


class Conversation(BaseModel):
    """Modèle de réponse pour une conversation."""
    model_config = ConfigDict(extra="ignore")
    id: str
    workspace_id: Optional[str]
    title: str
    created_at: str
    updated_at: str


# =============================================================================
# MODÈLES MESSAGE
# =============================================================================

class MessageCreate(BaseModel):
    """Modèle pour la création d'un message."""
    conversation_id: str
    parent_id: Optional[str] = None
    content: str
    role: str = "user"
    branch_name: str = "main"
    model_used: Optional[str] = "gpt-4o-mini"


class Message(BaseModel):
    """Modèle de réponse pour un message."""
    model_config = ConfigDict(extra="ignore")
    id: str
    conversation_id: str
    parent_id: Optional[str]
    content: str
    role: str
    branch_name: str
    model_used: Optional[str]
    created_at: str


class ForkRequest(BaseModel):
    """Modèle pour créer une branche à partir d'un message."""
    new_branch_name: str
    new_content: str


class BranchInfo(BaseModel):
    """Information sur une branche de conversation."""
    name: str
    message_count: int
    head_message_id: Optional[str]


# =============================================================================
# MODÈLES CHAT
# =============================================================================

class ChatRequest(BaseModel):
    """Modèle pour une requête de chat avec l'IA."""
    conversation_id: str
    parent_id: Optional[str] = None
    content: str
    branch_name: str = "main"
    model: str = "gpt-4o-mini"
    system_prompt: Optional[str] = None
    canvas_context: Optional[Dict[str, Any]] = None  # {content, language, isOpen}


# =============================================================================
# MODÈLES AUTHENTIFICATION
# =============================================================================

class UserCreate(BaseModel):
    """Modèle pour l'inscription d'un utilisateur."""
    email: EmailStr
    password: str = Field(..., min_length=8)
    name: Optional[str] = None


class UserLogin(BaseModel):
    """Modèle pour la connexion d'un utilisateur."""
    email: EmailStr
    password: str


class User(BaseModel):
    """Modèle de réponse pour un utilisateur."""
    model_config = ConfigDict(extra="ignore")
    id: str
    email: EmailStr
    name: Optional[str]
    avatar: Optional[str] = None
    provider: str = "email"
    access_granted: bool = False
    created_at: str


class Token(BaseModel):
    """Modèle pour le token JWT."""
    access_token: str
    token_type: str


class InviteCodeValidate(BaseModel):
    """Modèle pour valider un code d'invitation."""
    code: str


class InviteCode(BaseModel):
    """Modèle pour un code d'invitation."""
    model_config = ConfigDict(extra="ignore")
    code: str
    is_used: bool = False
    used_by: Optional[str] = None
    created_at: str


# =============================================================================
# MODÈLES FICHIERS
# =============================================================================

class FileDoc(BaseModel):
    """Modèle pour un fichier uploadé."""
    model_config = ConfigDict(extra="ignore")
    id: str
    workspace_id: str
    filename: str
    file_type: str
    content: str
    created_at: str


# =============================================================================
# MODÈLES ARTIFACTS
# =============================================================================

class Artifact(BaseModel):
    """Modèle pour un artifact généré (code, diagramme, etc.)."""
    model_config = ConfigDict(extra="ignore")
    id: str
    conversation_id: Optional[str]
    message_id: Optional[str]
    type: str  # code, mermaid, svg, csv, json
    content: str
    created_at: str


# =============================================================================
# MODÈLES CANVAS
# =============================================================================

class CanvasCreate(BaseModel):
    """Modèle pour la création d'un canvas."""
    content: str
    language: str = "html"
    workspace_id: Optional[str] = None
    conversation_id: Optional[str] = None


class CanvasVersionCreate(BaseModel):
    """Modèle pour ajouter une version au canvas."""
    content: str
    language: Optional[str] = None


class CanvasDoc(BaseModel):
    """Modèle de réponse pour un canvas."""
    model_config = ConfigDict(extra="ignore")
    id: str
    content: str
    language: str
    workspace_id: Optional[str]
    conversation_id: Optional[str]
    versions: List[Dict[str, Any]]
    created_at: str
    updated_at: str
