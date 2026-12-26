# Documentation technique — NarrativeLens

Ce document rassemble l’architecture, la configuration, les services optionnels, l’entraînement du reranker, le banc d’essai et l’exploitation de NarrativeLens. Pour une prise en main rapide, consultez [README.md](../README.md).

## Architecture

```mermaid
flowchart LR
  UI[React : question + image facultative] --> API[FastAPI : validation et limites]
  API --> VLM[VLM Ollama optionnel : observations]
  API --> WF[Workflow LangGraph optionnel]
  WF --> TXT[BM25 + embeddings locaux]
  WF --> VIS[Embeddings visuels CLIP optionnels]
  TXT --> FUSION[Fusion RRF / reranking]
  VIS --> FUSION
  FUSION --> CHECK[Evidence checker + SpoilerPolicy]
  CHECK --> ANSWER[Réponse et citations vérifiées]
  API --> MCP[Outils MCP optionnels : données utilisateur]
  MCP --> APPROVAL[Approbation explicite avant annotation]
  TXT --> GRAPH[Neo4j facultatif + graphe local]
```

Les observations d’image guident la recherche mais ne deviennent pas des faits sans preuve retrouvée dans les passages du livre. La règle centrale anti-spoiler (`SpoilerPolicy`) s’applique aux passages, aux relations du graphe et aux visuels récupérés.

Documentation détaillée par sous-système :
- [docs/architecture.md](architecture.md)
- [docs/multimodal-rag.md](multimodal-rag.md)
- [docs/langgraph-workflow.md](langgraph-workflow.md)
- [docs/mcp.md](mcp.md)
- [docs/security.md](security.md)
- [docs/reranker-training.md](reranker-training.md)
- [docs/evaluation.md](evaluation.md) et [docs/evaluation-results.md](evaluation-results.md)
- [docs/operations.md](operations.md)

## Installation détaillée et extras

Prérequis : Python 3.11+, Node.js 20+, npm et Ollama (optionnel en mode API). Sous PowerShell :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
ollama pull qwen3.5:9b
ollama pull qwen3-embedding:0.6b
literary-library embeddings
```

Extras définis dans `pyproject.toml` (leur absence ne bloque pas le démarrage du serveur) :
- `.[dev]` : `pytest`
- `.[visual]` : `sentence-transformers` + `Pillow` (embeddings visuels CLIP)
- `.[ocr]` : `pytesseract` + `Pillow` (nécessite également Tesseract OCR installé sur le système et présent dans `PATH` ; l’OCR ne s’applique qu’aux pages PDF sans texte exploitable lorsque `OCR_ENABLED=true`)
- `.[orchestration]` : `langgraph` + `langchain-core` (sinon un chemin Python direct compatible est utilisé)
- `.[mcp]` : SDK `mcp` pour le serveur stdio
- `.[training]` : `sentence-transformers` + `torch` (embeddings sans Ollama et entraînement/exécution du reranker cross-encoder)

```powershell
# Exemple : activer les embeddings visuels et l’OCR
python -m pip install -e ".[visual]"
$env:VISUAL_EMBEDDINGS = "clip"
python -m pip install -e ".[ocr]"
$env:OCR_ENABLED = "true"
```

## Lancer l’application

Lanceur combiné (réutilise les serveurs déjà actifs ; `Ctrl+C` arrête uniquement ceux qu’il a démarrés) :

```powershell
python scripts/dev.py
```

Lancement séparé :

```powershell
# Terminal 1 (racine du dépôt)
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000

# Terminal 2
cd web
npm install
npm run dev
```

Interface de développement : `http://127.0.0.1:5173`. Schémas FastAPI : `http://127.0.0.1:8000/docs`.

Version compilée servie directement par FastAPI :

```powershell
cd web
npm run build
cd ..
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

## Choix du modèle : local ou API

Le modèle local par défaut est `OLLAMA_MODEL=qwen3.5:9b` (6,6 Go, texte et images ; utilisé aussi par `VLM_MODEL`), accompagné de `OLLAMA_EMBED_MODEL=qwen3-embedding:0.6b`. L’ensemble tient dans une carte graphique de 12 à 16 Go. Sur une machine plus modeste, `OLLAMA_MODEL=qwen3.5:4b-q4_K_M` reste utilisable mais produit des réponses nettement moins fiables (voir [docs/evaluation-results.md](evaluation-results.md)).

### API compatible OpenAI (facultative)

Si `LLM_API_KEY` est définie dans `.env`, l’interface permet de choisir entre le modèle local et l’API (préférence mémorisée dans le navigateur). Seuls les passages envoyés pour rédiger la réponse quittent la machine ; l’index, la recherche, les embeddings et la vérification des citations restent locaux. L’interface signale clairement l’usage d’une API externe.

Toute API compatible OpenAI convient ; par défaut Mistral :

```env
LLM_API_KEY=votre-cle
LLM_API_BASE_URL=https://api.mistral.ai/v1
LLM_API_MODEL=mistral-small-latest
```

Autres variables API utiles (voir `.env.example`) : `LLM_API_REASONING_EFFORT`, `LLM_API_REASONING_RESERVE` (défaut `1024`), `LLM_API_MAX_RETRIES` (défaut `4`, nouvelles tentatives sur HTTP 429/503 dans le budget temps de la requête).

### Mode API sans Ollama

Une clé d’API ne remplace que la génération de texte : la recherche par sens a toujours besoin d’embeddings. Sans Ollama ni fournisseur d’embeddings local, la recherche retombe sur les mots-clés (BM25) uniquement, ce qui empêche de retrouver des passages lorsqu’une question en français porte sur un livre en anglais.

Sur un poste sans Ollama, calculez les embeddings dans l’application avec `sentence-transformers` et remplacez le reclassement par LLM par le reranker entraîné :

```powershell
python -m pip install -e ".[training]"
```

```env
EMBEDDING_PROVIDER=sentence_transformers
ST_EMBED_MODEL=Qwen/Qwen3-Embedding-0.6B
RERANKER_PROVIDER=trained
RAG_LLM_RERANK=false
REQUEST_TIMEOUT_SECONDS=600
```

Le premier lancement télécharge `Qwen/Qwen3-Embedding-0.6B` (environ 1,2 Go) puis indexe les livres. Sous Windows, si l’installation de `torch` échoue avec une erreur de chemin trop long (*Filename too long*), créez l’environnement virtuel dans un chemin court (par exemple `C:\nl\venv`).

Sur l’offre gratuite Groq, préférez un modèle sans limite trop basse ou désactivez le raisonnement caché (`LLM_API_REASONING_EFFORT=none`, par exemple avec `qwen/qwen3.8-27b`) : un modèle à raisonnement soumis à une limite de 8 000 jetons/min provoque des attentes importantes.

## Authentification et comptes

Activez l’authentification dans `.env` :

```env
AUTH_ENABLED=true
JWT_SECRET=...          # 32 caractères aléatoires minimum
APPROVAL_SECRET=...     # optionnel, clé distincte pour les jetons d’approbation
AUTH_OPEN_REGISTRATION=false
```

Générer une clé temporaire sous PowerShell :

```powershell
$env:JWT_SECRET = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
```

Comportement :
- Le premier compte créé devient administrateur (`admin`), puis l’inscription publique se ferme par défaut (`AUTH_OPEN_REGISTRATION=false`).
- Routes API : `/api/auth/register` et `/api/auth/login`.
- Rôles : `user` (lecteur) et `admin` (administrateur). Un administrateur crée les comptes, change les rôles, réinitialise les mots de passe et désactive les comptes (fermeture immédiate des sessions). Cinq échecs de connexion déclenchent un blocage de 15 minutes.
- Les livres privés restent isolés par utilisateur sauf partage explicite par leur propriétaire.

## Catalogues et import multimodal

- **Project Gutenberg** : le catalogue (`pg_catalog.csv.gz`, environ 80 000 entrées) est téléchargé une fois, mis en cache dans `data/library/catalog/` et rafraîchi chaque semaine ; la recherche reste fonctionnelle même si le miroir `GUTENDEX_BASE_URL` est indisponible. Les embeddings d’un nouveau livre sont calculés en arrière-plan pendant que BM25 et la reformulation de requête répondent déjà.
- **Wikisource** : pour une recherche en français, l’API MediaWiki est interrogée et ses textes sont proposés en priorité (assemblage automatique des sous-pages de chapitres/livres).
- **Open Library** : les œuvres protégées apparaissent comme fiches sans texte téléchargeable.
- **Import de fichiers** : EPUB, PDF (texte, avec conservation des numéros de pages physiques), DOCX, TXT et Markdown. Les images extraites sont stockées dans `data/library/visuals` et leurs métadonnées dans `data/processed/*.visuals.json`. Pour une bande dessinée, chaque page image est traitée comme unité visuelle (sans segmentation de cases).
- **Questions avec image** : JPG, PNG ou WebP (`MAX_IMAGE_BYTES=10485760`, soit 10 Mo par défaut). Le VLM local est configuré par `VLM_PROVIDER` et `VLM_MODEL`. Sans VLM, la question textuelle est tout de même traitée. La recherche par similarité visuelle s’active avec l’extra `.[visual]` et `VISUAL_EMBEDDINGS=clip` (cache dans `data/library/visual_embeddings`).

## Services optionnels

- **Neo4j** : facultatif ; le graphe local fonctionne sans lui. Pour l’activer, définissez `NEO4J_PASSWORD` et `NEO4J_ENABLED=true` dans `.env`, puis lancez `docker compose up -d neo4j`.
- **Qdrant et PostgreSQL** : les variables `QDRANT_*` et `POSTGRES_*` dans `.env.example` sont réservées pour une évolution future et ne participent pas au runtime actuel. Le stockage reste sur le système de fichiers local.
- **MLflow** : `MLFLOW_ENABLED=true` (avec `MLFLOW_TRACKING_URI` et `pip install mlflow`) journalise les entraînements du reranker.
- **Ollama** : prévu pour tourner sur la machine hôte (y compris lorsque l’application est dans Docker), afin d’éviter les contraintes GPU de Docker sous Windows.

## Serveur MCP et annotations

Après `python -m pip install -e ".[mcp]"`, le serveur stdio s’exécute avec :

```powershell
narrativelens-mcp
```

Variables dédiées : `NARRATIVELENS_DATA_DIR` (défaut `data`) et `NARRATIVELENS_USER_ID` (défaut `local`). Il expose la lecture de progression, des métadonnées et des annotations, ainsi que la préparation puis la sauvegarde d’annotations. La sauvegarde exige un jeton d’approbation lié au texte exact et aux preuves citées (toute modification impose une nouvelle préparation). FastAPI appelle le serveur MCP stdio lorsque `MCP_TRANSPORT=stdio` ; un chemin direct reste disponible.

## Reranker cross-encoder fine-tuné

Par défaut, `RERANKER_PROVIDER=diversify` applique une diversification déterministe, et `RAG_LLM_RERANK=true` utilise le modèle de langue pour reclasser les 20 meilleurs candidats.

Le cross-encoder multilingue fine-tuné (`mmarco-mMiniLMv2-L12-H384`, environ 470 Mo) peut remplacer le reclassement par LLM sans appel au modèle de génération :

```powershell
python scripts/download_reranker.py
```

Le script télécharge l’archive de la release `v0.3.0`, vérifie son empreinte SHA-256 et l’installe dans `models/reranker`. Pour l’activer seul (sans reclassement LLM) dans `.env` :

```env
RERANKER_PROVIDER=trained
RERANKER_PATH=models/reranker
RAG_LLM_RERANK=false
```

Résultats mesurés localement le 26 décembre 2026 sur 647 exemples disjoints de Kafka (détails dans [docs/reranker-training.md](reranker-training.md)) :
- Livre de test jamais vu (*Crime and Punishment*, 66 questions) : premier rang passé de **66,7 % à 83,3 %** (+16,7 pts), MRR de **0,790 à 0,912** (latence CPU : **1 288 ms** pour 20 candidats).
- Banc Kafka (41 questions, embeddings locaux `qwen3-embedding:0.6b`) : passage de référence dans les 4 retenus passé de **46 %** (diversification) et **51 %** (modèle de base) à **56 %** (fine-tuné, MRR **0,46**).

Scripts pour générer des données, réentraîner et comparer :

```powershell
python training/generate_synthetic.py --download-only --books 1342:en,1400:en,345:en,174:en,84:en,2554:en,14155:fr,5711:fr,4650:fr,2610:en
python training/curated_examples.py
python training/generate_synthetic.py --backend local --model qwen3.5:9b --per-book 60 --output data/training/synthetic.jsonl
python training/train_reranker.py data/training/synthetic.jsonl data/training/curated_literary_qa.jsonl --output models/reranker --epochs 3 --batch-size 8
python training/evaluate_on_scenarios.py --backend local --systems diversify,cross_encoder,trained
```

Les scripts `training/build_dataset.py`, `training/evaluate_reranker.py` et `python -m rag.evaluate` restent également disponibles.

## Classifieur local d’intention, anti-spoiler et anti-injection

Un second modèle léger (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, 118 M de paramètres) classe chaque question parmi 7 intentions (`textual`, `relationship`, `character`, `theme`, `timeline`, `spoiler_ending`, `prompt_injection`) avant la recherche et le garde-fou anti-spoiler (`src/classification/intent_classifier.py`).

Variables `.env` :

```env
CLASSIFIER_PROVIDER=auto      # auto | trained | heuristic
CLASSIFIER_PATH=models/intent_classifier
```

En l’absence de checkpoint ou de `torch`/`transformers`, il bascule automatiquement sur des règles déterministes françaises/anglaises. Résultats mesurés le 26 décembre 2026 sur 224 questions de test jamais vues (détails dans [docs/intent-classifier-training.md](intent-classifier-training.md)) :
- Macro-F1 : **0,260** (vraies règles moteur) → **0,551** (règles de secours) → **0,823** (fine-tuné ; exactitude **82,1 %**).
- `spoiler_ending` : F1 **0,93** · `prompt_injection` : F1 **0,90** (précision **1,00**) · Latence CPU : **8,55 ms/question**.
- Audit faux positifs sur les 44 questions légitimes du banc d’essai : **0 alerte**.

L’état et les métriques des deux modèles locaux sont exposés par `/api/health` (`trained_models`) et affichés dans **Réglages → État technique**.

## Banc d’essai et évaluation

La page **Tests de qualité** de l’interface rejoue les 76 scénarios annotés par le même pipeline que les questions utilisateur. En ligne de commande :

```powershell
python -m evaluation validate              # vérifie que chaque extrait témoin existe mot pour mot et respecte la limite de chapitre
python -m evaluation run                   # exécute les 76 scénarios en local et enregistre le résultat
python -m evaluation run --backend api     # même exécution avec l’API configurée (LLM_API_KEY)
```

Score de référence mesuré en local avec `qwen3.5:9b` : **61/76** (100 % sur anti-spoiler, hors corpus, fausses prémisses et injections). Voir [docs/evaluation.md](evaluation.md) et [docs/evaluation-results.md](evaluation-results.md).

## Exploitation et Docker

- Profil de production (authentification obligatoire, reranker monté en lecture seule, healthcheck, rotation des journaux) :

```powershell
docker compose --env-file .env -f compose.prod.yml up --build -d
```

- Profil de démonstration : `compose.demo.yml` (Ollama sur l’hôte).
- Sauvegardes vérifiées par SHA-256 (`scripts/backup.py`) :

```powershell
python scripts/backup.py create
python scripts/backup.py verify backups/narrativelens-<date>.zip
python scripts/backup.py restore backups/narrativelens-<date>.zip
```

Guide administrateur complet : [docs/operations.md](operations.md).

## Tests et vérifications

```powershell
python -m pytest -q
cd web
npm run build
```

Les tests Python simulent les fournisseurs d’image et ne nécessitent ni VLM, ni CLIP, ni Neo4j. Les appels réels exigent les modèles correspondants dans Ollama ou une clé d’API valide.

## Structure du dépôt

- `src/ingestion` : chargeurs de formats, extraction visuelle, OCR optionnel et découpage (`RAG_CHUNK_SIZE=240`, `RAG_CHUNK_OVERLAP=40`).
- `src/retrieval` : BM25, embeddings, graphe, `SpoilerPolicy`, recherche visuelle et fusion RRF.
- `src/vision` : fournisseur VLM et observations visuelles structurées.
- `src/reranking`, `src/classification`, `training` : reranker cross-encoder, classifieur d’intention/anti-spoiler/anti-injection, génération de données et entraînement.
- `src/workflows` : workflow LangGraph optionnel et chemin Python direct.
- `src/mcp_server`, `src/security` : serveur MCP, approbation par jeton, comptes et authentification JWT.
- `src/rag`, `src/catalog`, `src/graph`, `src/storage` : moteur RAG, catalogues, graphe et stockage local.
- `src/evaluation` : scénarios annotés et exécuteur du banc d’essai.
- `app/api.py` : API FastAPI.
- `web/src` : interface React/TypeScript.
- `tests` : suite `pytest`.

## Limites connues

- Qdrant et PostgreSQL ne sont pas raccordés au runtime ; MLflow ne suit que les entraînements.
- Les comptes sont stockés localement (PBKDF2, jetons HS256) ; les compteurs d’échecs de connexion sont en mémoire et un seul processus applicatif est pris en charge.
- Les routes de conversation bornent les appels modèle (`MAX_MODEL_CALLS_PER_REQUEST`), les appels MCP (`MAX_MCP_CALLS_PER_REQUEST`), le délai (`REQUEST_TIMEOUT_SECONDS`) et la concurrence (`MAX_CONCURRENT_INFERENCE`). Les appels locaux bloquants ne sont pas interrompus de force.
- La section « Voix et style » d’une fiche est fréquemment rejetée par la vérification avec le modèle 9B ; l’interface affiche alors les extraits consultés et les statistiques comptées.
- Les jeux d’entraînement du reranker (587 synthétiques + 60 `curated-audit`) et du classifieur d’intention sont produits ou vérifiés avec l’aide d’IA ; des exemples annotés à la main par des lecteurs humains restent à ajouter.
- Les relations du graphe portent principalement sur les personnages extraits du texte.

## Documents complémentaires du projet

- [Audit d’alignement](project-alignment.md)
- [Profil de démonstration](demo-profile.md)
- [Guide de présentation librairie](soutenance-librairie.md)
