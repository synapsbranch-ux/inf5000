"""
Module de configuration avec Pydantic Settings.

Ce module gère la configuration de l'application avec:
- Priorité aux variables d'environnement (production)
- Fallback vers le fichier .env (développement local)

Les paramètres critiques (MONGO_URL, JWT_SECRET_KEY) n'ont pas de valeurs
par défaut et provoqueront une erreur si non définis.

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from typing import List, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Configuration de l'application.
    
    En production (Railway), les variables d'environnement sont définies directement.
    En développement local, les valeurs sont chargées depuis le fichier .env.
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",  # Ignorer les variables non définies ici
    )
    
    # =========================================================================
    # BASE DE DONNÉES - REQUIS (pas de valeur par défaut)
    # =========================================================================
    MONGO_URL: str = Field(..., description="Chaîne de connexion MongoDB")
    DB_NAME: str = Field(default="synapsbranch", description="Nom de la base de données")
    
    # =========================================================================
    # AUTHENTIFICATION JWT - REQUIS (pas de valeur par défaut pour le secret)
    # =========================================================================
    JWT_SECRET_KEY: str = Field(
        ..., 
        description="Clé secrète JWT - DOIT être définie en production"
    )
    JWT_ALGORITHM: str = Field(default="HS256", description="Algorithme de signature JWT")
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=1440, 
        description="Expiration du token en minutes (24h par défaut)"
    )
    
    # =========================================================================
    # OAUTH - OPTIONNEL (chaîne vide = désactivé)
    # =========================================================================
    GOOGLE_CLIENT_ID: str = Field(default="", description="Client ID OAuth Google")
    GOOGLE_CLIENT_SECRET: str = Field(default="", description="Client Secret OAuth Google")
    GITHUB_CLIENT_ID: str = Field(default="", description="Client ID OAuth GitHub")
    GITHUB_CLIENT_SECRET: str = Field(default="", description="Client Secret OAuth GitHub")
    
    # =========================================================================
    # CONFIGURATION FRONTEND/CORS
    # =========================================================================
    FRONTEND_URL: str = Field(
        default="http://localhost:3000", 
        description="URL du frontend pour les redirections OAuth"
    )
    CORS_ORIGINS: str = Field(
        default="*", 
        description="Liste d'origines autorisées séparées par des virgules"
    )
    
    # =========================================================================
    # AWS BEDROCK - OPTIONNEL (pour le LLM)
    # =========================================================================
    AWS_ACCESS_KEY_ID: Optional[str] = Field(default=None, description="AWS Access Key ID")
    AWS_SECRET_ACCESS_KEY: Optional[str] = Field(default=None, description="AWS Secret Access Key")
    AWS_BEDROCK_REGION: str = Field(default="us-east-1", description="Région AWS Bedrock")
    
    # =========================================================================
    # OPENAI - OPTIONNEL (LLM fallback)
    # =========================================================================
    OPENAI_API_KEY: Optional[str] = Field(default=None, description="Clé API OpenAI")
    OPENAI_ORG_ID: Optional[str] = Field(default=None, description="ID Organisation OpenAI")
    
    # =========================================================================
    # CONFIGURATION LLM
    # =========================================================================
    DEFAULT_LLM_MODEL: str = Field(
        default="amazon.nova-pro-v1:0", 
        description="Modèle LLM par défaut"
    )
    
    # =========================================================================
    # PROPRIÉTÉS CALCULÉES
    # =========================================================================
    @property
    def cors_origins_list(self) -> List[str]:
        """Parser la chaîne CORS_ORIGINS en liste."""
        if self.CORS_ORIGINS == "*":
            return ["*"]
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    @property
    def google_oauth_enabled(self) -> bool:
        """Vérifier si OAuth Google est configuré."""
        return bool(self.GOOGLE_CLIENT_ID and self.GOOGLE_CLIENT_SECRET)
    
    @property
    def github_oauth_enabled(self) -> bool:
        """Vérifier si OAuth GitHub est configuré."""
        return bool(self.GITHUB_CLIENT_ID and self.GITHUB_CLIENT_SECRET)
    
    @property
    def aws_configured(self) -> bool:
        """Vérifier si les credentials AWS sont configurés."""
        return bool(self.AWS_ACCESS_KEY_ID and self.AWS_SECRET_ACCESS_KEY)
    
    @property
    def openai_configured(self) -> bool:
        """Vérifier si OpenAI est configuré."""
        return bool(self.OPENAI_API_KEY)


# Instance singleton - créée à l'import
# Lève ValidationError si les champs requis sont manquants
settings = Settings()
