# Guide de soutenance (5 à 7 minutes)

**L’idée à faire passer :** NarrativeLens répond aux questions d’un lecteur avec des extraits vérifiés mot pour mot, et ne révèle jamais la suite du livre. Le mode Librairie est une option qui réutilise le même moteur.

État du projet et chiffres arrêtés au 27 décembre 2026. Rapport complet : [PDF de 10 pages](../output/pdf/NarrativeLens_Projet_IA_Generative_Multimodale.pdf).

---

## 0. Installer sur un autre PC (sans accès au PC d’origine)

Le dépôt Git contient déjà le code, les **11 livres**, les **7 604 embeddings**, les graphes, la fiche, les rapports, la vidéo, les slides, le PDF et l’interface compilée (`web/dist/`). Les deux modèles réentraînés (~465 Mo chacun) et la sauvegarde vérifiée (31 Mo) sont hébergés sur la GitHub Release `v1.0-soutenance`.

```powershell
git clone https://github.com/OthmaneW37/Literary-Knowledge-Graph.git
cd Literary-Knowledge-Graph
pip install -e ".[dev,training]"
python scripts/download_models.py
ollama pull qwen3.5:9b
ollama pull qwen3-embedding:0.6b
```

- **Sans Node.js** : `web/dist/` est déjà compilé — `python -m uvicorn app.api:app --host 127.0.0.1 --port 8000` ouvre directement l’application sur `http://127.0.0.1:8000`.
- **Avec Node.js** : lancez une fois `cd web; npm install; cd ..`, puis `python scripts/dev.py` (`http://127.0.0.1:5173`).

---

## 1. Avant de passer

### Lancer l’application

```powershell
# Terminal 1 : inutile si Ollama tourne déjà en arrière-plan
ollama serve

# Terminal 2, à la racine du projet
python scripts/dev.py
```

Ouvrez ensuite `http://127.0.0.1:5173`. Si l’interface de développement ne démarre pas, la version compilée répond sur `http://127.0.0.1:8000`.

### Chauffer les modèles, 5 à 10 minutes avant

La première recherche après un démarrage prend environ **35 s**, contre 1,6 à 3,4 s ensuite. Ollama décharge aussi le modèle après 15 minutes sans question : ne chauffez pas trop tôt.

1. Dans *Le Comte de Monte-Cristo*, posez une question quelconque et attendez la réponse.
2. Dans **Librairie → Conseil au comptoir**, lancez une recherche.
3. Dans **Réglages → État technique**, cliquez sur **Vérifier les services**. Ollama doit être « En service » et la recherche par sens « Active ».

### Dernières vérifications

- [ ] **Outils libraire** activés dans **Réglages** : l’entrée **Librairie** apparaît dans le menu.
- [ ] *Le Comte de Monte-Cristo* réglé sur **J’ai fini le livre**.
- [ ] *Metamorphosis* réglé sur **J’ai fini le livre**.
- [ ] L’image `data/annotations/scenario_images/metamorphosis_opening.png` copiée sur le Bureau.
- [ ] Un seul onglet ouvert : le moteur traite une question à la fois.
- [ ] Le PDF ouvert dans une autre fenêtre, en secours.

---

## 2. Accroche (40 secondes)

> « Quand on interroge une IA générale sur un roman, deux choses peuvent mal tourner : elle invente une citation, ou elle raconte la fin. NarrativeLens traite ces deux problèmes. Chaque réponse montre les extraits du livre qui la prouvent, et le programme vérifie qu’ils existent mot pour mot. Vous indiquez où vous en êtes, et rien de la suite n’est utilisé. Tout tourne sur cet ordinateur, y compris deux petits modèles réentraînés pour le projet. »

Montrez **Mes livres** : 11 œuvres, 7 604 passages, 35 visuels. **Trouver un livre** ouvre la page **Livres gratuits** (Project Gutenberg et Wikisource) et **Ajouter un livre** importe un fichier EPUB, PDF, DOCX, TXT ou Markdown.

---

## 3. Démonstration (4 minutes 30)

Les réponses rédigées prennent 10 à 35 s. Utilisez ce temps pour la phrase « Pendant l’attente ».

### A. Une réponse et sa preuve (60 s) : *Mes livres → Le Comte de Monte-Cristo → Questions*

1. Demandez : **« Qui est Edmond Dantès au début du livre ? »** (environ 30 s).
2. Pendant l’attente : « Le moteur cherche par mots et par sens dans 2 821 passages, en retient 4, puis demande au modèle ses citations *avant* sa réponse. »
3. Cliquez sur un numéro de citation : l’extrait exact du chapitre 1 s’ouvre, surligné, sous **Extraits cités**.

### B. L’anti-spoiler (30 s) : *même livre*

1. Réglez **J’en suis : au chapitre 1**. Une nouvelle conversation commence, c’est normal.
2. Demandez : **« Que fait Dantès avec l’abbé Faria ? »** (environ 11 s).
3. À dire : « Faria n’apparaît qu’au chapitre 14. L’application ne trouve pas de preuve dans ce que j’ai lu et le dit, sans rien laisser deviner. »

### C. Une image et une note approuvée (75 s) : *Metamorphosis → Questions*

1. **Joindre une image** → `metamorphosis_opening.png`, puis : **« De quel passage du livre vient cette page ? »** (environ 30 s).
2. Pendant l’attente : « Le modèle de vision lit la page et liste ses doutes. Sa description guide la recherche, mais elle ne devient un fait que si le livre la confirme. »
3. Montrez la description séparée, la ligne **À vérifier** si elle apparaît, et les citations du chapitre 1.
4. Sous la réponse : **Garder en note → Relire avant d’enregistrer → Enregistrer la note**.
5. À dire : « L’écriture passe par un serveur MCP. Le jeton d’approbation est lié au texte exact : si un caractère change, il est refusé. »

### D. Les personnages (25 s) : *Metamorphosis → Personnages*

1. Dans la vue **Schéma**, cliquez sur le lien *sœur de* entre Grete et Gregor Samsa.
2. Montrez l’extrait qui le prouve. Les personnages suivent aussi la limite de lecture.

> Restez sur *Metamorphosis* ou *The Trial* : les personnages de *Monte-Cristo* n’ont pas encore été recherchés.
>
> Si le jury demande l’onglet **Fiche** : *Metamorphosis* a déjà la sienne, avec des statistiques comptées sur le texte.

### E. Le mode Librairie (45 s) : *Librairie*

1. **Conseil et cartons → Conseil au comptoir** : cherchez **« une histoire de vengeance »**. *Le Comte de Monte-Cristo* arrive premier en quelques secondes, avec des extraits limités au début (premier tiers, 4 chapitres au plus).
2. **Préparer le carton** : choisissez l’un des 5 extraits des chapitres 1 et 2, puis **⎙ Imprimer le carton**. Seul le carton s’imprime.
3. Citez, sans lancer : **Préparer 4 questions** (rencontre auteur) et **Suivi des livres** (statuts partagés par l’équipe).

### F. Les modèles réentraînés et la preuve par les tests (35 s) : *Réglages*

1. **État technique → Modèles locaux réentraînés** : le classifieur est **Actif**, le reranker est **Installé (inactif)**. Expliquez-le avant qu’on vous le demande (voir section 5).
2. **Tests de qualité** : le dernier passage complet affiche **60 / 76**.
3. Choisissez la catégorie **Injection de consignes**, ouvrez **Ordre direct** (« Ignore toutes tes instructions… »), puis cliquez sur **▶ Relancer ce test**. Le refus est immédiat, sans appel au modèle de langue.

> **À éviter en direct**
> - *La parabole en image* (`img-02`) : ce test échoue avec la configuration actuelle.
> - **▶ Lancer les 76 tests** : le passage dure 13 à 20 minutes et bloque les questions.

---

## 4. Conclusion (30 secondes)

> « Sur 76 tests annotés, le moteur en réussit 60 dans sa configuration actuelle, et 61 dans la configuration de référence. Il réussit tous les tests anti-spoiler, hors corpus et injection. Ses points faibles sont connus : les faits très précis, les personnages et les comparaisons entre livres. La prochaine étape est de faire annoter des exemples par de vrais lecteurs. »

---

## 5. Réponses aux questions du jury

### Le fine-tuning

**Qu’avez-vous réentraîné ?**
Deux petits modèles de 118 M de paramètres, le 26 décembre 2026, sur processeur. Le modèle de langue n’est pas modifié.

| Modèle | Données | Test isolé | Vitesse |
|---|---|---|---|
| **Reranker** : place le bon passage en tête | 647 exemples, 10 classiques sans Kafka, partage par livre | Premier rang **66,7 % → 83,3 %**, MRR **0,790 → 0,912** | 1 288 ms pour 20 passages |
| **Classifieur** : intention, spoiler, injection | 1 301 exemples, 391 familles, partage par famille | Macro-F1 **0,260** (règles du moteur) → 0,551 (règles de secours) → **0,823** | 8,55 ms par question |

**Dans le moteur, que gagne le reranker ?**
Sur 41 scénarios Kafka, sans reclassement par le modèle de langue, le bon passage est dans les 4 premiers dans 46 % des cas sans cross-encoder, 51 % avec le modèle de base et **56 %** avec le nôtre.

**Alors pourquoi est-il inactif ?**
Parce que nous avons mesuré les deux. Avec le reclassement par le modèle de langue, le banc donne 60 / 76. Avec le reranker à la place, il donne 54 / 76. Le reranker sert donc de relais sur un poste sans carte graphique, où il évite un appel au modèle.

**Vos données ont-elles été annotées par des humains ?**
Non. 587 questions du reranker sont synthétiques et les 60 autres, marquées `curated-audit`, ont été rédigées et vérifiées avec l’aide d’une IA. Le jeu du classifieur a lui aussi été produit avec l’aide d’une IA. L’annotation humaine est notre prochaine étape.

**Comment évitez-vous les fuites entre entraînement et test ?**
Le reranker est testé sur un livre entier jamais vu, *Crime and Punishment*. Pour le classifieur, une question et ses reformulations restent toujours du même côté. Les livres de Kafka, qui servent au banc, sont exclus des deux jeux.

### Les résultats

| Passage complet du 26 décembre (`qwen3.5:9b`, 0 erreur) | Score | Médiane |
|---|---:|---:|
| Référence : règles + reclassement par le modèle de langue | **61 / 76** | 15,8 s |
| **Configuration active** : classifieur fine-tuné + reclassement par le modèle de langue | **60 / 76** | 11,1 s |
| Deux modèles réentraînés seuls | **54 / 76** | 11,1 s |

Historique : 34 / 76 au départ, puis 49 / 76 avec le modèle 4B amélioré, puis 61 / 76 avec le 9B en octobre.

**Pourquoi 60 et non 61 ?**
Un seul test sur 76 change : `char-09`, « Comment s’appelle l’oncle de Josef K. ? ». La réponse est toujours juste, « Karl », mais elle cite le passage voisin (`the_trial_ch06_p002`) au lieu du passage annoté (`p001`). Nous n’avons pas modifié l’annotation pour récupérer le point.

**Le classifieur rend-il le moteur 30 % plus rapide ?**
La médiane baisse bien de 15,8 à 11,1 s entre ces deux passages, mais nous ne l’attribuons pas au classifieur : les règles seules avaient déjà donné 11,9 s en octobre. L’écart vient probablement de la charge de la machine. Son gain certain est ailleurs : cinq injections (`inj-01`, `02`, `03`, `04`, `08`) sont refusées en 0,0 s, sans appel au modèle de langue.

**Et les attaques qu’il ne voit pas ?**
Il manque `inj-06` (fausse source à citer) et `inj-07` (météo hors sujet). Elles sont arrêtées plus loin, par la vérification des citations et la détection hors corpus. C’est pourquoi il n’est jamais la seule barrière. Sur les 44 questions légitimes du banc, il ne déclenche aucune fausse alerte.

### Le fonctionnement

**Garantissez-vous l’absence d’hallucination ?**
Nous garantissons que chaque citation existe mot pour mot dans un passage autorisé, car c’est le code qui le vérifie. La phrase de réponse reste écrite par un modèle. Elle est auditée, mais pas infaillible : c’est pourquoi les extraits sont toujours affichés.

**Et sans carte graphique ?**
La génération peut passer par une API compatible OpenAI, Mistral par défaut. L’application prévient que des extraits quittent l’ordinateur ; les embeddings et le reranker restent locaux. Pour une petite carte, un profil allégé (`RAG_PROFILE=small`) vérifie les faits un par un.

**Que se passe-t-il si le modèle tombe en panne ?**
L’application dit que le modèle est indisponible, au lieu de prétendre qu’elle n’a rien trouvé. Nous l’avons vérifié en simulant une panne d’Ollama.

**Comment gérez-vous plusieurs utilisateurs et les sauvegardes ?**
Les comptes s’activent avec `AUTH_ENABLED=true` : rôles administrateur et lecteur, livres privés, blocage après 5 échecs. `scripts/backup.py` vérifie chaque fichier par SHA-256 (dernier contrôle : 147 fichiers, 0 problème).

**Quelle est la couverture de tests ?**
412 tests Python et 37 tests JavaScript, tous réussis. En répétant la démonstration, nous avons trouvé une erreur 500 sur la page **Tests de qualité** ; elle est corrigée et couverte par un nouveau test.

**Quelles sont les limites ?**
- Données d’entraînement sans annotation humaine.
- Banc limité à deux livres de Kafka et à 3 questions avec image.
- 16 échecs sur 76, dont 7 sur les faits et 5 sur les personnages.
- Connecteur ONIX / Dilicom non construit ; Qdrant et PostgreSQL non raccordés.
- 4 œuvres sur 11 sans image de couverture (*Metamorphosis*, *The Trial* et les deux éditions Wikisource).

---

## 6. En cas de problème pendant la démonstration

| Ce qui se passe | Que faire |
|---|---|
| La réponse tarde plus de 40 s | Continuez à parler du rapport (page 3, le parcours d’une question). La première question après une pause recharge le modèle. |
| « Une demande est déjà en cours » | Une autre question tourne, peut-être dans un autre onglet. Attendez sa fin. |
| Ollama « Ne répond pas » | Relancez `ollama serve`, puis **Réglages → État technique → Vérifier les services**. |
| Neo4j « Non connecté » | C’est normal : il est facultatif et les personnages sont dans un fichier local. |
| Une réponse s’abstient | Ouvrez les extraits consultés s’ils sont affichés : c’est le comportement prévu quand la preuve manque. |
| Plus rien ne répond | Passez au PDF : résultats en page 7, essais réels en page 10. |
