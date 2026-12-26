# Fine-tuning du reranker

## Ce qui est adapté, et pourquoi

Le modèle de langue (Qwen 3.5 9B ou l’API) n’est pas modifié. L’adaptation porte sur un **cross-encoder multilingue de 118 M de paramètres** (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`) qui reclasse les 20 passages candidats avant la génération. C’est l’étape où la recherche échouait le plus souvent : le bon passage était retrouvé, mais pas placé parmi les 4 transmis au modèle.

Le reranker fine-tuné peut remplacer le reclassement par le modèle de langue (`RAG_LLM_RERANK=false`, `RERANKER_PROVIDER=trained`) : il tourne localement sur CPU sans appel au LLM, ce qui économise du contexte et réduit les appels modèle (notamment en mode API ou sur machines modestes).

## Données : 10 classiques distincts du banc d’essai (génération locale)

Jeu réentraîné localement le **26 décembre 2026** sur **647 exemples** :

1. **Livres (10 titres Project Gutenberg, strictement disjoints de Kafka)** : *Pride and Prejudice* (`1342:en`), *Great Expectations* (`1400:en`), *Dracula* (`345:en`), *The Picture of Dorian Gray* (`174:en`), *Frankenstein* (`84:en`), *Crime and Punishment* (`2554:en`), *Madame Bovary* (`14155:fr`), *Germinal* (`5711:fr`), *Candide* (`4650:fr`) et *Notre-Dame de Paris* (`2610:en`, traduction anglaise). Les identifiants du banc d’essai (`metamorphosis`, `the_trial`, `gutenberg_5200`, `gutenberg_7849`) sont bloqués explicitement par `generate_synthetic.py` et `train_reranker.py`.
2. **Questions synthétiques (`587`)** : générées en local par `qwen3.5:9b` (`think=False`) via Ollama avec filtrage qualité (longueur minimale, rejet des questions recopiant ≥ 8 mots consécutifs du passage et des quasi-doublons ; 5 rejets pour recopie, 8 faute de négatif difficile).
3. **Questions structurées (`60`, `curated_examples.py`)** : 6 ancres par livre (35 en français, 25 en anglais), toutes rattachées aux vrais passages Gutenberg. Ces exemples portent le marqueur `reviewed_by: "curated-audit"` : ils ont été **rédigés et vérifiés de façon structurée par IA**, et **ne constituent pas une annotation humaine** par un lecteur ou un libraire.
4. **Négatifs difficiles** : les 3 passages que BM25 classe le plus haut pour chaque question dans le même livre, en excluant le passage cible et ses voisins immédiats.

## Entraînement et partage

`training/train_reranker.py` partage **par livre** avant de créer les paires :
- **Test** : *Crime and Punishment* (`gutenberg_2554`, 66 questions jamais vues) ;
- **Validation** : *Germinal* (`gutenberg_5711`, 256 paires) ;
- **Entraînement** : les 8 autres livres (2 057 paires).

Entraînement par boucle PyTorch directe (compatible `sentence-transformers 6.3` / `torch 2.16+cpu`) : `BCEWithLogitsLoss`, `lr = 2e-5`, `batch_size = 8`, `max_length = 384`, 3 époques, graine 37 (pertes moyennes : `0,408 → 0,258 → 0,166`). Exactitude sur validation : **87,5 %**. Rapport complet : [reranker-training-report.json](reranker-training-report.json).

## Résultats mesurés (26 décembre 2026)

**Livre de test jamais vu (`gutenberg_2554`, 66 questions, 1 positif + 3 négatifs difficiles)** :

| Modèle | Premier rang (Hit@1) | MRR |
|---|---:|---:|
| Cross-encoder de base | 66,7 % | 0,790 |
| **Fine-tuné local (`models/reranker`)** | **83,3 %** | **0,912** |

Gain : **+16,7 points** au premier rang et **+0,121** en MRR. Latence CPU médiane pour noter 20 passages candidats : **1 288 ms** (6 threads, après chauffe).

**Dans le moteur, sur le banc d’essai Kafka (41 scénarios annotés, recherche locale seule, embeddings `qwen3-embedding:0.6b`, 4 passages retenus)** — [reranker-scenarios-results.json](reranker-scenarios-results.json) :

| Reclassement | Trouvé@4 | Rang 1 | MRR@4 | ms/question | Par catégorie (faits / pers. / comp.) |
|---|---:|---:|---:|---:|---|
| Diversification (défaut) | 46 % (19/41) | 27 % | 0,35 | 131 ms | 8/20 · 7/14 · 2/4 |
| Cross-encoder de base | 51 % (21/41) | 37 % | 0,42 | 1 418 ms | 10/20 · 8/14 · 1/4 |
| **Cross-encoder fine-tuné** | **56 % (23/41)** | **39 %** | **0,46** | 1 404 ms | **11/20 · 9/14** · 1/4 |

Lecture honnête : le reranker fine-tuné gagne **+10 points** en `Trouvé@4` (+0,11 MRR) face à la diversification par défaut et **+5 points** (+0,04 MRR) face au modèle de base sur des livres totalement inédits (Kafka). Sur CPU, il ajoute ~1,3 s par question (aucun appel LLM supplémentaire). Pour mémoire, l’entraînement précédent du 7 décembre 2026 (555 questions Groq sur GTX 1650 Ti, `models/reranker` distribué dans la release `v0.3.0`) obtenait 91,4 % Hit@1 sur son test interne et 63 % Trouvé@4 sur Kafka avec la version d’embeddings et de négatifs de cette session.

## Reproduire

```powershell
python -m pip install -e ".[training]"
python training/generate_synthetic.py --download-only --books 1342:en,1400:en,345:en,174:en,84:en,2554:en,14155:fr,5711:fr,4650:fr,2610:en
python training/curated_examples.py
python training/generate_synthetic.py --backend local --model qwen3.5:9b --per-book 60 --output data/training/synthetic.jsonl
python training/train_reranker.py data/training/synthetic.jsonl data/training/curated_literary_qa.jsonl --output models/reranker --epochs 3 --batch-size 8
python training/evaluate_on_scenarios.py --backend local --systems diversify,cross_encoder,trained
```

Les poids locaux (`models/reranker`, ~466 Mo) sont ignorés par Git. Un checkpoint pré-entraîné reste téléchargeable depuis la release GitHub `v0.3.0` via `python scripts/download_reranker.py` (empreinte SHA-256 vérifiée).

## Limites et suites

- Les 647 exemples sont synthétiques ou générés/vérifiés par IA (`curated-audit`) : l’ajout d’exemples véritablement annotés par des lecteurs humains reste la prochaine amélioration majeure.
- Sur le banc complet des 76 scénarios avec `qwen3.5:9b`, voir la comparaison `RAG_LLM_RERANK=false` (reranker fine-tuné seul) vs `RAG_LLM_RERANK=true` dans [evaluation-results.md](evaluation-results.md).
- Pour adapter le reranker au catalogue d’un éditeur : passer `--manifest data/annotations/work_manifest.json --processed-dir data/processed --only-works <ids>` (hors livres du banc d’essai) avec `--backend local`.
