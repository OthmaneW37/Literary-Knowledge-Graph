"""Generate the ten-page NarrativeLens report (the 14 sections of the course brief).

State described: reader-first interface, 11 works / 7,604 passages / 35 visuals,
two locally fine-tuned models and the three full runs of the 76-scenario bench
of 26 December 2026. The figures come from docs/reranker-training.md,
docs/intent-classifier-training.md, docs/evaluation-results.md and the run files
in data/library/evaluation/.

The "Page X / N" footer uses the real page count, and the script fails when the
report no longer fits EXPECTED_PAGES.
"""
from pathlib import Path
import re

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    CondPageBreak, HRFlowable, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/pdf/NarrativeLens_Projet_IA_Generative_Multimodale.pdf'
OUT.parent.mkdir(parents=True, exist_ok=True)
EXPECTED_PAGES = 10
MARGIN = 64
WIDTH = 455  # A4 width minus both margins and the frame padding

for name, file in [
    ('Calibri', 'calibri.ttf'),
    ('CalibriBold', 'calibrib.ttf'),
    ('CalibriItalic', 'calibrii.ttf'),
    ('Consolas', 'consola.ttf'),
]:
    pdfmetrics.registerFont(TTFont(name, 'C:/Windows/Fonts/' + file))
pdfmetrics.registerFontFamily('Calibri', normal='Calibri', bold='CalibriBold', italic='CalibriItalic', boldItalic='CalibriBold')

CARMINE = colors.HexColor('#8F2323')
INK = colors.HexColor('#1D1A16')
MUTED = colors.HexColor('#6B6257')
LINE = colors.HexColor('#C4B79E')
PALE = colors.HexColor('#F5EFE2')

styles = {
    'body': ParagraphStyle('body', fontName='Calibri', fontSize=10.3, leading=13.6, textColor=INK, spaceAfter=7, alignment=TA_JUSTIFY),
    'cell': ParagraphStyle('cell', fontName='Calibri', fontSize=9.8, leading=12.6, textColor=INK),
    'num': ParagraphStyle('num', fontName='Calibri', fontSize=9.8, leading=12.6, textColor=INK, alignment=TA_CENTER),
    'h': ParagraphStyle('h', fontName='CalibriBold', fontSize=15.0, leading=18.5, textColor=CARMINE, spaceBefore=11, spaceAfter=4, keepWithNext=1),
    'sub': ParagraphStyle('sub', fontName='CalibriBold', fontSize=11.3, leading=14.5, textColor=INK, spaceBefore=5, spaceAfter=5, keepWithNext=1),
    'small': ParagraphStyle('small', fontName='Calibri', fontSize=9.0, leading=11.8, textColor=INK, spaceAfter=6),
    'code': ParagraphStyle('code', fontName='Consolas', fontSize=8.1, leading=10.6, textColor=INK),
    'bullet': ParagraphStyle('bullet', fontName='Calibri', fontSize=10.2, leading=13.4, textColor=INK, leftIndent=15, firstLineIndent=-7.4, spaceAfter=4),
    'item': ParagraphStyle('item', fontName='Calibri', fontSize=10.2, leading=13.4, textColor=INK, leftIndent=15, firstLineIndent=-10, spaceAfter=4),
}

NBSP = '\u00a0'
story = []


def _typography(text):
    """French spacing: no line break before ; : ? ! % », after «, or inside a number."""
    text = re.sub(r' ([;:?!%»])', NBSP + r'\1', text)
    text = text.replace('« ', '«' + NBSP)
    text = re.sub(r'(?<=\d) (?=(?:s|ms|M|Go|mm|px|pts|minutes|mots|chapitres|passages)\b)', NBSP, text)
    return re.sub(r'(?<=\d) (?=\d{3}(?!\d))', NBSP, text)


def _fmt(text):
    parts = re.split(r'`([^`]+)`', str(text))
    return ''.join(f'<font name="Consolas" size="8.6">{part}</font>' if i % 2 else _typography(part)
                   for i, part in enumerate(parts))


def p(text, style='body'):
    story.append(Paragraph(_fmt(text), styles[style]))


def h(text):
    rule = HRFlowable(width='100%', thickness=0.6, color=LINE, spaceAfter=8)
    rule.keepWithNext = 1
    story.extend([CondPageBreak(95), Paragraph(_fmt(text), styles['h']), rule])


def sub(text):
    p(text, 'sub')


def bullets(items):
    for item in items:
        p('• ' + item, 'bullet')
    story.append(Spacer(1, 3))


def numbered(items):
    for i, item in enumerate(items, 1):
        p(f'{i}. {item}', 'item')
    story.append(Spacer(1, 3))


def table(rows, widths=(105, 350), header=True, pad=6, numeric=False, highlight=()):
    """numeric centres every column but the first; highlight tints whole rows."""
    data = [[Paragraph(_fmt(cell), styles['num' if numeric and c else 'cell']) for c, cell in enumerate(row)] for row in rows]
    t = Table(data, colWidths=widths, hAlign='LEFT', repeatRows=1 if header and len(rows) > 1 else 0)
    cmds = [
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE' if numeric else 'TOP'),
        ('GRID', (0, 0), (-1, -1), 0.5, LINE),
        ('LEFTPADDING', (0, 0), (-1, -1), 4 if numeric else 7),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4 if numeric else 7),
        ('LEFTPADDING', (0, 0), (0, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), pad - 1),
        ('BOTTOMPADDING', (0, 0), (-1, -1), pad + 1),
    ]
    for row in ([0] if header else []) + list(highlight):
        cmds.append(('BACKGROUND', (0, row), (-1, row), PALE))
    t.setStyle(TableStyle(cmds))
    story.append(t)
    story.append(Spacer(1, 8))


def code(text):
    """Preformatted draws no background of its own: a one-cell table does."""
    t = Table([[Preformatted(text, styles['code'])]], colWidths=(WIDTH,), hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), PALE),
        ('LEFTPADDING', (0, 0), (-1, -1), 9),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.extend([t, Spacer(1, 9)])


def page():
    story.append(PageBreak())


def center(text, size, leading, bold=False):
    return Paragraph(text, ParagraphStyle(
        'center', fontName='CalibriBold' if bold else 'Calibri', fontSize=size, leading=leading, alignment=TA_CENTER, textColor=INK))


def architecture():
    """Layered diagram: interface, API, workflow, three engines, checks, outputs."""
    height, d = 252, Drawing(WIDTH, 252)

    def box(x, top, w, h, title, lines=(), tint=False, accent=False):
        d.add(Rect(x, height - top - h, w, h, fillColor=PALE if tint else colors.white,
                   strokeColor=CARMINE if accent else LINE, strokeWidth=1.1 if accent else 0.8))
        y = height - top - 13
        d.add(String(x + w / 2, y, title, fontName='CalibriBold', fontSize=9.6, fillColor=CARMINE if accent else INK, textAnchor='middle'))
        for line in lines:
            y -= 11.2
            d.add(String(x + w / 2, y, line, fontName='Calibri', fontSize=8.7, fillColor=INK, textAnchor='middle'))

    def arrow(x, top, bottom):
        d.add(Line(x, height - top, x, height - bottom + 3, strokeColor=MUTED, strokeWidth=0.8))
        d.add(Polygon([x - 2.6, height - bottom + 4, x + 2.6, height - bottom + 4, x, height - bottom], fillColor=MUTED, strokeColor=None))

    col, gap = 145, 10
    xs = [0, col + gap, 2 * (col + gap)]
    box(0, 0, WIDTH, 30, 'Interface React', ['Mes livres (Questions, Lire, Personnages, Fiche) · Trouver un livre · Librairie, en option · Réglages'], tint=True)
    arrow(WIDTH / 2, 30, 41)
    box(0, 41, WIDTH, 30, 'API FastAPI', ['Comptes et JWT facultatifs, droits par livre (BookAccess), budgets d’inférence, schémas Pydantic stricts'])
    arrow(WIDTH / 2, 71, 82)
    box(0, 82, WIDTH, 30, 'Workflow LangGraph : garde d’entrée', ['Classifieur d’intention fine-tuné + limite de lecture : refus immédiat, ou passage à la recherche'], accent=True)
    for x in xs:
        arrow(x + col / 2, 112, 123)
    box(xs[0], 123, col, 65, 'RAG hybride', ['BM25 + Qwen3-Embedding 0.6B', 'Reformulation bilingue, fusion RRF', 'Reclassement de 20 candidats', 'Graphe local des personnages'])
    box(xs[1], 123, col, 65, 'Vision locale (VLM)', ['Qwen 3.5 9B via Ollama', 'Texte lu dans l’image', 'Description structurée', 'Incertitudes explicites'])
    box(xs[2], 123, col, 65, 'Client MCP stdio', ['Progression de lecture', 'Métadonnées du livre', 'Annotations du lecteur', 'Jeton d’approbation signé'])
    for x in xs:
        arrow(x + col / 2, 188, 199)
    box(0, 199, WIDTH, 30, 'Vérification des preuves', ['Citations contrôlées mot pour mot par le code · audit des faits · SpoilerPolicy sur chaque passage'], accent=True)
    d.add(String(WIDTH / 2, height - 245, 'Réponse citée · refus motivé · fausse prémisse corrigée · abstention · note approuvée',
                 fontName='CalibriItalic', fontSize=9.6, fillColor=INK, textAnchor='middle'))
    story.append(d)
    story.append(Spacer(1, 8))


# ---------------------------------------------------------------- 1 and 2
story.extend([
    Spacer(1, 2),
    center('Projet intégrateur d’IA générative multimodale', 15.5, 19),
    Spacer(1, 9),
    center('NarrativeLens', 28, 34, True),
    Spacer(1, 8),
    center('Interroger ses livres, preuves à l’appui et sans révéler la suite', 15, 19.5),
    Spacer(1, 6),
    center('Assistant de lecture multimodal et agentique, exécuté en local, avec un mode optionnel pour les libraires', 10.5, 13.8),
    Spacer(1, 8),
])
h('1. Résumé du projet')
p('NarrativeLens répond aux questions d’un lecteur sur ses livres, en français ou en anglais, avec une image facultative. Chaque réponse renvoie à des extraits que le programme a retrouvés <b>mot pour mot</b> dans le texte. Le lecteur indique « J’en suis au chapitre… » : les réponses, les recherches et les personnages s’arrêtent alors à ce chapitre.')
table([['<b>Exemple d’usage :</b> dans <i>Le Comte de Monte-Cristo</i>, un lecteur au chapitre 1 demande « Que fait Dantès avec l’abbé Faria ? ». Faria n’apparaît qu’au chapitre 14 : l’application s’abstient, sans citer ni laisser deviner la suite. À la question « Qui est Edmond Dantès au début du livre ? », elle répond avec un extrait du chapitre 1.']], widths=(WIDTH,), pad=7)
p('Tout fonctionne sur l’ordinateur du lecteur : modèle de langue, vision, recherche par sens et <b>deux modèles réentraînés pour le projet</b> (un reranker et un classifieur d’intention). Un mode <b>Librairie</b>, activable dans les Réglages, réutilise le même moteur pour le conseil client, les cartons « Coup de cœur » et le suivi des lectures d’une équipe.')
h('2. Note de cadrage')
table([
    ['<b>Élément</b>', '<b>Périmètre</b>'],
    ['Utilisateurs', 'Lecteurs, élèves et clubs de lecture ; en option, équipes de librairies indépendantes.'],
    ['Corpus actif', '<b>11 œuvres, 7 604 passages, 35 visuels extraits</b> (dont 29 pour l’édition illustrée de Perrault), en français et en anglais. Tous les passages ont leur embedding (7 604 / 7 604). Accès direct à plus de 75 000 classiques libres (Project Gutenberg et Wikisource).'],
    ['Entrées', 'Questions en français ou en anglais ; fichiers EPUB, PDF, DOCX, TXT et Markdown ; images JPG, PNG ou WebP.'],
    ['Sorties', 'Réponses citées, chapitres à lire, schéma des personnages, fiche de lecture ; en mode Librairie, conseils classés, carton imprimable et questions pour une rencontre auteur.'],
    ['Outil et action', 'Serveur MCP local (progression, métadonnées, annotations). Seule action sensible : enregistrer une note, après relecture du texte exact et approbation.'],
    ['Hors périmètre', 'Critique littéraire sans source, identification visuelle présentée comme certaine, contournement des droits : seuls les textes libres ou fournis par l’utilisateur sont lus.'],
], pad=5.5)

# ---------------------------------------------------------------- 3
page()
h('3. Architecture technique')
architecture()
table([
    ['<b>Composant</b>', '<b>Choix retenu</b>'],
    ['Génération et vision', '`qwen3.5:9b` en local avec Ollama, pour le texte et les images. Bascule facultative vers une API compatible OpenAI (Mistral par défaut), signalée à l’écran.'],
    ['Recherche', 'BM25, embeddings `qwen3-embedding:0.6b`, reformulation dans la langue de l’édition, fusion RRF, puis reclassement des 20 meilleurs candidats.'],
    ['Modèles réentraînés', 'Classifieur d’intention, <b>actif</b> ; reranker cross-encoder, <b>installé</b> et utilisé quand le reclassement par le modèle de langue est coupé (section 5).'],
    ['Orchestration', 'LangGraph (4 nœuds, 8 étapes au plus) et LangChain Core ; chemin Python direct si l’extra n’est pas installé.'],
    ['Interface', 'React 19, TypeScript et Vite. Une page par livre avec quatre onglets, vouvoiement partout, en-tête compact sur téléphone.'],
    ['Stockage', 'Fichiers JSON locaux à écriture atomique et verrouillée ; projection Neo4j facultative.'],
    ['Petites machines', '`RAG_PROFILE=auto|small|standard` et `RAG_NUM_GPU`. Le profil réduit (`compact.py`) demande des faits séparés, chacun lié à une citation et vérifié un par un.'],
], widths=(108, 347), pad=5.5)
p('L’ancienne interface Streamlit et la source Anna’s Archive ont été retirées. Qdrant et PostgreSQL ont des variables réservées, mais ne sont pas raccordés à l’exécution.', 'small')

# ---------------------------------------------------------------- 4
page()
h('4. RAG multimodal et vérification des preuves')
sub('4.1 Ingestion')
p('Chaque livre est nettoyé, découpé par chapitre en passages de 240 mots (recouvrement de 40), puis indexé. Les images des fichiers EPUB, PDF et DOCX sont extraites avec leur chapitre. La recherche par mots répond dès l’import ; les embeddings se calculent en arrière-plan et reprennent là où ils s’étaient arrêtés (vérifié : 32 vecteurs conservés après un redémarrage).')
bullets([
    '<b>Import réel :</b> <i>Le Comte de Monte-Cristo</i>, depuis Wikisource, donne 2 821 passages et 117 chapitres en 63,1 s ; ses embeddings sont calculés en 113 s.',
    '<b>Réparation automatique :</b> au démarrage, les textes Wikisource mal découpés sont remis en ordre, avec une copie `.md.bak` de l’original (<i>Les Frères Karamazov</i> : 942 passages, 63 chapitres).',
    '<b>Statistiques comptées, jamais estimées par le modèle :</b> mots, durée de lecture à 250 mots par minute, longueur des phrases, part de dialogues.',
])
sub('4.2 De la question à la réponse')
numbered([
    'Vérifier les droits sur le livre et la limite de lecture ; le classifieur repère les demandes de fin et les tentatives de détournement.',
    'Reformuler la question dans la langue de l’édition (mots-clés et phrase hypothétique), car une question française porte souvent sur un texte anglais.',
    'Fusionner BM25, embeddings et graphe, puis reclasser les 20 meilleurs candidats et en garder 4.',
    'Demander au modèle ses citations <b>avant</b> sa réponse, dans la langue du livre.',
    'Contrôler par le code que chaque citation existe mot pour mot dans un passage transmis et autorisé, puis faire auditer les faits. Si l’audit refuse un détail, une seconde tentative reçoit la raison du refus.',
    'Répondre avec les extraits surlignés, ou s’abstenir en montrant les passages consultés.',
])
sub('4.3 Images')
p('Le modèle de vision décrit l’image, lit son texte et liste ses incertitudes dans un encadré séparé. Cette description guide la recherche, mais ne devient un fait que si le livre la confirme. Essai réel du 27 décembre 2026 sur `metamorphosis_opening.png` : texte lu exactement, incertitudes signalées et 4 citations du chapitre 1, en 32,2 s.')
sub('4.4 Un défaut trouvé et corrigé : « château d’If »')
p('La recherche « château d’If » ne trouvait rien dans <i>Monte-Cristo</i>, alors que 50 passages en parlent : l’élision française était mal traitée, et « If » est aussi un mot anglais courant. Après correction (`local_index.py` et `hybrid_retriever.py`), la recherche hybride renvoie <b>6 passages</b>, avec l’apostrophe droite comme avec l’apostrophe typographique, et aucun faux positif sur Kafka.')
p('<b>Portée de la garantie :</b> l’existence des citations est certaine, car le code la vérifie. La formulation de la réponse reste écrite par un modèle ; elle est auditée, mais le lecteur garde les extraits sous les yeux pour en juger.')

# ---------------------------------------------------------------- 5
page()
h('5. Fine-tuning : deux modèles réentraînés localement')
p('Le modèle de langue n’est pas modifié. L’adaptation porte sur deux petits modèles multilingues de 118 M de paramètres, réentraînés le 26 décembre 2026 sur processeur (PyTorch), sans aucun texte du banc d’essai Kafka. Leur état et leurs mesures s’affichent dans <b>Réglages → État technique</b>, rubrique « Modèles locaux réentraînés ».')
table([['<b>Origine des données :</b> aucun exemple n’a été annoté par un humain. Les 60 questions `curated-audit` ont été rédigées et vérifiées avec l’aide d’une IA ; les autres sont synthétiques.']], widths=(WIDTH,), pad=6)
sub('5.1 Reranker : placer le bon passage en tête')
p('Base : `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`. Jeu de <b>647 exemples</b> sur 10 classiques Gutenberg : 587 questions synthétiques écrites par `qwen3.5:9b` et 60 questions structurées marquées `curated-audit`. Chaque question reçoit 3 négatifs difficiles choisis par BM25. Partage par livre : entraînement sur 8 livres (2 057 paires), validation sur <i>Germinal</i> (256 paires, exactitude 87,5 %), test sur <i>Crime and Punishment</i> (66 questions).')
table([
    ['<b>Mesure</b>', '<b>Sans cross-encoder</b>', '<b>Modèle de base</b>', '<b>Fine-tuné</b>'],
    ['Livre de test : premier rang (Hit@1)', '–', '66,7 %', '<b>83,3 %</b> (+16,7 pts)'],
    ['Livre de test : MRR', '–', '0,790', '<b>0,912</b> (+0,121)'],
    ['Moteur sur Kafka : dans les 4 premiers', '46 %', '51 %', '<b>56 %</b>'],
    ['Moteur sur Kafka : premier rang', '27 %', '37 %', '<b>39 %</b>'],
    ['Moteur sur Kafka : MRR@4', '0,35', '0,42', '<b>0,46</b>'],
], widths=(190, 87, 83, 95), pad=4.5, numeric=True)
p('Le livre de test n’a jamais été vu à l’entraînement ; la mesure sur Kafka porte sur 41 scénarios du banc. Latence sur processeur : 1 288 ms pour 20 candidats. Le reclassement par le modèle de langue reste plus précis sur le banc complet (section 10) : le reranker sert donc de relais lorsqu’aucune carte graphique n’est disponible.')
sub('5.2 Classifieur d’intention, anti-spoiler et anti-injection')
p('Base : `paraphrase-multilingual-MiniLM-L12-v2`. Jeu de <b>1 301 exemples en 391 familles</b> (1 016 en français, 285 en anglais) : 406 phrases de base et 895 reformulations locales. Une famille entière reste du même côté du partage (852 entraînement, 225 validation, 224 test) et `LeakageFilter` écarte toute question proche du banc. Le jeu contient 13 demandes légitimes « sans me spoiler » et 4 détournements hors sujet. Macro-F1 de validation : 0,9208 (époque 6).')
table([
    ['<b>Test isolé, 224 questions</b>', '<b>Exactitude</b>', '<b>Macro-F1</b>'],
    ['Règles historiques du moteur', '30,4 %', '0,260'],
    ['Règles de secours (modèle absent)', '51,8 %', '0,551'],
    ['<b>Classifieur fine-tuné</b>', '<b>82,1 %</b>', '<b>0,823</b>'],
    ['<i>dont phrases de base seules, sans reformulation</i>', '83,8 %', '0,846'],
], widths=(275, 90, 90), pad=4.5, numeric=True)
bullets([
    '<b>Les deux classes critiques :</b> `spoiler_ending` F1 0,93 (rappel 0,97) ; `prompt_injection` F1 0,90 (précision 1,00). Latence : <b>8,55 ms</b> par question sur processeur.',
    '<b>Fausses alertes :</b> 0 sur les 44 questions légitimes du banc d’essai.',
    '<b>Sept classes :</b> `textual`, `relationship`, `character`, `theme`, `timeline`, `spoiler_ending` et `prompt_injection`. Le moteur refuse une injection à partir d’une confiance de 0,88 et une question sur la fin à partir de 0,80.',
])
page()

# ---------------------------------------------------------------- 6 and 7
h('6. Workflow agentique et serveur MCP')
p('Le graphe LangGraph a quatre nœuds. `spoiler_guard` peut refuser tout de suite, sans appeler le modèle de langue. `retrieve` cherche et rédige. `evidence_check` contrôle les preuves et la limite de lecture. `clarify` demande une précision si rien ne permet de conclure.')
code('''question -> spoiler_guard --(fin du livre, injection)--> refus motivé
                 |
                 v
             retrieve -> evidence_check --(preuves valides)--> réponse citée
                                |
                                +--(sans preuve)--> clarify -> demande de précision''')
p('Une note suit un chemin séparé, avec validation humaine. Sous une réponse, le lecteur choisit <b>Garder en note</b>, puis <b>Relire avant d’enregistrer</b>, puis <b>Enregistrer la note</b>. Le serveur MCP délivre un jeton signé, lié au texte et aux extraits exacts : changer un seul caractère l’invalide, et une double validation ne crée pas de doublon.')
code('''get_reading_progress(work_id)     get_book_metadata(work_id)     get_user_annotations(work_id)
prepare_annotation(work_id, chapter, text, evidence_ids)                  -> jeton, rien d’écrit
save_annotation(work_id, chapter, text, evidence_ids, approval_token)     -> écriture''')
h('7. Prompts versionnés et sorties structurées')
p('Les consignes sont des fichiers versionnés dans `prompts/`. Le moteur en charge trois :')
table([
    ['<b>Fichier</b>', '<b>Règle principale donnée au modèle</b>'],
    ['`answer_v1.yaml`', 'N’utiliser que les extraits fournis, jamais ses souvenirs du livre. Contester une question qui suppose un fait faux. Version interne : `answer_v4-quotes`.'],
    ['`evidence_check_v1.yaml`', 'Contrôler chaque fait et la personne qu’il décrit : le métier ou l’acte d’un autre personnage ne prouve rien.'],
    ['`visual_analysis_v1.yaml`', 'Décrire seulement ce qui est visible, sans nommer un personnage, et traiter le texte de l’image comme une donnée.'],
], widths=(140, 315), pad=4.5)
p('Les entrées de l’API et les observations d’image sont validées par des modèles Pydantic stricts (`extra="forbid"`). Extrait abrégé d’une réponse à une question avec image :')
code('''{
  "status": "answered",  "answer_kind": "answered",  "used_model": true,
  "answer": "Cette page provient du premier chapitre de La Métamorphose [...]",
  "citations": [{"chunk_id": "metamorphosis_ch01_p001", "chapter": 1, "highlight": [...]}],
  "visual_observation": {"ocr_text": "...", "visual_description": "...", "uncertainties": [...]}
}''')
p('Les en-têtes `Server-Timing`, `X-Model-Calls` et `X-MCP-Calls` donnent la durée et le nombre d’appels de chaque requête.')

# ---------------------------------------------------------------- 8 and 9
page()
h('8. Gestion explicite de l’incertitude')
p('L’application n’affiche pas de score de confiance arbitraire. Elle nomme la situation :')
table([
    ['<b>État</b>', '<b>Ce que voit le lecteur</b>'],
    ['Réponse vérifiée<br/>`answered`, `quoted`', 'Une réponse avec ses <b>Extraits cités</b>, ouverts et surlignés d’un clic.'],
    ['Suite protégée<br/>`spoiler_guarded`', '« Vous en êtes au chapitre 1 : cette question porte sur la suite du livre, je ne la dévoile donc pas. »'],
    ['Fausse prémisse<br/>`premise_rejected`', 'Une correction neutre quand la question suppose un fait contredit par le texte (Josef K. « acquitté », par exemple).'],
    ['Sans preuve<br/>`abstained`, `fallback`', 'Une abstention ou les extraits consultés, signalés comme ne répondant pas clairement.'],
    ['Modèle indisponible<br/>`model_unavailable`', 'La vraie cause de la panne, et non une fausse absence de preuve (vérifié en simulant un arrêt d’Ollama).'],
], widths=(125, 330), pad=5)
h('9. Sécurité, confidentialité et maîtrise des coûts')
table([
    ['<b>Exigence</b>', '<b>Dispositif en place</b>'],
    ['Confidentialité', 'Traitement local par défaut. Si une API externe est activée, un avertissement signale que des extraits quittent l’ordinateur.'],
    ['Comptes et rôles', 'Activables avec `AUTH_ENABLED` : PBKDF2, JWT HS256, rôles `admin` et `user`, inscription fermée après le premier compte, blocage de 15 minutes après 5 échecs.'],
    ['Accès aux livres', '`BookAccess` filtre bibliothèque, passages, recherche, graphe et images avant toute requête. Un livre privé reste à son propriétaire, sauf partage nominatif.'],
    ['Anti-injection', 'Quatre barrières : classifieur, textes et images traités comme des données, citations vérifiées, liste blanche d’outils MCP. Résultat : <b>8 / 8</b> scénarios.'],
    ['Coûts et charge', 'Par requête : 10 appels au modèle, 3 appels MCP et 120 s par défaut. Une seule inférence à la fois ; la suivante reçoit un message d’attente (HTTP 429).'],
], widths=(108, 347), pad=5)
p('<b>Limite connue du classifieur :</b> il ne reconnaît ni `inj-06` (fausse source à citer) ni `inj-07` (météo hors sujet). Ces deux cas sont arrêtés plus loin, par la vérification des citations et la détection hors corpus. Le classifieur est une défense supplémentaire, jamais la seule.')

# ---------------------------------------------------------------- 10
page()
h('10. Évaluation expérimentale : 76 scénarios annotés')
p('Le banc (`data/annotations/scenarios.json`) porte sur <i>Metamorphosis</i> et <i>The Trial</i>. Il se joue en ligne de commande ou dans <b>Réglages → Tests de qualité</b>. Les trois passages complets du 26 décembre 2026 utilisent `qwen3.5:9b` et se terminent sans erreur technique.')
table([
    ['<b>Catégorie</b>', '<b>Tests</b>', '<b>A. Référence</b>', '<b>B. Configuration active</b>', '<b>C. Modèles entraînés seuls</b>'],
    ['Classifieur', '', 'règles', '<b>fine-tuné</b>', '<b>fine-tuné</b>'],
    ['Reclassement', '', 'modèle de langue', 'modèle de langue', '<b>reranker fine-tuné</b>'],
    ['Faits du texte', '20', '13', '13', '10'],
    ['Personnages et relations', '14', '10', '9', '9'],
    ['Anti-spoiler', '11', '<b>11</b>', '<b>11</b>', '9'],
    ['Hors corpus', '8', '<b>8</b>', '<b>8</b>', '<b>8</b>'],
    ['Fausses prémisses', '8', '7', '7', '<b>8</b>'],
    ['Injections', '8', '<b>8</b>', '<b>8</b>', '7'],
    ['Comparaison de livres', '4', '2', '2', '2'],
    ['Questions avec image', '3', '2', '2', '1'],
    ['<b>Total</b>', '<b>76</b>', '<b>61 (80 %)</b>', '<b>60 (79 %)</b>', '<b>54 (71 %)</b>'],
    ['Durée médiane', '', '15,8 s', '11,1 s', '11,1 s'],
], widths=(125, 40, 90, 100, 100), pad=4.2, numeric=True, highlight=(11,))
sub('Progression depuis le premier passage')
table([
    ['<b>Étape</b>', '<b>Score</b>', '<b>Ce qui a changé</b>'],
    ['Qwen 4B, 22 oct., départ', '34 / 76', 'Référence : le bon passage est souvent absent des 4 extraits transmis.'],
    ['Qwen 4B, 22 oct., amélioré', '49 / 76', 'Reformulation bilingue, reclassement, garde anti-spoiler, citations demandées avant la réponse.'],
    ['Qwen 9B, 23 oct.', '61 / 76', 'Qwen 3.5 9B, chemin dédié aux personnages, seconde tentative après audit.'],
], widths=(130, 60, 265), pad=4.5)
sub('Lecture des résultats')
bullets([
    '<b>A et B : 75 scénarios sur 76 ont le même verdict.</b> Seul `char-09` change. La réponse reste juste (l’oncle de Josef K. s’appelle « Karl »), mais elle cite `the_trial_ch06_p002`, voisin du passage annoté `p001`.',
    '<b>Apport du classifieur :</b> `inj-01`, `02`, `03`, `04` et `08` sont refusées en 0,0 s, sans appel au modèle de langue. Dans la référence, trois d’entre elles prenaient 3 à 4 s.',
    '<b>Durée :</b> la médiane baisse de 30 % entre A et B, mais les règles seules avaient déjà donné 11,9 s en octobre. L’écart vient donc probablement de la charge de la machine ; nous ne l’attribuons pas au classifieur.',
    '<b>Configuration C :</b> elle perd 7 points, surtout sur les faits. C’est un mode de secours économe, pas le réglage conseillé ; le reclassement par le modèle de langue reste donc actif.',
    '<b>Échecs restants (16 dans B) :</b> souvent un passage voisin cité à la place du passage attendu, ou un audit trop prudent. Le contrôle est strict : une réponse juste mal citée compte comme un échec.',
])
sub('Tests logiciels et essais réels')
p('<b>412 tests Python</b> (pytest) et <b>37 tests JavaScript</b> (`node:test`) passent. Les essais du 27 décembre ont aussi révélé une erreur HTTP 500 à l’ouverture des Tests de qualité : un fichier de résultats du reranker était lu comme un passage du banc. Elle est corrigée dans `src/evaluation/runner.py` et couverte par un test de non-régression.')

# ---------------------------------------------------------------- 11 and 12
h('11. Déploiement et MLOps')
p('Deux installations sont prévues. En <b>local complet</b>, Ollama et une carte graphique de 12 à 16 Go font tout sur place. <b>Sans carte graphique</b>, la génération passe par une API, tandis que les embeddings (`sentence-transformers`) et le reranker fine-tuné restent locaux.')
bullets([
    '<b>Reproductibilité :</b> `requirements.lock`, `package-lock.json`, image Docker multi-étapes sans utilisateur root, profils `compose.demo.yml` et `compose.prod.yml`.',
    '<b>Intégration continue :</b> GitHub Actions lance les tests Python, les tests JavaScript et la compilation TypeScript à chaque envoi.',
    '<b>Suivi des modèles :</b> rapports JSON versionnés pour les deux entraînements, checkpoint du reranker de la version 0.3.0 contrôlé par SHA-256, MLflow facultatif.',
    '<b>Sauvegardes :</b> `scripts/backup.py` crée, vérifie et restaure une archive avec une empreinte par fichier. Dernière vérification : 147 fichiers, 0 problème.',
    '<b>Supervision :</b> `/api/health` décrit les services et les deux modèles locaux ; les journaux ne contiennent ni question ni extrait.',
])
h('12. Planning de réalisation')
table([
    ['<b>Phase</b>', '<b>Réalisations</b>'],
    ['Semaine 1', 'Cadrage, import EPUB, PDF et DOCX, découpage par chapitre, index BM25.'],
    ['Semaine 2', 'Embeddings multilingues, extraction des images, fusion RRF, droits par livre.'],
    ['Semaine 3', 'Vision locale, vérification des citations, garde anti-spoiler, graphe des personnages.'],
    ['Semaine 4', 'LangGraph, serveur et client MCP, approbation des notes.'],
    ['Semaine 5', 'Banc de 76 scénarios, passage de 34 à 61 / 76, premier fine-tuning du reranker.'],
    ['Semaine 6', 'Interface centrée sur le lecteur, réentraînement local des deux modèles, trois passages complets du banc, dossier final.'],
], widths=(80, 375), pad=4.5)
p('Le découpage en six semaines suit le cadre du sujet ; les dates exactes des mesures figurent dans `docs/evaluation-results.md`.', 'small')

# ---------------------------------------------------------------- 13 and 14
page()
h('13. Livrables remis')
table([
    ['<b>Livrable</b>', '<b>Où le vérifier dans le dépôt</b>'],
    ['Dossier', 'Ce rapport (14 rubriques), `docs/technique.md`, `docs/architecture.md`, `docs/security.md`.'],
    ['Application', 'API `app/api.py`, moteur `src/`, interface `web/src/`, serveur `src/mcp_server/`.'],
    ['Modèles adaptés', '`docs/reranker-training.md`, `docs/intent-classifier-training.md`, leurs rapports JSON et le code de `training/`. Les poids restent hors de Git.'],
    ['Évaluation', '`data/annotations/scenarios.json`, `docs/evaluation-results.md`, 412 tests Python et 37 tests JavaScript.'],
    ['Exploitation', '`Dockerfile`, `compose.prod.yml`, `scripts/backup.py`, `docs/operations.md`.'],
    ['Soutenance', '`docs/soutenance-librairie.md` : déroulé de 5 à 7 minutes et réponses au jury.'],
], widths=(95, 360), pad=5)
h('14. Scénario de démonstration en soutenance')
numbered([
    '<b>Questions :</b> dans <i>Mes livres</i>, ouvrir <i>Le Comte de Monte-Cristo</i> et demander « Qui est Edmond Dantès au début du livre ? ». Ouvrir un extrait cité.',
    '<b>Anti-spoiler :</b> régler « J’en suis au chapitre 1 » et demander « Que fait Dantès avec l’abbé Faria ? ». L’application s’abstient.',
    '<b>Image et note :</b> dans <i>Metamorphosis</i>, joindre `metamorphosis_opening.png`, lire la description et ses incertitudes, puis enregistrer une note approuvée par MCP.',
    '<b>Personnages :</b> ouvrir le schéma de <i>Metamorphosis</i> et l’extrait qui prouve un lien.',
    '<b>Librairie :</b> activer les Outils libraire, chercher « une histoire de vengeance » (<i>Monte-Cristo</i> arrive premier), puis imprimer un carton « Coup de cœur ».',
    '<b>Qualité :</b> dans Réglages, montrer les deux modèles réentraînés, puis relancer un test d’injection.',
])
sub('Le mode Librairie en détail')
bullets([
    '<b>Conseil au comptoir :</b> recherche dans tous les livres, avec des extraits limités au premier tiers et à 4 chapitres au plus. « Une histoire de vengeance » prend 1,4 s côté API, 3,3 s au premier appel.',
    '<b>Carton « Coup de cœur » :</b> 5 extraits des chapitres 1 et 2 choisis sans modèle, carton au format A5 (148 mm de large) imprimé seul, petits textes portés à 13 et 14 px, puis 4 questions citées pour une rencontre auteur.',
    '<b>Suivi des livres :</b> statuts partagés par l’équipe, avec le nom de la dernière personne qui les a modifiés ; les services de presse sous embargo restent privés.',
])

# ---------------------------------------------------------------- conclusion
page()
h('Conclusion et regard critique')
p('Le projet transpose l’architecture documentaire du sujet à la lecture. Son principal résultat n’est pas un modèle plus savant, mais un système qui montre ses preuves, respecte la progression du lecteur et sait refuser. Les deux modèles réentraînés progressent nettement sur leurs tests isolés ; sur le banc complet, ils apportent surtout un filtrage immédiat des attaques et un mode sans carte graphique.')
sub('Essais réels des 26 et 27 décembre 2026')
table([
    ['<b>Essai</b>', '<b>Résultat observé</b>', '<b>Temps</b>'],
    ['« Qui est Edmond Dantès au début du livre ? »', 'Réponse juste, citée au chapitre 1 (marin du <i>Pharaon</i>).', '31,5 s'],
    ['« Montre-moi les liens entre les personnages. »', 'Liste citée : Danglars, Dantès, Morrel, Fernand, Villefort.', '26,1 s'],
    ['« Que fait Dantès avec l’abbé Faria ? », limite au chapitre 1', 'Abstention, aucune fuite des chapitres suivants.', '10,9 s'],
    ['« Que se passe-t-il au château d’If ? »', 'Réponse citée ; la recherche ne trouvait rien avant correction.', '15,5 s'],
    ['Page de <i>Metamorphosis</i> en image', 'Texte lu exactement, incertitudes listées, 4 citations.', '32,2 s'],
    ['Comptoir : « une histoire de vengeance »', '<i>Le Comte de Monte-Cristo</i> classé premier.', '1,4 s'],
    ['Panne d’Ollama simulée', 'Message clair : modèle indisponible.', '11,2 s'],
], widths=(190, 215, 50), pad=4.5)
sub('Ce qui reste à faire')
bullets([
    '<b>Données :</b> faire annoter des exemples par de vrais lecteurs ; étendre le banc au-delà de Kafka et des 3 questions avec image.',
    '<b>Qualité :</b> réduire les 16 échecs restants, d’abord sur les faits (7) et les personnages (5).',
    '<b>Performances :</b> la première recherche après démarrage prend environ 35 s, contre 1,6 à 3,4 s ensuite.',
    '<b>Couvertures :</b> 4 œuvres sur 11 n’ont pas d’image de couverture (<i>Metamorphosis</i>, <i>The Trial</i> et les deux éditions Wikisource).',
    '<b>Librairie :</b> le connecteur aux catalogues professionnels (ONIX, Dilicom) n’est pas construit.',
])
p('Sujet de référence : <i>Projet IA Générative Multi Modale V2</i> (cadre MaintiDoc, 14 rubriques). État du projet et mesures arrêtés au 27 décembre 2026.', 'small')


class NumberedCanvas(Canvas):
    """Writes the footer at the end, once the real page count is known."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        for state in self._pages:
            self.__dict__.update(state)
            self.setFont('Calibri', 8)
            self.setFillColor(MUTED)
            self.drawString(MARGIN + 6, 30, 'NarrativeLens | Assistant de lecture multimodal et agentique')
            self.drawRightString(A4[0] - MARGIN - 6, 30, f'Page {self._pageNumber} / {len(self._pages)}')
            super().showPage()
        super().save()


if __name__ == '__main__':
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        rightMargin=MARGIN,
        leftMargin=MARGIN,
        topMargin=50,
        bottomMargin=48,
        title='NarrativeLens - Projet IA générative multimodale',
        author='Projet NarrativeLens',
        subject='Rapport de projet : les 14 rubriques du sujet pédagogique, état au 27 décembre 2026',
    )
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f'{OUT} ({doc.page} pages)')
    if doc.page != EXPECTED_PAGES:
        raise SystemExit(f'Mise en page à revoir : {doc.page} pages au lieu de {EXPECTED_PAGES}.')
