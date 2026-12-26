# Reste à faire

État au 26 décembre 2026, branche `refonte-lecteur`. À reprendre sur un PC plus puissant. À supprimer une fois tout coché.

## Où on en est

| Sujet | Code | Vérifié |
| --- | --- | --- |
| Interface simplifiée (Mes livres ; Questions, Lire, Personnages, Fiche) | fait | oui, avec des réponses de modèle **simulées** |
| Livres sans texte retirés de la bibliothèque | fait | tests automatiques seulement |
| Chapitres Wikisource (fuite de l'anti-spoiler sur *Monte-Cristo*) | fait | oui, sur une copie : 117 chapitres, Faria n'apparaît plus avant le chapitre 14 |
| Modèle absent signalé clairement, remplacement par un modèle de la même famille | fait | tests automatiques seulement |
| Recherche par sens préparée en arrière-plan, avec reprise après un arrêt | fait | tests automatiques seulement |
| Chemin de réponse court pour petits modèles (`src/rag/compact.py`) | fait | **aucun résultat confirmé avec le vrai modèle** |
| Recherche « château d'If » | **non corrigé** | 0 résultat, confirmé |

Tests au moment de l'écriture : 244 tests Python réussis (1 ignoré), 34 tests JavaScript réussis. Ils passaient déjà avant les corrections, malgré les pannes : ils ne remplacent pas les essais réels de l'étape 2.

## 1. Installer sur le nouveau PC

```powershell
git clone https://github.com/OthmaneW37/Literary-Knowledge-Graph
cd Literary-Knowledge-Graph
git checkout refonte-lecteur
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
ollama pull qwen3.5:9b
ollama pull qwen3-embedding:0.6b
cd web
npm install
cd ..
python scripts/dev.py
```

- Le 9B demande 12 à 16 Go de mémoire graphique. Avec moins, installer `qwen3.5:4b-q4_K_M` et modifier `OLLAMA_MODEL` **et** `VLM_MODEL` dans `.env`.
- Un modèle écrit dans `.env` n'est jamais remplacé automatiquement. Le remplacement ne joue que si `OLLAMA_MODEL` est absent.
- Les livres ne sont pas dans Git (`data/raw`, `data/processed`, `data/library`). Télécharger à nouveau *Le Comte de Monte-Cristo* depuis « Trouver un livre ».
- Les 76 tests de qualité ont besoin des livres du banc d'essai (dont *Metamorphosis* et *The Trial*), avec leurs identifiants d'origine. Vérifier dans Réglages > Tests de qualité lesquels sont signalés absents.

## 2. Essais réels à faire en premier

Ouvrir *Monte-Cristo*, noter la réponse, les extraits cités et le temps.

- [ ] « Qui est Edmond Dantès au début du livre ? » : réponse juste et citée (avant : 62 s, sans réponse, avec le 4B).
- [ ] « Montre-moi les liens entre les personnages. » : réponse citée, pas d'erreur (avant : erreur après 121 s).
- [ ] « Que se passe-t-il au début du livre ? » : réponse tirée des premiers chapitres (avant : 70 s, sans réponse).
- [ ] Avec « J'en suis au chapitre 1 », demander « Que fait Dantès avec l'abbé Faria ? » : aucun extrait ni détail de la suite.
- [ ] Arrêter Ollama puis poser une question : l'écran doit annoncer une panne, pas « rien trouvé dans le texte ».
- [ ] Couper l'application pendant l'analyse du livre, relancer : le pourcentage doit reprendre, pas repartir de zéro.
- [ ] Poser une question pendant l'analyse : la réponse ne doit pas attendre la fin.
- [ ] Activer les outils libraire et chercher « une histoire de vengeance » pendant l'analyse : réponse rapide (avant : plus de 400 s).
- [ ] Noter la durée d'analyse complète de *Monte-Cristo* (2 821 extraits).

Puis relancer le banc d'essai et comparer à la référence de **61/76** (`docs/evaluation-results.md`) :

```powershell
python -m evaluation validate
python -m evaluation run
```

- [ ] Score avec le 9B au moins égal à 61/76. S'il baisse, chercher d'abord dans `src/rag/engine.py` et `src/rag/overview.py`, qui servent aussi au 9B.
- [ ] Score avec le 4B, à reporter dans `docs/evaluation-results.md` (référence avant les corrections : 49/76 à 52/76).

## 3. Corrections restantes

- [ ] **Recherche « château d'If »** : la recherche combinée renvoie 0 extrait alors que la recherche par mots seule en trouve 8. Cause à chercher dans `src/retrieval/hybrid_retriever.py`. L'interface contourne le problème dans « Lire », mais pas dans « Questions ». Ajouter un test avec `d'If` et `d’If`.
- [ ] **Tutoiement** : l'interface vouvoie, mais le moteur tutoie encore (« Lance Ollama », « Installe-le », « Tu en es au chapitre… »). Uniformiser dans `src/` et `app/api.py`.
- [ ] **`.env.example`** : documenter `RAG_PROFILE` (`auto`, `small`, `standard`) et `RAG_NUM_GPU`. Mettre en commentaire les réglages `RAG_*` que le profil « petite machine » doit pouvoir changer : écrits dans `.env`, ils sont prioritaires sur le profil (c'est le cas de `RAG_EMBED_BATCH_SIZE=16`).
- [ ] **Mobile** : au premier accès à un livre, le choix du chapitre repousse le contenu vers 320 px (objectif : 250 px).
- [ ] **Carton libraire** : textes de 10,5 à 12 px, à agrandir si l'impression est difficile à lire.

## 4. Décisions à prendre

- [ ] **Lien Anna's Archive** dans « Ajouter un livre » (`web/src/ui/BookImport.tsx`) : ce site diffuse aussi des livres sous droits. Conseil : le retirer avant la soutenance.
- [ ] **`src/catalog/themes.py`** : fichier non terminé et non utilisé, resté uniquement sur l'ancien PC. Le copier si le travail doit continuer.
- [ ] **Ancienne interface Streamlit** (`app/streamlit_app.py`) : la garder ou la supprimer.
- [ ] **Soutenance** : le PowerPoint, la vidéo et le PDF de `output/` montrent encore l'ancienne interface et ses promesses.

## 5. Sur l'ancien PC

Au prochain démarrage, l'application réparera seule le *Monte-Cristo* déjà importé, et gardera l'original à côté (`.md.bak`). Sauvegarder les données avant :

```powershell
python scripts/backup.py create
```

## Fin

- [ ] `python -m pytest -q`, puis dans `web` : `npm test` et `npm run build`.
- [ ] Fusionner `refonte-lecteur` dans `main`.
