"""
Routeur pour la gestion des workspaces.

Ce module contient les endpoints CRUD pour les workspaces.
Un workspace est un espace de travail qui regroupe des conversations.

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from fastapi import APIRouter, HTTPException
from typing import List
from datetime import datetime, timezone
import uuid

from database import db
from models import Workspace, WorkspaceCreate, WorkspaceUpdate

# Création du routeur avec préfixe et tag pour la documentation
router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.post("/", response_model=Workspace, status_code=201)
async def create_workspace(input: WorkspaceCreate):
    """
    Créer un nouveau workspace.
    
    Args:
        input: Données du workspace à créer
        
    Returns:
        Le workspace créé avec son ID généré
    """
    now = datetime.now(timezone.utc).isoformat()
    workspace = {
        "id": str(uuid.uuid4()),
        "name": input.name,
        "description": input.description or "",
        "color": input.color or "#6366f1",
        "icon": input.icon or "folder",
        "system_prompt": input.system_prompt or "You are a helpful AI assistant.",
        "created_at": now,
        "updated_at": now
    }
    await db.workspaces.insert_one(workspace)
    return Workspace(**workspace)


@router.get("/", response_model=List[Workspace])
async def get_workspaces():
    """
    Récupérer tous les workspaces.
    
    Returns:
        Liste de tous les workspaces
    """
    workspaces = await db.workspaces.find({}, {"_id": 0}).to_list(1000)
    return [Workspace(**w) for w in workspaces]


@router.get("/{workspace_id}", response_model=Workspace)
async def get_workspace(workspace_id: str):
    """
    Récupérer un workspace par son ID.
    
    Args:
        workspace_id: Identifiant unique du workspace
        
    Returns:
        Le workspace demandé
        
    Raises:
        HTTPException: Si le workspace n'existe pas
    """
    workspace = await db.workspaces.find_one({"id": workspace_id}, {"_id": 0})
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace non trouvé")
    return Workspace(**workspace)


@router.put("/{workspace_id}", response_model=Workspace)
async def update_workspace(workspace_id: str, input: WorkspaceUpdate):
    """
    Mettre à jour un workspace.
    
    Args:
        workspace_id: Identifiant du workspace à modifier
        input: Données à mettre à jour (seuls les champs fournis sont modifiés)
        
    Returns:
        Le workspace mis à jour
    """
    # Filtrer les champs non nuls pour la mise à jour partielle
    updates = {k: v for k, v in input.model_dump().items() if v is not None}
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    await db.workspaces.update_one({"id": workspace_id}, {"$set": updates})
    workspace = await db.workspaces.find_one({"id": workspace_id}, {"_id": 0})
    
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace non trouvé")
    return Workspace(**workspace)


@router.delete("/{workspace_id}")
async def delete_workspace(workspace_id: str):
    """
    Supprimer un workspace et toutes ses données associées.
    
    Cette opération supprime également:
    - Toutes les conversations du workspace
    - Tous les messages de ces conversations
    - Tous les fichiers uploadés dans le workspace
    
    Args:
        workspace_id: Identifiant du workspace à supprimer
        
    Returns:
        Message de confirmation
    """
    result = await db.workspaces.delete_one({"id": workspace_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Workspace non trouvé")
    
    # Supprimer les conversations associées
    convs = await db.conversations.find({"workspace_id": workspace_id}).to_list(1000)
    conv_ids = [c["id"] for c in convs]
    
    # Supprimer les messages des conversations
    await db.messages.delete_many({"conversation_id": {"$in": conv_ids}})
    
    # Supprimer les conversations
    await db.conversations.delete_many({"workspace_id": workspace_id})
    
    # Supprimer les fichiers
    await db.files.delete_many({"workspace_id": workspace_id})
    
    return {"message": "Workspace supprimé"}
