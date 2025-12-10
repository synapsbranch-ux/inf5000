# Documentation Backend SynapsBranch

> **Auteur**: Joseph Samuel Jonathan  
> **Licence**: Propriétaire - Tous droits réservés

---

## Table des Matières

1. [Vue d'ensemble](#vue-densemble)
2. [Architecture](#architecture)
3. [Structure des fichiers](#structure-des-fichiers)
4. [Fonctionnalités](#fonctionnalités)
5. [Configuration](#configuration)
6. [Déploiement Local](#déploiement-local)
7. [Déploiement Railway](#déploiement-railway)
8. [Déploiement AWS](#déploiement-aws)
9. [Déploiement Docker](#déploiement-docker)
10. [API Reference](#api-reference)

---

## Vue d'ensemble

**SynapsBranch Backend** est une API FastAPI pour un assistant IA conversationnel avec:
- Gestion de branches de conversation (fork de messages)
- Multi-modèles LLM (AWS Bedrock + OpenAI)
- Authentification OAuth (Google, GitHub) + Email/Password
- Workspaces avec system prompts personnalisés
- RAG (Retrieval Augmented Generation) via upload de fichiers
- Canvas collaboratif avec versioning
- Génération de visualisations (Mind Maps, Knowledge Graphs)

### Technologies

- **Framework**: FastAPI 0.110.1
- **Base de données**: MongoDB (via Motor)
- **LLM**: AWS Bedrock (Nova, Llama, Mistral) + OpenAI (fallback)
- **Auth**: JWT + OAuth 2.0
- **Streaming**: Server-Sent Events (SSE)

---

## Architecture

```mermaid
graph TB
    subgraph "Client Layer"
        Frontend[Frontend React]
    end
    
    subgraph "API Layer"
        Server[server.py<br/>FastAPI App]
        Server --> WR[workspaces_router]
        Server --> CR[conversations_router]
        Server --> MR[messages_router]
        Server --> AR[auth_router]
        Server --> CHR[chat_router]
        Server --> FR[files_router]
        Server --> CAR[canvas_router]
    end
    
    subgraph "Service Layer"
        LLM[llm_service.py<br/>LLMService]
        LLM --> Bedrock[AWS Bedrock]
        LLM --> OpenAI[OpenAI API]
    end
    
    subgraph "Data Layer"
        DB[(MongoDB)]
        Collections[workspaces<br/>conversations<br/>messages<br/>users<br/>files<br/>artifacts<br/>canvas_artifacts<br/>visualizations<br/>invite_codes]
    end
    
    Frontend --> Server
    Server --> LLM
    Server --> DB
```

### Principes de Design

1. **Séparation des responsabilités**: Chaque routeur gère un domaine spécifique
2. **Configuration externalisée**: Variables d'environnement via Pydantic Settings
3. **Abstraction LLM**: Interface unifiée pour plusieurs fournisseurs
4. **Streaming natif**: SSE pour les réponses IA en temps réel

---

## Structure des fichiers

```
backend/backendsynapsbranch/
├── server.py                    # Application FastAPI principale (100 lignes)
├── database.py                  # Connexion MongoDB
├── models.py                    # Modèles Pydantic (13 modèles)
├── settings.py                  # Configuration avec Pydantic Settings
├── llm_service.py              # Service LLM unifié (Bedrock + OpenAI)
│
├── routers/                     # Routeurs FastAPI par domaine
│   ├── __init__.py             # Export des routeurs
│   ├── workspaces.py           # CRUD workspaces
│   ├── conversations.py        # CRUD conversations + branches
│   ├── messages.py             # CRUD messages + fork
│   ├── auth.py                 # Authentication (email, OAuth)
│   ├── chat.py                 # Chat IA (streaming + non-streaming)
│   ├── files.py                # Upload fichiers + artifacts
│   └── canvas.py               # Canvas + visualisations
│
├── scripts/
│   └── generate_invite_codes.py # Génération de codes d'invitation
│
├── requirements.txt             # Dépendances Python
├── Procfile                    # Configuration Railway
├── runtime.txt                 # Version Python
├── railway.json                # Configuration Railway
├── .gitignore
├── DEPLOYMENT.md               # Guide de déploiement
└── DEPLOYMENT_CHECKLIST.md     # Checklist de déploiement
```

### Fichiers Core

#### `server.py`
Application FastAPI principale. Configure CORS et inclut tous les routeurs.

```python
app = FastAPI(title="SynapsBranch API", version="2.0.0")
app.add_middleware(CORSMiddleware, ...)
app.include_router(workspaces_router, prefix="/api")
# ... autres routeurs
```

#### `database.py`
Connexion MongoDB asynchrone via Motor.

```python
from motor.motor_asyncio import AsyncIOMotorClient
client = AsyncIOMotorClient(settings.MONGO_URL)
db = client[settings.DB_NAME]
```

#### `models.py`
Modèles Pydantic pour validation des données:
- Workspace, WorkspaceCreate, WorkspaceUpdate
- Conversation, ConversationCreate
- Message, MessageCreate, ForkRequest
- User, UserCreate, UserLogin, Token
- ChatRequest, BranchInfo
- FileDoc, Artifact, CanvasDoc

#### `settings.py`
Configuration centralisée avec Pydantic Settings:
- Variables d'environnement avec fallback vers `.env`
- Validation automatique des champs requis
- Propriétés calculées (ex: `cors_origins_list`)

#### `llm_service.py`
Service LLM unifié avec:
- `BedrockProvider`: AWS Bedrock (Nova, Llama, Mistral)
- `OpenAIProvider`: OpenAI GPT (fallback)
- `LLMService`: Abstraction unifiée avec fallback automatique
- Support streaming et non-streaming

---

## Fonctionnalités

### 1. Gestion des Workspaces

Les workspaces sont des espaces de travail isolés avec:
- System prompt personnalisé
- Couleur et icône
- Fichiers associés (RAG)
- Conversations isolées

**Endpoints**:
- `POST /api/workspaces` - Créer un workspace
- `GET /api/workspaces` - Lister les workspaces
- `GET /api/workspaces/{id}` - Récupérer un workspace
- `PUT /api/workspaces/{id}` - Mettre à jour
- `DELETE /api/workspaces/{id}` - Supprimer (cascade)

### 2. Conversations avec Branches

Système de conversation avec support de branches (fork):
- Arbre de messages (parent-child)
- Branches multiples par conversation
- Timeline historique

**Endpoints**:
- `POST /api/conversations` - Créer une conversation
- `GET /api/conversations` - Lister (filtres: workspace_id, standalone)
- `GET /api/conversations/{id}/branches` - Lister les branches
- `GET /api/conversations/{id}/tree` - Arbre complet pour visualisation

### 3. Messages et Fork

Messages avec support de fork pour créer des branches alternatives:
- Création de messages
- Récupération du chemin parent (pour contexte)
- Fork: copie l'historique + nouveau message sur nouvelle branche

**Endpoints**:
- `POST /api/messages` - Créer un message
- `GET /api/messages` - Lister (filtres: conversation_id, branch_name)
- `GET /api/messages/{id}/path` - Chemin de la racine au message
- `POST /api/messages/{id}/fork` - Créer une branche

### 4. Authentification

Support multi-provider:

**Email/Password**:
- `POST /api/auth/register` - Inscription
- `POST /api/auth/login` - Connexion (retourne JWT)
- `GET /api/auth/me` - Profil utilisateur

**OAuth** (Google, GitHub):
- `GET /api/auth/google` - Initier flux OAuth Google
- `GET /api/auth/google/callback` - Callback Google
- `GET /api/auth/github` - Initier flux OAuth GitHub
- `GET /api/auth/github/callback` - Callback GitHub

**Codes d'invitation**:
- `POST /api/auth/validate-invite` - Valider un code (accorde accès)

### 5. Chat IA

Deux modes: streaming (SSE) et non-streaming.

**Features**:
- Contexte multi-tours (path des messages parents)
- System prompt de workspace
- RAG: inclusion automatique des fichiers uploadés
- Canvas Tool: instructions pour écrire dans l'éditeur
- Extraction automatique d'artifacts (code blocks)
- Auto-titre après le premier message

**Endpoints**:
- `POST /api/chat` - Chat non-streaming
- `POST /api/chat/stream` - Chat avec streaming SSE

**Format SSE**:
```json
data: {"type": "meta", "user_message": {...}}
data: {"type": "chunk", "content": "fragment..."}
data: {"type": "done", "ai_message": {...}}
data: {"type": "error", "error": "message"}
```

### 6. Fichiers et Artifacts

**Upload de fichiers** (RAG):
- Stockage en MongoDB (limite 50KB par fichier)
- Inclusion automatique dans le contexte des conversations

**Artifacts**:
- Extraction automatique depuis réponses IA
- Types: `code`, `mermaid`, `svg`, `csv`, `json`
- Associés à un message spécifique

**Endpoints**:
- `POST /api/files/upload` - Upload un fichier
- `GET /api/files?workspace_id={id}` - Lister fichiers d'un workspace
- `DELETE /api/files/{id}` - Supprimer
- `GET /api/artifacts?workspace_id={id}` - Lister artifacts

### 7. Canvas

Éditeur de code collaboratif avec versioning:
- Contenu + langage
- Versions automatiques (snapshots)
- Association à workspace/conversation

**Endpoints**:
- `POST /api/canvas` - Créer un canvas
- `GET /api/canvas/{id}` - Récupérer
- `POST /api/canvas/{id}/versions` - Ajouter une version
- `GET /api/canvas/{id}/versions` - Lister versions
- `DELETE /api/canvas/{id}` - Supprimer

### 8. Visualisations

Génération automatique par IA:

**Mind Maps**:
- Analyse les conversations du workspace
- Génère nodes + links
- Cache avec option `force_refresh`

**Knowledge Graphs**:
- Extraction d'entités et relations
- Génère nodes + edges
- Cache avec option `force_refresh`

**Endpoints**:
- `POST /api/workspaces/{id}/mindmap?force_refresh=true`
- `POST /api/workspaces/{id}/knowledge-graph?force_refresh=true`
- `GET /api/workspaces/{id}/visualizations` - Lister toutes les viz

---

## Configuration

### Variables d'environnement

Créer un fichier `.env` à la racine du backend:

```bash
# BASE DE DONNÉES (REQUIS)
MONGO_URL=mongodb://localhost:27017
DB_NAME=synapsbranch

# JWT (REQUIS)
JWT_SECRET_KEY=votre-secret-key-tres-securisee
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=1440

# FRONTEND/CORS
FRONTEND_URL=http://localhost:3000
CORS_ORIGINS=http://localhost:3000,https://app.synapsbranch.xyz

# OAUTH GOOGLE (Optionnel)
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

# OAUTH GITHUB (Optionnel)
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=

# AWS BEDROCK (Optionnel)
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_BEDROCK_REGION=us-east-1

# OPENAI (Optionnel - fallback)
OPENAI_API_KEY=
OPENAI_ORG_ID=

# LLM
DEFAULT_LLM_MODEL=amazon.nova-pro-v1:0
```

### Génération de secrets

**JWT Secret Key**:
```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

**Codes d'invitation**:
```bash
python scripts/generate_invite_codes.py --count 10
```

---

## Déploiement Local

### Prérequis

- Python 3.11+
- MongoDB (local ou Atlas)
- (Optionnel) Credentials AWS Bedrock ou OpenAI

### Installation

```bash
# 1. Cloner le repository
git clone <url>
cd backend/backendsynapsbranch

# 2. Créer un environnement virtuel
python -m venv venv
source venv/bin/activate  # Linux/Mac
# .\venv\Scripts\activate  # Windows

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Configurer l'environnement
cp env.example .env
# Éditer .env avec vos valeurs

# 5. Démarrer MongoDB (si local)
mongod --dbpath ./data

# 6. Générer des codes d'invitation
python scripts/generate_invite_codes.py --count 5

# 7. Lancer le serveur
uvicorn server:app --reload --host 0.0.0.0 --port 8000
```

### Vérification

```bash
# Health check
curl http://localhost:8000/api/health
# {"status": "healthy"}

# Documentation interactive
# http://localhost:8000/docs
```

---

## Déploiement Railway

Railway détecte automatiquement FastAPI et configure le build.

### Étapes

1. **Créer un compte Railway**: https://railway.app

2. **Créer un nouveau projet**:
   - New Project → Deploy from GitHub repo
   - Sélectionner votre repository

3. **Ajouter MongoDB**:
   - Add service → Database → MongoDB
   - Railway génère automatiquement `MONGO_URL`

4. **Configurer les variables**:
   ```
   MONGO_URL=<auto-généré>
   JWT_SECRET_KEY=<générer avec secrets.token_urlsafe(64)>
   FRONTEND_URL=https://votre-frontend.vercel.app
   CORS_ORIGINS=https://votre-frontend.vercel.app
   AWS_ACCESS_KEY_ID=<vos credentials>
   AWS_SECRET_ACCESS_KEY=<vos credentials>
   OPENAI_API_KEY=<votre clé optionnelle>
   ```

5. **Générer des codes d'invitation**:
   ```bash
   # Localement
   python scripts/generate_invite_codes.py --count 10
   # Codes sauvegardés dans invite_codes.txt
   # Importer manuellement dans MongoDB
   ```

6. **Déployer**:
   - Railway build et deploy automatiquement
   - URL générée: `https://votre-app.up.railway.app`

### Fichiers de configuration

**`Procfile`**:
```
web: uvicorn server:app --host 0.0.0.0 --port $PORT
```

**`runtime.txt`**:
```
python-3.11.10
```

**`railway.json`**:
```json
{
  "$schema": "https://railway.app/railway.schema.json",
  "build": {
    "builder": "NIXPACKS"
  },
  "deploy": {
    "startCommand": "uvicorn server:app --host 0.0.0.0 --port $PORT",
    "restartPolicyType": "ON_FAILURE",
    "restartPolicyMaxRetries": 10
  }
}
```

---

## Déploiement AWS

### Option 1: AWS Elastic Beanstalk

**Avantages**: Gestion simplifiée, auto-scaling, load balancing.

#### Prérequis
- AWS CLI installé et configuré
- EB CLI: `pip install awsebcli`

#### Étapes

```bash
# 1. Initialiser EB
cd backend/backendsynapsbranch
eb init

# Sélectionner:
# - Region: us-east-1
# - Application name: synapsbranch-backend
# - Platform: Python 3.11
# - SSH: oui

# 2. Créer un fichier .ebextensions/python.config
mkdir .ebextensions
cat > .ebextensions/python.config << EOF
option_settings:
  aws:elasticbeanstalk:container:python:
    WSGIPath: server:app
  aws:elasticbeanstalk:environment:proxy:staticfiles:
    /static: static
EOF

# 3. Créer environnement
eb create synapsbranch-prod

# 4. Configurer les variables d'environnement
eb setenv MONGO_URL=<mongodb-atlas-url> \
         JWT_SECRET_KEY=<secret> \
         AWS_ACCESS_KEY_ID=<key> \
         AWS_SECRET_ACCESS_KEY=<secret> \
         FRONTEND_URL=https://app.synapsbranch.xyz

# 5. Déployer
eb deploy

# 6. Ouvrir dans le navigateur
eb open
```

#### MongoDB Atlas

Pour la base de données, utiliser MongoDB Atlas:
1. Créer un cluster: https://cloud.mongodb.com
2. Whitelist les IPs AWS Elastic Beanstalk
3. Copier la connection string

### Option 2: AWS ECS (Elastic Container Service)

Déploiement conteneurisé avec Docker.

#### Étapes

```bash
# 1. Build et push l'image Docker
docker build -t synapsbranch-backend .
docker tag synapsbranch-backend:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/synapsbranch-backend:latest
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/synapsbranch-backend:latest

# 2. Créer un cluster ECS
aws ecs create-cluster --cluster-name synapsbranch-cluster

# 3. Créer une task definition
# Utiliser la console AWS ou un fichier JSON

# 4. Créer un service
aws ecs create-service \
  --cluster synapsbranch-cluster \
  --service-name synapsbranch-service \
  --task-definition synapsbranch-task:1 \
  --desired-count 2 \
  --launch-type FARGATE

# 5. Configurer un Load Balancer (Application Load Balancer)
```

### Option 3: AWS Lambda + API Gateway

Pour une architecture serverless (plus complexe, nécessite adaptation).

#### Utiliser Mangum

```bash
pip install mangum
```

**Créer `lambda_handler.py`**:
```python
from mangum import Mangum
from server import app

handler = Mangum(app)
```

**Déployer avec SAM ou Serverless Framework**.

---

## Déploiement Docker

### Dockerfile

Créer `Dockerfile` à la racine du backend:

```dockerfile
# Image de base Python 3.11 slim
FROM python:3.11-slim

# Définir le répertoire de travail
WORKDIR /app

# Copier les fichiers de dépendances
COPY requirements.txt .

# Installer les dépendances
RUN pip install --no-cache-dir -r requirements.txt

# Copier le code de l'application
COPY . .

# Exposer le port
EXPOSE 8000

# Variables d'environnement par défaut (à override)
ENV MONGO_URL=mongodb://localhost:27017
ENV DB_NAME=synapsbranch
ENV JWT_SECRET_KEY=change-me-in-production

# Commande de démarrage
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Docker Compose

Créer `docker-compose.yml`:

```yaml
version: '3.8'

services:
  # Backend FastAPI
  backend:
    build: .
    ports:
      - "8000:8000"
    environment:
      - MONGO_URL=mongodb://mongo:27017
      - DB_NAME=synapsbranch
      - JWT_SECRET_KEY=${JWT_SECRET_KEY}
      - AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}
      - AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - FRONTEND_URL=http://localhost:3000
      - CORS_ORIGINS=http://localhost:3000
    depends_on:
      - mongo
    volumes:
      - .:/app
    command: uvicorn server:app --host 0.0.0.0 --port 8000 --reload

  # MongoDB
  mongo:
    image: mongo:7.0
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db
    environment:
      - MONGO_INITDB_DATABASE=synapsbranch

volumes:
  mongo_data:
```

### Commandes Docker

```bash
# Build l'image
docker-compose build

# Lancer les services
docker-compose up

# Lancer en arrière-plan
docker-compose up -d

# Voir les logs
docker-compose logs -f backend

# Arrêter
docker-compose down

# Supprimer les volumes
docker-compose down -v
```

### Production avec Docker

**`Dockerfile.prod`**:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Créer un utilisateur non-root
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Production: 4 workers Uvicorn
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

**Build et run**:
```bash
docker build -f Dockerfile.prod -t synapsbranch-backend:prod .
docker run -p 8000:8000 --env-file .env synapsbranch-backend:prod
```

---

## API Reference

### Endpoints Complets

#### Workspaces

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/api/workspaces` | Créer un workspace |
| GET | `/api/workspaces` | Lister tous les workspaces |
| GET | `/api/workspaces/{id}` | Récupérer par ID |
| PUT | `/api/workspaces/{id}` | Mettre à jour |
| DELETE | `/api/workspaces/{id}` | Supprimer (cascade) |

#### Conversations

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/api/conversations` | Créer |
| GET | `/api/conversations?workspace_id={id}` | Lister (filtre workspace) |
| GET | `/api/conversations?standalone=true` | Conversations sans workspace |
| GET | `/api/conversations/{id}` | Récupérer par ID |
| PUT | `/api/conversations/{id}` | Mettre à jour titre |
| DELETE | `/api/conversations/{id}` | Supprimer |
| GET | `/api/conversations/{id}/branches` | Lister branches |
| GET | `/api/conversations/{id}/tree` | Arbre de messages |

#### Messages

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/api/messages` | Créer un message |
| GET | `/api/messages?conversation_id={id}` | Lister |
| GET | `/api/messages?conversation_id={id}&branch_name={name}` | Filtrer par branche |
| GET | `/api/messages/{id}` | Récupérer par ID |
| GET | `/api/messages/{id}/path` | Chemin parent |
| POST | `/api/messages/{id}/fork` | Créer branche |
| DELETE | `/api/messages/{id}` | Supprimer |

#### Auth

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/api/auth/register` | Inscription email |
| POST | `/api/auth/login` | Connexion email |
| GET | `/api/auth/me` | Profil utilisateur |
| GET | `/api/auth/google` | OAuth Google (redirect) |
| GET | `/api/auth/google/callback` | Callback Google |
| GET | `/api/auth/github` | OAuth GitHub (redirect) |
| GET | `/api/auth/github/callback` | Callback GitHub |
| POST | `/api/auth/validate-invite` | Valider code invitation |

#### Chat

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/api/chat` | Chat non-streaming |
| POST | `/api/chat/stream` | Chat streaming (SSE) |

#### Fichiers & Artifacts

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/api/files/upload` | Upload fichier |
| GET | `/api/files?workspace_id={id}` | Lister fichiers |
| DELETE | `/api/files/{id}` | Supprimer fichier |
| GET | `/api/artifacts?workspace_id={id}` | Lister artifacts |

#### Canvas

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/api/canvas` | Créer canvas |
| GET | `/api/canvas/{id}` | Récupérer |
| POST | `/api/canvas/{id}/versions` | Ajouter version |
| GET | `/api/canvas/{id}/versions` | Lister versions |
| DELETE | `/api/canvas/{id}` | Supprimer |

#### Visualisations

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/api/workspaces/{id}/mindmap` | Générer mind map |
| POST | `/api/workspaces/{id}/knowledge-graph` | Générer knowledge graph |
| GET | `/api/workspaces/{id}/visualizations` | Lister visualisations |

### Authentification

Tous les endpoints (sauf `/auth/*` et `/health`) nécessitent un token JWT.

**Header**:
```
Authorization: Bearer <token>
```

**Exemple**:
```bash
curl -H "Authorization: Bearer eyJhbGc..." http://localhost:8000/api/workspaces
```

---

## Troubleshooting

### Erreur: Module 'fastapi' not found

```bash
pip install -r requirements.txt
```

### Erreur: MongoDB connection refused

Vérifier que MongoDB est démarré:
```bash
# Local
mongod

# Docker
docker-compose up mongo
```

### Erreur: JWT secret key not set

Définir dans `.env`:
```bash
JWT_SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(64))")
```

### Erreur CORS

Vérifier `CORS_ORIGINS` dans `.env`:
```bash
CORS_ORIGINS=http://localhost:3000,https://app.synapsbranch.xyz
```

---

## Ressources

- **Documentation FastAPI**: https://fastapi.tiangolo.com
- **MongoDB Motor**: https://motor.readthedocs.io
- **AWS Bedrock**: https://docs.aws.amazon.com/bedrock
- **Pydantic**: https://docs.pydantic.dev
- **Railway**: https://docs.railway.app

---

**Dernière mise à jour**: 2025-12-10  
**Version**: 2.0.0
