"""
Routeur pour la gestion du Canvas et des visualisations.

Ce module contient les endpoints pour:
- Canvas (éditeur de code collaboratif avec versioning)
- Mind Maps générés par IA
- Knowledge Graphs générés par IA

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from fastapi import APIRouter, HTTPException
from typing import List
from datetime import datetime, timezone
import uuid
import json
import re
import logging

from database import db
from models import CanvasCreate, CanvasVersionCreate, CanvasDoc
from llm_service import get_llm_service

# Configuration du logging
logger = logging.getLogger(__name__)

# Création du routeur
router = APIRouter(tags=["Canvas & Visualisations"])


# =============================================================================
# ENDPOINTS CANVAS
# =============================================================================

@router.post("/canvas")
async def create_canvas(input: CanvasCreate):
    """
    Créer un nouveau canvas.
    
    Un canvas est un éditeur de code avec versioning automatique.
    
    Args:
        input: Contenu initial, langage, workspace et conversation optionnels
        
    Returns:
        ID du canvas et de la première version
    """
    try:
        now = datetime.now(timezone.utc)
        
        canvas_doc = {
            "id": str(uuid.uuid4()),
            "content": input.content,
            "language": input.language,
            "workspace_id": input.workspace_id,
            "conversation_id": input.conversation_id,
            "versions": [{
                "id": str(uuid.uuid4()),
                "content": input.content,
                "language": input.language,
                "timestamp": now.isoformat(),
                "saved": True
            }],
            "created_at": now.isoformat(),
            "updated_at": now.isoformat()
        }
        
        await db.canvas_artifacts.insert_one(canvas_doc)
        
        return {
            "artifact_id": canvas_doc["id"],
            "version_id": canvas_doc["versions"][0]["id"],
            "created_at": canvas_doc["created_at"]
        }
        
    except Exception as e:
        logger.error(f"Erreur création canvas: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/canvas/{canvas_id}")
async def get_canvas(canvas_id: str):
    """
    Récupérer un canvas par son ID.
    
    Args:
        canvas_id: Identifiant unique du canvas
        
    Returns:
        Document complet du canvas avec toutes ses versions
    """
    try:
        canvas = await db.canvas_artifacts.find_one(
            {"id": canvas_id}, {"_id": 0}
        )
        
        if not canvas:
            raise HTTPException(status_code=404, detail="Canvas non trouvé")
        
        return canvas
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur récupération canvas: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/canvas/{canvas_id}/versions")
async def add_canvas_version(canvas_id: str, input: CanvasVersionCreate):
    """
    Ajouter une nouvelle version à un canvas.
    
    Crée un snapshot du contenu avec horodatage.
    
    Args:
        canvas_id: ID du canvas
        input: Nouveau contenu et langage optionnel
        
    Returns:
        ID de la version créée et nombre total de versions
    """
    try:
        canvas = await db.canvas_artifacts.find_one({"id": canvas_id})
        
        if not canvas:
            raise HTTPException(status_code=404, detail="Canvas non trouvé")
        
        now = datetime.now(timezone.utc)
        
        new_version = {
            "id": str(uuid.uuid4()),
            "content": input.content,
            "language": input.language or canvas.get("language", "html"),
            "timestamp": now.isoformat(),
            "saved": True
        }
        
        await db.canvas_artifacts.update_one(
            {"id": canvas_id},
            {
                "$push": {"versions": new_version},
                "$set": {
                    "content": input.content,
                    "language": input.language or canvas.get("language", "html"),
                    "updated_at": now.isoformat()
                }
            }
        )
        
        return {
            "artifact_id": canvas_id,
            "version_id": new_version["id"],
            "version_count": len(canvas.get("versions", [])) + 1
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur ajout version canvas: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/canvas/{canvas_id}/versions")
async def list_canvas_versions(canvas_id: str):
    """
    Lister toutes les versions d'un canvas.
    
    Args:
        canvas_id: ID du canvas
        
    Returns:
        Liste des versions avec contenu et horodatage
    """
    try:
        canvas = await db.canvas_artifacts.find_one(
            {"id": canvas_id}, {"_id": 0, "versions": 1}
        )
        
        if not canvas:
            raise HTTPException(status_code=404, detail="Canvas non trouvé")
        
        return canvas.get("versions", [])
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur liste versions canvas: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/canvas/{canvas_id}")
async def delete_canvas(canvas_id: str):
    """
    Supprimer un canvas et toutes ses versions.
    
    Args:
        canvas_id: ID du canvas à supprimer
        
    Returns:
        Confirmation de suppression
    """
    try:
        result = await db.canvas_artifacts.delete_one({"id": canvas_id})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Canvas non trouvé")
        
        return {"deleted": True}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur suppression canvas: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# ENDPOINTS VISUALISATIONS
# =============================================================================

@router.post("/workspaces/{workspace_id}/mindmap")
async def generate_mindmap(workspace_id: str, force_refresh: bool = False):
    """
    Générer une mind map pour un workspace.
    
    Utilise l'IA pour analyser les conversations et créer
    une représentation visuelle des concepts abordés.
    
    Args:
        workspace_id: ID du workspace à analyser
        force_refresh: Si True, regénère même si une version en cache existe
        
    Returns:
        Structure de la mind map (nodes et edges)
    """
    try:
        # Vérifier le cache
        if not force_refresh:
            existing = await db.visualizations.find_one(
                {"workspace_id": workspace_id, "type": "mindmap"},
                sort=[("created_at", -1)]
            )
            if existing:
                return {
                    **existing["data"], 
                    "cached": True, 
                    "created_at": existing.get("created_at")
                }

        # Récupérer les messages
        convs = await db.conversations.find(
            {"workspace_id": workspace_id}, {"_id": 0}
        ).to_list(1000)
        
        if not convs:
            return {
                "nodes": [], 
                "edges": [], 
                "workspace_id": workspace_id, 
                "message": "Aucune conversation"
            }
        
        conv_ids = [c["id"] for c in convs]
        messages = await db.messages.find(
            {"conversation_id": {"$in": conv_ids}}, {"_id": 0}
        ).to_list(10000)
        
        # Agréger le contenu
        all_content = "\n".join([m["content"] for m in messages])
        
        # Générer avec le LLM
        llm_service = get_llm_service()
        prompt = (
            f"Generate a comprehensive mind map from the following conversation content:\n\n"
            f"{all_content[:12000]}\n\n"
            f"Return ONLY a JSON object with 'nodes' and 'links'. "
            f"'nodes' should have {{'id', 'name', 'val', 'color'}}. "
            f"'links' should have {{'source', 'target', 'label'}}.\n"
            f"IMPORTANT: Every 'source' and 'target' in 'links' MUST match an 'id' in 'nodes'."
        )
        
        response = await llm_service.chat(
            messages=[{"role": "user", "content": prompt}],
            system_prompt="You are a mind map generator. Return strictly valid JSON.",
            model="gpt-4o-mini"
        )
        
        # Parser la réponse
        data = {"nodes": [], "edges": []}
        try:
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                parsed = json.loads(json_match.group())
                data["nodes"] = parsed.get("nodes", [])
                data["edges"] = parsed.get("links", []) if "links" in parsed else parsed.get("edges", [])
        except Exception as e:
            logger.error(f"Erreur parsing JSON: {e}")

        # Sauvegarder
        viz_doc = {
            "workspace_id": workspace_id,
            "type": "mindmap",
            "data": data,
            "created_at": datetime.utcnow()
        }
        await db.visualizations.insert_one(viz_doc)

        return {**data, "cached": False, "created_at": viz_doc["created_at"]}
        
    except Exception as e:
        logger.error(f"Erreur mind map: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/workspaces/{workspace_id}/visualizations")
async def list_visualizations(workspace_id: str):
    """
    Lister toutes les visualisations d'un workspace.
    
    Args:
        workspace_id: ID du workspace
        
    Returns:
        Liste des visualisations avec métadonnées
    """
    try:
        vizs = await db.visualizations.find(
            {"workspace_id": workspace_id},
            {"_id": 0, "data": 0}  # Exclure les données lourdes
        ).sort("created_at", -1).to_list(100)
        
        artifacts = []
        for v in vizs:
            artifacts.append({
                "id": "viz_" + str(int(v["created_at"].timestamp())),
                "type": "visualization_" + v["type"],
                "content": f"Visualisation: {v['type'].replace('_', ' ').title()}",
                "created_at": v["created_at"],
                "viz_type": v["type"],
                "workspace_id": v.get("workspace_id")
            })
            
        return artifacts
        
    except Exception as e:
        logger.error(f"Erreur liste visualisations: {str(e)}")
        return []


@router.post("/workspaces/{workspace_id}/knowledge-graph")
async def generate_knowledge_graph(workspace_id: str, force_refresh: bool = False):
    """
    Générer un knowledge graph pour un workspace.
    
    Extrait les entités et relations des conversations
    pour créer un graphe de connaissances.
    
    Args:
        workspace_id: ID du workspace à analyser
        force_refresh: Si True, regénère même si une version existe
        
    Returns:
        Structure du graphe (nodes et edges)
    """
    try:
        # Vérifier le cache
        if not force_refresh:
            existing = await db.visualizations.find_one(
                {"workspace_id": workspace_id, "type": "knowledge_graph"},
                sort=[("created_at", -1)]
            )
            if existing:
                return {
                    **existing["data"], 
                    "cached": True, 
                    "created_at": existing.get("created_at")
                }

        # Récupérer les messages
        convs = await db.conversations.find(
            {"workspace_id": workspace_id}, {"_id": 0}
        ).to_list(1000)
        
        if not convs:
            return {
                "nodes": [], 
                "edges": [], 
                "workspace_id": workspace_id, 
                "message": "Aucune conversation"
            }
        
        conv_ids = [c["id"] for c in convs]
        messages = await db.messages.find(
            {"conversation_id": {"$in": conv_ids}}, {"_id": 0}
        ).to_list(10000)
        
        all_content = "\n".join([m["content"] for m in messages])
        
        # Générer avec le LLM
        llm_service = get_llm_service()
        prompt = (
            f"Extract entities and relations from:\n\n{all_content[:12000]}\n\n"
            f"Return strictly valid JSON with keys: "
            f"'nodes' (list of {{'id', 'label', 'color', 'type'}}) and "
            f"'edges' (list of {{'from', 'to', 'relationship'}})."
        )
        
        response = await llm_service.chat(
            messages=[{"role": "user", "content": prompt}],
            system_prompt="You are an entity extractor. Return strictly valid JSON.",
            model="gpt-4o-mini"
        )
        
        # Parser la réponse
        data = {"nodes": [], "edges": []}
        try:
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                parsed = json.loads(json_match.group())
                data["nodes"] = parsed.get("nodes", [])
                data["edges"] = parsed.get("edges", [])
        except Exception as e:
            logger.error(f"Erreur parsing JSON: {e}")
        
        # Sauvegarder
        viz_doc = {
            "workspace_id": workspace_id,
            "type": "knowledge_graph",
            "data": data,
            "created_at": datetime.utcnow()
        }
        await db.visualizations.insert_one(viz_doc)
        
        return {**data, "cached": False, "created_at": viz_doc["created_at"]}
        
    except Exception as e:
        logger.error(f"Erreur knowledge graph: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
