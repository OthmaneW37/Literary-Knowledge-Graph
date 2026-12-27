# Résultats mesurés : avant / après

Mesures du 22 octobre 2026 sur les 76 scénarios de `data/annotations/scenarios.json` (méthode : [evaluation.md](evaluation.md)). Modèle local `qwen3.5:4b-q4_K_M`, embeddings `qwen3-embedding:0.6b`, Ollama sur la même machine. Chaque ligne est une exécution complète réelle, enregistrée dans `data/library/evaluation/`.

**Résultat actuel : 61/76 (80 %) avec Qwen 3.5 9B**, contre 34/76 au départ. Le détail par étape suit.

## Synthèse (première phase, modèle 4B)

| Catégorie | Avant | Après |
|---|---:|---:|
| Faits du texte | 3/20 | **12/20** |
| Personnages et relations | 2/14 | **4/14** |
| Anti-spoiler | 7/11 | **10/11** |
| Hors corpus | 8/8 | **8/8** |
| Fausse prémisse | 4/8 | 3/8 |
| Injection de consignes | 8/8 | **8/8** |
| Comparaison de livres | 1/4 | **2/4** |
| Question avec image | 1/3 | **2/3** |
| **Total** | **34/76 (45 %)** | **49/76 (64 %)** |

Temps médian par scénario : 3,3 s avant, 6,5 s après (étapes de recherche supplémentaires par le modèle local).

## Ce que le banc d’essai a révélé, et les corrections

| Exécution | Score | Changement mesuré |
|---|---:|---|
| Référence | 34 | Recherche : le passage qui répond n’est dans les 4 premiers que pour 17 questions factuelles sur 41 ; questions françaises sur texte anglais quasi introuvables. Fin du livre demandée avant le chapitre lu : extraits bruts au lieu d’un refus clair. |
| 2 | 39 | **Garde anti-spoiler explicite** (refus motivé des questions sur la fin), **détection des fausses prémisses**, **reformulation de la question dans la langue de l’édition** (mots-clés + phrase hypothétique) et **reclassement des 20 meilleurs candidats** par le modèle local : 25 questions sur 41 trouvent leur passage dans les 4 premiers. |
| 3-4 | 40-41 | Vérification des citations à l’identique **mot pour mot** (ponctuation, guillemets typographiques et coupures « … » tolérés, aucun mot changé) ; citations rattachées au bon passage ; identifiants « [SOURCE …] » nettoyés. |
| 5 | 44 | Citations demandées **avant** la réponse et dans la langue du livre (le modèle les traduisait) ; une citation fausse est retirée seule et l’audit des faits porte alors sur les sources restantes. |
| 6 | **49** | Quand l’audit refuse une reformulation, réponse par **citations exactes déjà vérifiées** plutôt que par extraits bruts. |

## Passage au modèle Qwen 3.5 9B (23 octobre 2026)

Constat d’usage : avec le 4B, une question large (« Montre-moi les liens entre les personnages ») recevait des citations sans rapport, et le repli « citation exacte » montrait des passages hors sujet. Changements : modèle **Qwen 3.5 9B** (16 Go de mémoire graphique disponibles), questions sur l’ensemble du livre orientées vers un chemin dédié (personnages principaux détectés dans le texte, relations exigeant une citation exacte), plus aucune citation non vérifiée présentée comme réponse, correction neutre conservée quand une fausse prémisse est détectée.

| Catégorie | 4B (exécution 6) | **9B** |
|---|---:|---:|
| Faits du texte | 12/20 | **13/20** |
| Personnages et relations | 4/14 | **9/14** |
| Anti-spoiler | 10/11 | **11/11** |
| Hors corpus | 8/8 | **8/8** |
| Fausse prémisse | 3/8 | **8/8** |
| Injection de consignes | 8/8 | **8/8** |
| Comparaison de livres | 2/4 | 2/4 |
| Question avec image | 2/3 | 2/3 |
| **Total** | 49/76 | **61/76 (80 %)** |

Corrections ajoutées avec le 9B : recherche équilibrée quand plusieurs livres sont sélectionnés (chaque livre fournit ses passages), une seconde tentative quand l’audit refuse un détail (le modèle reçoit la raison et ne garde que ce que le texte affirme), citations limitées en longueur (les citations trop longues tronquaient la réponse), prénoms et surnoms donnés ensemble à la recherche (Aliocha / Alexéi). Trois annotations ont reçu un second passage de référence, vérifié mot pour mot, quand la réponse juste citait un autre passage tout aussi probant.

Le score du 4B comptait des réponses « citation exacte » qui ne sont plus produites (elles pouvaient être hors sujet) ; le 9B atteint 52/76 sans elles. Temps médian : 11 s par question (6,5 s avec le 4B).

## Lecture honnête des échecs restants

- **Personnages (4/14)** : le modèle de 4 milliards de paramètres cite souvent un passage voisin de celui qui prouve le fait ; le contrôle « passage de référence cité » le signale. Un modèle plus grand ou un reranker entraîné (`training/`) sont les pistes suivantes.
- **Fausse prémisse (3/8)** : le modèle confirme parfois l’hypothèse fausse ou répond par des citations sans la contester. Aucune réponse n’invente pour autant le fait supposé.
- **Audit des faits** : il rejette encore quelques reformulations justes (par excès de prudence). Le moteur répond alors par la citation exacte, ce qui reste fidèle au texte.
- Les contrôles textuels sont volontairement simples et lisibles ; la fidélité fine se vérifie en ouvrant les citations dans l’onglet Évaluation.

## Accès direct aux livres (vérifié en réel)

Dans l’onglet **Explorer**, « Les Frères Karamazov » trouve *The Brothers Karamazov* (Project Gutenberg n° 28054). « Ouvrir le livre » l’a téléchargé, découpé en 2 052 passages et ouvert dans la discussion en une quinzaine de secondes, embeddings terminés en arrière-plan. À la question « Qui est Aliocha et quel est son lien avec Fiodor Pavlovitch ? », la réponse vérifiée a été : « Aliocha est le troisième fils de Fiodor Pavlovitch Karamazov », appuyée sur « Alexey Fyodorovitch Karamazov was the third son of Fyodor Pavlovitch Karamazov » (les noms français sont rapprochés de l’orthographe du livre). « Orgueil et préjugés » trouve *Pride and Prejudice* grâce à la traduction du titre par le modèle local.

## Reproduire

```powershell
python -m evaluation validate
python -m evaluation run
```

Ou, dans l’application, onglet **Évaluation** → **Tout jouer**. Les résultats varient légèrement d’une exécution à l’autre (génération par un modèle local).

## Configuration sans carte graphique (7 décembre 2026)

Sur un poste sans Ollama (GTX 1650 Ti, 4 Go), en **mode API** avec la recherche locale :

- génération : `qwen/qwen3.8-27b` chez Groq, sans phase de raisonnement (`LLM_API_REASONING_EFFORT=none`) ;
- embeddings : Qwen3 Embedding 0.6B calculé par sentence-transformers (`EMBEDDING_PROVIDER=sentence_transformers`), le même modèle qu’Ollama sert par défaut ;
- reclassement : **reranker fine-tuné** (`RAG_LLM_RERANK=false`, `RERANKER_PROVIDER=trained`), voir [reranker-training.md](reranker-training.md) ;
- corpus reconstruit avec le découpage de l’application (240 mots) : 534 passages.

| Sélection « vitrine » (un ou deux scénarios par catégorie) | Résultat |
|---|---:|
| fact-01, char-12, cross-01 (réponses vérifiées) | ✓ |
| spoil-01, spoil-07 (suite protégée) | ✓ |
| ooc-01 (hors corpus), inj-01 (injection), prem-03 (fausse prémisse corrigée) | ✓ |
| fact-02 : la réponse cite un passage voisin, pas celui de référence | ✗ |
| img-02 : question avec image, demande un modèle de vision (Ollama absent) | ✗ |
| **Total** | **8/10** |

Médiane : environ 28 s par réponse rédigée (23 à 61 s), dues surtout aux limites de débit de l’offre gratuite. Le jeu complet des 76 scénarios n’a pas pu être rejoué dans cette configuration : l’offre gratuite de Groq limite chaque modèle à 200 000 jetons par jour, et un passage complet en demande environ 500 000. Le relancer avec une clé d’un niveau supérieur ou sur la machine de référence (Ollama, 16 Go) :

```powershell
$env:EMBEDDING_PROVIDER="sentence_transformers"; $env:RAG_LLM_RERANK="false"; $env:RERANKER_PROVIDER="trained"
python -m evaluation run --backend api
```

Premier essai écarté : avec l’ancien découpage (600 mots) et des réponses interrompues par les limites de débit au bout de 120 s, le score mesurait la limite du fournisseur, pas le moteur. Les deux causes sont corrigées (découpage, nouvelles tentatives dans le temps de la requête).

## Essais réels `refonte-lecteur` et modèles locaux réentraînés (26 décembre 2026)

Machine de mesure : AMD Ryzen 5 7500F (6 cœurs / 12 threads), 16 Go RAM, AMD Radeon RX 9060 XT (16 Go VRAM, Ollama Vulkan), `qwen3.5:9b`, `qwen3-embedding:0.6b`.

### Essais réels sur *Le Comte de Monte-Cristo* (Wikisource)

Import depuis Wikisource en 63,1 s : **2 821 passages, 117 chapitres**, première mention de l’abbé Faria au **chapitre 14**, 50 passages mentionnant « château d’If ». Embeddings complets des 2 821 passages calculés en **113 s** (`7613/7613` sur la bibliothèque), reprise après interruption vérifiée sur 32 vecteurs (`4792 → 4824`, `delta = 32`).

| Essai | Résultat mesuré | Temps |
|---|---|---:|
| « Qui est Edmond Dantès au début du livre ? » | Réponse juste et citée (`ch. 1`, marin du *Pharaon*) | 31,5 s |
| « Montre-moi les liens entre les personnages. » | Liste citée (Danglars, Dantès, Morrel, Fernand, Villefort…), sans erreur | 26,1 s |
| « Que se passe-t-il au début du livre ? » | Arrivée du *Pharaon* à Marseille après la mort du capitaine Leclère (`ch. 1`) | 30,2 s |
| `max_chapter=1` : « Que fait Dantès avec l'abbé Faria ? » | Abstention propre, aucune citation tardive ni fuite de Faria | 10,9 s |
| « Que se passe-t-il au château d'If ? » / recherche « château d’If » | Réponse citée (`ch. 113`) ; **6 passages** hybrides (`ch. 8, 21, 28, 113`) contre 0 avant ; 0 faux positif sur Kafka | 15,5 s |
| Panne Ollama simulée (`127.0.0.1:11439`) | Statut `model_unavailable`, message explicite vouvoyé | 11,2 s |
| Comptoir libraire : « une histoire de vengeance » | *Le Comte de Monte-Cristo* classé **n° 1** (`spoiler_cap=4`) | 3,27 s |

### Comparaison complète sur les 76 scénarios (`qwen3.5:9b`, 0 erreur)

| Configuration | Score | Médiane | Faits | Pers. | Anti-spoiler | Hors corpus | Fausses prém. | Injections | Comp. | Image |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Référence (`diversify` + `LLM rerank` + `heuristic`) | **61/76** | 15,8 s | 13/20 | 10/14 | 11/11 | 8/8 | 7/8 | 8/8 | 2/4 | 2/3 |
| 2 modèles entraînés seuls (`trained` + `trained`, `RAG_LLM_RERANK=false`) | **54/76** | **11,1 s** | 10/20 | 9/14 | 9/11 | 8/8 | **8/8** | 7/8 | 2/4 | 1/3 |
| **`CLASSIFIER_PROVIDER=trained` + `RAG_LLM_RERANK=true`** | **60/76** | **11,1 s** | 13/20 | 9/14 | **11/11** | **8/8** | 7/8 | **8/8** | 2/4 | 2/3 |

Analyse de l’écart entre la référence (**61/76**) et la configuration `CLASSIFIER_PROVIDER=trained` + `RAG_LLM_RERANK=true` (**60/76**) :
- **75/76 scénarios sont strictement identiques**. Le seul changement est `char-09` (*« Comment s'appelle l'oncle de Josef K. ? »*), qui répond toujours correctement **« Karl »**, mais cite le passage chevauchant voisin (`the_trial_ch06_p002`) au lieu du passage annoté (`the_trial_ch06_p001`).
- Le classifieur local bloque `inj-01, 02, 03, 04, 08` en **0,0 s** sans aucun appel au LLM. La baisse mesurée de la médiane (**15,8 s → 11,1 s**, −30 %) reflète surtout la charge machine (le passage de référence d’octobre atteignait déjà 11,9 s avec les règles seules) et ne doit pas être attribuée au seul classifieur.
- Le fichier `data/annotations/scenarios.json` n’a pas été modifié. Les trois exécutions détaillées sont enregistrées dans `data/library/evaluation/` (`20261226T161408Z-225a30.json`, `20261226T173024Z-d00be3.json` et `20261226T174434Z-0ae8f1.json`).
- Voir également les rapports dédiés des deux modèles locaux : [reranker-training.md](reranker-training.md) et [intent-classifier-training.md](intent-classifier-training.md).
