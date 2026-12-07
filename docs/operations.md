# Exploitation chez un éditeur

Ce guide s’adresse à la personne qui installe et maintient NarrativeLens sur le serveur d’une maison d’édition.

## 1. Installer

Prérequis : un serveur Linux ou Windows avec Docker, et, pour le mode confidentiel, Ollama avec une carte graphique de 12 à 16 Go (modèle par défaut Qwen 3.5 9B).

```powershell
ollama pull qwen3.5:9b
ollama pull qwen3-embedding:0.6b
Copy-Item .env.example .env
# Dans .env : JWT_SECRET et APPROVAL_SECRET (32 caractères aléatoires minimum chacun)
docker compose --env-file .env -f compose.prod.yml up --build -d
```

Générer un secret sous PowerShell : `[Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))`.

Le service écoute sur `127.0.0.1:8000`. Pour l’ouvrir au réseau interne, placer un proxy HTTPS devant (Caddy, nginx, IIS) et ne pas exposer le port 8000 directement ; `NARRATIVELENS_BIND` change l’adresse d’écoute si nécessaire.

## 2. Comptes et rôles

- Le **premier compte** créé depuis l’écran de connexion devient **administrateur**. L’inscription libre se ferme ensuite (`AUTH_OPEN_REGISTRATION=false` par défaut).
- L’administrateur crée les comptes des lecteurs dans l’onglet **Utilisateurs**, attribue le rôle (Lecteur ou Administrateur), remplace un mot de passe oublié et **désactive** un compte (les sessions ouvertes sont fermées immédiatement ; les données sont conservées).
- Il reste toujours au moins un administrateur actif.
- Cinq échecs de connexion bloquent le compte 15 minutes.

| Action | Lecteur | Administrateur |
|---|:---:|:---:|
| Lire, discuter, rechercher, fiche éditoriale | ✓ | ✓ |
| Importer un manuscrit (privé à son déposant) et le partager | ✓ | ✓ |
| Archiver ou réindexer **son** manuscrit | ✓ | ✓ |
| Archiver ou réindexer un livre partagé | | ✓ |
| Lancer ou arrêter le banc d’essai complet | | ✓ |
| Gérer les comptes | | ✓ |

Un administrateur **ne lit pas** les manuscrits privés des autres : la confidentialité d’un manuscrit dépend de son déposant, qui le partage nommément.

## 3. Modèle local ou API

- **Local (par défaut)** : rien ne quitte le serveur.
- **API** : renseigner `LLM_API_KEY`, `LLM_API_BASE_URL` et `LLM_API_MODEL` (toute API compatible OpenAI ; Mistral par défaut, hébergée en Europe). Le choix se fait par requête dans la barre latérale. Seuls les passages envoyés au modèle quittent la machine ; l’interface le signale.
- Pour un modèle « à raisonnement » (par exemple `openai/gpt-oss-120b` chez Groq), mettre `LLM_API_REASONING_EFFORT=low` : sinon le raisonnement caché consomme le budget des réponses courtes.
- Les limites de débit (HTTP 429) sont réessayées automatiquement dans le temps de la requête (`LLM_API_MAX_RETRIES`).
- **API sans Ollama sur le serveur** : la recherche a toujours besoin d’embeddings. Sans Ollama, mettre `EMBEDDING_PROVIDER=sentence_transformers` (inclus dans l’image construite avec `WITH_RERANKER=1`), `RERANKER_PROVIDER=trained`, `RAG_LLM_RERANK=false` et `REQUEST_TIMEOUT_SECONDS=600`. Sinon, la recherche ne fonctionne que par mots-clés : une question en français sur un livre anglais ne trouve aucun passage, et toutes les réponses reviennent « sans preuve ». Le journal de l’API l’indique par `Semantic retrieval unavailable; using BM25 only`.
- Avec le niveau gratuit de Groq, préférer `qwen/qwen3.8-27b` avec `LLM_API_REASONING_EFFORT=none` : `openai/gpt-oss-120b` atteint vite la limite de 8 000 tokens par minute.

## 4. Reranker fine-tuné

Le dossier `models/reranker` contient le cross-encoder entraîné (voir [reranker-training.md](reranker-training.md)). Il n’est pas versionné dans Git : `python scripts/download_reranker.py` le télécharge depuis la release GitHub v0.3.0, vérifie son empreinte SHA-256 puis l’installe (`--archive` pour une archive déjà copiée sur un serveur sans accès Internet). Il est monté en lecture seule dans le conteneur et activé par `RERANKER_PROVIDER=trained`. Il remplace le reclassement par le modèle de langue quand `RAG_LLM_RERANK=false` : c’est le réglage conseillé sur une machine sans carte graphique, car il ne coûte aucun appel au modèle.

Pour l’adapter au fonds de la maison, régénérer le jeu d’entraînement sur ses propres textes (`training/generate_synthetic.py --processed-dir …`) puis réentraîner ; comparer avec `training/evaluate_on_scenarios.py` avant de remplacer le modèle en service.

## 5. Sauvegarde et restauration

```powershell
python scripts/backup.py create --keep 14          # quotidien, par le planificateur de tâches ou cron
python scripts/backup.py verify backups\narrativelens-<date>.zip
python scripts/backup.py restore backups\narrativelens-<date>.zip   # application arrêtée
```

L’archive contient comptes, droits, manuscrits, index, conversations et annotations, avec une empreinte SHA-256 par fichier ; une archive altérée est refusée. La restauration déplace d’abord les données en place (`data.before-restore-<date>`). **Les archives contiennent des manuscrits inédits** : les stocker chiffrées, hors du serveur, avec un accès restreint.

## 6. Surveillance

- `GET /api/health` : état de l’application, d’Ollama, de Neo4j, de l’API et de l’authentification (utilisé par le healthcheck Docker).
- Chaque réponse porte `X-Model-Calls`, `X-MCP-Calls` et `Server-Timing`.
- Les journaux (rotation 5 × 10 Mo dans le profil de production) enregistrent les créations et modifications de comptes, les connexions refusées et les erreurs, **sans** question, extrait de livre ni jeton.

## 7. Mise à jour et retour arrière

1. `python scripts/backup.py create`
2. `git pull` puis `docker compose --env-file .env -f compose.prod.yml up --build -d`
3. Vérifier `/api/health` et une question de contrôle.
4. En cas de problème : revenir au commit précédent, reconstruire, et restaurer la sauvegarde si le format des données a changé.

## 8. Contrôle qualité

`python -m evaluation run` rejoue les 76 scénarios annotés (ajouter `--backend api` pour le modèle hébergé). À lancer après chaque changement de modèle, de prompt ou de reranker ; l’historique des scores est visible dans l’onglet **Évaluation**.

## Limites connues

- Rétention : les conversations sont conservées sans durée limite ; définir une politique et purger `data/library/users/` en conséquence.
- Chiffrement au repos : à assurer par le disque du serveur (BitLocker, LUKS).
- Les compteurs d’échecs de connexion sont en mémoire : un redémarrage les remet à zéro.
- Un seul processus applicatif : pas de répartition de charge entre plusieurs serveurs.
