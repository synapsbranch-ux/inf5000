<!-- Author: Joseph Samuel Jonathan -->

# Guide de Déploiement SynapsBranch (Frontend)

Ce guide détaille les procédures pour déployer le frontend sur différents environnements.

---

## 💻 1. Déploiement Local

Pour développer ou tester localement.

### Prérequis
- Node.js (v20+)
- npm ou yarn

### Installation
Le projet utilise des dépendances spécifiques qui peuvent nécessiter des flags de compatibilité.

Utilisez **exactement** cette commande pour installer les dépendances (comme demandé) :

```bash
yarn --install force add ajv@8 ajv-keywords@5 remark-gfm rehype-highlight highlight.js --legacy-peer-deps
```

*Note : Si vous utilisez npm, la commande équivalente serait `npm install ajv@8 ajv-keywords@5 remark-gfm rehype-highlight highlight.js --legacy-peer-deps`.*

### Configuration (.env)
Créez un fichier `.env` à la racine :

```env
REACT_APP_BACKEND_URL=http://localhost:8000
```

### Lancement
```bash
npm start
# ou
yarn start
```
L'application sera accessible sur `http://localhost:3000`.

---

## 🐳 2. Déploiement Docker

Le projet inclut un `Dockerfile` optimisé (multi-stage build avec Nginx).

### Build de l'image
```bash
docker build -t synapsbranch-frontend .
```

### Lancement du conteneur
```bash
docker run -p 3000:80 -e PORT=80 -e REACT_APP_BACKEND_URL=https://api.votre-site.com synapsbranch-frontend
```
L'application sera accessible sur `http://localhost:3000`.

---

## 🚆 3. Déploiement sur Railway

Railway est la plateforme recommandée pour ce projet.

### Méthode Rapide (CLI)
1. Installez la CLI : `npm i -g @railway/cli`
2. Connectez-vous : `railway login`
3. Dans le dossier du projet : `railway init`
4. Déployez : `railway up`

### Configuration requise sur Railway
Ajoutez ces variables d'environnement dans le dashboard de votre projet Railway :

- `REACT_APP_BACKEND_URL` : L'URL de votre backend (ex: `https://backend-production.up.railway.app`)
- `PORT` : Railway le définit automatiquement, mais Nginx est configuré pour l'écouter.

*Le fichier `railway.json` et le `Dockerfile` sont déjà configurés pour gérer le port dynamiquement.*

---

## ☁️ 4. Déploiement sur AWS (Amazon Web Services)

Plusieurs options s'offrent à vous. La plus simple et performante pour une SPA (Single Page App) est **S3 + CloudFront**.

### Option A : AWS Amplify (Recommandé pour la simplicité)
1. Allez dans la console AWS Amplify.
2. Cliquez sur "Create new app" -> "Host web app".
3. Connectez votre repository GitHub.
4. Dans les paramètres de build, Amplify détectera React.
   - Assurez-vous d'ajouter `--legacy-peer-deps` dans la commande de build si nécessaire.
   - Ajoutez `REACT_APP_BACKEND_URL` dans les variables d'environnement de l'interface Amplify.
5. Déployez.

### Option B : S3 + CloudFront (Manuel)
1. **Build :**
   ```bash
   export REACT_APP_BACKEND_URL=https://api.votre-backend.com
   npm run build
   ```
2. **S3 (Stockage) :**
   - Créez un bucket S3 (ex: `mon-app-frontend`).
   - Désactivez "Block all public access" (ou utilisez une Origin Access Identity via CloudFront pour plus de sécurité).
   - Uploadez le contenu du dossier `build/` dans ce bucket.
   - Activez "Static website hosting" dans les propriétés du bucket.
3. **CloudFront (CDN & HTTPS) :**
   - Créez une distribution CloudFront.
   - Origine : Votre bucket S3.
   - Viewer Protocol Policy : "Redirect HTTP to HTTPS".
   - **Indispensable pour React Router :** Configurez les pages d'erreur personnalisées (Error Pages) :
     - Code: 404 -> Response Page Path: `/index.html` -> Response Code: 200.
     - Code: 403 -> Response Page Path: `/index.html` -> Response Code: 200.

---

## ⚠️ Notes Importantes pour tous les environnements

1. **Variables d'Environnement :** `REACT_APP_BACKEND_URL` est crucial. Sans elle, le frontend ne pourra pas communiquer avec l'API.
2. **CORS :** Assurez-vous que votre **Backend** autorise l'URL de votre frontend (ex: `https://mon-app.up.railway.app`) dans ses règles CORS.
3. **OAuth :** N'oubliez pas de mettre à jour les "Authorized redirect URIs" dans vos consoles Google/GitHub developer pour inclure l'URL de production :
   - `https://votre-domaine.com/auth/callback`
