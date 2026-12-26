# NarrativeLens

Posez des questions sur vos livres et obtenez des réponses accompagnées d’extraits vérifiés dans le texte, sans vous faire révéler la suite.

## Ce que vous pouvez faire

- **Questions** : interrogez un ou plusieurs livres en français ou en anglais, avec une image facultative (page, carte, illustration). Chaque réponse renvoie aux **Extraits cités** dans le livre.
- **Protection anti-spoiler** : indiquez « **J’en suis au chapitre** » pour limiter les réponses, les recherches et les personnages à ce que vous avez déjà lu.
- **Lire et Rechercher** : parcourez les chapitres du livre et retrouvez un passage par mots ou par sens.
- **Personnages et relations** : affichez les personnages rencontrés et les liens entre eux, chacun relié à son extrait.
- **Fiche** : créez une fiche récapitulative du livre avec statistiques (mots, temps de lecture, part de dialogues) et parties rédigées avec citations, exportable en Markdown ou PDF.
- **Livres gratuits ou fichiers personnels** : ouvrez des livres du domaine public (Wikisource, Project Gutenberg) ou importez vos fichiers (EPUB, PDF, DOCX, TXT, Markdown).

## Installation

Prérequis : Python 3.11+, Node.js 20+, npm et [Ollama](https://ollama.com). Sous PowerShell :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
ollama pull qwen3.5:9b
ollama pull qwen3-embedding:0.6b
cd web
npm install
cd ..
```

## Lancement

Depuis la racine du projet :

```powershell
python scripts/dev.py
```

Ouvrez ensuite `http://127.0.0.1:5173` dans votre navigateur. Appuyez sur `Ctrl+C` dans le terminal pour arrêter l’application.

## Premier usage pas à pas

1. Ouvrez **Livres gratuits** pour ajouter un classique du domaine public, ou cliquez sur **Ajouter un livre** pour importer un fichier EPUB, PDF, DOCX, TXT ou Markdown.
2. Ouvrez le livre puis réglez **J’en suis au chapitre** si vous ne l’avez pas encore terminé.
3. Rendez-vous dans **Questions**, saisissez votre question et cliquez sur **Envoyer**.
4. Cliquez sur un numéro de citation ou dépliez **Extraits cités** pour relire le passage exact dans le livre.

## Quel modèle choisir selon votre carte graphique ?

- **Carte graphique de 12 à 16 Go** : gardez le modèle par défaut `qwen3.5:9b` (6,6 Go, texte et images).
- **Machine plus modeste** : installez `qwen3.5:4b-q4_K_M` et indiquez-le dans `.env` (`OLLAMA_MODEL` et `VLM_MODEL`). Les réponses sont nettement moins fiables.
- **Sans carte graphique** : vous pouvez brancher une API compatible OpenAI (par exemple Mistral) tout en gardant vos livres et votre recherche en local ; voir [docs/technique.md](docs/technique.md).

## Limites à connaître

- **Fiabilité mesurée** : le moteur obtient **61/76** au banc de tests de qualité avec `qwen3.5:9b` en local (voir [docs/evaluation-results.md](docs/evaluation-results.md)).
- **Première analyse** : préparer un gros livre prend du temps sur une petite machine (la recherche par mots répond déjà pendant que la recherche par sens se termine).
- **Relecture nécessaire** : les extraits cités sont vérifiés mot pour mot dans le texte, mais la formulation de la réponse reste générée par un modèle d’IA et gagne à être relue.
- **Confidentialité** : en mode local, vos livres ne quittent pas votre ordinateur. Si vous activez une API externe, seuls les extraits envoyés pour rédiger la réponse transitent vers ce service.

## Mode libraire optionnel

NarrativeLens est conçu d’abord pour le lecteur. Si vous travaillez en librairie, vous pouvez activer les **outils libraire** dans **Réglages** pour accéder au conseil client au comptoir (extraits limités au premier tiers du livre), au suivi des services de presse, aux cartons « Coup de cœur » imprimables et à la préparation de questions pour les rencontres auteurs.

## Documentation

- [Documentation technique](docs/technique.md) : configuration `.env`, mode API sans Ollama, reranker, MCP, services optionnels, architecture et commandes.
- [Exploitation et déploiement](docs/operations.md) : Docker, comptes utilisateurs, sauvegardes et maintenance.
- [Tests de qualité](docs/evaluation.md) et [résultats mesurés](docs/evaluation-results.md).
- Modèles locaux réentraînés : [reranker cross-encoder](docs/reranker-training.md) et [classifieur d’intention, anti-spoiler et anti-injection](docs/intent-classifier-training.md).
- [Principes graphiques et vocabulaire](DESIGN.md) · [Journal des versions](CHANGELOG.md).
