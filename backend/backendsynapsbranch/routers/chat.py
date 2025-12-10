"""
Routeur pour le chat avec l'IA.

Ce module contient les endpoints pour:
- Chat simple (non-streaming)
- Chat en streaming (SSE)
- Intégration avec le Canvas

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from datetime import datetime, timezone
from typing import List
import uuid
import json
import re
import logging

from database import db
from models import ChatRequest, Message, Artifact
from llm_service import get_llm_service

# Configuration du logging
logger = logging.getLogger(__name__)

# Création du routeur
router = APIRouter(prefix="/chat", tags=["Chat IA"])


# =============================================================================
# FONCTIONS UTILITAIRES
# =============================================================================

def extract_artifacts(content: str, conversation_id: str, message_id: str) -> List[dict]:
    """
    Extraire les artifacts (code, diagrammes) de la réponse IA.
    
    Recherche les blocs de code Markdown et les identifie par type.
    
    Args:
        content: Contenu de la réponse IA
        conversation_id: ID de la conversation
        message_id: ID du message contenant les artifacts
        
    Returns:
        Liste des artifacts extraits
    """
    artifacts = []
    now = datetime.now(timezone.utc).isoformat()
    
    # Pattern pour les blocs de code Markdown
    code_pattern = r'```(\w+)?\n([\s\S]*?)```'
    matches = re.findall(code_pattern, content)
    
    for lang, code in matches:
        # Identifier le type d'artifact
        artifact_type = 'mermaid' if lang and lang.lower() == 'mermaid' else 'code'
        artifacts.append({
            "id": str(uuid.uuid4()),
            "conversation_id": conversation_id,
            "message_id": message_id,
            "type": artifact_type,
            "content": code.strip(),
            "language": lang or "text",
            "created_at": now
        })
    
    return artifacts


async def build_chat_context(request: ChatRequest) -> tuple:
    """
    Construire le contexte pour l'appel LLM.
    
    Récupère l'historique des messages et le system prompt.
    
    Args:
        request: Requête de chat
        
    Returns:
        Tuple (messages_contexte, system_prompt)
    """
    context_messages = []
    
    # Récupérer le chemin des messages parents
    if request.parent_id:
        path = []
        current_id = request.parent_id
        while current_id:
            msg = await db.messages.find_one({"id": current_id}, {"_id": 0})
            if not msg:
                break
            path.append(msg)
            current_id = msg.get("parent_id")
        path.reverse()
        
        for p in path:
            context_messages.append({"role": p["role"], "content": p["content"]})
    
    # Ajouter le message courant
    context_messages.append({"role": "user", "content": request.content})
    
    # Déterminer le system prompt
    system_prompt = request.system_prompt or (
        "You are a helpful AI assistant. Format your responses using Markdown "
        "when appropriate. When writing code, always use code blocks with "
        "language specification."
    )
    
    # Vérifier si la conversation appartient à un workspace
    conv = await db.conversations.find_one(
        {"id": request.conversation_id}, {"_id": 0}
    )
    
    if conv and conv.get("workspace_id"):
        workspace = await db.workspaces.find_one(
            {"id": conv["workspace_id"]}, {"_id": 0}
        )
        if workspace and workspace.get("system_prompt"):
            system_prompt = workspace["system_prompt"]
        
        # Ajouter le contexte des fichiers (RAG)
        files = await db.files.find(
            {"workspace_id": conv["workspace_id"]}, {"_id": 0}
        ).to_list(10)
        
        if files:
            file_context = "\n\nContext from uploaded files:\n"
            for f in files:
                file_context += f"\n--- {f['filename']} ---\n{f['content'][:2000]}\n"
            system_prompt += file_context
    
    # Ajouter les instructions Canvas si ouvert
    if request.canvas_context and request.canvas_context.get("isOpen"):
        canvas_instructions = """

=== CANVAS TOOL ===
The user has a Canvas (code editor) open. You can write code DIRECTLY to the canvas.

To write code to the canvas, use this exact XML format:
<canvas lang="LANGUAGE">
YOUR CODE HERE
</canvas>

Supported languages: html, css, javascript, typescript, python, jsx, tsx, json, markdown, mermaid

RULES:
1. Keep explanations OUTSIDE the canvas tags - they appear in chat
2. Put ALL code INSIDE the canvas tags - it streams to the editor
3. When modifying existing code, output the COMPLETE updated file
4. Use the appropriate language tag for syntax highlighting

Example response:
"Here's a React component for you:
<canvas lang="jsx">
import React from 'react';

export default function Button({ label }) {
  return <button className="btn">{label}</button>;
}
</canvas>
This component accepts a label prop and renders a styled button."
"""
        if request.canvas_context.get("content"):
            canvas_instructions += f"""

=== CURRENT CANVAS CONTENT ({request.canvas_context.get('language', 'html').upper()}) ===
```
{request.canvas_context.get('content', '')[:5000]}
```
When the user asks to modify or update, use this as the base and output the complete modified version.
"""
        system_prompt += canvas_instructions
    
    return context_messages, system_prompt


# =============================================================================
# ENDPOINTS CHAT
# =============================================================================

@router.post("/")
async def chat(request: ChatRequest):
    """
    Envoyer un message et recevoir une réponse IA (non-streaming).
    
    Args:
        request: Message utilisateur et paramètres
        
    Returns:
        Message utilisateur et réponse IA
    """
    try:
        # Sauvegarder le message utilisateur
        now = datetime.now(timezone.utc).isoformat()
        user_message = {
            "id": str(uuid.uuid4()),
            "conversation_id": request.conversation_id,
            "parent_id": request.parent_id,
            "content": request.content,
            "role": "user",
            "branch_name": request.branch_name,
            "model_used": None,
            "created_at": now
        }
        await db.messages.insert_one(user_message)
        
        # Construire le contexte
        context_messages, system_prompt = await build_chat_context(request)
        
        # Appeler le LLM
        llm_service = get_llm_service()
        response = await llm_service.chat(
            messages=context_messages,
            system_prompt=system_prompt,
            model=request.model
        )
        
        # Sauvegarder la réponse IA
        ai_message_id = str(uuid.uuid4())
        ai_message = {
            "id": ai_message_id,
            "conversation_id": request.conversation_id,
            "parent_id": user_message["id"],
            "content": response,
            "role": "assistant",
            "branch_name": request.branch_name,
            "model_used": request.model,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.messages.insert_one(ai_message)
        
        # Extraire et sauvegarder les artifacts
        artifacts = extract_artifacts(response, request.conversation_id, ai_message_id)
        if artifacts:
            await db.artifacts.insert_many(artifacts)
        
        # Mettre à jour la conversation
        await db.conversations.update_one(
            {"id": request.conversation_id},
            {"$set": {"updated_at": datetime.now(timezone.utc).isoformat()}}
        )
        
        # Auto-titre si premier message
        msg_count = await db.messages.count_documents(
            {"conversation_id": request.conversation_id}
        )
        if msg_count <= 2:
            title = request.content[:50] + ("..." if len(request.content) > 50 else "")
            await db.conversations.update_one(
                {"id": request.conversation_id},
                {"$set": {"title": title}}
            )
        
        return {
            "user_message": Message(**user_message),
            "ai_message": Message(**ai_message)
        }
        
    except Exception as e:
        logger.error(f"Erreur chat: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """
    Envoyer un message et recevoir une réponse IA en streaming (SSE).
    
    Retourne un flux d'événements Server-Sent Events avec:
    - type: 'meta' - Métadonnées du message utilisateur
    - type: 'chunk' - Fragment de réponse IA
    - type: 'done' - Message IA complet
    - type: 'error' - Erreur survenue
    
    Args:
        request: Message utilisateur et paramètres
        
    Returns:
        StreamingResponse avec flux SSE
    """
    try:
        # Sauvegarder le message utilisateur
        now = datetime.now(timezone.utc).isoformat()
        user_message_id = str(uuid.uuid4())
        user_message = {
            "id": user_message_id,
            "conversation_id": request.conversation_id,
            "parent_id": request.parent_id,
            "content": request.content,
            "role": "user",
            "branch_name": request.branch_name,
            "model_used": None,
            "created_at": now
        }
        await db.messages.insert_one(user_message)

        # Construire le contexte
        context_messages, system_prompt = await build_chat_context(request)

        async def event_generator():
            """Générateur d'événements SSE."""
            llm_service = get_llm_service()
            full_response = ""
            
            # Envoyer les métadonnées du message utilisateur
            user_msg_copy = {k: v for k, v in user_message.items() if k != '_id'}
            yield f"data: {json.dumps({'type': 'meta', 'user_message': user_msg_copy})}\n\n"

            try:
                # Streamer la réponse
                async for chunk in llm_service.stream_chat(
                    messages=context_messages,
                    system_prompt=system_prompt,
                    model=request.model
                ):
                    full_response += chunk
                    yield f"data: {json.dumps({'type': 'chunk', 'content': chunk})}\n\n"
                    
                # Sauvegarder le message IA complet
                ai_message_id = str(uuid.uuid4())
                ai_message = {
                    "id": ai_message_id,
                    "conversation_id": request.conversation_id,
                    "parent_id": user_message_id,
                    "content": full_response,
                    "role": "assistant",
                    "branch_name": request.branch_name,
                    "model_used": request.model,
                    "created_at": datetime.now(timezone.utc).isoformat()
                }
                await db.messages.insert_one(ai_message)
                
                # Extraire les artifacts
                artifacts = extract_artifacts(
                    full_response, 
                    request.conversation_id, 
                    ai_message_id
                )
                if artifacts:
                    await db.artifacts.insert_many(artifacts)
                
                # Auto-titre
                msg_count = await db.messages.count_documents(
                    {"conversation_id": request.conversation_id}
                )
                if msg_count <= 2:
                    title = request.content[:50] + ("..." if len(request.content) > 50 else "")
                    await db.conversations.update_one(
                        {"id": request.conversation_id},
                        {"$set": {"title": title}}
                    )

                # Envoyer le message IA complet
                ai_msg_copy = {k: v for k, v in ai_message.items() if k != '_id'}
                yield f"data: {json.dumps({'type': 'done', 'ai_message': ai_msg_copy})}\n\n"
                
            except Exception as e:
                logger.error(f"Erreur streaming: {e}")
                yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"

        return StreamingResponse(
            event_generator(), 
            media_type="text/event-stream"
        )

    except Exception as e:
        logger.error(f"Erreur chat stream: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
