"""
Routeur pour la gestion des messages.

Ce module contient les endpoints pour créer, lire et supprimer des messages.
Inclut la fonctionnalité de fork pour créer des branches de conversation.

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from fastapi import APIRouter, HTTPException
from typing import List
from datetime import datetime, timezone
import uuid

from database import db
from models import Message, MessageCreate, ForkRequest

# Création du routeur avec préfixe et tag pour la documentation
router = APIRouter(prefix="/messages", tags=["Messages"])


@router.post("/", response_model=Message, status_code=201)
async def create_message(input: MessageCreate):
    """
    Créer un nouveau message dans une conversation.
    
    Args:
        input: Données du message (conversation_id, content, role, etc.)
        
    Returns:
        Le message créé avec son ID généré
    """
    now = datetime.now(timezone.utc).isoformat()
    message = {
        "id": str(uuid.uuid4()),
        "conversation_id": input.conversation_id,
        "parent_id": input.parent_id,
        "content": input.content,
        "role": input.role,
        "branch_name": input.branch_name,
        "model_used": input.model_used,
        "created_at": now
    }
    await db.messages.insert_one(message)
    
    # Mettre à jour le timestamp de la conversation
    await db.conversations.update_one(
        {"id": input.conversation_id}, 
        {"$set": {"updated_at": now}}
    )
    
    return Message(**message)


@router.get("/", response_model=List[Message])
async def get_messages(conversation_id: str, branch_name: str = None):
    """
    Récupérer les messages d'une conversation.
    
    Args:
        conversation_id: Identifiant de la conversation
        branch_name: Filtrer par branche (optionnel)
        
    Returns:
        Liste des messages triés par date de création
    """
    query = {"conversation_id": conversation_id}
    if branch_name:
        query["branch_name"] = branch_name
        
    messages = await db.messages.find(
        query, {"_id": 0}
    ).sort("created_at", 1).to_list(10000)
    
    return [Message(**m) for m in messages]


@router.get("/{message_id}", response_model=Message)
async def get_message(message_id: str):
    """
    Récupérer un message par son ID.
    
    Args:
        message_id: Identifiant unique du message
        
    Returns:
        Le message demandé
        
    Raises:
        HTTPException: Si le message n'existe pas
    """
    message = await db.messages.find_one({"id": message_id}, {"_id": 0})
    if not message:
        raise HTTPException(status_code=404, detail="Message non trouvé")
    return Message(**message)


@router.delete("/{message_id}")
async def delete_message(message_id: str):
    """
    Supprimer un message.
    
    Args:
        message_id: Identifiant du message à supprimer
        
    Returns:
        Message de confirmation
        
    Raises:
        HTTPException: Si le message n'existe pas
    """
    result = await db.messages.delete_one({"id": message_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Message non trouvé")
    return {"message": "Message supprimé"}


@router.get("/{message_id}/path", response_model=List[Message])
async def get_message_path(message_id: str):
    """
    Récupérer le chemin complet de la racine jusqu'au message.
    
    Utile pour reconstruire le contexte d'une conversation
    en suivant la chaîne des parent_id.
    
    Args:
        message_id: Identifiant du message cible
        
    Returns:
        Liste ordonnée des messages de la racine au message cible
    """
    path = []
    current_id = message_id
    
    # Remonter la chaîne des parents
    while current_id:
        msg = await db.messages.find_one({"id": current_id}, {"_id": 0})
        if not msg:
            break
        path.append(Message(**msg))
        current_id = msg.get("parent_id")
    
    # Inverser pour avoir l'ordre chronologique
    path.reverse()
    return path


@router.post("/{message_id}/fork", response_model=Message, status_code=201)
async def fork_message(message_id: str, input: ForkRequest):
    """
    Créer une branche à partir d'un message existant.
    
    Cette opération:
    1. Copie tout l'historique jusqu'au message source
    2. Crée un nouveau message utilisateur sur la nouvelle branche
    
    Args:
        message_id: Identifiant du message à partir duquel forker
        input: Nom de la nouvelle branche et contenu du nouveau message
        
    Returns:
        Le nouveau message créé sur la branche
        
    Raises:
        HTTPException: Si le message source n'existe pas
    """
    # Récupérer le message parent
    parent_msg = await db.messages.find_one({"id": message_id}, {"_id": 0})
    if not parent_msg:
        raise HTTPException(status_code=404, detail="Message non trouvé")
    
    # Récupérer le chemin complet jusqu'à ce message
    path = []
    current_id = message_id
    while current_id:
        msg = await db.messages.find_one({"id": current_id}, {"_id": 0})
        if not msg:
            break
        path.append(msg)
        current_id = msg.get("parent_id")
    path.reverse()
    
    # Copier tous les messages vers la nouvelle branche
    now = datetime.now(timezone.utc).isoformat()
    prev_id = None
    
    for msg in path:
        new_msg = {
            "id": str(uuid.uuid4()),
            "conversation_id": parent_msg["conversation_id"],
            "parent_id": prev_id,
            "content": msg["content"],
            "role": msg["role"],
            "branch_name": input.new_branch_name,
            "model_used": msg.get("model_used"),
            "created_at": now
        }
        await db.messages.insert_one(new_msg)
        prev_id = new_msg["id"]
    
    # Ajouter le nouveau message utilisateur
    new_message = {
        "id": str(uuid.uuid4()),
        "conversation_id": parent_msg["conversation_id"],
        "parent_id": prev_id,
        "content": input.new_content,
        "role": "user",
        "branch_name": input.new_branch_name,
        "model_used": None,
        "created_at": now
    }
    await db.messages.insert_one(new_message)
    
    # Mettre à jour la conversation
    await db.conversations.update_one(
        {"id": parent_msg["conversation_id"]}, 
        {"$set": {"updated_at": now}}
    )
    
    return Message(**new_message)
