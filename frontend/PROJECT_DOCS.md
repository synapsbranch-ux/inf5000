<!-- Author: Joseph Samuel Jonathan -->

# Analyse du Codebase SynapsBranch (Frontend)

## 1. Vue d'ensemble
Ce projet est une application web React moderne ("SynapsBranch") conçue comme un espace de travail assisté par AI. Elle intègre des fonctionnalités de chat avancé, de gestion de "canvas" pour la génération de code/contenu, de visualisation de connaissances (graphes, mindmaps) et de gestion de fichiers.

**Stack Technique :**
- **Core Framework :** React 19, Create React App (via Craco).
- **Langage :** JavaScript (ES6+).
- **State Management :** Zustand (avec persistance locale).
- **Styling :** Tailwind CSS, Shadcn UI (Radix Primitives), Lucide React.
- **Réseau :** Axios.
- **Visualisation :** Recharts, Mermaid, React Flow (impliqué par les graphes), React Syntax Highlighter.

## 2. Architecture & Structure

```
src/
├── components/       # Interface Utilisateur (UI)
│   ├── ui/           # Composants de base (Boutons, Inputs, Dialogs...)
│   ├── canvas/       # Composants liés à l'éditeur de code/artefacts
│   └── ...           # Composants fonctionnels (ChatView, Sidebar, etc.)
├── store/            # Gestion d'état global
│   ├── useStore.js   # Store principal (Auth, Workspace, Chat)
│   └── useCanvasStore.js # Store dédié aux artefacts/canvas
├── lib/              # Utilitaires (clsx/tailwind-merge)
├── hooks/            # Hooks personnalisés
└── App.js            # Point d'entrée, Routing et Layout global
```

## 3. Fonctionnalités Principales & Logique

### 🔐 Authentification & Sécurité
- **Double Système :** Supporte OAuth (Google/GitHub) et une liste d'attente via Code d'Invitation.
- **Protected Routes :** Le composant `ProtectedRoute` vérifie `isAuthenticated` ET `access_granted`. Si l'utilisateur est connecté mais n'a pas validé de code d'invitation, il est redirigé vers `/invite`.
- **Persistance :** Le token JWT est stocké dans le `localStorage` et automatiquement attaché aux headers Axios.

### 💬 Système de Chat & Streaming "Agentic"
La fonctionnalité la plus complexe réside dans `sendMessage` (`useStore.js`) :
1. **Streaming Custom :** Utilise `fetch` avec `ReadableStream` pour lire la réponse de l'AI caractère par caractère.
2. **Protocole de Canvas :** Le frontend parse le flux pour détecter des balises spéciales `<canvas lang="...">`.
   - **Détection :** Quand la balise ouvrante est trouvée, le mode "Canvas" s'active.
   - **Routing :** Le contenu entre les balises est détourné du chat et envoyé vers `useCanvasStore` pour un affichage en temps réel dans l'éditeur de code (le "Canvas").
   - **Placeholder :** Une référence `[CANVAS_ARTIFACT:lang]` est insérée dans le chat.
   - **Sauvegarde :** À la fermeture de la balise, l'artefact est sauvegardé via l'API.
3. **Branching :** Supporte la création de branches de conversation (type Git) pour explorer différentes directions.

### 📂 Gestion de Workspaces (Espaces de Travail)
- **Organisation :** Les conversations et fichiers sont cloisonnés par "Workspace".
- **RAG (Retrieval Augmented Generation) :** Upload de fichiers via `/files/upload` pour donner du contexte à l'AI.
- **Visualisations :**
  - **Knowledge Graph :** Vue en graphe des relations entre concepts.
  - **Mind Map :** Vue heuristique.
  - **Git Graph :** Visualisation de l'arbre de conversation (branches).

### 🎨 Interface Utilisateur
- **Thème :** Support Dark/Light mode, persistant.
- **Composants Riches :** Utilisation intensive de composants interactifs (Dialogues, Popovers, Toasts via Sonner).
- **Layout :** Sidebar rétractable, zone principale flexible (mode Chat ou mode Workspace).

## 4. Points d'Attention Techniques
- **React 19 Compatibility :** Utilisation de `--legacy-peer-deps` nécessaire pour certaines librairies tierces.
- **Dépendance Backend :** Le frontend est très couplé à l'API backend (`REACT_APP_BACKEND_URL`). Il attend des endpoints spécifiques pour l'Auth, le Chat (`/chat/stream`), et les Workspaces.
- **Gestion d'Erreurs :** Le store gère les erreurs 401/403 en déconnectant l'utilisateur, mais tente de préserver la session si le fetch user échoue initialement sans erreur d'auth.
