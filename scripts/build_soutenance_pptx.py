"""Generate the 13-slide defense presentation for NarrativeLens.

Visual identity follows DESIGN.md ("Edition Brochee & Ligne Claire"):
desk paper (#EAE1CE), sheet ivory (#FAF6EC), manila tabs (#DFD4BC),
India ink (#161412), carmine ink (#9E2424), Prussian ink (#1B435D),
ochre cartouche (#F1D683), and verified olive (#2B5B3F).
"""
from __future__ import annotations

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "output" / "presentation"
OUT_PPTX = OUT_DIR / "NarrativeLens_Soutenance.pptx"
SHOTS_DIR = Path(
    os.getenv(
        "DEMO_SHOTS_DIR",
        r"C:\Users\othma\.gemini\antigravity\brain\8a382ac4-5ab4-47fa-bf27-6813b514abe2\scratch\demo_shots",
    )
)
CHARTS_DIR = SHOTS_DIR / "charts"

# Palette from DESIGN.md
DESK = RGBColor(0xEA, 0xE1, 0xCE)
IVORY = RGBColor(0xFA, 0xF6, 0xEC)
MANILA = RGBColor(0xDF, 0xD4, 0xBC)
INK = RGBColor(0x16, 0x14, 0x12)
CARMINE = RGBColor(0x9E, 0x24, 0x24)
PRUSSIAN = RGBColor(0x1B, 0x43, 0x5D)
OCHRE = RGBColor(0xF1, 0xD6, 0x83)
GRAPHITE = RGBColor(0x57, 0x50, 0x46)
RULE_SOFT = RGBColor(0xC8, 0xBC, 0xA4)
OLIVE = RGBColor(0x2B, 0x5B, 0x3F)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT_SERIF = "Georgia"
FONT_MONO = "Consolas"
FONT_BODY = "Calibri"


def _load_pil_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    font_map = {
        "serif": "C:/Windows/Fonts/georgia.ttf",
        "serif_bold": "C:/Windows/Fonts/georgiab.ttf",
        "serif_italic": "C:/Windows/Fonts/georgiai.ttf",
        "mono": "C:/Windows/Fonts/consola.ttf",
        "mono_bold": "C:/Windows/Fonts/consolab.ttf",
        "body": "C:/Windows/Fonts/calibri.ttf",
        "body_bold": "C:/Windows/Fonts/calibrib.ttf",
    }
    return ImageFont.truetype(font_map[name], size)


def build_charts() -> tuple[Path, Path]:
    """Render two crisp editorial bar charts at 2x resolution for slides 9 & 10."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    # Chart 1: Reranker fine-tuning comparison
    c1 = CHARTS_DIR / "chart_reranker.png"
    w, h = 1120, 620
    img = Image.new("RGB", (w, h), "#FAF6EC")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline="#161412", width=3)

    f_kicker = _load_pil_font("mono_bold", 20)
    f_title = _load_pil_font("serif_bold", 30)
    f_label = _load_pil_font("body_bold", 22)
    f_small = _load_pil_font("mono", 18)
    f_val = _load_pil_font("mono_bold", 24)

    d.text((34, 24), "GAINS MESURÉS DU CROSS-ENCODER FINE-TUNÉ (118 M PARAM.)", fill="#9E2424", font=f_kicker)
    d.text((34, 54), "Split strict par livre · Aucune fuite entre train et test", fill="#161412", font=f_title)
    d.line([(34, 102), (w - 34, 102)], fill="#161412", width=2)

    groups = [
        ("Livre de test jamais vu\n(Top-1 · Crime & Punishment)", [
            ("Base", 78.6, "#C8BCA4"),
            ("Fine-tuné", 91.4, "#9E2424"),
        ]),
        ("Banc Kafka dans le moteur\n(Passage dans le Top-4)", [
            ("Divers.", 44.0, "#C8BCA4"),
            ("Base", 61.0, "#1B435D"),
            ("Fine-tuné", 63.0, "#9E2424"),
        ]),
        ("Banc Kafka dans le moteur\n(Passage au 1er rang)", [
            ("Divers.", 29.0, "#C8BCA4"),
            ("Base", 39.0, "#1B435D"),
            ("Fine-tuné", 46.0, "#2B5B3F"),
        ]),
    ]

    # Grid lines
    base_y = 485
    top_y = 165
    chart_h = base_y - top_y
    for pct in (0, 25, 50, 75, 100):
        y = int(base_y - (pct / 100.0) * chart_h)
        d.line([(85, y), (w - 40, y)], fill="#DFD4BC", width=2)
        d.text((32, y - 10), f"{pct:>3}%", fill="#575046", font=f_small)
    d.line([(85, base_y), (w - 40, base_y)], fill="#161412", width=3)

    x_starts = [135, 455, 795]
    for gx, (glabel, bars) in zip(x_starts, groups):
        bw = 74
        gap = 20
        for i, (blabel, val, color) in enumerate(bars):
            bx = gx + i * (bw + gap)
            bh = int((val / 100.0) * chart_h)
            by = base_y - bh
            # Crisp ink drop shadow
            d.rectangle([bx + 5, by + 5, bx + bw + 5, base_y], fill="#161412")
            d.rectangle([bx, by, bx + bw, base_y], fill=color, outline="#161412", width=2)
            vtxt = f"{val:.1f}%" if val % 1 else f"{int(val)}%"
            d.text((bx + 6, by - 32), vtxt, fill="#161412", font=f_val)
            d.text((bx, base_y + 10), blabel, fill="#575046", font=f_small)
        d.multiline_text((gx, base_y + 42), glabel, fill="#161412", font=f_label, spacing=4)

    img.save(c1)

    # Chart 2: Evaluation progression 34 -> 49 -> 61 / 76
    c2 = CHARTS_DIR / "chart_eval.png"
    w2, h2 = 1040, 560
    img2 = Image.new("RGB", (w2, h2), "#FAF6EC")
    d2 = ImageDraw.Draw(img2)
    d2.rectangle([0, 0, w2 - 1, h2 - 1], outline="#161412", width=3)

    d2.text((30, 22), "PROGRESSION SUR LE BANC D'ESSAI (76 SCÉNARIOS)", fill="#9E2424", font=f_kicker)
    d2.text((30, 52), "De 45 % initial à 80 % validé (100 % sur garde-fous)", fill="#161412", font=f_title)
    d2.line([(30, 98), (w2 - 30, 98)], fill="#161412", width=2)

    stages = [
        ("Référence\n(Qwen 4B)", 34, "#C8BCA4", "45 %"),
        ("Après vérif. mot à mot\n& anti-spoiler (4B)", 49, "#1B435D", "64 %"),
        ("Production locale\n(Qwen 3.5 9B)", 61, "#2B5B3F", "80 %"),
    ]
    y_cursor = 140
    for label, score, color, pct in stages:
        d2.multiline_text((32, y_cursor + 6), label, fill="#161412", font=f_label, spacing=3)
        bar_x = 305
        max_w = 505
        bar_w = int((score / 76.0) * max_w)
        # Track
        d2.rectangle([bar_x, y_cursor + 8, bar_x + max_w, y_cursor + 62], fill="#EAE1CE", outline="#161412", width=2)
        # Bar + shadow
        d2.rectangle([bar_x + 4, y_cursor + 12, bar_x + bar_w + 4, y_cursor + 66], fill="#161412")
        d2.rectangle([bar_x, y_cursor + 8, bar_x + bar_w, y_cursor + 62], fill=color, outline="#161412", width=2)
        d2.text((bar_x + max_w + 18, y_cursor + 18), f"{score}/76 ({pct})", fill="#161412", font=f_val)
        y_cursor += 108

    # Guardrail badges strip
    d2.line([(30, 466), (w2 - 30, 466)], fill="#C8BCA4", width=2)
    badges = [
        ("Anti-spoiler", "11/11"),
        ("Hors corpus", "8/8"),
        ("Fausse prémisse", "8/8"),
        ("Injections", "8/8"),
    ]
    bx = 32
    for btitle, bscore in badges:
        d2.rectangle([bx + 3, 485 + 3, bx + 228 + 3, 536 + 3], fill="#161412")
        d2.rectangle([bx, 485, bx + 228, 536], fill="#F1D683", outline="#161412", width=2)
        d2.text((bx + 12, 498), f"{btitle} : {bscore}", fill="#161412", font=f_small)
        bx += 248

    img2.save(c2)
    return c1, c2


def add_bg(slide, color: RGBColor = DESK) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_box(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill: RGBColor = IVORY,
    border: RGBColor = INK,
    border_pt: float = 1.5,
    shadow: bool = False,
    shadow_offset: float = 0.05,
):
    if shadow:
        sh = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(left + shadow_offset),
            Inches(top + shadow_offset),
            Inches(width),
            Inches(height),
        )
        sh.fill.solid()
        sh.fill.fore_color.rgb = INK
        sh.line.fill.background()
    rect = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    rect.fill.solid()
    rect.fill.fore_color.rgb = fill
    if border is not None:
        rect.line.color.rgb = border
        rect.line.width = Pt(border_pt)
    else:
        rect.line.fill.background()
    return rect


def add_text(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    *,
    font: str = FONT_BODY,
    size: float = 14,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = INK,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.15,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
    return tb


def add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: list[tuple[str, str]],
    *,
    size: float = 13.5,
    accent: RGBColor = CARMINE,
    space_after: float = 7,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.16
        r0 = p.add_run()
        r0.text = "▪ "
        r0.font.name = FONT_MONO
        r0.font.size = Pt(size - 1)
        r0.font.bold = True
        r0.font.color.rgb = accent

        if lead:
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT_BODY
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = INK

        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT_BODY
        r2.font.size = Pt(size)
        r2.font.color.rgb = GRAPHITE if lead else INK
    return tb


def add_header(slide, numeral: str, kicker: str, title: str, subtitle: str = "") -> None:
    add_bg(slide, DESK)
    # Main ivory sheet container
    add_box(slide, 0.35, 0.32, 12.63, 6.86, fill=IVORY, border=INK, border_pt=2.0, shadow=True, shadow_offset=0.06)
    # Top editorial hairline inside sheet
    add_box(slide, 0.52, 0.44, 12.29, 0.02, fill=RULE_SOFT, border=None)
    # Kicker
    add_text(
        slide,
        0.60,
        0.52,
        9.5,
        0.28,
        f"{numeral}  {kicker.upper()}",
        font=FONT_MONO,
        size=10.5,
        bold=True,
        color=CARMINE,
    )
    # Top-right brand mark
    add_text(
        slide,
        10.2,
        0.52,
        2.55,
        0.28,
        "NARRATIVELENS · SOUTENANCE",
        font=FONT_MONO,
        size=9.5,
        color=GRAPHITE,
        align=PP_ALIGN.RIGHT,
    )
    # Title
    add_text(
        slide,
        0.60,
        0.79,
        12.1,
        0.54,
        title,
        font=FONT_SERIF,
        size=25,
        bold=True,
        color=INK,
    )
    if subtitle:
        add_text(
            slide,
            0.60,
            1.30,
            12.1,
            0.34,
            subtitle,
            font=FONT_SERIF,
            size=12.5,
            italic=True,
            color=GRAPHITE,
        )
        rule_y = 1.66
    else:
        rule_y = 1.40
    # Double editorial rule
    add_box(slide, 0.60, rule_y, 12.13, 0.025, fill=INK, border=None)
    add_box(slide, 0.60, rule_y + 0.045, 12.13, 0.01, fill=CARMINE, border=None)


def add_footer(slide, slide_num: int, total: int, note_left: str = "Atelier multimodal et agentique · Circuit fermé local ou API souveraine") -> None:
    add_box(slide, 0.60, 6.77, 12.13, 0.012, fill=RULE_SOFT, border=None)
    add_text(slide, 0.60, 6.83, 9.8, 0.25, note_left, font=FONT_MONO, size=8.5, color=GRAPHITE)
    add_text(
        slide,
        11.2,
        6.83,
        1.53,
        0.25,
        f"FOLIO {slide_num:02d} / {total:02d}",
        font=FONT_MONO,
        size=9,
        bold=True,
        color=INK,
        align=PP_ALIGN.RIGHT,
    )


def add_framed_picture(
    slide,
    img_path: Path,
    left: float,
    top: float,
    max_w: float,
    max_h: float,
    caption: str = "",
) -> None:
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    add_box(slide, x - 0.04, y - 0.04, w + 0.08, h + 0.08, fill=IVORY, border=INK, border_pt=1.8, shadow=True, shadow_offset=0.05)
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))
    if caption:
        add_text(slide, left, y + h + 0.08, max_w, 0.28, caption, font=FONT_MONO, size=9, color=GRAPHITE, align=PP_ALIGN.CENTER)


def set_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def build_presentation() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    chart_reranker, chart_eval = build_charts()

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    total = 13

    # ------------------------------------------------------------------
    # SLIDE 1 — COUVERTURE
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_bg(s, DESK)
    add_box(s, 0.45, 0.40, 12.43, 6.70, fill=IVORY, border=INK, border_pt=2.5, shadow=True, shadow_offset=0.09)
    add_box(s, 0.62, 0.56, 12.09, 6.38, fill=IVORY, border=CARMINE, border_pt=1.0)

    # Top badge
    add_box(s, 0.92, 0.85, 4.95, 0.36, fill=INK, border=INK)
    add_text(s, 0.98, 0.90, 4.85, 0.28, "PROJET IA GÉNÉRATIVE MULTIMODALE · SOUTENANCE", font=FONT_MONO, size=10, bold=True, color=IVORY)

    add_text(s, 0.92, 1.48, 11.4, 0.95, "NarrativeLens", font=FONT_SERIF, size=50, bold=True, color=INK)
    add_text(
        s,
        0.92,
        2.42,
        11.2,
        0.90,
        "L’atelier multimodal et agentique de lecture, de conseil client au comptoir\net de cartons « Coup de cœur » pour les librairies indépendantes",
        font=FONT_SERIF,
        size=20,
        italic=True,
        color=CARMINE,
    )

    add_box(s, 0.92, 3.45, 11.4, 0.025, fill=INK, border=None)

    add_text(
        s,
        0.92,
        3.65,
        11.2,
        0.72,
        "RAG hybride multilingue · Double verrou anti-hallucination · Garde-fou anti-spoiler · Fine-tuning cross-encoder ·\nGraphe de personnages · Vision VLM & CLIP · MCP à approbation humaine · Double mode Librairie & Lecteur",
        font=FONT_BODY,
        size=13.5,
        color=GRAPHITE,
    )

    # 4 KPI cards along bottom
    kpis = [
        ("100 %", "CITATIONS VÉRIFIÉES", "Mot pour mot sur le texte"),
        ("61 / 76", "BANC D'ESSAI (9B)", "100 % anti-spoiler & injections"),
        ("+12,8 pts", "RERANKER FINE-TUNÉ", "78,6 % → 91,4 % en Top-1"),
        ("198 + 24", "TESTS AUTOMATISÉS", "Python + JS · CI verte"),
    ]
    kx = 0.92
    for val, lbl, sub in kpis:
        add_box(s, kx, 4.70, 2.68, 1.38, fill=MANILA, border=INK, border_pt=1.5, shadow=True, shadow_offset=0.05)
        add_text(s, kx + 0.14, 4.82, 2.4, 0.50, val, font=FONT_SERIF, size=26, bold=True, color=CARMINE)
        add_text(s, kx + 0.14, 5.36, 2.4, 0.25, lbl, font=FONT_MONO, size=9.5, bold=True, color=INK)
        add_text(s, kx + 0.14, 5.64, 2.4, 0.34, sub, font=FONT_BODY, size=10.5, color=GRAPHITE)
        kx += 2.91

    add_text(
        s,
        0.92,
        6.40,
        11.4,
        0.34,
        "Othmane Moussawi · Dépôt GitHub : OthmaneW37/Literary-Knowledge-Graph · Version 0.4 (Librairie & Lecteur)",
        font=FONT_MONO,
        size=10,
        color=GRAPHITE,
    )
    set_notes(
        s,
        "Bonjour à tous. Je présente NarrativeLens : un atelier d'IA générative multimodale conçu pour les librairies indépendantes "
        "(avec un double mode Lecteur). L'objectif : conseiller un client au comptoir sans jamais halluciner ni spoiler, préparer des cartons "
        "Coup de cœur imprimables et exploiter un fonds de services de presse sous embargo en circuit fermé."
    )

    # ------------------------------------------------------------------
    # SLIDE 2 — PROBLÈME MÉTIER & POURQUOI CHATGPT ÉCHOUE
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "01",
        "Problème métier & cadrage B2B",
        "Pourquoi les librairies indépendantes ont besoin d’une IA souveraine",
        "À chaque rentrée littéraire, une petite équipe doit absorber des centaines de services de presse sous embargo.",
    )

    # Left column: Reality of independent bookshops
    add_box(s, 0.60, 1.92, 5.85, 4.62, fill=MANILA, border=INK, border_pt=1.8, shadow=True)
    add_text(s, 0.82, 2.08, 5.4, 0.32, "LA RÉALITÉ DU TERRAIN EN LIBRAIRIE", font=FONT_MONO, size=11, bold=True, color=CARMINE)
    add_bullets(
        s,
        0.82,
        2.48,
        5.4,
        3.9,
        [
            ("300 à 500 services de presse (SP)", "reçus en EPUB/PDF en quelques semaines : une équipe de 2 à 6 libraires ne peut pas tout lire intégralement avant la mise en table."),
            ("Demandes clients sur mesure en caisse :", "« Un roman court et oppressant en huis clos, moins de 2 h 30, sans me raconter la fin »."),
            ("Production éditoriale répétitive :", "rédiger les cartons Bristol « Coup de cœur », relever des citations d’accroche sûres, préparer les soirées dédicaces."),
            ("Embargo éditeur strict :", "les épreuves avant parution sont confidentielles et ne peuvent pas quitter la librairie vers un cloud américain."),
        ],
        size=13.5,
        space_after=11,
    )

    # Right column: Why generic LLMs fail + NarrativeLens answer
    add_box(s, 6.75, 1.92, 5.98, 2.22, fill=IVORY, border=CARMINE, border_pt=1.8, shadow=True)
    add_text(s, 6.97, 2.06, 5.55, 0.30, "POURQUOI CHATGPT / UN LLM GÉNÉRIQUE NE CONVIENT PAS", font=FONT_MONO, size=10.5, bold=True, color=CARMINE)
    add_bullets(
        s,
        6.97,
        2.40,
        5.55,
        1.65,
        [
            ("Hallucinations fatales :", "inventer une citation ou mélanger deux intrigues détruit instantanément la crédibilité d’un libraire."),
            ("Fuite de confidentialité :", "téléverser un SP inédit sur une API grand public viole l’embargo des maisons d’édition."),
            ("Divulgâchage involontaire :", "un LLM standard ne sait pas borner ses réponses au premier tiers d’un roman."),
        ],
        size=12.5,
        space_after=6,
    )

    add_box(s, 6.75, 4.34, 5.98, 2.20, fill=OCHRE, border=INK, border_pt=1.8, shadow=True)
    add_text(s, 6.97, 4.48, 5.55, 0.30, "LA PROMESSE NARRATIVELENS", font=FONT_MONO, size=10.5, bold=True, color=INK)
    add_bullets(
        s,
        6.97,
        4.82,
        5.55,
        1.65,
        [
            ("Circuit fermé :", "Ollama en local (Qwen 3.5 9B) ou mode API européenne souveraine (Mistral) avec indexation 100 % locale."),
            ("Zéro hallucination :", "chaque conseil, carton ou question renvoie à un extrait cité mot pour mot et vérifié sur le texte."),
            ("Anti-spoiler mécanique :", "filtrage strict en amont sur les chapitres autorisés."),
        ],
        size=12.5,
        accent=INK,
        space_after=6,
    )

    add_footer(s, 2, total)
    set_notes(
        s,
        "Le problème est concret : 300 à 500 services de presse à chaque rentrée littéraire pour une équipe de 2 à 6 libraires. "
        "ChatGPT ne répond pas à ce besoin pour trois raisons : il hallucine des citations, il pose un problème d'embargo sur les épreuves "
        "inédites et il spoile la fin des romans. NarrativeLens résout ces trois points en circuit fermé."
    )

    # ------------------------------------------------------------------
    # SLIDE 3 — LA SOLUTION & NAVIGATION EN 4 PÔLES + DOUBLE MODE
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "02",
        "Vue d’ensemble du produit",
        "Un atelier papier & encre en 4 pôles métier + double mode Librairie / Lecteur",
        "Identité graphique « Édition Brochée & Ligne Claire » pensée pour un métier du livre, loin du SaaS générique.",
    )

    add_framed_picture(
        s,
        SHOTS_DIR / "01_comptoir_accueil.png",
        0.60,
        1.88,
        7.45,
        4.65,
        "Capture réelle — Interface NarrativeLens (4 pôles métier, Pupitre multi-volumes, basculeur Librairie | Lecteur)",
    )

    add_box(s, 8.25, 1.88, 4.48, 4.65, fill=MANILA, border=INK, border_pt=1.8, shadow=True)
    add_text(s, 8.45, 2.02, 4.10, 0.30, "ARCHITECTURE DE NAVIGATION", font=FONT_MONO, size=10.5, bold=True, color=CARMINE)
    add_bullets(
        s,
        8.45,
        2.38,
        4.10,
        4.05,
        [
            ("I. Comptoir & Rayon :", "Conseil client transversal sans spoiler, Cartons Bristol imprimables et suivi collectif des SP."),
            ("II. Atelier de lecture :", "Cahier multimodal + notes MCP, Fiche de lecture, Planche des personnages, Feuillets & Concordance."),
            ("III. Catalogue :", "Accès 1-clic à +75 000 classiques libres (Gutenberg & Wikisource) comme corpus de démo légal."),
            ("IV. Qualité & Équipe :", "Banc d’épreuves (76 scénarios), gestion des comptes (admin/user) et Colophon technique."),
            ("Double mode Librairie | Lecteur :", "un clic dans le bandeau supérieur bascule vers un compagnon de lecture B2C épuré sur le même moteur."),
        ],
        size=12.2,
        space_after=8,
    )

    add_footer(s, 3, total)
    set_notes(
        s,
        "Voici l'interface réelle. Nous avons regroupé toutes les fonctionnalités en 4 pôles métier lisibles : Comptoir & Rayon pour le quotidien en boutique, "
        "Atelier de lecture pour l'analyse approfondie, Catalogue pour les classiques libres et Qualité & Équipe à droite pour le contrôle technique. "
        "Et grâce au basculeur en haut, le même moteur offre aussi un mode Lecteur personnel épuré."
    )

    # ------------------------------------------------------------------
    # SLIDE 4 — COMPTOIR CLIENT SANS SPOILER
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "03",
        "Parcours B2B · Étape 1",
        "Le Comptoir client : recommander parmi tout le fonds sans jamais spoiler",
        "Classement hybride multilingue (BM25 + embeddings + étiquettes libraire) avec métriques comptées mécaniquement.",
    )

    add_framed_picture(
        s,
        SHOTS_DIR / "02_comptoir_recommandations.png",
        0.60,
        1.88,
        7.55,
        4.65,
        "Capture réelle — Conseil client sur « récit court et oppressant » : Metamorphosis #1 avec preuves ch. 1 (0 spoiler)",
    )

    cards = [
        (
            "CLASSEMENT TRANSVERSAL < 1 s",
            PRUSSIAN,
            "Un seul appel d’embeddings couvre tout le fonds actif (sans appel LLM par livre). Croise sens multilingue, BM25 et étiquettes métier du libraire.",
        ),
        (
            "INDICATEURS MÉCANIQUES FIABLES",
            INK,
            "Mots comptés sur le texte intégral, temps de lecture réel (250 mots/min) et part de dialogue : jamais estimés ni inventés par le modèle.",
        ),
        (
            "GARANTIE ANTI-SPOILER BOUT EN BOUT",
            CARMINE,
            "Extraits bornés au premier tiers du roman (early_chapter_cap) — plafond strictement propagé jusque dans l’argumentaire comparatif généré.",
        ),
    ]
    cy = 1.88
    for title_c, col, body_c in cards:
        add_box(s, 8.35, cy, 4.38, 1.44, fill=IVORY, border=col, border_pt=1.8, shadow=True)
        add_text(s, 8.53, cy + 0.12, 4.05, 0.26, title_c, font=FONT_MONO, size=10, bold=True, color=col)
        add_text(s, 8.53, cy + 0.42, 4.05, 0.94, body_c, font=FONT_BODY, size=12, color=INK)
        cy += 1.60

    add_footer(s, 4, total)
    set_notes(
        s,
        "Au comptoir, le libraire saisit l'envie du client, peut filtrer par durée de lecture réelle ou parmi les Coups de cœur de l'équipe, "
        "et obtient les meilleurs titres du rayon avec des extraits garantis sans spoiler, limités au premier tiers du livre. "
        "Si le libraire demande en plus un argumentaire comparatif généré par le modèle, le même plafond anti-spoiler est appliqué."
    )

    # ------------------------------------------------------------------
    # SLIDE 5 — CARTON BRISTOL, RAYONNAGE SP & DÉDICACES
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "04",
        "Parcours B2B · Étape 2",
        "Carton Bristol « Coup de cœur » imprimable, Rayonnage SP & Rencontres auteurs",
        "Du service de presse numérique au carton papier découpé sur la table de la librairie en moins d’une minute.",
    )

    add_framed_picture(
        s,
        SHOTS_DIR / "03_carton_bristol.png",
        0.60,
        1.88,
        7.55,
        4.65,
        "Capture réelle — Studio Carton Bristol : 5 citations extraites des chapitres 1–2 (0 spoiler) + aperçu PDF grandeur nature",
    )

    add_box(s, 8.35, 1.88, 4.38, 4.65, fill=MANILA, border=INK, border_pt=1.8, shadow=True)
    add_text(s, 8.55, 2.02, 4.0, 0.30, "CHAÎNE COMPLÈTE DE MISE EN TABLE", font=FONT_MONO, size=10.5, bold=True, color=CARMINE)
    add_bullets(
        s,
        8.55,
        2.38,
        4.0,
        4.05,
        [
            ("5 citations d’ouverture automatiques :", "extraites mécaniquement des chapitres 1 et 2, filtrées contre le boilerplate éditeur."),
            ("Accroche assistée sans spoiler :", "le libraire rédige son mot ou génère un premier jet sourcé sur les premiers chapitres."),
            ("Impression PDF isolée :", "règle @media print dédiée pour imprimer le carton Bristol seul, prêt à glisser dans le livre."),
            ("Suivi d’équipe partagé :", "statuts SP à lire / En lecture / ♥ Coup de cœur / En rayon synchronisés entre collègues avec traçabilité (updated_by)."),
            ("Soirée & Dédicace auteur :", "génération de 4 questions d’entretien sourcées par chapitre et extrait exact."),
        ],
        size=12.2,
        space_after=8,
    )

    add_footer(s, 5, total)
    set_notes(
        s,
        "En un clic depuis une recommandation ou le rayonnage, le libraire ouvre l'atelier Carton Coup de cœur. "
        "À gauche, 5 citations exactes tirées des chapitres 1 et 2 garantissent zéro spoiler ; à droite, l'aperçu du carton Bristol "
        "s'actualise en direct et s'imprime isolément en PDF. Juste en dessous, le module Rencontre auteur prépare 4 questions sourcées pour les dédicaces."
    )

    # ------------------------------------------------------------------
    # SLIDE 6 — PLANCHE DRAMATIS PERSONAE & DOUBLE MODE LECTEUR
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "05",
        "Graphe de connaissances & Double mode",
        "Planche Dramatis Personæ sourcée & Mode Lecteur personnel",
        "Un seul moteur RAG + Graphe qui sert autant le travail d’équipe en librairie que la lecture personnelle sans spoiler.",
    )

    add_framed_picture(
        s,
        SHOTS_DIR / "05_planche_graphe.png",
        0.60,
        1.88,
        6.00,
        3.95,
        "Planche Dramatis Personæ (Metamorphosis) : 11 personnages, 13 liaisons prouvées",
    )
    add_framed_picture(
        s,
        SHOTS_DIR / "09_mode_lecteur_biblio.png",
        6.78,
        1.88,
        5.95,
        3.95,
        "Mode Lecteur (1 clic) : 3 pôles épurés, signet personnel, zéro jargon commercial",
    )

    add_box(s, 0.60, 6.08, 6.00, 0.58, fill=OCHRE, border=INK, border_pt=1.4)
    add_text(
        s,
        0.74,
        6.14,
        5.75,
        0.46,
        "Graphe vérifié : résolution d’alias, zéro lien sans preuve textuelle, filtrage anti-spoiler par chapitre et synchro Neo4j optionnelle.",
        font=FONT_BODY,
        size=11,
        color=INK,
    )

    add_box(s, 6.78, 6.08, 5.95, 0.58, fill=MANILA, border=INK, border_pt=1.4)
    add_text(
        s,
        6.92,
        6.14,
        5.70,
        0.46,
        "Double mode Librairie | Lecteur : réconcilie l’offre B2B librairie avec un compagnon de lecture personnel B2C sans dupliquer le moteur.",
        font=FONT_BODY,
        size=11,
        color=INK,
    )

    add_footer(s, 6, total)
    set_notes(
        s,
        "À gauche, la Planche Dramatis Personæ : chaque personnage consolide ses alias et chaque relation affichée renvoie à sa citation exacte, "
        "avec synchronisation Neo4j optionnelle. À droite, le mode Lecteur activable en un clic en haut de l'écran : il masque les outils commerciaux "
        "et recentre l'interface sur le cahier, les feuillets, le graphe et le catalogue libre."
    )

    # ------------------------------------------------------------------
    # SLIDE 7 — ARCHITECTURE TECHNIQUE GLOBALE
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "06",
        "Architecture logicielle & IA",
        "Pipeline multimodal, agentique et hybride (Local GPU ou API souveraine sans GPU)",
        "Conçue pour fonctionner en circuit fermé sans dépendance cloud obligatoire, avec fallbacks propres à chaque couche.",
    )

    # Diagram boxes
    # Row 1: Frontend -> API -> Workflow -> Retrieval -> Verification
    flow_nodes = [
        (0.65, 2.05, 2.05, 1.35, IVORY, INK, "1. INTERFACE", "React 18 + TS\n16:9 & Print PDF\nMode Librairie / Lecteur"),
        (2.98, 2.05, 2.15, 1.35, MANILA, INK, "2. API FASTAPI", "Auth JWT · ACL SP\nInferenceGuard\nBudgets & Verrous JSON"),
        (5.41, 2.05, 2.15, 1.35, OCHRE, INK, "3. LANGGRAPH", "StateGraph borné (≤8)\nGarde anti-spoiler\nClarification auto"),
        (7.84, 2.05, 2.25, 1.35, IVORY, PRUSSIAN, "4. RETRIEVAL", "BM25 + Qwen3 Emb.\nFusion RRF + Graphe\nCross-Encoder 0,8 s"),
        (10.37, 2.05, 2.30, 1.35, IVORY, CARMINE, "5. DOUBLE VERROU", "Citations mot à mot\nAudit factuel LLM\nAbstention honnête"),
    ]
    for x, y, w, h, fl, bd, hdr, txt in flow_nodes:
        add_box(s, x, y, w, h, fill=fl, border=bd, border_pt=1.8, shadow=True)
        add_text(s, x + 0.10, y + 0.10, w - 0.20, 0.26, hdr, font=FONT_MONO, size=9.5, bold=True, color=bd if bd != INK else CARMINE)
        add_text(s, x + 0.10, y + 0.40, w - 0.20, 0.88, txt, font=FONT_BODY, size=11.5, color=INK)

    # Arrows between row 1 nodes
    for ax in (2.72, 5.15, 7.58, 10.11):
        add_text(s, ax, 2.52, 0.26, 0.36, "→", font=FONT_MONO, size=18, bold=True, color=CARMINE, align=PP_ALIGN.CENTER)

    # Row 2: 3 supporting pillars underneath
    pillars = [
        (
            0.65,
            3.85,
            3.85,
            2.65,
            PRUSSIAN,
            "MULTIMODALITÉ (VLM + CLIP + OCR)",
            [
                ("Extraction locale :", "images extraites des EPUB, PDF et DOCX (35 visuels dans le corpus démo, gravures Perrault)."),
                ("VLM Ollama (Qwen 3.5) :", "observations structurées en cartouche ocre explicitement marquées comme incertaines."),
                ("CLIP & OCR optionnels :", "recherche visuelle par similarité + Tesseract sur PDF scannés."),
            ],
        ),
        (
            4.75,
            3.85,
            3.85,
            2.65,
            OLIVE,
            "AGENTIQUE & SERVEUR MCP STDIO",
            [
                ("Serveur narrativelens-mcp :", "outils dédiés progression, métadonnées et annotations utilisateur."),
                ("Human-in-the-loop :", "préparation d’un bon d’annotation signé par jeton HMAC-SHA256 lié au texte exact."),
                ("Idempotence stricte :", "toute modification invalide le jeton ; sauvegarde protégée par locked_path."),
            ],
        ),
        (
            8.85,
            3.85,
            3.82,
            2.65,
            CARMINE,
            "DEUX MODES D’EXÉCUTION AU CHOIX",
            [
                ("Local confidentiel (défaut) :", "Ollama Qwen 3.5 9B + Qwen3 Embedding 0.6B (GPU 12–16 Go). Rien ne sort."),
                ("Mode API sans GPU :", "embeddings locaux sentence-transformers + reranker fine-tuné CPU + API Mistral européenne."),
                ("Sélecteur par requête :", "en-tête X-Model-Backend + bandeau d’avertissement embargo visible."),
            ],
        ),
    ]
    for px, py, pw, ph, col, ptitle, pitems in pillars:
        add_box(s, px, py, pw, ph, fill=IVORY, border=col, border_pt=1.8, shadow=True)
        add_box(s, px, py, pw, 0.36, fill=col, border=col)
        add_text(s, px + 0.12, py + 0.06, pw - 0.24, 0.26, ptitle, font=FONT_MONO, size=9.5, bold=True, color=IVORY)
        add_bullets(s, px + 0.12, py + 0.44, pw - 0.24, ph - 0.50, pitems, size=11.3, accent=col, space_after=6)

    add_footer(s, 7, total)
    set_notes(
        s,
        "L'architecture suit un pipeline rigoureux : interface React/TS, API FastAPI sécurisée, workflow LangGraph borné avec garde anti-spoiler, "
        "retrieval hybride BM25 + embeddings + graphe + cross-encoder fine-tuné, puis double verrou anti-hallucination. "
        "Elle repose sur trois socles : multimodalité VLM/CLIP, serveur MCP stdio avec approbation HMAC, et compatibilité GPU local ou PC sans GPU."
    )

    # ------------------------------------------------------------------
    # SLIDE 8 — DOUBLE VERROU ANTI-HALLUCINATION & FICHE DE LECTURE
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "07",
        "Fiabilité & ingénierie RAG",
        "Comment NarrativeLens élimine les hallucinations et les attributions erronées",
        "Un protocole en 4 étapes vérifié sur chaque réponse du cahier, de la fiche de lecture et des rencontres auteurs.",
    )

    steps = [
        ("1. CITATIONS D'ABORD (JSON STRICT)", "Le schéma JSON force le modèle à copier `evidence_quotes` dans la langue d’origine du livre AVANT de rédiger `answer`.", PRUSSIAN),
        ("2. VÉRIFICATION MOT À MOT EN PYTHON", "`_quote_in_source()` valide l’ordre exact des mots (ponctuation et ellipses tolérées, zéro paraphrase). Toute citation non prouvée est écartée.", INK),
        ("3. AUDIT D'ATTRIBUTION INDÉPENDANT", "Un second appel (`prompts/evidence_check_v1.yaml`) vérifie que chaque fait est bien attribué au bon personnage, avec 1 tentative guidée en cas de rejet.", CARMINE),
        ("4. ABSTENTION OU EXTRAIT EXACT", "Si l’audit échoue encore, le moteur refuse d’inventer et renvoie une abstention honnête ou les passages exacts vérifiés.", OLIVE),
    ]
    sy = 1.90
    for stitle, sbody, scol in steps:
        add_box(s, 0.60, sy, 5.70, 1.06, fill=IVORY, border=scol, border_pt=1.6, shadow=True)
        add_box(s, 0.60, sy, 0.12, 1.06, fill=scol, border=scol)
        add_text(s, 0.82, sy + 0.08, 5.36, 0.26, stitle, font=FONT_MONO, size=10, bold=True, color=scol)
        add_text(s, 0.82, sy + 0.36, 5.36, 0.64, sbody, font=FONT_BODY, size=11.8, color=INK)
        sy += 1.20

    add_framed_picture(
        s,
        SHOTS_DIR / "06_fiche_lecture.png",
        6.55,
        1.90,
        6.18,
        4.66,
        "Capture réelle — Fiche de lecture : indicateurs comptés mécaniquement + résumé sourcé [1][2][3]",
    )

    add_footer(s, 8, total)
    set_notes(
        s,
        "Le cœur technique du projet est ce double verrou anti-hallucination. D'abord, le JSON force le modèle à extraire la citation verbatim "
        "avant de formuler la réponse. Ensuite, Python contrôle mot pour mot que la citation existe dans le passage autorisé. Enfin, un audit séparé "
        "vérifie qu'un métier ou une action n'est pas attribué au mauvais personnage. À droite, la fiche de lecture combine ces textes vérifiés avec des chiffres 100 % comptés mécaniquement."
    )

    # ------------------------------------------------------------------
    # SLIDE 9 — FINE-TUNING DU RERANKER CROSS-ENCODER
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "08",
        "Fine-tuning & adaptation domaine",
        "Cross-encoder multilingue fine-tuné pour la littérature (sans fuite de données)",
        "Remplace le reclassement LLM par un modèle local de 118 M paramètres exécuté en 0,8 s sur CPU.",
    )

    add_framed_picture(
        s,
        chart_reranker,
        0.60,
        1.90,
        7.35,
        4.60,
        "Résultats reproductibles via training/train_reranker.py & training/evaluate_on_scenarios.py",
    )

    add_box(s, 8.18, 1.90, 4.55, 4.60, fill=MANILA, border=INK, border_pt=1.8, shadow=True)
    add_text(s, 8.38, 2.04, 4.15, 0.30, "PROTOCOLE SCIENTIFIQUE", font=FONT_MONO, size=10.5, bold=True, color=CARMINE)
    add_bullets(
        s,
        8.38,
        2.40,
        4.15,
        4.0,
        [
            ("Modèle adapté :", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (118 M paramètres, 466 Mo, vérifié SHA-256)."),
            ("Dataset synthétique bilingue :", "555 questions (442 FR / 113 EN) sur 10 classiques totalement distincts du banc Kafka + 3 négatifs difficiles BM25."),
            ("Zéro data leakage :", "split strict par livre (test = Crime & Punishment, val = Frankenstein, train = 7 autres romans)."),
            ("Gain mesuré hors-domaine :", "Top-1 : 78,6 % → 91,4 % (MRR 0,870 → 0,949). Dans le moteur sur Kafka : 44 % → 63 % dans le Top-4."),
            ("Avantage B2B :", "tourne en 0,8 s sur CPU sans GPU ni jetons d’API supplémentaires, et ré-adaptable au fonds d’une librairie."),
        ],
        size=11.8,
        space_after=8,
    )

    add_footer(s, 9, total)
    set_notes(
        s,
        "Plutôt que de fine-tuner un gros LLM sans gain mesurable, j'ai attaqué le vrai goulot d'étranglement du RAG : le reclassement des 20 candidats. "
        "J'ai entraîné un cross-encoder multilingue avec un split strict par livre pour éviter toute fuite de données. "
        "Sur un roman jamais vu, le Top-1 passe de 78,6 % à 91,4 %, et dans le moteur complet sur Kafka, le passage de référence entre dans le Top-4 pour 63 % des questions en 0,8 seconde."
    )

    # ------------------------------------------------------------------
    # SLIDE 10 — BANC D'ÉPREUVES & QUALITÉ MESURÉE
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "09",
        "Évaluation & résistance aux attaques",
        "Banc d’essai intégré de 76 scénarios : de 34/76 à 61/76 (+35 pts)",
        "Rejouable scénario par scénario en direct dans l’interface ou en CLI, avec vérifications automatiques explicables.",
    )

    add_framed_picture(
        s,
        SHOTS_DIR / "07_qualite_epreuves.png",
        0.60,
        1.90,
        6.10,
        4.60,
        "Capture réelle — Onglet IV. Qualité & Équipe → Épreuves (rejouable en direct)",
    )

    add_framed_picture(
        s,
        chart_eval,
        6.92,
        1.90,
        5.81,
        3.55,
        "Progression mesurée (docs/evaluation-results.md) sur Qwen 3.5 4B puis 9B",
    )

    add_box(s, 6.92, 5.75, 5.81, 0.78, fill=IVORY, border=OLIVE, border_pt=1.5)
    add_text(
        s,
        7.08,
        5.82,
        5.50,
        0.64,
        "Validation continue : `python -m evaluation validate` (0 erreur) · 198 tests Python (pytest) · 24 tests JS · CI GitHub Actions verte à chaque push.",
        font=FONT_BODY,
        size=11.5,
        color=INK,
    )

    add_footer(s, 10, total)
    set_notes(
        s,
        "L'évaluation est intégrée directement dans l'application : 76 scénarios annotés couvrant les faits, les personnages, l'anti-spoiler, "
        "le hors-corpus, les fausses prémisses, les injections de consignes et les images. En itérant à partir des échecs mesurés, nous sommes passés de 34/76 à 61/76 avec Qwen 3.5 9B, "
        "avec 100 % de réussite sur les quatre catégories de sécurité et garde-fous."
    )

    # ------------------------------------------------------------------
    # SLIDE 11 — SÉCURITÉ, ÉQUIPE, MCP & EXPLOITATION
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "10",
        "Sécurité, gouvernance & MLOps",
        "Prêt pour une équipe de libraires : comptes, ACL, MCP signé et production Docker",
        "Durcissement complet vérifié par tests automatisés de concurrence, d’isolation et de non-régression.",
    )

    grid = [
        (
            0.60,
            1.92,
            5.92,
            2.20,
            CARMINE,
            "COMPTES D'ÉQUIPE & CONTRÔLE D'ACCÈS",
            [
                ("Rôles admin / user :", "le premier compte devient administrateur, puis l’inscription libre se ferme par défaut."),
                ("Protection brute-force :", "hachage PBKDF2-SHA256 (310k itérations), JWT HS256, blocage 15 min après 5 échecs, révocation instantanée."),
                ("SP privés vs Rayon partagé :", "ACL par livre pour les épreuves sous embargo ; rayonnage et Coups de cœur partagés entre collègues."),
            ],
        ),
        (
            6.80,
            1.92,
            5.93,
            2.20,
            PRUSSIAN,
            "PROTECTION DES DONNÉES & CONCURRENCE",
            [
                ("Résistance aux injections :", "pages, OCR, notices externes et historique isolés comme données non fiables (8/8 validés)."),
                ("Uploads durcis :", "vérification des signatures binaires JPG/PNG/WebP, limites 10 Mo image / 50 Mo livre, CORS maîtrisé."),
                ("Stockage JSON atomique :", "verrous de concurrence `locked_path` (durcis Windows) sur comptes, ACL, fiches, annotations et rayonnage."),
            ],
        ),
        (
            0.60,
            4.34,
            5.92,
            2.20,
            OLIVE,
            "MCP STDIO & APPROBATION HUMAINE",
            [
                ("Validation en 2 temps :", "préparation d’un bon d’annotation exact puis confirmation par jeton cryptographique HMAC-SHA256."),
                ("Intégrité garantie :", "toute modification du texte ou des preuves après préparation invalide le jeton ; écriture idempotente."),
                ("Budgets d’inférence :", "`InferenceGuard` plafonne appels modèles, appels MCP et délai réseau par requête."),
            ],
        ),
        (
            6.80,
            4.34,
            5.93,
            2.20,
            INK,
            "EXPLOITATION & MLOPS REPRODUCTIBLE",
            [
                ("Docker production :", "Dockerfile multi-stage non-root + `compose.prod.yml` (auth obligatoire, reranker monté en lecture seule, healthcheck)."),
                ("Sauvegarde SHA-256 :", "`scripts/backup.py` vérifie l’empreinte et assure une restauration réversible des données."),
                ("Traçabilité :", "versions des modèles, prompts YAML, index et reranker renvoyées dans chaque réponse + suivi MLflow optionnel."),
            ],
        ),
    ]
    for gx, gy, gw, gh, col, gtitle, gitems in grid:
        add_box(s, gx, gy, gw, gh, fill=IVORY, border=col, border_pt=1.8, shadow=True)
        add_box(s, gx, gy, gw, 0.34, fill=col, border=col)
        add_text(s, gx + 0.14, gy + 0.05, gw - 0.28, 0.24, gtitle, font=FONT_MONO, size=9.5, bold=True, color=IVORY)
        add_bullets(s, gx + 0.14, gy + 0.42, gw - 0.28, gh - 0.48, gitems, size=11.4, accent=col, space_after=5)

    add_footer(s, 11, total)
    set_notes(
        s,
        "Pour une utilisation en équipe, l'application intègre l'authentification avec rôles admin/lecteur, l'isolation par ACL des services de presse "
        "confidentiels tout en partageant le rayonnage et les coups de cœur, des écritures JSON atomiques verrouillées, un serveur MCP à approbation "
        "HMAC, un profil Docker de production non-root et des sauvegardes vérifiées par SHA-256."
    )

    # ------------------------------------------------------------------
    # SLIDE 12 — MODÈLE ÉCONOMIQUE B2B & LIMITES ASSUMÉES
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_header(
        s,
        "11",
        "Déploiement B2B & recul critique",
        "Modèle économique envisagé et lecture honnête des limites actuelles",
        "Deux options matérielles adaptées aux moyens réels d’une librairie indépendante + feuille de route lucide.",
    )

    # Left: Business model table
    add_box(s, 0.60, 1.92, 6.25, 4.60, fill=IVORY, border=INK, border_pt=1.8, shadow=True)
    add_text(s, 0.82, 2.06, 5.8, 0.30, "HYPOTHÈSES DE DÉPLOIEMENT EN LIBRAIRIE", font=FONT_MONO, size=10.5, bold=True, color=CARMINE)

    rows = [
        ("Abonnement annuel", "Par librairie (paliers 1–3 postes ou 4–10 postes), mises à jour moteur & reranker incluses."),
        ("Option A · Local GPU", "Mini-PC 12–16 Go VRAM en arrière-boutique (Qwen 3.5 9B) : coût marginal nul, 100 % sous embargo."),
        ("Option B · Sans GPU", "PC de caisse existant : embeddings locaux + reranker CPU + API souveraine européenne (Mistral)."),
        ("Extension naturelle", "Comités de lecture de maisons d’édition, agents et scouts littéraires (manuscrits multilingues)."),
    ]
    ry = 2.48
    for rhead, rdesc in rows:
        add_box(s, 0.82, ry, 5.81, 0.90, fill=MANILA, border=RULE_SOFT, border_pt=1.0)
        add_text(s, 0.94, ry + 0.08, 5.55, 0.25, rhead, font=FONT_MONO, size=10, bold=True, color=INK)
        add_text(s, 0.94, ry + 0.35, 5.55, 0.50, rdesc, font=FONT_BODY, size=11.5, color=GRAPHITE)
        ry += 0.99

    # Right: Honest limitations & next steps
    add_box(s, 7.10, 1.92, 5.63, 4.60, fill=OCHRE, border=INK, border_pt=1.8, shadow=True)
    add_text(s, 7.32, 2.06, 5.2, 0.30, "LIMITES ACTUELLES & PROCHAINES ÉTAPES", font=FONT_MONO, size=10.5, bold=True, color=INK)
    add_bullets(
        s,
        7.32,
        2.44,
        5.2,
        3.95,
        [
            ("Données d’entraînement synthétiques :", "555 exemples non relus par un humain ; objectif 1 000–1 500 paires annotées avec relecture libraire."),
            ("Plafond de rappel Top-20 (66 %) :", "l’amélioration future passe par le découpage sémantique et la recherche multi-requêtes."),
            ("Analyse « Voix et style » en 9B :", "parfois rejetée par l’audit factuel ; compensée par nos indicateurs comptés mécaniquement."),
            ("Intégration caisse (ONIX / Dilicom) :", "connecteur catalogue/stock à bâtir pour privilégier automatiquement les titres présents en magasin."),
            ("Synthèse multimodale directe :", "envoyer les visuels retrouvés directement au VLM de synthèse tout en conservant le contrôle de preuves."),
        ],
        size=12,
        accent=CARMINE,
        space_after=8,
    )

    add_footer(s, 12, total)
    set_notes(
        s,
        "Pour lever la barrière matérielle des petites librairies, nous proposons soit un mini-serveur GPU en arrière-boutique, "
        "soit un mode hybride sur un simple PC de caisse sans carte graphique. Côté limites, nous sommes totalement transparents : "
        "les 555 exemples du reranker restent à relire, le rappel Top-20 plafonne à 66 % sur Kafka, et un connecteur ONIX/Dilicom "
        "sera la prochaine étape d'industrialisation."
    )

    # ------------------------------------------------------------------
    # SLIDE 13 — CONCLUSION & DÉMONSTRATION LIVE
    # ------------------------------------------------------------------
    s = prs.slides.add_slide(blank)
    add_bg(s, DESK)
    add_box(s, 0.45, 0.40, 12.43, 6.70, fill=IVORY, border=INK, border_pt=2.5, shadow=True, shadow_offset=0.09)
    add_box(s, 0.62, 0.56, 12.09, 6.38, fill=IVORY, border=CARMINE, border_pt=1.0)

    add_text(s, 0.95, 0.90, 11.4, 0.30, "12  CONCLUSION & PARCOURS DE DÉMONSTRATION", font=FONT_MONO, size=11, bold=True, color=CARMINE)
    add_text(s, 0.95, 1.25, 11.4, 0.65, "NarrativeLens : une IA littéraire fiable, souveraine et utilisable dès aujourd’hui", font=FONT_SERIF, size=27, bold=True, color=INK)
    add_box(s, 0.95, 2.02, 11.4, 0.025, fill=INK, border=None)

    demo_steps = [
        ("A", "Comptoir client", "Demande en caisse + durée + preuves sans spoiler"),
        ("B", "Carton Bristol & Dédicace", "Citations ch. 1–2 + impression PDF + 4 questions auteur"),
        ("C", "Cahier multimodal & MCP", "Planche illustrée + approbation HMAC d’une note"),
        ("D", "Planche Dramatis Personæ", "Graphe encré des personnages & liens sourcés"),
        ("E", "Épreuves & Mode Lecteur", "Rejeu en direct anti-injection + bascule B2B / B2C"),
    ]
    dx = 0.95
    for letter, dtitle, ddesc in demo_steps:
        add_box(s, dx, 2.35, 2.12, 2.55, fill=MANILA, border=INK, border_pt=1.6, shadow=True)
        add_box(s, dx + 0.14, 2.50, 0.44, 0.44, fill=CARMINE, border=INK, border_pt=1.2)
        add_text(s, dx + 0.14, 2.54, 0.44, 0.36, letter, font=FONT_SERIF, size=18, bold=True, color=IVORY, align=PP_ALIGN.CENTER)
        add_text(s, dx + 0.14, 3.08, 1.84, 0.55, dtitle, font=FONT_SERIF, size=14, bold=True, color=INK)
        add_text(s, dx + 0.14, 3.68, 1.84, 1.10, ddesc, font=FONT_BODY, size=11.5, color=GRAPHITE)
        dx += 2.31

    add_box(s, 0.95, 5.25, 11.4, 1.10, fill=OCHRE, border=INK, border_pt=1.8, shadow=True)
    add_text(
        s,
        1.15,
        5.42,
        11.0,
        0.78,
        "Merci pour votre attention — Place à la démonstration en direct et à vos questions !\nCode, tests (198 Python · 24 JS), banc d’essai (76 scénarios) & documentation : github.com/OthmaneW37/Literary-Knowledge-Graph",
        font=FONT_SERIF,
        size=15,
        bold=True,
        color=INK,
        align=PP_ALIGN.CENTER,
    )

    set_notes(
        s,
        "Pour conclure, NarrativeLens réunit un moteur RAG vérifié mot à mot, un reranker fine-tuné, la multimodalité, MCP et la sécurité d'équipe "
        "dans un produit pensé pour les librairies indépendantes — et réversible en mode Lecteur en un clic. Je vous propose de passer à la démonstration en direct."
    )

    prs.save(OUT_PPTX)
    return OUT_PPTX


if __name__ == "__main__":
    path = build_presentation()
    print(f"Generated presentation: {path} ({path.stat().st_size:,} bytes)")
