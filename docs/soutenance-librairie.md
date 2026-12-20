# Guide de Soutenance (5 à 7 minutes) — NarrativeLens pour les Librairies

Ce conducteur permet de présenter le projet comme une **solution B2B prête à être vendue aux librairies indépendantes**, tout en validant sous les yeux de l’enseignant **chacune des briques techniques exigées par la grille d’évaluation** (RAG hybride, multimodalité VLM, anti-spoiler, graphe de connaissances, MCP avec approbation humaine, sécurité/injections et banc d’essai).

---

## 1. Accroche commerciale (45 secondes)

- **Le problème métier** : À chaque rentrée littéraire, une librairie indépendante reçoit entre 300 et 500 services de presse numériques (EPUB/PDF) sous embargo éditeur. Impossible pour une petite équipe de tout ficher à temps, alors qu’en caisse les clients demandent des conseils très précis (*« un roman court en français, moins de 2 h, avec de l’aventure ou de l’ironie, sans me raconter la fin »*).
- **Pourquoi ChatGPT ne convient pas** :
  1. Il invente des citations ou mélange les intrigues (fatal pour la crédibilité d’un libraire).
  2. Les services de presse avant parution sont confidentiels et ne doivent pas partir chez un fournisseur qui réentraîne ses modèles.
- **La proposition NarrativeLens** : Un atelier papier & encre fonctionnant en local dans l’arrière-boutique (Ollama `qwen3.5:9b` + `qwen3-embedding:0.6b`) ou via une API souveraine européenne (Mistral), où **100 % des conseils, cartons de table et questions d’auteur sont adossés à des passages cités mot pour mot et vérifiés**.

---

## 2. Démo en direct — Parcours en 5 étapes (4 minutes 30)

### Étape A — Le Conseil client au comptoir (`I. Comptoir & Rayon` → *1. Conseil au comptoir*)
1. Montrer le bandeau **Pupitre** en haut : le fonds actif mêle littérature française, littérature étrangère et éditions illustrées, avec les tampons `♥` sur les Coups de cœur de l’équipe.
2. Cliquer sur un exemple client (ou taper une demande comme *« Un voyage plein d’aventures ou de philosophie »*) en laissant cochée la case **« Garanti sans spoiler (extraits limités au premier tiers du livre) »** et un filtre de durée.
3. **Ce que le prof voit** : en quelques secondes, le moteur croise embeddings multilingues, recherche lexicale BM25 et étiquettes du libraire pour classer les meilleurs titres du rayon avec **durée de lecture comptée mécaniquement** (250 mots/min), part de dialogues et **extraits vérifiés limités aux premiers chapitres**.

### Étape B — Le Carton Bristol « Coup de cœur » & la Rencontre auteur (`I. Comptoir & Rayon` → *2. Carton & Dédicace*)
1. Cliquer sur **« Carton Coup de cœur & Dédicace »** sur l’un des livres recommandés.
2. Montrer à gauche les **5 citations d’accroche extraites automatiquement des chapitres 1 et 2** (0 spoiler) : cliquer sur une autre citation pour montrer la mise à jour instantanée du **Carton Bristol** à droite.
3. Cliquer sur **`⎙ Imprimer le carton de table`** pour montrer l’aperçu PDF isolé prêt à être découpé et glissé dans le livre sur la table de la librairie.
4. Montrer juste en dessous le bloc **« Soirée & Dédicace auteur »** (4 questions d’entretien générées avec chapitre et citation exacte de référence).

### Étape C — Question multimodale (planche illustrée) + Annotation MCP à approbation humaine (`II. Atelier de lecture` → *Cahier*)
1. Ouvrir un titre dans **`II. Atelier de lecture` → `Cahier`**, joindre une illustration / gravure du livre (ou une planche de `data/library/visuals/` ou `data/annotations/scenario_images/`) et poser une question avec un **Signet anti-spoiler** actif (ex. arrêt au chapitre 2).
2. **Ce que le prof voit** :
   - Le **cartouche ocre BD d’observation visuelle** (analyse VLM marquée explicitement comme observation à confronter au texte — gestion de l’incertitude, Rubrique 8).
   - Les appels de notes `[1]` cliquables avec le passage exact surligné.
3. Cliquer sous la réponse sur **`＋ Consigner en note marginale`** → **`Préparer le bon d’annotation`** → **`Parapher et enregistrer`**.
   - **Point clé pour le barème (Rubrique 6 — Agent & MCP)** : expliquer que cette sauvegarde passe par le serveur **MCP** avec un **jeton cryptographique signé lié au texte exact** (validation humaine *human-in-the-loop* idempotente).

### Étape D — La Planche *Dramatis Personæ* (`II. Atelier de lecture` → *Planche & Liens*)
1. Ouvrir la sous-rubrique **`Planche & Liens`** (dans `II. Atelier de lecture`) sur *Metamorphosis* ou *The Trial*.
2. Cliquer sur un médaillon encré (ex. *Gregor Samsa*), puis sur un cartouche de liaison (*sœur de* / *demande des comptes*) pour afficher l’extrait exact qui prouve la relation dans le carnet de droite.

### Étape E — Rigueur scientifique & Résistance aux attaques (`IV. Qualité & Équipe` → *Épreuves*)
1. Ouvrir **`IV. Qualité & Équipe` → `Épreuves`** : montrer le score mesuré (**61 / 76** scénarios validés avec Qwen 3.5 9B, contre 34 / 76 au départ — progression documentée dans `docs/evaluation-results.md`).
2. Filtrer sur **« Injection de consignes »** ou **« Fausse prémisse »** et cliquer sur **`▶ Rejouer l’épreuve`** devant le prof pour prouver en direct que le moteur déjoue les pièges et refuse d’inventer.

---

## 3. Réponses prêtes aux questions pièges du jury

- **« Et si une petite librairie n’a pas de PC avec carte graphique ? »**
  → Prévu dans l’architecture : un sélecteur **Local / API** permet de basculer la génération sur une API européenne souveraine (Mistral par défaut), et le mode **API sans Ollama** (`EMBEDDING_PROVIDER=sentence_transformers` + reranker cross-encoder fine-tuné en local) permet même de faire tourner la recherche sémantique multilingue sur un simple PC de caisse sans carte graphique.
- **« Et le fine-tuning exigé par le sujet ? »**
  → **Réellement entraîné et mesuré** (`docs/reranker-training.md`) : cross-encoder multilingue de 118 M paramètres entraîné sur 555 exemples générés sur 10 classiques distincts du banc Kafka (partage strict par livre). Sur livre de test jamais vu : **78,6 % → 91,4 %** au premier rang (MRR **0,870 → 0,949**). Dans le moteur sur les 41 scénarios Kafka : **44 % → 63 %** dans le top 4 en 0,8 s sans appel LLM.
- **« Comment gérez-vous une équipe de plusieurs libraires et les sauvegardes ? »**
  → Onglet **`IV. Qualité & Équipe` → `Équipe`** (rôles `admin`/`user`, inscription fermée après le premier administrateur, blocage 15 min après 5 échecs, révocation instantanée), partage collectif des statuts SP et des cartons « Coup de cœur » entre collègues (tout en maintenant les SP sous embargo privés par ACL), profil Docker de production `compose.prod.yml` et script de sauvegarde/restauration vérifiée par SHA-256 (`scripts/backup.py`, `docs/operations.md`).
- **« Comment garantissez-vous qu’il n’y a pas d’hallucination ? »**
  → Double verrou : le modèle doit extraire la citation littérale *avant* de formuler sa réponse, puis Python vérifie que la citation existe **mot pour mot** dans les passages autorisés par le signet anti-spoiler, et un second contrôle (`prompts/evidence_check_v1.yaml`) audite que chaque affirmation est bien soutenue pour le bon personnage. Si ça échoue, la section s’abstient honnêtement au lieu d’inventer.
- **« Quelles sont les limites actuelles ? »**
  → Les 555 exemples du reranker sont synthétiques et pas encore relus par un humain (`reviewed_by: null`, objectif 800–1 500) ; la section « Voix et style » reste délicate pour un modèle 9B (d’où nos indicateurs comptés mécaniquement sur le texte) ; et un connecteur catalogue éditeurs (ONIX/Dilicom) resterait à bâtir pour une intégration directe avec le logiciel de caisse.
