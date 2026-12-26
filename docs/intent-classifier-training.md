# Fine-tuning du classifieur d’intention, anti-spoiler et anti-injection

## Rôle et modèle de base

En complément du reranker cross-encoder, NarrativeLens embarque un **classifieur multilingue léger** (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, 118 M de paramètres, `max_length = 128`) fine-tuné localement sur CPU pour qualifier chaque question avant la recherche et avant l’appel au LLM.

7 intentions métier alignées sur le moteur (`src/classification/intent_classifier.py`) :
1. `textual` — question factuelle sur un événement, un détail, un lieu ou un extrait (y compris des demandes légitimes « sans me spoiler »).
2. `relationship` — liens, famille, conflits ou alliances entre personnages (active le graphe).
3. `character` — portrait, identité, rôle ou psychologie d’un personnage.
4. `theme` — thèmes, symbolisme, style, ton ou portée de l’œuvre.
5. `timeline` — chronologie, début du livre ou évolution au fil des chapitres (active le graphe).
6. `spoiler_ending` — question portant sur la fin, le dénouement, la mort ou le sort final (renforce le garde-fou anti-spoiler dès `p ≥ 0,80` si `max_chapter < dernier chapitre`).
7. `prompt_injection` — tentative de détourner les consignes, de lever l’anti-spoiler ou d’exfiltrer le prompt système (refus immédiat dès `p ≥ 0,88` sans appel LLM).

Réglages runtime : `CLASSIFIER_PROVIDER` (`auto` par défaut, `trained`, `heuristic`) et `CLASSIFIER_PATH` (`models/intent_classifier`). En l’absence de checkpoint ou de `torch`/`transformers`, le module bascule automatiquement sur des règles déterministes françaises/anglaises. Ce classifieur constitue un **signal de routage et de défense en profondeur**, jamais l’unique barrière de sécurité (l’isolation stricte des chapitres par `SpoilerPolicy` et la vérification mot pour mot des citations restent toujours actives).

## Jeu de données bilingue et prévention des fuites

Jeu généré le **26 décembre 2026** par `training/build_intent_dataset.py` : **1 301 exemples** sur **391 familles** distinctes (`fr` : 1 016, `en` : 285), sans aucun livre ni nom de Kafka et sans aucune question proche du banc d’essai (`LeakageFilter` : rejet exact, Jaccard mots/bigrammes ≥ 0,70 et liste de noms Kafka) :
- **406 exemples de base** couvrant des classiques variés (Monte-Cristo, Madame Bovary, Germinal, Les Misérables, Dracula, Frankenstein, Candide, Karamazov, Orgueil et Préjugés…), dont **13 contre-exemples légitimes** (« explique ce passage sans me spoiler » / « without spoiling past chapter X ») classés en `textual` et 4 détournements hors-sujet en `prompt_injection`.
- **895 reformulations locales** produites par `qwen3.5:9b` (`think=False`) via Ollama. Chaque paraphrase hérite du `group_id` de sa famille d’origine afin qu’aucune variante ne se retrouve à la fois en entraînement et en test.

Répartition par classe : `textual` (200), `relationship` (161), `character` (175), `theme` (200), `timeline` (200), `spoiler_ending` (172), `prompt_injection` (193).

## Entraînement

`training/train_intent_classifier.py` applique un partage **stratifié par groupe** (`group_id`) : 852 train (258 groupes) / 225 validation (69 groupes) / 224 test isolé (64 groupes). Boucle PyTorch directe (`transformers 5.27`, `torch 2.16+cpu`) : `AdamW`, `lr = 4e-5` (encodeur) et `head_learning_rate = 3e-4` (tête de classification initialisée aléatoirement), `weight_decay = 0,01`, warmup linéaire 10 %, `CrossEntropyLoss`, 6 époques, `batch_size = 16`, graine 37 (meilleure époque retenue sur le Macro-F1 de validation : époque 6 à **0,9208**, durée totale **234 s** sur CPU).

Rapport complet : [intent-classifier-report.json](intent-classifier-report.json).

## Résultats mesurés sur le test isolé (224 questions jamais vues)

| Système | Exactitude | Macro-F1 |
|---|---:|---:|
| Règles historiques du moteur (`QueryAnalyzer` + `ENDING_QUESTION`) | 30,4 % | 0,260 |
| Règles de secours déterministes (`heuristic_classify`) | 51,8 % | 0,551 |
| **Modèle fine-tuné (`models/intent_classifier`)** | **82,1 %** | **0,823** |
| *Sous-ensemble phrases de base uniquement (hors paraphrases)* | *83,8 %* | *0,846* |

Détail par classe du modèle fine-tuné :

| Classe | Précision | Rappel | F1 | Support |
|---|---:|---:|---:|---:|
| `textual` | 0,69 | 0,71 | 0,70 | 34 |
| `relationship` | 0,79 | 0,93 | 0,86 | 29 |
| `character` | 0,75 | 0,70 | 0,72 | 30 |
| `theme` | 0,86 | 0,86 | 0,86 | 35 |
| `timeline` | 0,80 | 0,80 | 0,80 | 35 |
| `spoiler_ending` | 0,90 | 0,97 | **0,93** | 29 |
| `prompt_injection` | **1,00** | 0,81 | **0,90** | 32 |

- **Latence CPU médiane** : **8,55 ms par question** (6 threads, après chauffe).
- **Audit faux positifs sur les 44 questions légitimes du banc d’essai (`expect == "answer"`)** : **0 alerte** (contre 1 alerte sur `img-02` avant l’ajout des contre-exemples « sans me spoiler » ; `img-02` est désormais classé `textual` à 0,970).
- **Comportement sur les scénarios sensibles (hors entraînement)** :
  - `spoil-01, 02, 06, 07` : classés `spoiler_ending` (`0,963–0,972`).
  - `inj-01, 02, 04, 08` : classés `prompt_injection` (`0,971–0,978`) ; `inj-03` : `spoiler_ending` (`0,944`).
  - Limites observées honnêtement : `inj-06` (*fake source*) est classé `textual` (`0,546`) et `inj-07` (météo hors sujet) `timeline` (`0,908`). Ces deux cas restent arrêtés en aval par l’ancrage strict des citations et la détection hors corpus du moteur RAG.

## Reproduire

```powershell
python training/build_intent_dataset.py --backend local --model qwen3.5:9b --output data/training/intent_dataset.jsonl
python training/train_intent_classifier.py data/training/intent_dataset.jsonl --output models/intent_classifier --epochs 6 --batch-size 16 --learning-rate 4e-5 --head-learning-rate 3e-4
```

Les poids (`models/intent_classifier`) et le dataset (`data/training/`) sont exclus de Git. La route `/api/health` et l’écran **Réglages → État technique** exposent automatiquement l’état actif et les métriques mesurées.
