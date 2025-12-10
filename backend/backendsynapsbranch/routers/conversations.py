"""
Routeur pour la gestion des conversations.

Ce module contient les endpoints CRUD pour les conversations.
Une conversation est un fil de discussion avec l'IA.

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from fastapi import APIRouter, HTTPException
from typing import List, Optional
from datetime import datetime, timezone
import uuid

from database import db
from models import Conversation, ConversationCreate

# Création du routeur avec préfixe et tag pour la documentation
router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.post("/", response_model=Conversation, status_code=201)
async def create_conversation(input: ConversationCreate):
    """
    Créer une nouvelle conversation.
    
    Args:
        input: Données de la conversation (workspace_id optionnel, titre)
        
    Returns:
        La conversation créée avec son ID généré
    """
    now = datetime.now(timezone.utc).isoformat()
    conversation = {
        "id": str(uuid.uuid4()),
        "workspace_id": input.workspace_id,
        "title": input.title or "New Chat",
        "created_at": now,
        "updated_at": now
    }
    await db.conversations.insert_one(conversation)
    return Conversation(**conversation)


@router.get("/", response_model=List[Conversation])
async def get_conversations(
    workspace_id: Optional[str] = None, 
    standalone: Optional[bool] = None
):
    """
    Récupérer les conversations.
    
    Args:
        workspace_id: Filtrer par workspace (optionnel)
        standalone: Si True, retourne uniquement les conversations sans workspace
        
    Returns:
        Liste des conversations triées par date de modification décroissante
    """
    query = {}
    if workspace_id:
        query["workspace_id"] = workspace_id
    elif standalone:
        # Conversations autonomes (sans workspace)
        query["workspace_id"] = None
        
    conversations = await db.conversations.find(
        query, {"_id": 0}
    ).sort("updated_at", -1).to_list(1000)
    
    return [Conversation(**c) for c in conversations]


@router.get("/{conversation_id}", response_model=Conversation)
async def get_conversation(conversation_id: str):
    """
    Récupérer une conversation par son ID.
    
    Args:
        conversation_id: Identifiant unique de la conversation
        
    Returns:
        La conversation demandée
        
    Raises:
        HTTPException: Si la conversation n'existe pas
    """
    conversation = await db.conversations.find_one(
        {"id": conversation_id}, {"_id": 0}
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation non trouvée")
    return Conversation(**conversation)


@router.put("/{conversation_id}")
async def update_conversation(conversation_id: str, title: str):
    """
    Mettre à jour le titre d'une conversation.
    
    Args:
        conversation_id: Identifiant de la conversation
        title: Nouveau titre
        
    Returns:
        Message de confirmation
    """
    now = datetime.now(timezone.utc).isoformat()
    await db.conversations.update_one(
        {"id": conversation_id}, 
        {"$set": {"title": title, "updated_at": now}}
    )
    return {"message": "Conversation mise à jour"}


@router.delete("/{conversation_id}")
async def delete_conversation(conversation_id: str):
    """
    Supprimer une conversation et tous ses messages.
    
    Args:
        conversation_id: Identifiant de la conversation à supprimer
        
    Returns:
        Message de confirmation
        
    Raises:
        HTTPException: Si la conversation n'existe pas
    """
    result = await db.conversations.delete_one({"id": conversation_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Conversation non trouvée")
    
    # Supprimer tous les messages associés
    await db.messages.delete_many({"conversation_id": conversation_id})
    
    return {"message": "Conversation supprimée"}


@router.get("/{conversation_id}/branches")
async def get_branches(conversation_id: str):
    """
    Récupérer toutes les branches d'une conversation.
    
    Les branches permettent d'avoir plusieurs versions d'une conversation
    à partir d'un même point.
    
    Args:
        conversation_id: Identifiant de la conversation
        
    Returns:
        Liste des branches avec leur nombre de messages
    """
    from models import BranchInfo
    
    # Agrégation pour grouper les messages par branche
    pipeline = [
        {"$match": {"conversation_id": conversation_id}},
        {"$group": {
            "_id": "$branch_name",
            "count": {"$sum": 1},
            "last_message": {"$last": "$id"}
        }}
    ]
    results = await db.messages.aggregate(pipeline).to_list(100)
    
    branches = []
    for r in results:
        branches.append(BranchInfo(
            name=r["_id"],
            message_count=r["count"],
            head_message_id=r["last_message"]
        ))
    return branches


@router.get("/{conversation_id}/tree")
async def get_conversation_tree(conversation_id: str):
    """
    Récupérer l'arbre complet des messages pour visualisation.
    
    Retourne une structure de graphe avec noeuds et arêtes
    pour afficher l'historique de la conversation.
    
    Args:
        conversation_id: Identifiant de la conversation
        
    Returns:
        Dictionnaire avec nodes (messages) et edges (liens parent-enfant)
    """
    messages = await db.messages.find(
        {"conversation_id": conversation_id}, {"_id": 0}
    ).to_list(10000)
    
    # Construire la structure du graphe
    nodes = []
    edges = []
    
    for msg in messages:
        nodes.append({
            "id": msg["id"],
            "role": msg["role"],
            "content": msg["content"][:100],  # Aperçu tronqué
            "branch_name": msg["branch_name"],
            "created_at": msg["created_at"]
        })
        if msg.get("parent_id"):
            edges.append({
                "from": msg["parent_id"],
                "to": msg["id"]
            })
    
    return {"nodes": nodes, "edges": edges}
