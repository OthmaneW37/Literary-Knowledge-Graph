# NarrativeLens

**L’atelier de lecture, de conseil client au comptoir et de cartons « Coup de cœur » pour les librairies indépendantes**

## L’offre pour les librairies

**Le problème.** À chaque rentrée littéraire, une librairie indépendante reçoit plusieurs centaines de services de presse numériques (EPUB, PDF) en quelques semaines. Une équipe de 2 à 6 libraires ne peut pas tout lire intégralement avant la mise en table, alors qu’au comptoir les clients demandent des conseils sur mesure (*« Un roman court et tendu en huis clos, moins de 2 h de lecture »*, *« Un conte philosophique vif en français »*) sans jamais vouloir se faire divulgâcher l’intrigue. Par ailleurs, les services de presse avant parution sont confiés sous embargo : il est exclu de les téléverser sur des IA grand public qui réutilisent les textes.

**La solution.** NarrativeLens fonctionne en circuit fermé dans la librairie (sur un mini-serveur en arrière-boutique avec Ollama, ou en mode hybride sans Ollama avec embeddings locaux + API européenne souveraine) et garantit **zéro hallucination** : chaque réponse, conseil ou question d’entretien est adossé à un extrait cité mot pour mot et vérifié sur le texte.

- **Comptoir client (`I. Comptoir & Rayon` → *Comptoir & Cartons*)** : le libraire saisit l’envie d’un client en caisse, filtre par durée de lecture réelle ou parmi les *Coups de cœur* de l’équipe, et obtient en moins d’une seconde les titres les plus pertinents parmi **tout le fonds actif**, avec extraits et argumentaire comparatif garantis **sans spoiler** (limités au premier tiers du livre).
- **Cartons « Coup de cœur » imprimables & Rencontres auteurs** : extraction automatique de 5 citations d’accroche vérifiées dans les chapitres 1–2, rédaction ou suggestion d’un mot signé par le libraire, aperçu grandeur nature et **impression PDF isolée du carton Bristol** prêt pour la table. Pour les soirées dédicaces, génération de **4 questions d’entretien sourcées**.
- **Suivi des services de presse (`I. Comptoir & Rayon` → *Rayonnage SP*)** : pilotage collectif partagé par toute l’équipe de la rentrée littéraire (`SP à lire`, `En lecture`, `♥ Coup de cœur`, `En rayon`), classement par rayon/table, étiquettes de conseil et partage interne des épreuves sous embargo.
- **Atelier de lecture (`II. Atelier de lecture`)** : Cahier multimodal, Fiche de lecture, Planche des personnages (graphe dessiné à l’encre de Chine), Feuillets et Concordance, avec indicateurs comptés mécaniquement sur le texte (mots, temps de lecture à 250 mots/min, chapitres, longueur des phrases, part de dialogue).
- **Qualité & Équipe (`IV. Qualité & Équipe`)** : gestion des comptes d’équipe (`admin`/`user`, inscription fermée par défaut, blocage de 15 min après cinq échecs), Colophon technique et banc d’essai intégré.
- **Reranker cross-encoder fine-tuné** : modèle multilingue adapté à la littérature qui reclasse les passages localement en 0,8 s sans appel au LLM ; sur le livre de test jamais vu, le premier rang passe de **78,6 % à 91,4 %** (+12,8 pts), et sur le banc Kafka, le passage de référence entre dans les 4 retenus pour **63 %** des questions contre **44 %** par défaut ([détails](docs/reranker-training.md)).
- **Exploitation** : profil Docker de production (`compose.prod.yml`), sauvegarde et restauration vérifiées par SHA-256 (`scripts/backup.py`), guide administrateur ([docs/operations.md](docs/operations.md)).
- **Double mode `Librairie | Lecteur`** : un basculeur discret en haut de l’écran permet de passer instantanément de l’atelier professionnel (**Librairie** : Comptoir, Cartons Bristol, Rayonnage SP, Qualité & Équipe) à un compagnon de lecture épuré (**Lecteur** : Cahier sans spoiler, Feuillets, Planche des personnages, Ma bibliothèque et Catalogue libre), sur exactement le même moteur vérifié.
- **Qualité mesurée (`IV. Qualité & Équipe` → *Épreuves*)** : banc d’essai de 76 scénarios (61/76 réussis sur Qwen 3.5 9B, 100 % sur anti-spoiler, hors corpus, fausses prémisses et injections), 198 tests Python et 24 tests JavaScript.

**Pour qui.** Librairies indépendantes (conseil au comptoir, suivi des services de presse, tables thématiques, rencontres auteurs), et par extension comités de lecture de maisons d’édition et agents littéraires.

**Modèle économique envisagé** (hypothèses de présentation, pas de tarifs constatés) :

| Poste | Forme |
| --- | --- |
| Abonnement annuel | par librairie (paliers 1–3 postes ou 4–10 postes), incluant mises à jour du moteur et du reranker |
| Mise en service | installation sur mini-serveur local ou en mode API sans GPU, création des comptes d’équipe |
| Matériel | mini-PC GPU 12–16 Go (Qwen 3.5 9B en local, coût marginal nul) ou PC de caisse existant en mode API souveraine (Mistral) |
| Support | maintenance, sauvegardes planifiées et adaptation éventuelle du reranker au fonds |

En mode local, le coût par service de presse analysé se limite à l’électricité du serveur : pas de facturation au mot ni de fuite d’épreuves sous embargo.

**Local ou API, au choix.** Sur un poste sans carte graphique, le modèle local est lent. Si une clé d’API est configurée, la barre latérale propose un choix **Modèle : Local (confidentiel) / API (plus rapide)**, mémorisé dans le navigateur. Avec l’API, seuls les passages envoyés au modèle quittent la machine : l’index, la recherche et les embeddings restent locaux, et la vérification des citations s’applique de la même façon. L’interface signale le mode API (barre du haut et pied de fiche), puisqu’un manuscrit inédit ne devrait pas en principe y passer. Toute API compatible OpenAI convient ; par défaut Mistral (hébergée en Europe) :

```powershell
# dans .env
LLM_API_KEY=ta-clé
LLM_API_BASE_URL=https://api.mistral.ai/v1
LLM_API_MODEL=mistral-small-latest
```

**Mode API sans Ollama.** La clé d’API ne remplace que le modèle qui rédige : la recherche a toujours besoin des embeddings. Sans Ollama, ils ne sont pas calculés et la recherche se réduit aux mots-clés (BM25). Une question en français sur un livre anglais (« Comment s’appelle le personnage principal ? » sur *Metamorphosis*) ne trouve alors aucun passage, et chaque réponse revient en quelques secondes avec « Je n’ai pas trouvé de preuve vérifiable ». Sur un poste sans Ollama, calcule les embeddings dans l’application et remplace le reclassement par le modèle de langue par le reranker entraîné :

```powershell
python -m pip install -e ".[training]"   # torch + sentence-transformers
# dans .env
EMBEDDING_PROVIDER=sentence_transformers
RERANKER_PROVIDER=trained
RAG_LLM_RERANK=false
REQUEST_TIMEOUT_SECONDS=600
```

Le premier lancement télécharge le modèle d’embeddings (Qwen3 Embedding 0.6B, environ 1,2 Go) et indexe les livres. Avec Groq gratuit, préfère `LLM_API_MODEL=qwen/qwen3.8-27b` et `LLM_API_REASONING_EFFORT=none` : avec `openai/gpt-oss-120b`, la limite de 8 000 tokens par minute provoque des attentes et la réponse a été rejetée lors d’un essai (114 s). Avec Qwen, la même question obtient « Le personnage principal s’appelle Gregor », citation vérifiée, en 27 s. Sous Windows, si l’installation de torch échoue (« Filename too long »), crée l’environnement virtuel dans un chemin court, par exemple `C:\nl\venv`.

**Déploiement.** `compose.demo.yml` et le `Dockerfile` lancent l’application ; Ollama tourne sur l’hôte. Les classiques du domaine public (onglet Explorer) servent de démonstration sans exposer de manuscrit réel.

**Limites actuelles.** Un administrateur ne lit pas les manuscrits privés des autres : c’est voulu, le partage reste décidé par le déposant. La section « Voix et style » est souvent refusée par la vérification avec le modèle 9B (le modèle commet des erreurs, par exemple sur le temps du récit) ; la fiche affiche alors les passages consultés et les indicateurs comptés. Une fiche complète prend quelques minutes sur une carte graphique grand public.

## Le moteur

NarrativeLens fait évoluer Literary Chat sans remplacer son moteur de lecture : questions en français ou en anglais, recherche hybride locale BM25 + embeddings, citations vérifiées, progression de lecture et graphe de personnages restent disponibles. Une image facultative peut maintenant accompagner une question sur une page, une illustration, une carte ou une planche.

Les observations d’image servent à guider la recherche. Elles ne deviennent pas des faits sans preuve trouvée dans les passages du livre. La génération conserve les citations textuelles vérifiées et la limite de chapitre.

## Fonctionnalités

- **Accès direct à plus de 75 000 livres du domaine public** : l’onglet **Explorer** cherche dans le catalogue officiel de Project Gutenberg (titre, auteur, en français ou en anglais, tolérant aux accents et translittérations : « les frères Karamazov », « Dostoïevski »). « Ouvrir le livre » le télécharge, l’indexe et l’ouvre dans la discussion en quelques secondes ; la recherche sémantique se termine en arrière-plan.
- Import de fichiers personnels EPUB, TXT, Markdown, PDF avec texte et DOCX.
- Extraction locale d’images intégrées EPUB, PDF et DOCX, avec identifiant, livre, repère de chapitre/page, légende, contexte, OCR disponible et chemin local.
- Chat texte historique conservé, avec BM25, embeddings Ollama, fusion RRF, graphe et réponse extractive de secours.
- Question texte + image JPG, PNG ou WebP, prévisualisation, analyse VLM optionnelle et observations marquées comme incertaines.
- Recherche visuelle par embeddings image/texte CLIP multilingues en option. Les vecteurs sont mis en cache localement. Sans cette option, les questions texte continuent de fonctionner; les citations visuelles ne sont pas produites.
- Règle centrale anti-spoiler appliquée aux passages, relations et visuels récupérés.
- Progression, conversations et annotations locales; authentification JWT activable, stockage séparé par utilisateur pour ces données.
- Annotation préparée puis affichée exactement avant approbation; jeton lié au texte et aux preuves, sauvegarde idempotente.
- Serveur MCP optionnel pour la progression, les métadonnées et les annotations avec confirmation.
- Workflow LangGraph optionnel; chemin Python direct compatible si LangGraph n’est pas installé.
- Reranker cross-encoder fine-tuné (questions synthétiques sur 10 livres distincts du banc d’essai, partage par livre), avec scripts pour générer les données, entraîner, comparer dans le moteur et l’adapter au fonds d’un éditeur.
- Embeddings calculés sans Ollama (`EMBEDDING_PROVIDER=sentence_transformers`, même modèle Qwen3 Embedding) : la recherche sémantique reste locale en mode API sur un poste sans carte graphique.
- **Banc d’essai intégré** : 76 scénarios annotés (faits, personnages, anti-spoiler, hors corpus, fausse prémisse, injection, comparaison, image), jouables un par un en direct dans l’onglet **Évaluation** ou en série, avec verdicts expliqués et historique des scores.
- Recherche renforcée par le modèle local : reformulation de la question dans la langue de l’édition (mots-clés + phrase hypothétique) et reclassement des 20 meilleurs candidats. Ces étapes ne servent qu’à trouver les passages ; la réponse reste vérifiée sur le texte.
- Garde anti-spoiler explicite pour les questions sur la fin du livre et correction des questions à fausse prémisse.

## Architecture

```mermaid
flowchart LR
  UI[React: question + image facultative] --> API[FastAPI: validation et limites]
  API --> VLM[VLM Ollama optionnel: observations]
  API --> WF[Workflow LangGraph optionnel]
  WF --> TXT[BM25 + embeddings Ollama]
  WF --> VIS[Embeddings visuels CLIP optionnels]
  TXT --> FUSION[Fusion RRF / reranking]
  VIS --> FUSION
  FUSION --> CHECK[Evidence checker + SpoilerPolicy]
  CHECK --> ANSWER[Réponse et citations vérifiées]
  API --> MCP[Outils MCP optionnels: données utilisateur]
  MCP --> APPROVAL[Approbation explicite avant annotation]
  TXT --> GRAPH[Neo4j facultatif + graphe local]
```

Le détail des chemins exécutables et de leurs limites est dans [docs/architecture.md](docs/architecture.md), [docs/multimodal-rag.md](docs/multimodal-rag.md), [docs/langgraph-workflow.md](docs/langgraph-workflow.md), [docs/mcp.md](docs/mcp.md), [docs/security.md](docs/security.md), [docs/reranker-training.md](docs/reranker-training.md) et [docs/evaluation.md](docs/evaluation.md).

## Installation locale

Prérequis : Python 3.11+, Node.js 20+, npm et Ollama. Sous PowerShell :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,legacy-ui]"
Copy-Item .env.example .env
ollama pull qwen3.5:9b
ollama pull qwen3-embedding:0.6b
literary-library embeddings
```

Le modèle par défaut est **Qwen 3.5 9B** (6,6 Go, texte et images) : il tient avec le modèle d’embeddings dans une carte graphique de 12 à 16 Go. Sur une machine plus modeste, `OLLAMA_MODEL=qwen3.5:4b-q4_K_M` reste possible, avec des réponses nettement moins fiables (voir [docs/evaluation-results.md](docs/evaluation-results.md)). Le même modèle sert à l’analyse d’images (`VLM_MODEL`).

Pour les embeddings visuels et OCR local, installer seulement les extras nécessaires :

```powershell
python -m pip install -e ".[visual]"
$env:VISUAL_EMBEDDINGS = "clip"
python -m pip install -e ".[ocr]"
$env:OCR_ENABLED = "true"
```

L’extra OCR installe le client Python. Tesseract OCR doit également être installé sur le système et accessible dans `PATH`. L’OCR n’est lancé que sur des pages PDF sans texte exploitable, et seulement si `OCR_ENABLED=true`.

## Lancer l’application

Pour démarrer l’API et l’interface ensemble, depuis la racine :

```powershell
python scripts/dev.py
```

Le lanceur réutilise les serveurs déjà actifs. `Ctrl+C` arrête uniquement ceux qu’il a démarrés. Cela évite de lancer Vite seul et d’obtenir une erreur de proxy sur le port 8000.

Pour les lancer séparément :

Terminal 1, racine du dépôt :

```powershell
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

Terminal 2 :

```powershell
cd web
npm install
npm run dev
```

Ouvre `http://127.0.0.1:5173`. L’API et ses schémas sont sur `http://127.0.0.1:8000/docs`. Pour la version servie par FastAPI : `cd web; npm run build; cd ..; python -m uvicorn app.api:app --host 127.0.0.1 --port 8000`.

Active l’authentification dans `.env` avec `AUTH_ENABLED=true` et un `JWT_SECRET` aléatoire d’au moins 32 caractères; `APPROVAL_SECRET` permet d’utiliser une clé distincte pour les approbations. Génère une clé temporaire de session PowerShell avec `$env:JWT_SECRET = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))`. Les comptes locaux se créent depuis l’écran de connexion; l’API expose aussi `/api/auth/register` et `/api/auth/login`. Sans cette option, le mode local historique reste actif.

## Trouver un livre

Onglet **Explorer** (ou le bouton ＋ de la bibliothèque) : tape un titre ou un auteur, puis **Ouvrir le livre**. Le catalogue officiel de Project Gutenberg (`pg_catalog.csv.gz`, environ 80 000 entrées) est téléchargé une fois, mis en cache dans `data/library/catalog/` et rafraîchi chaque semaine ; la recherche fonctionne ensuite même si le miroir Gutendex est hors service. Le livre est téléchargé depuis gutenberg.org, découpé et indexé, puis s’ouvre dans la discussion. Les embeddings sont calculés en arrière-plan (progression dans la barre du haut) ; pendant ce temps la recherche par mots-clés et la reformulation par le modèle local répondent déjà.

**En français** : pour une recherche en français, Explorer interroge aussi **Wikisource** (API MediaWiki) et place ses textes en premier. Une œuvre est assemblée depuis sa page et ses sous-pages (« Livre I », « Livre II »…), par exemple *Les Frères Karamazov* dans la traduction Halpérine-Kaminsky et Morice (162 000 mots, environ 15 s). Une page qui ne liste que des éditions est signalée : il suffit de choisir une édition précise. Quand seul un texte anglais existe, chaque passage (sources d’une réponse, lecture par chapitre) propose **Traduire en français** : traduction automatique par le modèle local, clairement signalée, le texte original restant la preuve citée.

Les œuvres encore protégées par le droit d’auteur apparaissent comme fiches Open Library sans texte : si tu possèdes le fichier, **Importer un fichier personnel**.

## Import et questions multimodales

Depuis **Ajouter un livre**, importe un EPUB/PDF/DOCX contenant texte et images. Les images extraites restent dans `data/library/visuals`; leurs métadonnées sont dans `data/processed/*.visuals.json`. Les pages PDF gardent leurs numéros physiques. Pour une BD, chaque page image est l’unité visuelle; la segmentation des cases n’est pas faite.

Dans la discussion, joins un JPG, PNG ou WebP (10 Mo par défaut) et pose une question, par exemple :

- « Explique cette page sans me spoiler après le chapitre 5. »
- « Cette illustration peut-elle correspondre à une scène que j’ai déjà lue ? »
- « Quels indices du passage accompagnant cette carte aident à la lire ? »

Le VLM local par défaut est configuré par `VLM_PROVIDER` et `VLM_MODEL`. Sans VLM, la question textuelle est quand même traitée et l’interface indique l’absence d’analyse visuelle. Pour chercher une image dans les visuels du livre par similarité, active `[visual]` et `VISUAL_EMBEDDINGS=clip`; le premier passage calcule les vecteurs puis les conserve dans `data/library/visual_embeddings`. Ce modèle joint image/texte est séparé des observations du VLM.

## Services optionnels

Neo4j reste facultatif; lance-le avec `docker compose up -d neo4j` après avoir défini `NEO4J_PASSWORD`. Le graphe local continue sans Neo4j.

`QDRANT_*` et `POSTGRES_*` sont réservés pour une évolution future : ces services ne sont pas raccordés au runtime. `MLFLOW_ENABLED=true` (avec `pip install mlflow`) enregistre les entraînements du reranker. Le stockage actuel reste le système de fichiers local. Ollama s’exécute sur l’hôte, ce qui évite les contraintes GPU de Docker sous Windows.

Extras optionnels supplémentaires : `.[orchestration]` pour LangGraph, `.[mcp]` pour le SDK MCP et `.[training]` pour les outils d’entraînement. Les absences de ces paquets ne bloquent pas le serveur.

## MCP et annotations

Le serveur stdio s’exécute avec `narrativelens-mcp` après `python -m pip install -e ".[mcp]"`. Il propose les outils de lecture de progression, annotations, métadonnées, préparation et sauvegarde d’annotations. Définis `NARRATIVELENS_DATA_DIR` et `NARRATIVELENS_USER_ID` pour le profil local du serveur. La sauvegarde exige le jeton correspondant au contenu exact; un changement impose une nouvelle préparation. Le frontend utilise les routes locales FastAPI qui appellent le même service d’annotation.

## Reranker et évaluation

Le reranker par défaut est la diversification déterministe ; avec une carte graphique, le modèle de langue reclasse en plus les 20 meilleurs candidats (`RAG_LLM_RERANK=true`). Le **cross-encoder fine-tuné** remplace ce reclassement sans appel au modèle : `RAG_LLM_RERANK=false`, `RERANKER_PROVIDER=trained`, `RERANKER_PATH=models/reranker` (extra `.[training]` ou `.[visual]`). C’est le réglage conseillé sur un poste sans carte graphique et en mode API. Le modèle (environ 470 Mo) n’est pas dans Git : il est publié avec la [release v0.3.0](https://github.com/OthmaneW37/Literary-Knowledge-Graph/releases/tag/v0.3.0) et s’installe avec `python scripts/download_reranker.py` (empreinte SHA-256 vérifiée avant extraction).

```powershell
python training/generate_synthetic.py --books 1342:en,14155:fr --per-book 70   # questions écrites par le modèle (API ou --backend local)
python training/train_reranker.py data/training/synthetic.jsonl --output models/reranker --epochs 3
python training/evaluate_on_scenarios.py --systems diversify,cross_encoder,trained
```

Méthode, données, partage par livre et résultats mesurés : [docs/reranker-training.md](docs/reranker-training.md). Le modèle entraîné (466 Mo) n’est pas versionné dans Git. Les anciens outils (`build_dataset.py` pour des exemples relus à la main, `evaluate_reranker.py`, `python -m rag.evaluate`) restent disponibles.

## Banc d’essai

L’onglet **Évaluation** de l’interface rejoue des scénarios annotés par le même chemin que la discussion et affiche, pour chacun, la réponse, ses citations et chaque contrôle réussi ou échoué. En ligne de commande :

```powershell
python -m evaluation validate   # chaque citation de référence existe mot pour mot et respecte la limite de chapitre
python -m evaluation run        # joue les 76 scénarios et enregistre le résultat
python -m evaluation run --backend api   # même chose avec le modèle hébergé (LLM_API_KEY)
```

Méthode, catégories et limites : [docs/evaluation.md](docs/evaluation.md). Résultats mesurés avant et après les améliorations : [docs/evaluation-results.md](docs/evaluation-results.md).

## Exploitation

Installation chez un éditeur, comptes et rôles, choix local ou API, sauvegarde (`python scripts/backup.py create`), surveillance et mise à jour : [docs/operations.md](docs/operations.md). Profil Docker : `docker compose --env-file .env -f compose.prod.yml up --build -d`.

## Tests et vérifications

```powershell
python -m pytest -q
cd web
npm run build
```

Les tests mockent les providers d’image et n’ont besoin ni de VLM, ni de CLIP, ni de Neo4j. Les appels réels aux modèles nécessitent les modèles correspondants dans Ollama; l’index visuel requiert son extra et son premier calcul d’embeddings.

## Structure

- `src/ingestion` : chargeurs, extraction visuelle, OCR optionnel et découpage.
- `src/retrieval` : BM25, embeddings, graphe, SpoilerPolicy, retrieval visuel et fusion.
- `src/vision` : provider VLM et sorties structurées d’observations.
- `src/reranking`, `training` : cross-encoder optionnel, données et entraînement.
- `src/workflows` : graphe de conversation LangGraph optionnel et fallback direct.
- `src/mcp_server`, `src/security` : outils MCP, approbation, comptes et jetons.
- `src/rag`, `src/catalog`, `src/graph`, `src/storage` : moteur existant, bibliothèque, graphe et persistance locale.
- `app/api.py` : API FastAPI.
- `web/src` : interface React/TypeScript.
- `tests` : suite pytest.

## Limites connues

Qdrant et PostgreSQL sont des variables de configuration réservées et ne participent pas au runtime ; MLflow ne suit que les entraînements. Le client FastAPI appelle le serveur MCP stdio lorsque MCP_TRANSPORT=stdio ; le mode direct reste disponible. Les comptes sont stockés localement (PBKDF2, jetons HS256) ; les compteurs d’échecs de connexion sont en mémoire et un seul processus applicatif est pris en charge. Les routes de conversation limitent les appels Ollama/MCP, le temps restant des appels réseau et la concurrence. Les traitements locaux bloquants ne sont pas interrompus de force. Le reranker fine-tuné est entraîné sur des questions synthétiques non relues ; des exemples relus par un lecteur restent à ajouter. Les relations du graphe sont encore principalement des relations de personnages issues du texte.

## Correspondance au sujet pédagogique & Supports de soutenance

- [Audit des 14 rubriques](docs/project-alignment.md), [profil de démonstration](docs/demo-profile.md) et [guide de soutenance](docs/soutenance-librairie.md)
- Dossier PDF (10 pages) : `output/pdf/NarrativeLens_Projet_IA_Generative_Multimodale.pdf`
- Présentation PowerPoint (13 diapositives + notes orateur) : `output/presentation/NarrativeLens_Soutenance.pptx` (`scripts/build_soutenance_pptx.py`)
- Vidéo de démonstration narrée HD (1080p, 2 min 50 s) : `output/demo/NarrativeLens_Demo_Soutenance.mp4` (`scripts/build_demo_video.py`)
