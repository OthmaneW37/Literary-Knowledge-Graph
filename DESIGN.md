# DESIGN.md — NarrativeLens (« Édition Brochée & Ligne Claire »)

## Parti pris esthétique

NarrativeLens est une application de lecture et d'analyse de livres (y compris illustrés et bandes dessinées), conçue d'abord pour le lecteur avec des outils libraire en option. L'interface rejette intégralement les codes des applications SaaS génériques (barre latérale grise fixe, cartes arrondies à ombres floues, pastilles pastel, bulles de chat à avatars ronds) au profit d'un objet imprimé hybride :

1. **La Gazette & l'Édition Brochée française** : papier vergé ivoire posé sur un buvard journal, filets typographiques doubles (filet fort `2px` + filet maigre `1px`), lettrines sur les pages de lecture, mise en page structurée en colonnes séparées par des filets d'encre.
2. **La Ligne Claire franco-belge & l'Encre de Chine** : contours francs à la plume (`#161412`), ombres portées pleines sans flou (`3px 3px 0 #161412` / `5px 5px 0 #161412`), trame de points Ben-Day subtile sur la carte des personnages et les couvertures manquantes, et **cartouches ocre** pour les observations visuelles, alertes anti-spoiler et notes système.

---

## Palette de pigments (6 valeurs de base)

| Token | Hex | Rôle matériel |
| --- | --- | --- |
| `--desk-paper` | `#EAE1CE` | Papier journal / buvard d'atelier en fond de table, grain fibreux subtil |
| `--sheet-ivory` | `#FAF6EC` | Feuillet vergé ivoire principal (la page imprimée ouverte) |
| `--manila-tab` | `#DFD4BC` | Carton manille pressé (onglets, état technique, bandeaux secondaires) |
| `--india-ink` | `#161412` | Encre de Chine noire (filets structurels, typographie du livre, ombres franches au trait) |
| `--carmine-ink` | `#9E2424` | Rouge carmin d'imprimeur (filet d'édition, repère de chapitre actif, lettrines) |
| `--prussian-ink` | `#1B435D` | Bleu de Prusse stylo-plume (questions et notes du lecteur, appels de citations, liens) |
| `--cartouche-ochre` | `#F1D683` | Lavis ocre de cartouche BD / surlignage d'extrait cité (`<mark>`) |

*Couleurs secondaires fonctionnelles (encres atténuées)* :
- `--graphite` (`#575046`) : notes marginales, métadonnées secondaires.
- `--rule-soft` (`#C8BCA4`) : réglure fine à l'intérieur des listes denses.
- `--stamp-olive` (`#2B5B3F`) : encre verte de validation (tests de qualité).

---

## Typographie

Deux familles volontairement contrastées :

1. **`Newsreader`** (Serif optique éditorial, romain & italique véritable)
   - *Rôles* : Fronton de la gazette, titres d'œuvres, corps des réponses analytiques, citations littéraires et lecture par chapitre (longueur de ligne contrôlée `< 75` caractères pour la lecture continue).
2. **`IBM Plex Mono`** (Mécanographique / machine à écrire d'éditeur)
   - *Rôles* : étiquettes de relations, numéros de citation, carton à imprimer et valeurs techniques. Les boutons, onglets et réglages sont en `Newsreader`, à 13 px minimum.

---

## Règles structurelles & interdits (Anti-Slop)

- **Zéro rayon mou** : `border-radius: 0` partout (au maximum `2px` pour simuler un coin de carton découpé). Les pilules `999px` et cartes `12px` sont interdites.
- **Zéro ombre floue (`blur`)** : aucune ombre `rgba(0,0,0,0.1)` diffuse. Par défaut, un simple filet d'encre suffit ; le décalage franc (`box-shadow: 3px 3px 0 var(--india-ink)`) reste réservé à la carte des personnages et aux outils libraire.
- **Zéro barre latérale SaaS** : l'application conserve une mise en page papier avec un bandeau de tête, un sélecteur de livre et de limite de chapitre (« J'en suis au chapitre ») et des onglets sobres posés sur le bord supérieur de la page.
- **Zéro avatar rond de chatbot** : la vue *Questions* présente chaque échange comme une question encadrée en bleu de Prusse suivie d'une réponse claire avec appels de notes `[1]` et **Extraits cités** dépliables.
- **Carte des personnages et relations** : fond tramé façon papier à dessin, nœuds encrés à double contour pour les personnages, étiquettes nettes pour les relations et colonne de droite dédiée aux extraits cités.

---

## Vocabulaire

**Règle générale : mots simples d'abord.** L'esthétique reste celle du papier et de l'encre, mais les textes visibles ne doivent jamais imiter un jargon d'imprimerie ni un jargon technique. Chaque libellé doit être compris immédiatement par un lecteur.

Principes d'écriture :
- **Vouvoiement partout**, phrases courtes, un libellé = une action.
- **Aucun sur-titre décoratif** (ne pas ajouter de bandeau purement décoratif au-dessus d'un titre de page).
- **Aucun jargon technique hors administration** (pas de *BM25*, *embeddings*, *Neo4j*, *RRF*, *chunk*, *vectorisation* hors *Tests de qualité* et *État technique* / *Comptes*). Utiliser « recherche par mots » et « recherche par sens ».
- **Aucune promesse exagérée** : pas de « zéro hallucination », « garanti » ni « en moins d'une seconde ». Décrire des faits vérifiables (ex. « extraits limités au début du livre », « extraits vérifiés dans le texte »).
- **Public lecteur par défaut** : l'expression « service de presse » (toujours écrite en entier, jamais « SP ») est réservée aux outils libraire. Partout ailleurs, dire « livre ».

### Lexique de référence

| À éviter | À utiliser |
| --- | --- |
| Cahier / feuillet (conversation) | Questions / conversation |
| Interroger | Envoyer |
| Feuillets / passages découpés | Lire / extraits |
| Concordance | Rechercher |
| Planche, Dramatis personæ, encrage | Personnages, relations |
| Fiche éditoriale / Fiche lecture | Fiche |
| Dépouiller / dépouillement | Analyser / analyse |
| Signet | J'en suis au chapitre |
| Pupitre / volume / ouvrage / manuscrit | Livre |
| Pièces justificatives | Extraits cités |
| Fonds classique | Livres gratuits |
| SP (abréviation) | Service de presse (uniquement dans les outils libraire) ; « livre » ailleurs |
| Colophon / épreuves | État technique / Tests de qualité |
| BM25 / embeddings / vectorisation / RRF / chunk | Recherche par mots / recherche par sens / extrait (sauf administration) |
