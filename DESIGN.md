# DESIGN.md — NarrativeLens (« Édition Brochée & Ligne Claire »)

## Parti pris esthétique

NarrativeLens est un cabinet d'analyse éditoriale de manuscrits et de romans (y compris illustrés et bandes dessinées). L'interface rejette intégralement les codes des applications SaaS génériques (barre latérale grise fixe, cartes arrondies à ombres floues, pastilles pastel, bulles de chat à avatars ronds) au profit d'un objet imprimé hybride :

1. **La Gazette & l'Édition Brochée française** : papier vergé ivoire posé sur un buvard journal, filets typographiques doubles (filet fort `2px` + filet maigre `1px`), lettrines sur les feuillets de lecture, mise en page structurée en colonnes séparées par des filets d'encre.
2. **La Ligne Claire franco-belge & l'Encre de Chine** : contours francs à la plume (`#161412`), ombres portées pleines sans flou (`3px 3px 0 #161412` / `5px 5px 0 #161412`), trame de points Ben-Day subtile sur la planche du graphe et les couvertures manquantes, et **cartouches narratifs ocre** pour les observations visuelles, alertes anti-spoiler et notes système.

---

## Palette de pigments (6 valeurs de base)

| Token | Hex | Rôle matériel |
| --- | --- | --- |
| `--desk-paper` | `#EAE1CE` | Papier journal / buvard d'atelier en fond de table, grain fibreux subtil |
| `--sheet-ivory` | `#FAF6EC` | Feuillet vergé ivoire principal (la page imprimée ouverte) |
| `--manila-tab` | `#DFD4BC` | Carton manille pressé (onglets de registre, colophon, bandeaux secondaires) |
| `--india-ink` | `#161412` | Encre de Chine noire (filets structurels, typographie du livre, ombres franches au trait) |
| `--carmine-ink` | `#9E2424` | Rouge carmin d'imprimeur (filet d'édition, tampons de comité, signet actif, lettrines) |
| `--prussian-ink` | `#1B435D` | Bleu de Prusse stylo-plume (questions et notes du lecteur, appels de citations, liens) |
| `--cartouche-ochre` | `#F1D683` | Lavis ocre de cartouche BD / surlignage d'épreuve vérifiée (`<mark>`) |

*Couleurs secondaires fonctionnelles (encres atténuées)* :
- `--graphite` (`#575046`) : notes marginales, métadonnées secondaires.
- `--rule-soft` (`#C8BCA4`) : réglure fine de cahier à l'intérieur des listes denses.
- `--stamp-olive` (`#2B5B3F`) : encre verte de tampon « Bon à tirer / Vérifié » (banc d'essai).

---

## Typographie

Deux familles volontairement contrastées :

1. **`Newsreader`** (Serif optique éditorial, romain & italique véritable)
   - *Rôles* : Fronton de la gazette, titres d'œuvres, corps des réponses analytiques, citations littéraires et lecture par chapitre (longueur de ligne contrôlée `< 75` caractères pour la lecture continue).
2. **`IBM Plex Mono`** (Mécanographique / machine à écrire d'éditeur)
   - *Rôles* : Onglets de registre, cotes de bibliothèque, tampons d'épreuve, compteurs lexicaux, cartouches techniques, boutons d'action et contrôles de filtrage.

---

## Règles structurelles & interdits (Anti-Slop)

- **Zéro rayon mou** : `border-radius: 0` partout (au maximum `2px` pour simuler un coin de carton découpé). Les pilules `999px` et cartes `12px` sont interdites.
- **Zéro ombre floue (`blur`)** : aucune ombre `rgba(0,0,0,0.1)` diffuse. Toute élévation utilise un décalage franc à l'encre de Chine (`box-shadow: 3px 3px 0 var(--india-ink)`).
- **Zéro barre latérale SaaS** : l'application s'ouvre comme un numéro de revue / dossier de comité avec un **Fronton (Masthead)**, une **Réglette de lecture** (sélection de manuscrits, signet anti-spoiler, mode d'analyse) et une **rangée d'onglets d'index découpés** posés sur le bord supérieur du feuillet.
- **Zéro avatar rond de chatbot** : la vue *Cahier de lecture* présente chaque échange comme une **Question au crayon/plume** (cartouche encré bleu de Prusse) suivie d'une **Note analytique composée** avec appels de notes `[1]` encadrés et fiches de preuves détachables.
- **Planche Dramatis Personæ (Graphe)** : fond tramé façon planche à dessin, médaillons/cartouches encrés à double contour pour les personnages, phylactères/étiquettes encrés pour les relations, colonne de droite traitée comme un carnet de pièces justificatives.
