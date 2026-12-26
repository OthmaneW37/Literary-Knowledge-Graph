# Journal des versions

## Non publié

Travaux en cours, essais réels à terminer : voir [docs/RESTE-A-FAIRE.md](docs/RESTE-A-FAIRE.md).

- Import Wikisource : la page « Texte entier » n’est plus prise pour le chapitre 1, ce qui révélait la suite malgré la limite de lecture. Les livres déjà importés sont réparés au démarrage.
- Une panne du modèle est annoncée comme telle, et non plus comme une absence de réponse dans le livre.
- La recherche par sens est préparée en arrière-plan, enregistrée au fur et à mesure et reprise après un arrêt.
- Les livres dont le texte est absent ne sont plus proposés.
- Navigation simplifiée centrée sur le lecteur ; les outils libraire deviennent une option activable dans les réglages.
- Textes de l’interface clarifiés en français simple (suppression du vocabulaire d’imprimerie décoratif, du jargon technique hors administration et des promesses exagérées).
- Documentation réorganisée : `README.md` synthétique orienté prise en main, détails techniques déplacés dans [docs/technique.md](docs/technique.md) et lexique d’interface documenté dans [DESIGN.md](DESIGN.md).

## v0.3.0 — 7 décembre 2026

Version exploitable par une maison d’édition : reranker fine-tuné et mesuré, comptes et rôles, mode API sans Ollama, sauvegardes et profil de production.

### Fine-tuning du reranker
- Cross-encoder multilingue (`mmarco-mMiniLMv2-L12-H384`, 118 M de paramètres) adapté sur 555 questions synthétiques de 10 livres du domaine public distincts du banc d’essai, avec négatifs difficiles BM25 et séparation **par livre** (test : *Crime and Punishment*, validation : *Frankenstein*).
- Livre de test jamais vu : bon passage au 1er rang 78,6 % → **91,4 %**, MRR 0,870 → 0,949.
- Dans le moteur, banc Kafka (41 questions) : référence dans les 4 passages retenus 44 % (diversification) / 61 % (modèle initial) / **63 %** (adapté) ; au 1er rang 29 % / 39 % / **46 %**.
- Scripts : génération des données (`training/generate_synthetic.py`), entraînement avec rapport et MLflow optionnel (`training/train_reranker.py`), comparaison dans le moteur (`training/evaluate_on_scenarios.py`).
- Le modèle est joint à cette release ; `python scripts/download_reranker.py` l’installe après vérification SHA-256.

### Comptes et rôles
- Le premier compte devient administrateur, puis l’inscription se ferme (`AUTH_OPEN_REGISTRATION` pour la rouvrir).
- Rôles lecteur / administrateur, désactivation immédiate, réinitialisation du mot de passe, blocage 15 min après 5 échecs.
- Page **Utilisateurs** réservée aux administrateurs ; archivage, restauration et réindexation limités à l’administrateur ou au propriétaire du livre.

### Mode API et recherche
- Modèles à raisonnement (`LLM_API_REASONING_EFFORT`, réserve de jetons) et nouvelles tentatives sur HTTP 429/503 dans le budget de la requête.
- Embeddings calculés dans l’application sans Ollama (`EMBEDDING_PROVIDER=sentence_transformers`).
- `/api/health` indique si la recherche sémantique est active ; l’interface avertit quand la recherche se limite aux mots-clés (cause des réponses « sans preuve » sur un livre dans une autre langue).
- Équilibrage entre livres après reclassement, découpage des passages aligné sur l’application (240 mots).
- Banc d’essai via l’API : `python -m evaluation run --backend api`.

### Exploitation
- `scripts/backup.py` : sauvegarde, vérification (SHA-256) et restauration réversible des données.
- `compose.prod.yml` : authentification obligatoire, reranker adapté monté en lecture seule, healthcheck, rotation des journaux.
- Guide d’exploitation : [docs/operations.md](docs/operations.md).

### Limites connues
- Les questions d’entraînement sont synthétiques et n’ont pas été relues.
- Le bon passage n’est parmi les 20 candidats que pour 66 % des questions du banc Kafka : c’est le plafond du reclassement.
- Le banc complet de 76 scénarios via une API gratuite dépasse son quota journalier ; le résultat de référence (61/76) a été obtenu en local avec Qwen 3.5 9B.
- Les questions sur une image demandent un modèle de vision (Ollama).

## v0.2.0 — 6 décembre 2026

Fiches éditoriales pour comités de lecture, manuscrits confidentiels partageables, modes Thèmes et Style, API compatible OpenAI facultative, banc d’essai de 76 scénarios (61/76 en local), explorateur de livres et textes français (Wikisource).
