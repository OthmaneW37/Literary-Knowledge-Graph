"""Structured literary questions drafted with AI assistance, anchored to real passages of the training books.

Each anchor holds a question, the words that must appear in the answering
passage, and the short answer. The passage is found in the installed books by
exact phrase, never guessed: an anchor whose words are not in the edition is
reported and left out. Hard negatives come from BM25 in the same book.

    python training/curated_examples.py --dry-run     # yield, without writing
    python training/curated_examples.py               # data/training/curated_literary_qa.jsonl

Install the books first:

    python training/generate_synthetic.py --download-only \
        --books 1342:en,1400:en,345:en,174:en,84:en,2554:en,14155:fr,5711:fr,4650:fr,2610:en

2610 is an English translation of Notre-Dame de Paris, despite its title.

Provenance: the questions were drafted with an AI assistant, then each matched
passage was checked against its answer. `reviewed_by: "curated-audit"` names
that check. It does not mean that a human annotator signed each example.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    from .generate_synthetic import (QuestionFilter, copies_passage, neighbours, normalized_words, read_json,
                                     refuse_benchmark_works)
except ImportError:
    from generate_synthetic import (QuestionFilter, copies_passage, neighbours, normalized_words, read_json,
                                    refuse_benchmark_works)

ROOT = Path(__file__).resolve().parent.parent
from rag.local_index import LocalLiteraryIndex  # noqa: E402  (generate_synthetic puts src on the path)

MIN_PASSAGE_WORDS = 120
BOOKS = {"1342": "Pride and Prejudice", "1400": "Great Expectations", "345": "Dracula",
         "174": "The Picture of Dorian Gray", "84": "Frankenstein", "2554": "Crime and Punishment",
         "14155": "Madame Bovary", "5711": "Germinal", "4650": "Candide", "2610": "Notre-Dame de Paris (en anglais)"}
FRENCH_BOOKS = {"14155", "5711", "4650"}


@dataclass(frozen=True)
class Anchor:
    book: str
    language: str  # of the question
    question: str
    phrases: tuple[str, ...]  # all of them, in the same passage
    answer: str

    @property
    def work_id(self) -> str:
        return f"gutenberg_{self.book}"


def _anchor(book: str, language: str, question: str, phrases: str, answer: str) -> Anchor:
    return Anchor(book, language, question, tuple(part.strip() for part in phrases.split("|")), answer)


ANCHORS = [
    # Pride and Prejudice
    _anchor("1342", "fr", "Quelle propriété des environs vient enfin de trouver un locataire, à la grande joie de Mme Bennet ?",
            "Netherfield Park is let at last", "Netherfield Park"),
    _anchor("1342", "en", "How does Darcy dismiss Elizabeth when Bingley offers to introduce her at the ball?",
            "not handsome enough to tempt me", "He finds her tolerable but not handsome enough"),
    _anchor("1342", "fr", "Pourquoi les filles de M. Bennet n’hériteront-elles pas du domaine de leur père ?",
            "entailed, in default of heirs male", "Le domaine revient à un parent éloigné, faute d’héritier mâle"),
    _anchor("1342", "en", "Thanks to whom did Mr. Collins obtain his parish?",
            "Lady Catherine de Bourgh when the living of Hunsford was vacant", "Lady Catherine de Bourgh"),
    _anchor("1342", "fr", "En quels termes M. Darcy avoue-t-il ses sentiments à Elizabeth pour la première fois ?",
            "ardently I admire and love you", "Il dit l’admirer et l’aimer ardemment, malgré ses efforts"),
    _anchor("1342", "en", "Why are the Bingley sisters shocked by the way Elizabeth came to Netherfield?",
            "above her ancles in dirt", "She walked miles alone through the mud"),
    # Great Expectations
    _anchor("1400", "fr", "Qu’est-ce que le forçat du cimetière ordonne à Pip de lui apporter ?",
            "that file and them wittles", "Une lime et de la nourriture"),
    _anchor("1400", "en", "What strange detail does Pip notice about the timepieces around Miss Havisham?",
            "her watch had stopped at twenty minutes to nine", "They all stopped at twenty to nine"),
    _anchor("1400", "fr", "Qu’y a-t-il sous les toiles d’araignée, sur la longue table de Miss Havisham ?",
            "A bride-cake. Mine", "Son gâteau de mariage"),
    _anchor("1400", "fr", "Quelle nouvelle M. Jaggers vient-il annoncer à Pip devant Joe ?",
            "communication I have got to make is, that he has great expectations", "Pip a de grandes espérances de fortune"),
    _anchor("1400", "en", "What object is found next to Mrs. Joe after she is struck down?",
            "a convict's leg-iron which had been filed asunder", "A convict's leg-iron"),
    _anchor("1400", "fr", "Quel est le vrai nom du forçat revenu voir Pip à Londres ?",
            "Magwitch|chrisen'd Abel", "Abel Magwitch"),
    # Dracula
    _anchor("345", "fr", "Quel objet protecteur l’aubergiste donne-t-elle à Jonathan Harker avant son départ ?",
            "taking a crucifix from her neck offered it to me", "Un crucifix"),
    _anchor("345", "en", "What does Harker discover about the Count while shaving?",
            "there was no reflection of him in the mirror", "He casts no reflection"),
    _anchor("345", "fr", "De quelle façon inquiétante Harker voit-il le comte sortir du château ?",
            "begin to crawl down the castle wall", "Il rampe le long du mur, tête en bas"),
    _anchor("345", "en", "What was the Russian ship wrecked at Whitby carrying?",
            "almost entirely in ballast of silver sand", "Silver sand and wooden boxes filled with mould"),
    _anchor("345", "fr", "À quelles bêtes Renfield s’intéresse-t-il après les mouches ?",
            "turned his mind now to spiders", "Aux araignées"),
    _anchor("345", "fr", "Pourquoi Lucy croit-elle que Van Helsing plaisante en lui offrant des fleurs ?",
            "these flowers are only common garlic", "Ce sont de simples fleurs d’ail"),
    # The Picture of Dorian Gray
    _anchor("174", "fr", "Quel souhait insensé Dorian formule-t-il devant son portrait achevé ?",
            "the picture that was to grow old", "Rester jeune pendant que le tableau vieillit"),
    _anchor("174", "en", "Which alteration does Dorian first see in his portrait after leaving the theatre?",
            "One would have said that there was a touch of cruelty in the mouth", "A cruel expression around the mouth"),
    _anchor("174", "fr", "Quelle pièce poussiéreuse Dorian demande-t-il à sa gouvernante d’ouvrir ?",
            "He asked her for the key of the schoolroom", "L’ancienne salle d’étude"),
    _anchor("174", "en", "How is Basil Hallward killed?",
            "the great vein that is behind the ear", "Dorian stabs him in the neck"),
    _anchor("174", "en", "Which part was Sibyl Vane performing the night Dorian first talked to her?",
            "She had been playing Rosalind", "Rosalind"),
    _anchor("174", "fr", "Que trouve Dorian en haut après le départ d’Alan Campbell ?",
            "horrible smell of nitric acid", "Une odeur d’acide nitrique, et le corps a disparu"),
    # Frankenstein
    _anchor("84", "en", "What was the weather and season like when Victor's creature came alive?",
            "dreary night of November|accomplishment of my toils", "A dreary, rainy November night"),
    _anchor("84", "fr", "Quel phénomène détruit le vieux chêne près de la maison des Frankenstein ?",
            "stream of fire issue from an old and beautiful oak", "La foudre"),
    _anchor("84", "fr", "Dans quelle université les parents de Victor l’envoient-ils étudier ?",
            "I should become a student at the university of Ingolstadt", "Ingolstadt"),
    _anchor("84", "en", "What tragedy does Victor learn about in his father's letter?",
            "William is dead", "The murder of his little brother William"),
    _anchor("84", "fr", "Où Victor s’installe-t-il pour fabriquer une compagne à sa créature ?",
            "one of the remotest of the Orkneys as the scene of my labours", "Sur une île isolée des Orcades"),
    _anchor("84", "en", "What does the explorer Walton hope to find in the Arctic?",
            "by discovering a passage near the pole", "A northern passage, and the secret of the magnet"),
    # Crime and Punishment
    _anchor("2554", "fr", "Combien de pas y a-t-il entre l’immeuble de Raskolnikov et celui de l’usurière ?",
            "exactly seven hundred and thirty", "Sept cent trente"),
    _anchor("2554", "en", "Which family keepsakes could Raskolnikov still take to the pawnbroker?",
            "his father's old silver watch and a little gold ring", "His father's watch and a ring from his sister"),
    _anchor("2554", "en", "Why did Sonia have to move out of the family lodging?",
            "has been forced to take a yellow ticket", "She was registered as a prostitute and the landlady refused her"),
    _anchor("2554", "fr", "Quel récit de l’Évangile Sonia lit-elle à voix haute à Raskolnikov ?",
            "a certain man was sick named Lazarus of Bethany", "La résurrection de Lazare"),
    _anchor("2554", "en", "What does Sonia hang around Raskolnikov's neck?",
            "put the wooden cross on his neck", "A cypress wood cross"),
    _anchor("2554", "fr", "Selon la théorie de Raskolnikov, qu’ont en commun les grands législateurs de l’histoire ?",
            "Lycurgus, Solon, Mahomet, Napoleon", "Ils ont tous été des criminels en brisant l’ancienne loi"),
    # Madame Bovary
    _anchor("14155", "fr", "Que comprend la classe quand le nouvel élève bredouille son nom ?",
            "ce mot: Charbovari", "Charbovari"),
    _anchor("14155", "fr", "De quelle infirmité Charles entreprend-il de guérir Hippolyte ?",
            "quelle espèce de pied-bot il avait|Hippolyte", "Un pied bot"),
    _anchor("14155", "fr", "Quelle trouvaille Charles fait-il sur la route au retour du château ?",
            "il ramassa un porte-cigares tout bordé de soie verte", "Un porte-cigares de soie verte"),
    _anchor("14155", "fr", "Où Rodolphe dissimule-t-il sa lettre de rupture ?",
            "cueillir une corbeille d'abricots", "Au fond d’une corbeille d’abricots"),
    _anchor("14155", "en", "What poison has Emma swallowed, according to her letter?",
            "Charles montra la lettre. C'était de l'arsenic", "Arsenic"),
    _anchor("14155", "en", "What does the coach that serves Yonville look like?",
            "l'Hirondelle enfin s'arrêta|un coffre jaune porté par deux grandes roues", "A yellow box on two large wheels"),
    # Germinal
    _anchor("5711", "fr", "D’où vient le surnom du vieux charretier que rencontre Étienne ?",
            "je m'appelle Bonnemort|On m'a retiré trois fois", "Il a survécu à trois accidents de mine"),
    _anchor("5711", "fr", "Depuis combien d’années le plus vieux cheval du Voreux vit-il sous terre ?",
            "le doyen de la mine|dix ans", "Dix ans"),
    _anchor("5711", "fr", "Chez quel commerçant la Maheude a-t-elle une dette ?",
            "Nous devons soixante francs à Maigrat", "Maigrat"),
    _anchor("5711", "fr", "À quel bruit Catherine apprend-elle à Étienne à reconnaître le gaz ?",
            "pareil à un sifflement d'oiseau|C'est du grisou", "Un petit sifflement d’oiseau"),
    _anchor("5711", "en", "What do the hungry strikers chant while crossing the plain?",
            "Du pain! du pain! du pain!|la faim des six semaines de grève", "They cry out for bread"),
    _anchor("5711", "en", "How old is Jeanlin, and with whom does he share his bed?",
            "couché avec son frère Jeanlin, qui achevait sa onzième année", "Almost eleven; with his brother Zacharie"),
    # Candide
    _anchor("4650", "fr", "Pour quelle faute Candide est-il mis à la porte par le baron ?",
            "chassa Candide du château", "Il a embrassé Cunégonde derrière un paravent"),
    _anchor("4650", "fr", "Quels animaux tirent les voitures au pays d’Eldorado ?",
            "traînés rapidement par de gros moutons rouges", "De gros moutons rouges"),
    _anchor("4650", "fr", "Comment l’esclave rencontré près de Surinam explique-t-il ses mutilations ?",
            "C'est à ce prix que vous mangez du sucre en Europe", "Ce sont les punitions des sucreries"),
    _anchor("4650", "en", "What is Candide's final answer to Pangloss's reasoning?",
            "Cela est bien dit, répondit Candide, mais il faut cultiver notre jardin", "We must cultivate our garden"),
    _anchor("4650", "fr", "Qui prend soin de Candide quand il mendie en Hollande ?",
            "un bon anabaptiste, nommé Jacques", "L’anabaptiste Jacques"),
    _anchor("4650", "en", "How do the scholars of Lisbon plan to prevent another earthquake?",
            "secret infaillible pour empêcher la terre de trembler", "By burning people in an auto-da-fé"),
    # Notre-Dame de Paris, English translation
    _anchor("2610", "fr", "Quel animal accompagne la jeune bohémienne dans ses spectacles de rue ?",
            "a pretty little white goat", "Une petite chèvre blanche, Djali"),
    _anchor("2610", "en", "What is the name of the handsome officer who saves the gypsy at night?",
            "Captain Phœbus de Châteaupers, at your service", "Phoebus de Chateaupers"),
    _anchor("2610", "fr", "Quel métier exerce Quasimodo, et pour le compte de qui ?",
            "he's the bellringer of my brother, the archdeacon", "Sonneur de cloches pour l’archidiacre"),
    _anchor("2610", "fr", "Que fait la bohémienne pour Quasimodo quand il souffre au pilori ?",
            "detaching a gourd from her girdle", "Elle lui donne à boire"),
    _anchor("2610", "en", "What does the archdeacon predict when he compares the printed book to the cathedral?",
            "from the book to the church|this will kill that", "The book will kill the building"),
    _anchor("2610", "en", "What does Quasimodo shout after snatching the condemned girl from the scaffold?",
            "lifting the young girl above his head|Sanctuary", "Sanctuary!"),
]


@dataclass
class Match:
    anchor: Anchor
    passage: object | None = None
    negatives: tuple = ()
    problem: str = ""


def contains_phrases(text: str, phrases) -> bool:
    """Every phrase, compared word by word: case, accents, quotes and line breaks do not matter."""
    haystack = f" {' '.join(normalized_words(text))} "
    return all(f" {' '.join(normalized_words(phrase))} " in haystack for phrase in phrases)


def match_anchor(anchor: Anchor, index: LocalLiteraryIndex, negatives: int = 3) -> Match:
    passages = [p for p in index.passages if p.work_id == anchor.work_id]
    if not passages:
        return Match(anchor, problem="livre absent")
    # Chapter 0 is the front matter: prefaces and lists of illustrations quote the novel.
    answering = [p for p in passages if contains_phrases(p.text, anchor.phrases)]
    usable = [p for p in answering if str(p.chapter) != "0" and len(p.text.split()) >= MIN_PASSAGE_WORDS]
    if not usable:
        return Match(anchor, problem="passage trop court ou liminaire" if answering else "phrase introuvable")
    # Overlapping windows can share the phrase: keep the one that shows most of the scene around it.
    passage = max(usable[:2], key=lambda p: len(p.text.split()))
    if copies_passage(anchor.question, passage.text):
        return Match(anchor, passage, problem="question recopiée du passage")
    # A passage that also holds the answer would be a wrong negative.
    excluded = neighbours(passage, index) | {p.chunk_id for p in answering}
    ranked = index.search(anchor.question, work_ids=[anchor.work_id], top_k=negatives + len(excluded) + 3)
    hard = tuple(p for p in ranked if p.chunk_id not in excluded and p.text != passage.text)[:negatives]
    if not hard:
        # A French question about an English text may share no word with it: search with the answer instead.
        ranked = index.search(" ".join(anchor.phrases), work_ids=[anchor.work_id], top_k=negatives + len(excluded) + 3)
        hard = tuple(p for p in ranked if p.chunk_id not in excluded and p.text != passage.text)[:negatives]
    return Match(anchor, passage, hard, "" if hard else "aucun négatif")


def build(index: LocalLiteraryIndex, anchors=None, negatives: int = 3) -> tuple[list[dict], list[Match]]:
    """Training rows, and the anchors left out with the reason."""
    questions = QuestionFilter()
    rows, unmatched = [], []
    for anchor in ANCHORS if anchors is None else anchors:
        match = match_anchor(anchor, index, negatives)
        if not match.problem:
            match.problem = questions.problem(anchor.question, match.passage.text, anchor.work_id) or ""
        if match.problem:
            unmatched.append(match)
            continue
        questions.accept(anchor.question, anchor.work_id)
        rows.append({"question": anchor.question, "positive": match.passage.text,
                     "hard_negatives": [p.text for p in match.negatives],
                     "work_id": anchor.work_id, "group_id": anchor.work_id,
                     "source_ids": [match.passage.chunk_id, *(p.chunk_id for p in match.negatives)],
                     "question_language": anchor.language, "answer": anchor.answer,
                     "generated_by": None, "reviewed_by": "curated-audit"})
    return rows, unmatched


def report(rows: list[dict], unmatched: list[Match]) -> None:
    total = len(rows) + len(unmatched)
    print(f"{len(rows)}/{total} ancres retrouvées.")
    for book, title in BOOKS.items():
        work_id = f"gutenberg_{book}"
        found = sum(row["work_id"] == work_id for row in rows)
        missing = [match for match in unmatched if match.anchor.work_id == work_id]
        absent = any(match.problem == "livre absent" for match in missing)
        print(f"  {title:<34} {found}/{found + len(missing)}" + ("  livre absent" if absent else ""))
        for match in missing:
            if not absent:
                print(f"      {match.problem} : {match.anchor.question}  [{' | '.join(match.anchor.phrases)}]")
    languages = [row["question_language"] for row in rows]
    print(f"  Questions : {languages.count('fr')} en français, {languages.count('en')} en anglais.")
    absent = sorted({m.anchor.book for m in unmatched if m.problem == "livre absent"}, key=list(BOOKS).index)
    if absent:
        specs = ",".join(f"{book}:{'fr' if book in FRENCH_BOOKS else 'en'}" for book in absent)
        print(f"Livres à installer : python training/generate_synthetic.py --download-only --books {specs}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--processed-dir", type=Path, default=ROOT / "data/training/processed")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/training/manifest.json")
    parser.add_argument("--output", type=Path, default=ROOT / "data/training/curated_literary_qa.jsonl")
    parser.add_argument("--negatives", type=int, default=3)
    parser.add_argument("--dry-run", action="store_true", help="Afficher le rendement sans écrire le fichier")
    parser.add_argument("--show", action="store_true", help="Afficher aussi chaque question avec son passage")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # a Windows console may lack some letters of the books

    refuse_benchmark_works({anchor.work_id for anchor in ANCHORS}, "ancres")
    refuse_benchmark_works([row["work_id"] for row in read_json(args.manifest, [])], str(args.manifest))
    rows, unmatched = build(LocalLiteraryIndex(args.manifest, args.processed_dir), negatives=args.negatives)
    if args.show:
        for row in rows:
            print(f"\n[{row['source_ids'][0]}] {row['question']}\n  → {row['answer']}\n{row['positive']}")
        print()
    report(rows, unmatched)
    if args.dry_run:
        return
    if not rows:
        raise SystemExit("Aucune ancre retrouvée : installe d’abord les livres d’entraînement.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    print(f"{len(rows)} exemples écrits dans {args.output}")


if __name__ == "__main__":
    main()
