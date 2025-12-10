"""
Service LLM - Intégration AWS Bedrock pour SynapsBranch.

Ce module fournit une abstraction unifiée pour les modèles de langage:
- AWS Bedrock (Amazon Nova, Meta Llama, Mistral)
- OpenAI (GPT-4o) en fallback

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

import json
import logging
from typing import List, Dict, Any, Optional, AsyncGenerator
from abc import ABC, abstractmethod

import boto3
from botocore.config import Config

from settings import settings

logger = logging.getLogger(__name__)

# Mapping des noms de modèles conviviaux vers les IDs Bedrock
MODEL_MAPPING = {
    # Modèles Bedrock
    "nova-pro": "amazon.nova-pro-v1:0",
    "nova": "amazon.nova-pro-v1:0",
    "llama3-70b": "meta.llama3-70b-instruct-v1:0",
    "llama": "meta.llama3-70b-instruct-v1:0",
    "mistral-large": "mistral.mistral-large-2402-v1:0",
    "mistral": "mistral.mistral-large-2402-v1:0",
    # IDs directs
    "amazon.nova-pro-v1:0": "amazon.nova-pro-v1:0",
    "meta.llama3-70b-instruct-v1:0": "meta.llama3-70b-instruct-v1:0",
    "mistral.mistral-large-2402-v1:0": "mistral.mistral-large-2402-v1:0",
    # OpenAI fallback
    "gpt-4o": "gpt-4o",
    "gpt-4o-mini": "gpt-4o-mini",
}


class LLMProvider(ABC):
    """Classe abstraite de base pour les fournisseurs LLM."""
    
    @abstractmethod
    async def chat(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str,
        model: str
    ) -> str:
        """Envoyer des messages et obtenir une réponse."""
        pass
    
    @abstractmethod
    async def stream_chat(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str,
        model: str
    ) -> AsyncGenerator[str, None]:
        """Streamer les fragments de réponse."""
        pass


class BedrockProvider(LLMProvider):
    """
    Fournisseur AWS Bedrock.
    
    Supporte Nova, Llama et Mistral via l'API Converse unifiée.
    """
    
    def __init__(self):
        """Initialiser le client Bedrock avec les credentials AWS."""
        self.region = settings.AWS_BEDROCK_REGION
        self.config = Config(
            region_name=self.region,
            retries={"max_attempts": 3, "mode": "adaptive"}
        )
        self.client = boto3.client(
            "bedrock-runtime",
            config=self.config,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
        
    def _format_messages_for_model(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str,
        model_id: str
    ) -> Dict[str, Any]:
        """
        Formater les messages pour l'API Converse de Bedrock.
        
        Args:
            messages: Liste des messages de la conversation
            system_prompt: Instructions système pour le modèle
            model_id: Identifiant du modèle Bedrock
            
        Returns:
            Corps de requête formaté pour Bedrock
        """
        formatted_messages = []
        for msg in messages:
            role = "user" if msg["role"] == "user" else "assistant"
            formatted_messages.append({
                "role": role,
                "content": [{"text": msg["content"]}]
            })
        
        return {
            "modelId": model_id,
            "messages": formatted_messages,
            "system": [{"text": system_prompt}],
            "inferenceConfig": {
                "maxTokens": 4096,
                "temperature": 0.7,
                "topP": 0.9,
            }
        }
    
    async def chat(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str,
        model: str
    ) -> str:
        """
        Envoyer des messages à Bedrock et obtenir une réponse.
        
        Args:
            messages: Historique de la conversation
            system_prompt: Instructions système
            model: Nom ou ID du modèle
            
        Returns:
            Réponse textuelle du modèle
        """
        try:
            model_id = MODEL_MAPPING.get(model, model)
            request_body = self._format_messages_for_model(messages, system_prompt, model_id)
            
            # Utiliser l'API Converse (interface unifiée)
            response = self.client.converse(**request_body)
            
            # Extraire le texte de la réponse
            output_message = response.get("output", {}).get("message", {})
            content = output_message.get("content", [])
            
            if content and len(content) > 0:
                return content[0].get("text", "")
            
            return ""
            
        except Exception as e:
            logger.error(f"Erreur chat Bedrock: {str(e)}")
            raise
    
    async def stream_chat(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str,
        model: str
    ) -> AsyncGenerator[str, None]:
        """
        Streamer la réponse depuis Bedrock.
        
        Args:
            messages: Historique de la conversation
            system_prompt: Instructions système
            model: Nom ou ID du modèle
            
        Yields:
            Fragments de texte de la réponse
        """
        try:
            model_id = MODEL_MAPPING.get(model, model)
            request_body = self._format_messages_for_model(messages, system_prompt, model_id)
            
            # Utiliser l'API Converse Stream
            response = self.client.converse_stream(**request_body)
            
            stream = response.get("stream")
            if stream:
                for event in stream:
                    if "contentBlockDelta" in event:
                        delta = event["contentBlockDelta"].get("delta", {})
                        text = delta.get("text", "")
                        if text:
                            yield text
                            
        except Exception as e:
            logger.error(f"Erreur streaming Bedrock: {str(e)}")
            raise


class OpenAIProvider(LLMProvider):
    """
    Fournisseur OpenAI en fallback.
    
    Utilisé si AWS Bedrock échoue ou si un modèle GPT est explicitement demandé.
    """
    
    def __init__(self):
        """Initialiser le client OpenAI."""
        try:
            from openai import AsyncOpenAI
            self.client = AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                organization=settings.OPENAI_ORG_ID,
            )
            self.available = settings.openai_configured
        except ImportError:
            logger.warning("Package OpenAI non installé, fallback indisponible")
            self.available = False
    
    async def chat(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str,
        model: str
    ) -> str:
        """
        Envoyer des messages à OpenAI et obtenir une réponse.
        
        Args:
            messages: Historique de la conversation
            system_prompt: Instructions système
            model: Nom du modèle OpenAI
            
        Returns:
            Réponse textuelle du modèle
        """
        if not self.available:
            raise RuntimeError("Fournisseur OpenAI non disponible")
            
        try:
            formatted_messages = [{"role": "system", "content": system_prompt}]
            formatted_messages.extend(messages)
            
            response = await self.client.chat.completions.create(
                model=model,
                messages=formatted_messages,
                max_tokens=4096,
                temperature=0.7,
            )
            
            return response.choices[0].message.content or ""
            
        except Exception as e:
            logger.error(f"Erreur chat OpenAI: {str(e)}")
            raise
    
    async def stream_chat(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str,
        model: str
    ) -> AsyncGenerator[str, None]:
        """
        Streamer la réponse depuis OpenAI.
        
        Args:
            messages: Historique de la conversation
            system_prompt: Instructions système
            model: Nom du modèle OpenAI
            
        Yields:
            Fragments de texte de la réponse
        """
        if not self.available:
            raise RuntimeError("Fournisseur OpenAI non disponible")
            
        try:
            formatted_messages = [{"role": "system", "content": system_prompt}]
            formatted_messages.extend(messages)
            
            stream = await self.client.chat.completions.create(
                model=model,
                messages=formatted_messages,
                max_tokens=4096,
                temperature=0.7,
                stream=True,
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"Erreur streaming OpenAI: {str(e)}")
            raise


class LLMService:
    """
    Service LLM unifié avec fallback automatique.
    
    Principal: AWS Bedrock (Nova, Llama, Mistral)
    Fallback: OpenAI (GPT-4o)
    """
    
    def __init__(self):
        """Initialiser les fournisseurs LLM."""
        self.bedrock = BedrockProvider()
        self.openai = OpenAIProvider()
        self.default_model = settings.DEFAULT_LLM_MODEL
    
    def _is_openai_model(self, model: str) -> bool:
        """Vérifier si le modèle est un modèle OpenAI."""
        return model.startswith("gpt-") or model in ["gpt-4o", "gpt-4o-mini"]
    
    def _get_provider(self, model: str) -> LLMProvider:
        """Obtenir le fournisseur approprié pour le modèle."""
        if self._is_openai_model(model):
            return self.openai
        return self.bedrock
    
    async def chat(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str = "You are a helpful AI assistant.",
        model: Optional[str] = None
    ) -> str:
        """
        Envoyer des messages et obtenir une réponse.
        
        Bascule automatiquement vers OpenAI si Bedrock échoue.
        
        Args:
            messages: Historique de la conversation
            system_prompt: Instructions système
            model: Modèle à utiliser (défaut: settings.DEFAULT_LLM_MODEL)
            
        Returns:
            Réponse textuelle du modèle
        """
        model = model or self.default_model
        provider = self._get_provider(model)
        
        try:
            return await provider.chat(messages, system_prompt, model)
        except Exception as e:
            logger.warning(f"Fournisseur principal échoué: {e}, tentative fallback...")
            
            # Essayer le fallback si pas déjà sur OpenAI
            if not self._is_openai_model(model) and self.openai.available:
                try:
                    return await self.openai.chat(messages, system_prompt, "gpt-4o")
                except Exception as fallback_error:
                    logger.error(f"Fallback également échoué: {fallback_error}")
                    raise fallback_error
            raise
    
    async def stream_chat(
        self, 
        messages: List[Dict[str, str]], 
        system_prompt: str = "You are a helpful AI assistant.",
        model: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """
        Streamer les fragments de réponse.
        
        Bascule automatiquement vers OpenAI si Bedrock échoue.
        
        Args:
            messages: Historique de la conversation
            system_prompt: Instructions système
            model: Modèle à utiliser
            
        Yields:
            Fragments de texte de la réponse
        """
        model = model or self.default_model
        provider = self._get_provider(model)
        
        try:
            async for chunk in provider.stream_chat(messages, system_prompt, model):
                yield chunk
        except Exception as e:
            logger.warning(f"Streaming principal échoué: {e}, tentative fallback...")
            
            # Essayer le fallback
            if not self._is_openai_model(model) and self.openai.available:
                try:
                    async for chunk in self.openai.stream_chat(messages, system_prompt, "gpt-4o"):
                        yield chunk
                except Exception as fallback_error:
                    logger.error(f"Fallback streaming également échoué: {fallback_error}")
                    raise fallback_error
            else:
                raise


# Liste des modèles disponibles pour le frontend
AVAILABLE_MODELS = [
    {"id": "amazon.nova-pro-v1:0", "name": "Amazon Nova Pro", "provider": "AWS Bedrock"},
    {"id": "meta.llama3-70b-instruct-v1:0", "name": "Llama 3 70B", "provider": "AWS Bedrock"},
    {"id": "mistral.mistral-large-2402-v1:0", "name": "Mistral Large", "provider": "AWS Bedrock"},
    {"id": "gpt-4o", "name": "GPT-4o", "provider": "OpenAI"},
    {"id": "gpt-4o-mini", "name": "GPT-4o Mini", "provider": "OpenAI"},
]


# Instance singleton
_llm_service: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """Obtenir ou créer l'instance singleton du service LLM."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service
