"""
Module de connexion à la base de données MongoDB.

Ce module gère la connexion asynchrone à MongoDB via Motor.
Il expose les variables client et db pour l'accès aux données.

Auteur: Joseph Samuel Jonathan
Licence: Propriétaire - Tous droits réservés
"""

from motor.motor_asyncio import AsyncIOMotorClient
from settings import settings

# Connexion au client MongoDB
# Motor est un driver asynchrone pour MongoDB
client = AsyncIOMotorClient(settings.MONGO_URL)

# Référence à la base de données principale
db = client[settings.DB_NAME]
