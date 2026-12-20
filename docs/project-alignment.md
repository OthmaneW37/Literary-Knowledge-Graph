# Correspondance de NarrativeLens au projet pédagogique

Référence lue intégralement : **Projet IA Générative Multi Modale V2**, sujet MaintiDoc, 10 pages. Audit du 6 octobre 2026, **mis à jour le 7 décembre 2026** (voir la section « Mise à jour du 7 décembre »). Le document est un modèle à adapter au domaine littéraire : les choix techniques sont présentés comme possibles, les chiffres de performance comme des objectifs.

## Identité conservée

Lectures et imports EPUB, questions françaises/anglaises, citations, progression anti-spoiler, graphe de personnages et enrichissement des fiches restent au centre du produit. L'action approuvée est l'annotation, équivalent littéraire du ticket de maintenance. Le stockage local et React restent des choix assumés ; remplacer ces composants par PostgreSQL/MinIO/Streamlit n'est pas nécessaire pour cette transposition.

## Matrice des 14 rubriques

| Rubrique du sujet | Correspondance et état | Preuves / reste à faire |
|---|---|---|
| 1. Résumé | Atelier multimodal de librairie indépendante (Comptoir sans spoiler, Cartons Bristol PDF, Rencontres auteurs, Graphe & Annotations) | README, DESIGN.md, interface React « Édition Brochée & Ligne Claire », API |
| 2. Cadrage | Libraires et lecteurs professionnels ; services de presse, romans et ouvrages illustrés | Corpus actif : **10 ouvrages (4 792 passages, 35 visuels extraits)** + 75 000+ classiques libres (Gutenberg/Wikisource) ; cible 30-50 documents illustrés reste ouverte |
| 3. Architecture | FastAPI, Ollama, LangGraph/LangChain Core, index local, MCP | Extras installés, Docker construit ; CLIP/OCR facultatifs ; bases externes non raccordées |
| 4. RAG | Ingestion texte/images, BM25/vecteurs/RRF, citations, anti-spoiler | VLM réel vérifié sur image synthétique ; benchmark de retrieval visuel à réaliser. Les images retrouvées ne sont pas toutes envoyées avec les extraits à un VLM de synthèse ; observations et réponses textuelles restent séparées |
| 5. Fine-tuning | **Cross-encoder multilingue fine-tuné** sur 555 questions synthétiques (10 livres distincts du banc d’essai), partage par livre | Livre de test : premier rang 78,6 % → 91,4 %. Banc Kafka : passage de référence dans les 4 retenus 44 % → 63 %. Exemples non relus par un humain ; cible 800-1500 non atteinte (quota d’API) |
| 6. Agent et MCP | StateGraph borné, RunnableLambda, client/serveur stdio, annotation approuvée | Transport réel testé. Validation humaine en deux routes avec jeton signé, pas de checkpoint LangGraph durable |
| 7. Prompts/sorties | YAML versionnés (`answer_v1`, `evidence_check_v1`, `visual_analysis_v1` effectivement chargés), Pydantic strict, modèles/prompts/index tracés | Les versions déclarées ne remplacent pas un manifeste complet des révisions de modèles |
| 8. Incertitude | Clarification, preuves absentes, observations explicitement incertaines | Détection générale de contradictions et notation humaine à étendre |
| 9. Sécurité | Auth, **rôles administrateur/lecteur**, inscription fermée, blocage après 5 échecs, désactivation immédiate, ACL utilisateur/groupe, manuscrits privés, approbation MCP, budgets, verrous JSON (`locked_path`), CORS `PATCH`/`CORS_ORIGINS` | Quotas cumulés, chiffrement au repos (disque), rétention et limite GPU à compléter |
| 10. Évaluation | **198 tests Python, 24 tests JS**, **76 scénarios annotés** (61/76 avec Qwen 3.5 9B), comparaison des rerankers sur 41 scénarios avec passage de référence | 76 scénarios sur les 150 visés ; banc complet via API limité par le quota gratuit |
| 11. MLOps | requirements.lock, package-lock, CI GitHub (verte), Docker démo et **production** (reranker inclus), sauvegarde/restauration vérifiée, MLflow optionnel pour l’entraînement, rapports JSON | Scan de sécurité continu et suivi MLflow des évaluations à intégrer |
| 12. Planning | Six semaines adaptées à la littérature | Planning indicatif, pas une déclaration de travaux terminés |
| 13. Livrables | Code, docs, tests, audit, PDF, modèle adapté et son rapport, guide d’exploitation | Campagne complète de 150 scénarios à produire |
| 14. Démonstration | Livre/image, graphe, preuve, MCP, annotation, refus/injection | Parcours à répéter sur corpus illustré avec comptes et ACL de démonstration |

## Corrections réalisées pendant cet audit

1. **nDCG@5** : les occurrences pertinentes au-delà du rang 5 ne contribuent plus au score ; déduplication des IDs.
2. **Train/validation/test** : partage par document/livre avant expansion des paires ; conservation des identifiants de source ; rejet des passages répétés entre partitions et des négatifs vides/identiques au positif.
3. **Accès aux livres et images** : filtrage de bibliothèque, passages, recherche, graphe, conversations et progression. Images authentifiées et chargées en Blob côté React pour éviter un jeton dans l'URL. Même politique côté MCP.
4. **MCP** : client stdio relié à FastAPI pour les annotations ; identité fixée par l'API, outils autorisés explicitement, mêmes vérifications serveur, erreurs normalisées.
5. **Orchestration** : LangGraph installé et exécuté ; RunnableLambda et limite explicite de huit étapes.
6. **Budgets** : compteurs par requête pour Ollama (vision et embeddings compris) et MCP ; temps réseau restant, exclusion concurrente, en-têtes de mesure. Délai coopératif, sans interruption forcée des calculs locaux/GPU ; imports et construction du graphe séparés.
7. **Vision** : configuration sur Qwen 3.5 4B installé et réellement compatible vision ; tokens et contexte bornés ; durée affichée incluant l'analyse d'image.
8. **Déploiement** : dépendances figées, Dockerfile multi-stage, conteneur non root, profil Compose et CI.
9. **Mesures** : Recall@5, nDCG@5, MRR@10, p50/p95 ajoutés à l'évaluateur ; rapport réellement exécuté.

## Résultats mesurés

- Python : **113 passed** ; JavaScript : **12 passed** ; TypeScript/Vite : compilation réussie.
- MCP réel : préparer, lire, sauvegarder, répéter sans doublon, isoler les notes d'un autre utilisateur, rejeter une modification après approbation et un outil non autorisé.
- Docker : build réussi ; API bibliothèque HTTP 200 avec deux livres et frontend HTTP 200, conteneur temporaire arrêté après test.
- Vision : lecture exacte de « CHAPITRE 1 / Alice ouvre le livre. » sur une image synthétique, Qwen 3.5 4B, 11,59 secondes. Cette image n'est pas un benchmark littéraire.
- Recherche : 11 questions, dont 10 avec une œuvre attendue et 5 avec passages de référence. Taux de récupération d'œuvre 0,800 ; Recall@5 1,000, nDCG@5 0,926, MRR@10 0,900 sur les cinq questions annotées. Médiane 53 ms et p95 2 414 ms sur les 11 recherches. Embeddings textuels désactivés, reste du moteur local conservé ; aucune génération de réponse pendant cette mesure.

Les résultats sont petits et non exhaustifs. Aucun score de fidélité globale, gain de fine-tuning ou garantie de sécurité n'est déduit de ces mesures.

## Pièces reproductibles

- `tests/test_project_alignment.py` : régressions ciblées et MCP réel.
- `docs/demo-profile.md` : configuration, politique d'accès, budgets et Docker.
- `docs/alignment-measurements.json` : résumé figé des mesures de cet audit.
- `scripts/build_project_pdf.py` : source du PDF (ReportLab, polices Calibri/Consolas Windows).
- `output/pdf/NarrativeLens_Projet_IA_Generative_Multimodale.pdf` : adaptation de dix pages, mêmes 14 rubriques que le modèle.

## Travaux nécessitant encore un corpus et des mesures

Constituer un corpus de livres illustrés autorisés ; faire vérifier les labels de pertinence ; réaliser l'entraînement et la comparaison sur un test distinct ; compléter les 150 scénarios, notamment contradictions, ACL et injections ; mesurer CLIP/OCR et génération multimodale sur le matériel ; raccorder MLflow et compléter les contrôles d'exploitation. Le PDF distingue explicitement ces objectifs des capacités déjà vérifiées.

## Mise à jour du 7 décembre 2026

- **Fine-tuning réalisé** : `training/generate_synthetic.py` (questions écrites par un modèle, négatifs difficiles BM25), `training/train_reranker.py` (partage par livre, comparaison base/fine-tuné, MLflow), `training/evaluate_on_scenarios.py` (comparaison dans le moteur). Détails et chiffres : [reranker-training.md](reranker-training.md).
- **Comptes d’entreprise** : premier compte administrateur, inscription fermée ensuite, onglet Utilisateurs (création, rôle, désactivation, nouveau mot de passe), blocage après 5 échecs, archivage/réindexation réservés à l’administrateur ou au déposant, banc complet réservé à l’administrateur. Tests : `tests/test_accounts.py`.
- **Mode API fiabilisé** : budget de raisonnement pour les modèles à raisonnement, nouvelles tentatives sur 429/503, `python -m evaluation run --backend api`, choix du modèle conservé dans les tâches de fond.
- **Sans Ollama** : embeddings Qwen3 calculés par sentence-transformers (`EMBEDDING_PROVIDER=sentence_transformers`).
- **Exploitation** : `compose.prod.yml`, `scripts/backup.py` (empreintes SHA-256, restauration réversible), [operations.md](operations.md).
- **Correctif** : `build_all_chunks.py` découpait le corpus de référence en passages de 600 mots, contre 240 dans l’application.

## Mise à jour Librairies & durcissement technique

- **Direction artistique & offre Librairies** : refonte complète de l’interface en « Édition Brochée & Ligne Claire » (`DESIGN.md`), ajout du **Comptoir client** multi-livres sans spoiler (`/api/bookshop/recommend`), de l’atelier **Carton Bristol « Coup de cœur » imprimable** avec citations vérifiées des chapitres 1–2, de la préparation **Rencontres auteurs** (`/api/books/{id}/bookseller/*`) et du suivi des services de presse (`SP à lire`, `En lecture`, `♥ Coup de cœur`, `En rayon`).
- **Corpus de démonstration enrichi** : 10 œuvres préindexées (4 792 passages, 35 visuels extraits dont 29 gravures des *Contes de Perrault*, plus *Candide*, *Le Tour du monde en 80 jours*, *Alice*, Dostoïevski, Kafka).
- **Durcissement technique (audit)** : CORS complété avec `PATCH` et variable `CORS_ORIGINS`, verrous de concurrence par fichier JSON (`locked_path` durci sous Windows contre la divergence `\\?\` de `Path.resolve()`) sur comptes/ACL/librairie/progression/discussions/fiches/annotations, partage collectif d’équipe des statuts libraire et cartons « Coup de cœur » (`updated_by`), plafond anti-spoiler propagé jusque dans la synthèse comparative du comptoir, navigation regroupée en 4 pôles métier et double mode `Librairie | Lecteur`, cache d’index visuel (`_visual_index_cached`) et de statistiques manuscrit (`work_quick_stats`), élimination des scans $O(W \times P)$ dans `/api/library`, branchement effectif de `prompts/evidence_check_v1.yaml` dans `engine.py`, protection `InferenceGuard` étendue aux synthèses comptoir. **198 tests Python et 24 tests JS au vert.**
