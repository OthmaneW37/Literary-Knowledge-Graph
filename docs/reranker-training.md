# Fine-tuning du reranker

## Ce qui est adapté, et pourquoi

Le modèle de langue (Qwen 3.5 9B ou l’API) n’est pas modifié. L’adaptation porte sur un **cross-encoder multilingue de 118 M de paramètres** (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`) qui reclasse les 20 passages candidats avant la génération. C’est l’étape où le moteur échouait le plus souvent : le passage qui répond était retrouvé, mais pas placé parmi les 4 transmis au modèle.

Le reranker fine-tuné remplace le reclassement par le modèle de langue (`RAG_LLM_RERANK=false`, `RERANKER_PROVIDER=trained`) : il tourne localement en moins d’une seconde par question, sans appel au modèle de langue, ce qui convient aux postes sans carte graphique et au mode API (moins de jetons envoyés, rien de plus ne quitte la machine).

## Données : questions générées sur des livres distincts du banc d’essai

`training/generate_synthetic.py` construit le jeu :

1. **Livres** : 10 titres du domaine public (Project Gutenberg), **aucun en commun avec le banc d’essai** (Kafka) : 6 en anglais (*Pride and Prejudice*, *Great Expectations*, *Dracula*, *The Picture of Dorian Gray*, *Frankenstein*, *Crime and Punishment*) et 4 en français (*Madame Bovary*, *Germinal*, *Candide*, *Notre-Dame de Paris*). Nettoyage et découpage identiques aux imports de l’application (240 mots, recouvrement 40).
2. **Questions** : pour chaque passage tiré au hasard (≥ 120 mots), un modèle écrit une question de lecteur à laquelle ce passage répond, reformulée, compréhensible sans le passage. La moitié des questions sur les livres anglais sont posées **en français**, comme les questions des comités de lecture sur des textes étrangers.
3. **Négatifs difficiles** : les 3 passages que BM25 classe le plus haut pour cette question dans le même livre, en excluant le passage et ses voisins immédiats (qui peuvent contenir la réponse).

Jeu obtenu (7 décembre 2026) : **555 exemples**, 442 questions en français et 113 en anglais, écrites par `openai/gpt-oss-20b` (465) et `qwen/qwen3.8-27b` (90) via Groq. Chaque ligne garde `generated_by` et `reviewed_by: null` : ce sont des données **synthétiques, non relues**. Le quota gratuit de Groq (200 000 jetons par jour et par modèle) a limité le volume ; *Great Expectations* n’a que 20 exemples et *Dracula* aucun.

## Entraînement et partage

`training/train_reranker.py` partage **par livre** avant de créer les paires (aucun passage d’un livre de test ne sert à l’entraînement) : test = *Crime and Punishment*, validation = *Frankenstein*, entraînement = les 7 autres livres disposant d’exemples. 1 678 paires, 3 époques, BCE, lr 2e-5, graine 37 ; 343 s sur une GTX 1650 Ti (4 Go). Rapport complet : [reranker-training-report.json](reranker-training-report.json).

## Résultats

**Livre de test jamais vu** (70 questions ; le bon passage parmi lui et ses 3 négatifs difficiles) :

| Modèle | Premier rang | MRR |
|---|---:|---:|
| Cross-encoder de base | 78,6 % | 0,870 |
| **Fine-tuné** | **91,4 %** | **0,949** |

**Dans le moteur, sur le banc d’essai Kafka** (41 scénarios annotés avec passage de référence ; livres, questions et annotateur différents de l’entraînement ; recherche hybride BM25 + embeddings Qwen3 0.6B, 20 candidats, 4 passages retenus) — `training/evaluate_on_scenarios.py`, résultats : [reranker-scenarios-results.json](reranker-scenarios-results.json) :

| Reclassement | Passage de référence dans les 4 retenus | Au premier rang | MRR@4 | Temps |
|---|---:|---:|---:|---:|
| Diversification (défaut) | 44 % (18/41) | 29 % | 0,35 | 0,6 s |
| Cross-encoder de base | 61 % (25/41) | 39 % | 0,47 | 0,8 s |
| **Cross-encoder fine-tuné** | **63 % (26/41)** | **46 %** | **0,52** | 0,8 s |

Le passage de référence n’est parmi les 20 candidats que pour 66 % des questions : c’est le plafond de tout reclassement avec cette recherche. Faits du texte : 7/20 → 13/20 dans les 4 retenus. Comparaisons entre deux livres : 2/4 → 1/4 (le reclassement est équilibré par livre, mais reste en retrait sur ce petit groupe).

Lecture honnête : le gain sur le corpus Kafka par rapport au modèle de base (+2 points dans les 4 retenus, +7 points au premier rang) est réel mais modeste, sur 41 questions ; le gain principal vient de l’ajout d’un cross-encoder, le fine-tuning améliore surtout l’ordre. Des exemples relus par un lecteur et un corpus proche des manuscrits de la maison sont les prochaines étapes.

## Reproduire

```powershell
python -m pip install -e ".[training]"      # torch + sentence-transformers (GPU conseillé)
# Données (clé d’API dans .env, ou --backend local avec Ollama)
python training/generate_synthetic.py --books 1342:en,1400:en,345:en,174:en,84:en,2554:en,14155:fr,5711:fr,4650:fr,2610:fr --per-book 70 --model openai/gpt-oss-20b
# Entraînement (≈ 6 min sur une carte de 4 Go, compte rendu dans models/reranker/training_report.json)
python training/train_reranker.py data/training/synthetic.jsonl --output models/reranker --epochs 3
# Comparaison dans le moteur (EMBEDDING_PROVIDER=sentence_transformers si Ollama est absent)
python training/evaluate_on_scenarios.py --systems diversify,cross_encoder,trained
```

Sous Windows, l’environnement Python doit se trouver dans un chemin court : les DLL CUDA de PyTorch ne se chargent pas au-delà de 260 caractères.

Le modèle (466 Mo) n’est pas versionné dans Git : il est publié avec la release GitHub v0.3.0 et s’installe dans `models/reranker` avec `python scripts/download_reranker.py` (empreinte SHA-256 vérifiée ; le profil `compose.prod.yml` le monte en lecture seule). Avec `MLFLOW_ENABLED=true`, l’entraînement enregistre paramètres, métriques et rapport dans MLflow.

## Adapter au fonds d’un éditeur

Lancer `generate_synthetic.py --manifest data/annotations/work_manifest.json --processed-dir data/processed --only-works <identifiants>` : l’index charge alors les manuscrits importés dans l’application ; `--only-works` les désigne et tient à l’écart les livres du banc d’essai. Utiliser le modèle local (`--backend local`) pour qu’aucun texte ne sorte, puis réentraîner et comparer avec `evaluate_on_scenarios.py` avant de remplacer le modèle en service. Ajouter des exemples relus (`reviewed_by`) améliore la fiabilité des labels.
