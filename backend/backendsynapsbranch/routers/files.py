"""
Routeur pour la gestion des fichiers et artifacts.

Ce module contient les endpoints pour:
- Upload de fichiers dans un workspace (RAG)
- Récupération des fichiers d'un workspace
- Récupération des artifacts générés

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import List, Optional
from datetime import datetime, timezone
import uuid
import logging

from database import db
from models import FileDoc, Artifact

# Configuration du logging
logger = logging.getLogger(__name__)

# Création du routeur
router = APIRouter(tags=["Fichiers"])


# =============================================================================
# ENDPOINTS FICHIERS
# =============================================================================

@router.post("/files/upload", status_code=201)
async def upload_file(
    file: UploadFile = File(...), 
    workspace_id: str = Form(...)
):
    """
    Uploader un fichier dans un workspace.
    
    Le fichier est stocké en base pour être utilisé comme contexte
    dans les conversations (RAG - Retrieval Augmented Generation).
    
    Args:
        file: Fichier à uploader
        workspace_id: ID du workspace destination
        
    Returns:
        Document du fichier créé
    """
    try:
        # Lire le contenu du fichier
        content = await file.read()
        text_content = content.decode('utf-8', errors='ignore')
        
        now = datetime.now(timezone.utc).isoformat()
        file_doc = {
            "id": str(uuid.uuid4()),
            "workspace_id": workspace_id,
            "filename": file.filename,
            "file_type": file.content_type or "text/plain",
            "content": text_content[:50000],  # Limiter la taille du contenu
            "created_at": now
        }
        
        await db.files.insert_one(file_doc)
        return FileDoc(**file_doc)
        
    except Exception as e:
        logger.error(f"Erreur upload fichier: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/files", response_model=List[FileDoc])
async def get_files(workspace_id: str):
    """
    Récupérer tous les fichiers d'un workspace.
    
    Args:
        workspace_id: ID du workspace
        
    Returns:
        Liste des fichiers du workspace
    """
    files = await db.files.find(
        {"workspace_id": workspace_id}, {"_id": 0}
    ).to_list(100)
    return [FileDoc(**f) for f in files]


@router.delete("/files/{file_id}")
async def delete_file(file_id: str):
    """
    Supprimer un fichier.
    
    Args:
        file_id: ID du fichier à supprimer
        
    Returns:
        Message de confirmation
        
    Raises:
        HTTPException: Si le fichier n'existe pas
    """
    result = await db.files.delete_one({"id": file_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Fichier non trouvé")
    return {"message": "Fichier supprimé"}


# =============================================================================
# ENDPOINTS ARTIFACTS
# =============================================================================

@router.get("/artifacts", response_model=List[Artifact])
async def get_artifacts(workspace_id: Optional[str] = None):
    """
    Récupérer les artifacts générés.
    
    Les artifacts sont extraits automatiquement des réponses IA
    (blocs de code, diagrammes Mermaid, etc.).
    
    Args:
        workspace_id: Filtrer par workspace (optionnel)
        
    Returns:
        Liste des artifacts triés par date décroissante
    """
    query = {}
    
    if workspace_id:
        # Récupérer les conversations du workspace
        convs = await db.conversations.find(
            {"workspace_id": workspace_id}, {"_id": 0, "id": 1}
        ).to_list(1000)
        conv_ids = [c["id"] for c in convs]
        query["conversation_id"] = {"$in": conv_ids}
    
    artifacts = await db.artifacts.find(
        query, {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    return [Artifact(**a) for a in artifacts]
