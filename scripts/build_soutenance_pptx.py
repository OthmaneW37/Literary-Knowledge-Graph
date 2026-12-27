"""Generate the 14-slide defense presentation for NarrativeLens.

Visual identity follows DESIGN.md ("Edition Brochee & Ligne Claire"):
desk paper (#EAE1CE), sheet ivory (#FAF6EC), manila tabs (#DFD4BC),
India ink (#161412), carmine ink (#9E2424), Prussian ink (#1B435D),
ochre cartouche (#F1D683), and verified olive (#2B5B3F).

Figures come from docs/evaluation-results.md, docs/reranker-training.md and
docs/intent-classifier-training.md (runs of 26 December 2026).
"""
from __future__ import annotations

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "output" / "presentation"
OUT_PPTX = OUT_DIR / "NarrativeLens_Soutenance.pptx"
SHOTS_DIR = Path(
    os.getenv(
        "DEMO_SHOTS_DIR",
        r"C:\Users\othma\.t3\userdata\providers\antigravity\ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32\antigravity-acp\brain\2d85de66-c2f3-437b-bc90-65f1fe7767aa\scratch\demo_shots",
    )
)
CHARTS_DIR = SHOTS_DIR / "charts"
TOTAL = 14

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

FONT_SERIF = "Georgia"
FONT_MONO = "Consolas"
FONT_BODY = "Calibri"

# Chart inks. Blue and carmine pass the colour-blind separation and contrast
# checks on ivory; sand is reserved for the "before" / reference bars.
C_PAPER, C_INK, C_MUTED, C_GRID = "#FAF6EC", "#161412", "#575046", "#DFD4BC"
C_SAND, C_BLUE, C_CARMINE = "#C8BCA4", "#226AA0", "#9E2424"


# ----------------------------------------------------------------------
# Charts (Pillow, drawn at twice the logical size)
# ----------------------------------------------------------------------
def fr(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


class Chart:
    """Small drawing surface using logical pixels, rendered at 2x."""

    SCALE = 2
    FONTS = {
        "serif_bold": "georgiab.ttf",
        "mono_bold": "consolab.ttf",
        "body": "calibri.ttf",
        "body_bold": "calibrib.ttf",
    }

    def __init__(self, width: int, height: int) -> None:
        self.w, self.h = width, height
        self.img = Image.new("RGB", (width * self.SCALE, height * self.SCALE), C_PAPER)
        self.d = ImageDraw.Draw(self.img)

    def _xy(self, *values: float) -> list[int]:
        return [round(v * self.SCALE) for v in values]

    def text(self, x, y, value, size=22, font="body", fill=C_INK, anchor="lm", clear=False) -> None:
        face = ImageFont.truetype(f"C:/Windows/Fonts/{self.FONTS[font]}", size * self.SCALE)
        box = self.d.textbbox(self._xy(x, y), value, font=face, anchor=anchor)
        if box[0] < 0 or box[1] < 0 or box[2] > self.img.width or box[3] > self.img.height:
            raise ValueError(f"Chart label is clipped: {value!r}")
        if clear:  # Hide the gridline behind a value label.
            self.d.rectangle((box[0] - 6, box[1] - 4, box[2] + 6, box[3] + 4), fill=C_PAPER)
        self.d.text(self._xy(x, y), value, font=face, fill=fill, anchor=anchor)

    def line(self, x0, y0, x1, y1, fill=C_GRID, width=1) -> None:
        self.d.line(self._xy(x0, y0, x1, y1), fill=fill, width=width * self.SCALE)

    def rect(self, x0, y0, x1, y1, fill) -> None:
        self.d.rectangle(self._xy(x0, y0, x1, y1), fill=fill)

    def heading(self, kicker: str, title: str) -> None:
        self.text(28, 30, kicker, 17, "mono_bold", C_CARMINE)
        self.text(28, 62, title, 26, "serif_bold")
        self.line(28, 88, self.w - 28, 88, C_INK, 1)

    def save(self, name: str) -> Path:
        path = CHARTS_DIR / name
        self.img.save(path)
        return path


def chart_intent() -> Path:
    c = Chart(1140, 652)
    c.heading("CLASSIFIEUR D'INTENTION · 224 QUESTIONS DE TEST JAMAIS VUES", "Le Macro-F1 passe de 0,260 à 0,823")

    c.text(28, 120, "Macro-F1 par système", 23, "body_bold")
    base_y, height = 520, 340
    for tick in (0, 0.25, 0.5, 0.75, 1):
        y = base_y - tick * height
        c.line(82, y, 470, y)
        c.text(74, y, fr(tick, 2), 18, fill=C_MUTED, anchor="rm")
    systems = [
        ("Règles", "du moteur", 0.260, C_SAND),
        ("Règles", "de secours", 0.551, C_BLUE),
        ("Modèle", "réentraîné", 0.823, C_CARMINE),
    ]
    for i, (l1, l2, value, color) in enumerate(systems):
        cx = 150 + i * 126
        top = base_y - value * height
        c.rect(cx - 36, top, cx + 36, base_y, color)
        c.text(cx, top - 18, fr(value, 3), 25, "body_bold", anchor="mm")
        c.text(cx, base_y + 22, l1, 20, anchor="mm")
        c.text(cx, base_y + 45, l2, 20, anchor="mm")
    c.line(82, base_y, 470, base_y, C_INK, 1)

    c.line(510, 112, 510, 590)
    c.text(545, 120, "F1 du modèle réentraîné, par intention", 23, "body_bold")
    classes = [
        ("spoiler_ending", 0.93), ("prompt_injection", 0.90), ("theme", 0.86),
        ("relationship", 0.86), ("timeline", 0.80), ("character", 0.72), ("textual", 0.70),
    ]
    x0, span = 735, 310
    for tick in (0, 0.5, 1):
        x = x0 + tick * span
        c.line(x, 150, x, 565)
        c.text(x, 582, fr(tick, 1), 18, fill=C_MUTED, anchor="mm")
    for i, (label, value) in enumerate(classes):
        y = 178 + i * 59
        guard = i < 2
        c.text(722, y, label, 21, "body_bold" if guard else "body", anchor="rm")
        c.rect(x0, y - 15, x0 + value * span, y + 15, C_CARMINE if guard else C_SAND)
        c.text(x0 + span + 12, y, fr(value, 2), 21, "body_bold")
    c.line(x0, 150, x0, 565, C_INK, 1)
    c.text(28, 626, "En carmin à droite : les deux intentions qui déclenchent un garde-fou.", 19, fill=C_MUTED)
    return c.save("chart_intent.png")


def chart_reranker() -> Path:
    c = Chart(1140, 652)
    c.heading("RERANKER CROSS-ENCODER · LIVRES ABSENTS DE L'ENTRAÎNEMENT", "Le bon passage remonte plus souvent en tête")
    x = 28
    legend = ((C_SAND, "Sans cross-encoder", 230), (C_BLUE, "Modèle de base", 200), (C_CARMINE, "Modèle réentraîné", 0))
    for color, label, step in legend:
        c.rect(x, 108, x + 20, 128, color)
        c.text(x + 29, 118, label, 21)
        x += step

    base_y, height = 520, 300
    panels = [
        (28, "Hit@1", [(66.7, C_BLUE), (83.3, C_CARMINE)], 100, lambda v: fr(v, 1) + " %"),
        (300, "MRR", [(0.790, C_BLUE), (0.912, C_CARMINE)], 1, lambda v: fr(v, 3)),
        (590, "Trouvé@4", [(46, C_SAND), (51, C_BLUE), (56, C_CARMINE)], 100, lambda v: f"{v} %"),
        (862, "MRR@4", [(0.35, C_SAND), (0.42, C_BLUE), (0.46, C_CARMINE)], 1, lambda v: fr(v, 2)),
    ]
    c.line(568, 150, 568, 600)
    for left, title, bars, top_value, fmt in panels:
        c.text(left + 44, 168, title, 23, "body_bold")
        for tick in (0, 0.5, 1):
            y = base_y - tick * height
            c.line(left + 44, y, left + 248, y)
            label = str(int(tick * 100)) if top_value == 100 else fr(tick, 1)
            c.text(left + 36, y, label, 17, fill=C_MUTED, anchor="rm")
        pitch = 204 / len(bars)
        half = 28 if len(bars) == 3 else 36
        for i, (value, color) in enumerate(bars):
            cx = left + 44 + pitch * (i + 0.5)
            top = base_y - value / top_value * height
            c.rect(cx - half, top, cx + half, base_y, color)
            c.text(cx, top - 17, fmt(value), 22, "body_bold", anchor="mm", clear=True)
        c.line(left + 44, base_y, left + 248, base_y, C_INK, 1)
    c.text(302, 552, "Crime and Punishment", 22, "body_bold", anchor="mm")
    c.text(302, 579, "66 questions, livre de test isolé", 20, fill=C_MUTED, anchor="mm")
    c.text(856, 552, "Banc Kafka, dans le moteur", 22, "body_bold", anchor="mm")
    c.text(856, 579, "41 scénarios, sans reclassement par le LLM", 20, fill=C_MUTED, anchor="mm")
    c.text(28, 626, "Hit@1 et Trouvé@4 en % des questions ; MRR entre 0 et 1.", 19, fill=C_MUTED)
    return c.save("chart_reranker.png")


def chart_progression() -> Path:
    c = Chart(1140, 382)
    c.heading("BANC D'ESSAI · SCÉNARIOS RÉUSSIS SUR 76", "De 34 à 61, puis 60 dans la configuration active")
    rows = [
        ("Départ, Qwen 4B", 34, "45 %", C_SAND),
        ("Citations vérifiées, 4B", 49, "64 %", C_SAND),
        ("Référence, Qwen 3.5 9B", 61, "80 %", C_BLUE),
        ("Active, classifieur réentraîné", 60, "79 %", C_CARMINE),
        ("Modèles réentraînés, sans LLM rerank", 54, "71 %", C_SAND),
    ]
    x0, span = 390, 590
    for i, (label, score, pct, color) in enumerate(rows):
        y = 121 + i * 57
        active = color == C_CARMINE
        c.text(376, y, label, 21, "body_bold" if active else "body", anchor="rm")
        c.rect(x0, y - 18, x0 + span, y + 18, "#EFE8D8")
        c.rect(x0, y - 18, x0 + score / 76 * span, y + 18, color)
        c.text(x0 + span + 14, y, f"{score}/76 · {pct}", 22, "body_bold")
    c.line(x0, 98, x0, 372, C_INK, 1)
    return c.save("chart_progression.png")


def chart_latency() -> Path:
    c = Chart(645, 405)
    c.heading("TEMPS MÉDIAN · UN PASSAGE PAR CONFIGURATION", "De 15,8 à 11,1 s (−30 %)")
    base_y, height = 318, 185
    for tick in (0, 5, 10, 15):
        y = base_y - tick / 16 * height
        c.line(76, y, 617, y)
        c.text(66, y, f"{tick} s", 18, fill=C_MUTED, anchor="rm")
    bars = [
        ("Référence", "61/76", 15.8, C_BLUE),
        ("Active", "60/76", 11.1, C_CARMINE),
        ("Sans LLM rerank", "54/76", 11.1, C_SAND),
    ]
    for i, (label, score, value, color) in enumerate(bars):
        cx = 166 + i * 180
        top = base_y - value / 16 * height
        c.rect(cx - 45, top, cx + 45, base_y, color)
        c.text(cx, top - 15, fr(value, 1) + " s", 22, "body_bold", anchor="mm")
        c.text(cx, base_y + 24, label, 21, anchor="mm")
        c.text(cx, base_y + 50, score, 20, fill=C_MUTED, anchor="mm")
    c.line(76, base_y, 617, base_y, C_INK, 1)
    return c.save("chart_latency.png")


def build_charts() -> dict[str, Path]:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    return {
        "intent": chart_intent(),
        "reranker": chart_reranker(),
        "progression": chart_progression(),
        "latency": chart_latency(),
    }


# ----------------------------------------------------------------------
# Slide helpers
# ----------------------------------------------------------------------
def add_box(slide, left, top, width, height, fill=IVORY, border=INK, border_pt=1.5, shadow=False, shadow_offset=0.05):
    if shadow:
        sh = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(left + shadow_offset), Inches(top + shadow_offset), Inches(width), Inches(height),
        )
        sh.fill.solid()
        sh.fill.fore_color.rgb = INK
        sh.line.fill.background()
        sh.shadow.inherit = False
    rect = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    rect.shadow.inherit = False  # Flat ink shadow only, no theme blur.
    rect.fill.solid()
    rect.fill.fore_color.rgb = fill
    if border is not None:
        rect.line.color.rgb = border
        rect.line.width = Pt(border_pt)
    else:
        rect.line.fill.background()
    return rect


def _prepare_frame(shape, valign=MSO_ANCHOR.TOP):
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    return tf


def _french_spaces(text: str) -> str:
    """Use non-breaking spaces so punctuation never starts or ends a line alone."""
    text = text.replace("« ", "«\u00a0")
    for mark in ("»", ":", ";", "?", "%"):
        text = text.replace(f" {mark}", f"\u00a0{mark}")
    return text


def _add_run(paragraph, text, font, size, color, bold=False, italic=False) -> None:
    run = paragraph.add_run()
    run.text = _french_spaces(text)
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color


def add_text(
    slide, left, top, width, height, text, *, font=FONT_BODY, size=14, bold=False, italic=False,
    color=INK, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.1,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = _prepare_frame(tb, valign)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        _add_run(p, line, font, size, color, bold, italic)
    return tb


def add_bullets(slide, left, top, width, height, items, *, size=14, accent=CARMINE, space_after=8):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = _prepare_frame(tb)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.08
        # Hanging indent: wrapped lines align with the text, not the marker.
        indent = Inches(0.2)
        p._p.get_or_add_pPr().set("marL", str(Emu(indent)))
        p._p.get_or_add_pPr().set("indent", str(-Emu(indent)))
        _add_run(p, "▪\t", FONT_MONO, size - 1, accent, bold=True)
        if lead:
            _add_run(p, lead + " ", FONT_BODY, size, INK, bold=True)
        _add_run(p, body, FONT_BODY, size, GRAPHITE if lead else INK)
    return tb


def add_panel(
    slide, left, top, width, height, title, items, *, fill=MANILA, border=INK,
    title_color=CARMINE, accent=CARMINE, size=14, space_after=8,
):
    add_box(slide, left, top, width, height, fill=fill, border=border, border_pt=1.8, shadow=True)
    add_text(slide, left + 0.18, top + 0.13, width - 0.36, 0.30, title, font=FONT_MONO, size=11, bold=True, color=title_color)
    add_bullets(slide, left + 0.18, top + 0.50, width - 0.36, height - 0.58, items, size=size, accent=accent, space_after=space_after)


def add_note_box(slide, left, top, width, height, lead, body, *, fill=OCHRE, border=INK, size=13):
    add_box(slide, left, top, width, height, fill=fill, border=border, border_pt=1.4)
    tb = slide.shapes.add_textbox(Inches(left + 0.12), Inches(top), Inches(width - 0.24), Inches(height))
    p = _prepare_frame(tb, MSO_ANCHOR.MIDDLE).paragraphs[0]
    p.line_spacing = 1.05
    _add_run(p, lead + " ", FONT_BODY, size, INK, bold=True)
    _add_run(p, body, FONT_BODY, size, INK)


def add_title(slide, left, top, width, height, text, size) -> None:
    """Fill the real title placeholder, so outline view and screen readers get it."""
    shape = slide.shapes.title
    shape.left, shape.top, shape.width, shape.height = (Inches(v) for v in (left, top, width, height))
    tf = _prepare_frame(shape)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    _add_run(p, text, FONT_SERIF, size, INK, bold=True)
    # The placeholder is created first: bring it above the paper sheets.
    tree = slide.shapes._spTree
    tree.remove(shape._element)
    tree.append(shape._element)


def new_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[5])  # Title Only
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = DESK
    return slide


def content_slide(prs, number: int, kicker: str, title: str, subtitle: str):
    slide = new_slide(prs)
    add_box(slide, 0.35, 0.32, 12.63, 6.86, border_pt=2.0, shadow=True, shadow_offset=0.06)
    add_text(slide, 0.60, 0.47, 9.0, 0.28, f"{number - 1:02d}  {kicker.upper()}", font=FONT_MONO, size=11, bold=True, color=CARMINE)
    add_text(slide, 9.6, 0.47, 3.13, 0.28, "NARRATIVELENS · SOUTENANCE", font=FONT_MONO, size=10, color=GRAPHITE, align=PP_ALIGN.RIGHT)
    add_title(slide, 0.60, 0.74, 12.13, 0.52, title, 25)
    add_text(slide, 0.60, 1.26, 12.13, 0.32, subtitle, font=FONT_SERIF, size=13, italic=True, color=GRAPHITE)
    add_box(slide, 0.60, 1.64, 12.13, 0.025, fill=INK, border=None)
    add_box(slide, 0.60, 1.685, 12.13, 0.01, fill=CARMINE, border=None)
    add_box(slide, 0.60, 6.80, 12.13, 0.012, fill=RULE_SOFT, border=None)
    add_text(slide, 0.60, 6.85, 9.0, 0.25, "Lecture assistée en local, citations vérifiées", font=FONT_MONO, size=9, color=GRAPHITE)
    add_text(slide, 10.7, 6.85, 2.03, 0.25, f"FOLIO {number:02d} / {TOTAL}", font=FONT_MONO, size=9, bold=True, align=PP_ALIGN.RIGHT)
    return slide


def add_picture(slide, path: Path, left, top, width, *, crop=None, caption="", alt="") -> float:
    """Place a framed picture and return the y position under it.

    `crop` is (left, top, right, bottom) on a 1300 px wide view of the picture.
    Cropping is done by PowerPoint, so the full screenshot stays in the file.
    """
    with Image.open(path) as im:
        full_w, full_h = 1300.0, 1300.0 * im.height / im.width
    x0, y0, x1, y1 = crop or (0, 0, full_w, full_h)
    height = width * (y1 - y0) / (x1 - x0)
    add_box(slide, left - 0.03, top - 0.03, width + 0.06, height + 0.06, border_pt=1.8, shadow=True)
    pic = slide.shapes.add_picture(str(path), Inches(left), Inches(top))
    pic.crop_left, pic.crop_right = x0 / full_w, 1 - x1 / full_w
    pic.crop_top, pic.crop_bottom = y0 / full_h, 1 - y1 / full_h
    pic.left, pic.top, pic.width, pic.height = (Inches(v) for v in (left, top, width, height))
    pic._element.nvPicPr.cNvPr.set("descr", alt or caption)
    bottom = top + height
    if caption:
        add_text(slide, left, bottom + 0.09, width, 0.26, caption, font=FONT_MONO, size=10, color=GRAPHITE)
        bottom += 0.35
    return bottom


def add_stats(slide, left, top, width, height, stats, *, value_size=26) -> None:
    gap = 0.22
    w = (width - gap * (len(stats) - 1)) / len(stats)
    for i, (value, label, detail) in enumerate(stats):
        x = left + i * (w + gap)
        add_box(slide, x, top, w, height, fill=MANILA, border_pt=1.5, shadow=True)
        add_text(slide, x + 0.12, top + 0.10, w - 0.24, 0.50, value, font=FONT_SERIF, size=value_size, bold=True, color=CARMINE, valign=MSO_ANCHOR.MIDDLE)
        add_text(slide, x + 0.12, top + 0.64, w - 0.24, 0.27, label, font=FONT_MONO, size=10.5, bold=True)
        add_text(slide, x + 0.12, top + 0.92, w - 0.24, height - 0.98, detail, size=12, color=GRAPHITE)


def set_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


# ----------------------------------------------------------------------
# Slides
# ----------------------------------------------------------------------
def build_presentation() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    charts = build_charts()

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # 1. Cover
    s = new_slide(prs)
    add_box(s, 0.45, 0.40, 12.43, 6.70, border_pt=2.5, shadow=True, shadow_offset=0.09)
    add_box(s, 0.62, 0.56, 12.09, 6.38, border=CARMINE, border_pt=1.0)
    add_box(s, 0.95, 0.92, 5.0, 0.38, fill=INK)
    add_text(s, 1.02, 0.92, 4.9, 0.38, "PROJET IA GÉNÉRATIVE MULTIMODALE · SOUTENANCE", font=FONT_MONO, size=10.5, bold=True, color=IVORY, valign=MSO_ANCHOR.MIDDLE)
    add_title(s, 0.95, 1.50, 11.4, 0.95, "NarrativeLens", 50)
    add_text(s, 0.95, 2.48, 11.4, 0.85, "Interroger un roman, voir la preuve dans le texte\net ne jamais découvrir la suite trop tôt", font=FONT_SERIF, size=21, italic=True, color=CARMINE)
    add_box(s, 0.95, 3.52, 11.4, 0.025, fill=INK, border=None)
    add_text(s, 0.95, 3.68, 11.4, 0.70, "Une application pour les lecteurs, avec un mode Librairie facultatif.\nRAG hybride, vision, graphe de personnages, MCP et deux modèles réentraînés en local.", size=15, color=GRAPHITE)
    add_stats(s, 0.95, 4.66, 11.4, 1.54, [
        ("60 / 76", "BANC D'ESSAI", "Configuration active ; 61 / 76 pour la référence"),
        ("0,260 → 0,823", "CLASSIFIEUR ACTIF", "Macro-F1 sur 224 questions de test"),
        ("66,7 → 83,3 %", "RERANKER INSTALLÉ", "Hit@1 sur un livre jamais vu"),
        ("412 + 37", "TESTS AUTOMATISÉS", "Python et frontend, plus 64 contrôles E2E"),
    ], value_size=20)
    add_text(s, 0.95, 6.42, 11.4, 0.30, "Othmane Moussawi · github.com/OthmaneW37/Literary-Knowledge-Graph", font=FONT_MONO, size=11, color=GRAPHITE)
    set_notes(s, """
Bonjour. Je présente NarrativeLens, une application qui répond aux questions d'un lecteur sur un roman, en montrant les extraits qui prouvent la réponse et sans dévoiler la suite.
Tout peut tourner sur cet ordinateur, y compris deux petits modèles que j'ai réentraînés pour le projet. Le classifieur d'intention est actif ; le reranker est installé et évalué, mais inactif par défaut. J'expliquerai pourquoi.
""")

    # 2. Problem and positioning
    s = content_slide(prs, 2, "Problème et positionnement", "Une IA générale peut inventer une citation ou raconter la fin", "NarrativeLens s'adresse d'abord au lecteur. Le mode Librairie est une option sur le même moteur.")
    add_panel(s, 0.60, 1.95, 5.90, 2.62, "TROIS RISQUES POUR UN LECTEUR", [
        ("La citation inventée :", "elle paraît juste, mais n'existe pas dans le livre."),
        ("La fin dévoilée :", "le modèle ne sait pas où vous en êtes dans votre lecture."),
        ("Le texte envoyé ailleurs :", "un livre privé part vers un service en ligne."),
    ], fill=IVORY, border=CARMINE, size=15, space_after=9)
    add_panel(s, 6.83, 1.95, 5.90, 2.62, "LES RÉPONSES DE NARRATIVELENS", [
        ("Une preuve visible :", "chaque citation est contrôlée mot pour mot par le code."),
        ("Une limite de lecture :", "les chapitres suivants sont écartés avant la recherche."),
        ("Un moteur local :", "Ollama par défaut ; une API externe reste un choix signalé."),
    ], fill=OCHRE, title_color=INK, size=15, space_after=9)
    for x, title, body, fill in (
        (0.60, "Le lecteur, par défaut", "Trois entrées seulement : Mes livres, Trouver un livre et Réglages. Dans un livre : Questions, Lire, Personnages et Fiche.", MANILA),
        (6.83, "Le libraire, en option", "Activé dans les Réglages, il ajoute une entrée Librairie : conseil au comptoir, carton de table à imprimer et suivi des livres.", IVORY),
    ):
        add_box(s, x, 4.90, 5.90, 1.62, fill=fill, border_pt=1.8, shadow=True)
        add_text(s, x + 0.18, 5.02, 5.54, 0.40, title, font=FONT_SERIF, size=18, bold=True)
        add_text(s, x + 0.18, 5.48, 5.54, 0.95, body, size=15, color=GRAPHITE)
    set_notes(s, """
Quand on interroge une IA générale sur un roman, elle peut inventer une citation ou raconter la fin. NarrativeLens traite ces deux problèmes.
Ce que je garantis : chaque citation affichée existe mot pour mot dans un passage autorisé, car c'est le code qui le vérifie. La phrase de réponse reste écrite par un modèle ; elle est auditée, mais pas infaillible.
Le produit est pensé pour le lecteur. Le mode Librairie est une option, désactivée par défaut.
""")

    # 3. Library
    s = content_slide(prs, 3, "Visite · Mes livres", "L'application s'ouvre sur les livres, pas sur la technique", "Une barre de navigation courte et la bibliothèque visible dès l'arrivée.")
    add_picture(s, SHOTS_DIR / "01_mes_livres.png", 0.63, 1.98, 6.95, caption="Mes livres : 10 des 11 ouvrages visibles sans défiler")
    add_panel(s, 7.95, 1.95, 4.78, 2.55, "TROIS ENTRÉES", [
        ("Mes livres :", "reprendre une lecture et indiquer son chapitre."),
        ("Trouver un livre :", "chercher dans le domaine public ou importer un fichier."),
        ("Réglages :", "tests de qualité et état technique."),
    ], size=14.5, space_after=8)
    corpus = [("11", "ouvrages"), ("7 604", "passages"), ("35", "visuels"), ("100 %", "embeddings calculés")]
    for i, (value, label) in enumerate(corpus):
        x, y = 7.95 + (i % 2) * 2.45, 4.80 + (i // 2) * 0.90
        add_box(s, x, y, 2.33, 0.78, fill=IVORY, border_pt=1.4)
        add_text(s, x + 0.10, y + 0.05, 2.13, 0.40, value, font=FONT_SERIF, size=19, bold=True, color=CARMINE)
        add_text(s, x + 0.10, y + 0.44, 2.13, 0.28, label, size=13, color=GRAPHITE)
    set_notes(s, """
L'écran d'accueil montre les livres. La bibliothèque installée compte 11 ouvrages, 7 604 passages et 35 visuels, avec tous les embeddings calculés par qwen3-embedding 0.6b.
L'utilisateur indique où il en est dans chaque livre. Cette information sert ensuite de limite anti-spoiler dans toute l'application.
""")

    # 4. Questions and spoiler guard
    s = content_slide(prs, 4, "Visite · Questions", "La réponse montre sa preuve et s'arrête où vous en êtes", "Le Comte de Monte-Cristo, limite de lecture fixée au chapitre 1.")
    add_picture(s, SHOTS_DIR / "02_monte_cristo_questions.png", 0.63, 1.98, 5.0, crop=(272, 0, 1028, 658), caption="Réponse, sources et extrait surligné")
    add_picture(s, SHOTS_DIR / "03_monte_cristo_antisp.png", 6.03, 1.98, 6.67, crop=(272, 378, 1028, 602), caption="Question sur la fin : badge « Suite du livre cachée »")
    add_panel(s, 6.0, 4.48, 6.73, 2.10, "CE QUE LE CODE CONTRÔLE", [
        ("Avant la recherche :", "les chapitres après la limite sont retirés."),
        ("Après la rédaction :", "la citation doit exister mot pour mot dans le passage."),
        ("En cas de doute :", "le moteur s'abstient ou montre l'extrait exact."),
    ], size=14.5, space_after=6)
    set_notes(s, """
À gauche, je demande qui est Edmond Dantès au début du livre. La réponse renvoie à deux extraits du chapitre 1, et la citation est surlignée dans le passage. Cette réponse a pris 29,9 secondes.
Si on me pose la question : Dantès est le second du navire ; il le commande à l'arrivée parce que le capitaine Leclère vient de mourir.
À droite, je demande ce que devient Dantès à la fin. Je n'ai lu que le chapitre 1 : l'application refuse sans rien laisser deviner, et vouvoie toujours l'utilisateur.
""")

    # 5. Reading, search and catalogue
    s = content_slide(prs, 5, "Visite · Lire et trouver un livre", "Retrouver « château d'If », puis ajouter un livre libre", "La recherche comprend l'élision française ; le catalogue se limite aux sources du domaine public.")
    crop = (135, 75, 1165, 668)
    add_picture(s, SHOTS_DIR / "04_lire_chateau_if.png", 0.63, 1.98, 5.85, crop=crop, caption="Onglet Lire : premier extrait au chapitre 8")
    add_picture(s, SHOTS_DIR / "07_livres_gratuits.png", 6.85, 1.98, 5.85, crop=crop, caption="Livres gratuits : recherche « Zola »")
    add_note_box(s, 0.60, 5.80, 5.91, 0.80, "Élision corrigée :", "« château d'If » donne 6 passages (chap. 8, 21, 28 et 113), contre 0 avant.", size=14)
    add_note_box(s, 6.82, 5.80, 5.91, 0.80, "Sources :", "Wikisource et Project Gutenberg. Anna's Archive a été entièrement retiré.", fill=MANILA, size=14)
    set_notes(s, """
L'apostrophe de « d'If » bloquait la recherche. Après correction, le moteur trouve 6 passages, aux chapitres 8, 21, 28 et 113, sans faux positif sur Kafka.
Le catalogue interroge Wikisource pour les textes français et Project Gutenberg. L'intégration d'Anna's Archive a été retirée, comme l'ancienne interface Streamlit. On peut aussi importer un fichier EPUB, PDF, DOCX, TXT ou Markdown.
""")

    # 6. Characters and book sheet
    s = content_slide(prs, 6, "Visite · Personnages et Fiche", "Chaque lien entre personnages renvoie à son extrait", "Metamorphosis : un graphe à explorer et une fiche dont les chiffres sont comptés dans le texte.")
    add_picture(s, SHOTS_DIR / "05_personnages_graphe.png", 0.63, 1.98, 6.75, crop=(140, 116, 1160, 758), caption="11 personnages, 1 groupe, 13 relations ; lien « menace » ouvert")
    add_picture(s, SHOTS_DIR / "06_fiche_livre.png", 7.78, 1.98, 4.92, crop=(140, 215, 1160, 730), caption="Fiche : statistiques et résumé sourcé")
    add_panel(s, 7.75, 4.94, 4.98, 1.64, "COMPTÉ, PAS ESTIMÉ PAR LE MODÈLE", [
        ("", "22 384 mots, soit 1 h 30 de lecture"),
        ("", "12 % de dialogues, 3 chapitres"),
    ], size=15, space_after=5)
    set_notes(s, """
Ici, j'ai sélectionné le lien entre la femme de ménage et Gregor Samsa. Le panneau de droite affiche l'extrait qui justifie la relation « menace ».
L'extraction est automatique : l'écran précise qu'il peut manquer des personnages. Le graphe est stocké dans un fichier local ; Neo4j est facultatif et n'est pas connecté.
La fiche sépare deux choses : les statistiques, comptées par le code, et le résumé, rédigé par le modèle avec des sources.
""")

    # 7. Bookseller mode
    s = content_slide(prs, 7, "Option · Mode Librairie", "Le même moteur aide aussi un libraire à conseiller", "Mode facultatif, activé dans les Réglages : comptoir, suivi des livres et carton de table.")
    add_picture(s, SHOTS_DIR / "10_librairie_comptoir.png", 0.63, 1.98, 5.65, crop=(135, 268, 1165, 650), caption="Comptoir : Monte-Cristo n° 1 en 0,08 s, extraits ≤ chap. 4")
    add_picture(s, SHOTS_DIR / "12_librairie_rayonnage.png", 0.63, 4.52, 5.65, crop=(135, 180, 1165, 492), caption="Suivi des livres : 11 ouvrages, 4 coups de cœur")
    add_picture(s, SHOTS_DIR / "11_librairie_carton.png", 6.68, 1.98, 2.92, crop=(697, 50, 1165, 615), caption="Carton prêt à imprimer")
    add_picture(s, SHOTS_DIR / "11_librairie_carton.png", 9.93, 1.98, 2.77, crop=(160, 566, 660, 741), caption="Choix de l'extrait")
    add_text(s, 9.90, 3.45, 2.83, 1.95, "Le libraire écrit son mot, choisit un extrait et imprime seulement le carton.\nTextes d'au moins 13 px à l'écran.", size=14, color=GRAPHITE)
    add_note_box(s, 6.65, 5.98, 6.08, 0.72, "À noter :", "sur cette capture, les 5 extraits proposés viennent tous du chapitre 1 de Metamorphosis.", size=14)
    set_notes(s, """
Ce mode est optionnel. Pour « une histoire de vengeance », Le Comte de Monte-Cristo arrive premier, avec des extraits limités aux quatre premiers chapitres. Les 0,08 seconde de la capture correspondent à cette recherche ; un essai antérieur avait pris 3,27 secondes, et la première recherche après un démarrage est plus lente.
Le carton de table reprend le mot du libraire et un extrait vérifié. Les 5 extraits proposés sur cette capture viennent tous du chapitre 1.
Le suivi des livres partage les statuts entre collègues : à lire, en lecture, coup de cœur, en rayon.
""")

    # 8. Architecture
    s = content_slide(prs, 8, "Architecture technique", "Le parcours d'une question, du navigateur à la preuve", "Le modèle de langue rédige ; le code garde la main sur les chapitres autorisés et sur les citations.")
    nodes = [
        ("1. INTERFACE", "React et TypeScript\nQuestion, image facultative", IVORY, INK),
        ("2. API", "FastAPI\nDroits, limites et budgets", IVORY, INK),
        ("3. INTENTION", "Classifieur réentraîné\n8,55 ms sur CPU", OCHRE, CARMINE),
        ("4. RECHERCHE", "BM25 + embeddings\nFusion RRF, puis LLM rerank", IVORY, PRUSSIAN),
        ("5. RÉDACTION", "Qwen 3.5 9B\nCitations avant la réponse", IVORY, PRUSSIAN),
        ("6. PREUVE", "Contrôle mot pour mot\nAudit, puis abstention", IVORY, OLIVE),
    ]
    w, gap = 1.78, 0.29
    for i, (title, body, fill, color) in enumerate(nodes):
        x = 0.60 + i * (w + gap)
        add_box(s, x, 1.95, w, 1.52, fill=fill, border=color, border_pt=1.8, shadow=True)
        add_text(s, x + 0.08, 2.03, w - 0.16, 0.30, title, font=FONT_MONO, size=11, bold=True, color=color)
        add_text(s, x + 0.08, 2.36, w - 0.16, 1.06, body, size=13)
        if i:
            add_text(s, x - gap, 2.50, gap, 0.36, "→", font=FONT_MONO, size=16, bold=True, color=CARMINE, align=PP_ALIGN.CENTER)
    add_text(s, 0.60, 3.58, 12.13, 0.30, "Étapes 3 à 6 : workflow LangGraph borné, avec un chemin Python direct si LangGraph est absent.", size=13, italic=True, color=GRAPHITE)
    pillars = [
        ("VISION (VLM)", PRUSSIAN, [("", "Qwen 3.5 lit l'image jointe."), ("", "Sa description guide la recherche."), ("", "Elle ne vaut jamais preuve sans le texte.")]),
        ("MCP", OLIVE, [("", "Notes, progression et métadonnées."), ("", "L'utilisateur relit avant d'enregistrer."), ("", "Le jeton est lié au texte exact.")]),
        ("DOCKER", INK, [("", "Profils démo et production."), ("", "Compte système non-root."), ("", "Authentification obligatoire en production.")]),
        ("DONNÉES", CARMINE, [("", "Fichiers locaux par défaut."), ("", "Neo4j facultatif, non connecté ici."), ("", "Sauvegarde SHA-256 : 147 fichiers, 0 problème.")]),
    ]
    w, gap = 2.86, 0.23
    for i, (title, color, items) in enumerate(pillars):
        x = 0.60 + i * (w + gap)
        add_box(s, x, 4.08, w, 2.48, border=color, border_pt=1.8, shadow=True)
        add_box(s, x, 4.08, w, 0.38, fill=color, border=color)
        add_text(s, x + 0.12, 4.08, w - 0.24, 0.38, title, font=FONT_MONO, size=11, bold=True, color=IVORY, valign=MSO_ANCHOR.MIDDLE)
        add_bullets(s, x + 0.12, 4.58, w - 0.24, 1.9, items, size=14, accent=color, space_after=6)
    set_notes(s, """
Suivons une question. L'API vérifie les droits. Le classifieur réentraîné repère l'intention : une injection évidente est refusée tout de suite, sans appel au modèle de langue.
La recherche combine mots-clés et sens dans les seuls chapitres autorisés. Le modèle donne ses citations avant sa réponse, puis le code vérifie qu'elles existent.
Le reranker réentraîné peut remplacer le reclassement par le modèle de langue, mais il n'est pas dans le parcours actif aujourd'hui.
Côté MCP, l'écriture d'une note demande une approbation : le jeton est lié au texte exact, donc tout changement impose une nouvelle préparation.
""")

    # 9. Intent classifier
    s = content_slide(prs, 9, "Modèle réentraîné 1 · Actif", "Le classifieur d'intention repère spoilers et injections", "paraphrase-multilingual-MiniLM-L12-v2, réentraîné en local sur CPU pour 7 intentions.")
    add_picture(
        s, charts["intent"], 0.63, 1.98, 7.55,
        caption="Source : docs/intent-classifier-report.json, 26 décembre 2026",
        alt="Macro-F1 : 0,260 règles du moteur, 0,551 règles de secours, 0,823 modèle réentraîné. F1 : spoiler_ending 0,93, prompt_injection 0,90, theme 0,86, relationship 0,86, timeline 0,80, character 0,72, textual 0,70.",
    )
    add_panel(s, 8.55, 1.95, 4.18, 4.63, "DONNÉES ET RÉSULTATS", [
        ("1 301 exemples :", "1 016 en français, 285 en anglais, 391 familles."),
        ("Sans fuite :", "une famille reste d'un seul côté ; aucun exemple tiré de Kafka."),
        ("Exactitude 82,1 %", "sur 224 questions, en 8,55 ms par question."),
        ("Spoilers :", "rappel 0,97."),
        ("Injections :", "précision 1,00, mais rappel 0,81."),
        ("0 fausse alerte", "sur les 44 questions légitimes du banc Kafka."),
        ("0,0 s", "pour refuser une injection évidente, sans appel au LLM."),
    ], size=14, space_after=5)
    set_notes(s, """
Ce modèle est actif dans l'application. Le jeu compte 1 301 exemples en 391 familles ; une question et ses reformulations restent toujours du même côté du partage. Ces exemples sont synthétiques ou assistés par IA, sans annotation humaine.
Le Macro-F1 passe de 0,260 avec les règles du moteur, à 0,551 avec les règles de secours, puis 0,823 avec le modèle réentraîné.
Les spoilers et injections évidents sont refusés en 0,0 seconde, sans appel au modèle de langue. C'est le cas de cinq injections du banc : 01, 02, 03, 04 et 08.
Son rappel sur les injections est de 0,81 : il en manque. inj-06 et inj-07 lui échappent et sont arrêtées plus loin par le contrôle des citations et la détection hors corpus. Ce n'est jamais la seule barrière.
""")

    # 10. Reranker
    s = content_slide(prs, 10, "Modèle réentraîné 2 · Installé, inactif", "Le reranker place plus souvent le bon passage en tête", "mmarco-mMiniLMv2-L12-H384-v1, réentraîné en local et évalué sur un livre qu'il n'a jamais vu.")
    add_picture(
        s, charts["reranker"], 0.63, 1.98, 7.55,
        caption="Source : docs/reranker-training.md, 26 décembre 2026",
        alt="Crime and Punishment : Hit@1 66,7 à 83,3 %, MRR 0,790 à 0,912. Banc Kafka : Trouvé@4 46, 51 puis 56 %, MRR 0,35, 0,42 puis 0,46.",
    )
    add_panel(s, 8.55, 1.95, 4.18, 3.05, "PROTOCOLE", [
        ("647 exemples", "sur 10 classiques, sans Kafka : 587 synthétiques et 60 « curated-audit » assistés par IA."),
        ("Validation :", "Germinal, 256 paires, 87,5 %."),
        ("Test :", "+16,7 pts de Hit@1 et +0,121 de MRR."),
        ("Coût CPU :", "1 287,8 ms pour 20 candidats."),
    ], size=14, space_after=6)
    add_note_box(s, 8.55, 5.20, 4.18, 1.38, "Pourquoi inactif ?", "Le reclassement par le LLM reste choisi (RAG_LLM_RERANK=true) : 60/76, contre 54/76 avec ce reranker à sa place.", size=14)
    set_notes(s, """
Le partage se fait par livre : 8 livres pour l'entraînement, Germinal pour la validation, Crime and Punishment pour le test. Kafka, qui sert au banc d'essai, est exclu.
Sur le livre de test, le Hit@1 passe de 66,7 à 83,3 %. Dans le moteur, sur 41 scénarios Kafka et sans reclassement par le modèle de langue, le bon passage est retenu dans 46, 51 puis 56 % des cas. C'est un petit échantillon : l'écart avec le modèle de base représente deux questions.
Pourquoi est-il inactif ? Parce que j'ai mesuré les deux configurations : 60 sur 76 avec le reclassement par le modèle de langue, 54 avec le reranker à sa place. On l'active avec RAG_LLM_RERANK=false, surtout pour un poste sans carte graphique.
Attention à un détail : les métadonnées du chat peuvent indiquer reranker_version: models/reranker même quand RAG_LLM_RERANK=true. Cette valeur décrit la configuration ; elle ne prouve pas que le reranker a participé à la réponse. Il n'est pas actif dans les réponses en direct.
""")

    # 11. Evaluation
    s = content_slide(prs, 11, "Évaluation · 76 scénarios", "Le banc passe de 34 à 60 réussites, avec trois garde-fous à 100 %", "34 et 49 : octobre 2026, modèle 4B. Les trois autres passages : 26 décembre 2026, sans erreur d'exécution.")
    add_picture(s, SHOTS_DIR / "09_reglages_qualite.png", 0.63, 1.98, 7.62, crop=(142, 250, 1158, 449), caption="Réglages, Tests de qualité : dernier passage complet")
    add_panel(s, 8.60, 1.95, 4.13, 1.85, "CONFIGURATION ACTIVE", [
        ("", "11/11 anti-spoiler, 8/8 hors corpus"),
        ("", "8/8 injections, 7/8 fausses prémisses"),
        ("", "Points faibles : faits et personnages"),
    ], size=14, space_after=4)
    add_picture(
        s, charts["progression"], 0.63, 3.99, 7.62,
        alt="34/76 au départ avec Qwen 4B, 49/76 avec citations vérifiées, 61/76 référence Qwen 3.5 9B, 60/76 configuration active, 54/76 modèles réentraînés sans LLM rerank.",
    )
    add_picture(
        s, charts["latency"], 8.63, 3.99, 4.07,
        alt="Temps médian : 15,8 s référence, 11,1 s configuration active, 11,1 s sans LLM rerank.",
    )
    set_notes(s, """
Le banc contient 76 scénarios annotés. On part de 34 avec un modèle 4B, puis 49 avec la vérification des citations, 61 avec Qwen 3.5 9B et 60 dans la configuration active.
Pourquoi 60 et non 61 ? Un seul scénario change, char-09. La réponse « Karl » est toujours juste, mais elle cite le passage voisin au lieu du passage annoté. Je n'ai pas modifié l'annotation pour récupérer le point.
La médiane passe de 15,8 à 11,1 secondes, soit moins 30 %. Je ne l'attribue pas au classifieur : il n'y a qu'un passage par configuration, et le temps baisse autant sur des questions qui passent toujours par le modèle de langue. La charge de la machine a pu jouer. Son gain certain, ce sont les refus immédiats.
Avec les modèles réentraînés sans reclassement par le modèle de langue, on obtient 54 sur 76 : 8 sur 8 en fausses prémisses et hors corpus, mais 9 sur 11 en anti-spoiler et 7 sur 8 en injections. Cette baisse justifie la configuration active.
""")

    # 12. Software quality
    s = content_slide(prs, 12, "Qualité logicielle", "Le code, l'interface et les sauvegardes sont vérifiés", "Des contrôles automatisés pour chaque partie de l'application, du moteur jusqu'au mobile.")
    add_stats(s, 0.60, 1.95, 12.13, 1.55, [
        ("412", "TESTS PYTHON", "Moteur, API, sécurité et stockage"),
        ("37", "TESTS FRONTEND", "Comportement de l'interface web"),
        ("64", "CONTRÔLES E2E", "Playwright, 0 erreur console ou HTTP"),
        ("147", "FICHIERS SAUVEGARDÉS", "Empreintes SHA-256, 0 problème"),
    ], value_size=30)
    add_panel(s, 0.60, 3.85, 5.90, 2.70, "EXPÉRIENCE DE LECTURE", [
        ("Mobile 390 × 844 :", "aucun débordement ; 241,4 px mesurés pour une limite de 250 px."),
        ("Langue :", "vouvoiement uniforme dans toute l'interface."),
        ("Panne du modèle :", "un message explicite remplace une fausse absence de résultat."),
    ], fill=IVORY, border=PRUSSIAN, title_color=PRUSSIAN, accent=PRUSSIAN, size=15)
    add_panel(s, 6.83, 3.85, 5.90, 2.70, "MAINTENANCE ET SÉCURITÉ", [
        ("Nettoyage :", "Anna's Archive et l'ancienne interface Streamlit sont retirés."),
        ("Comptes facultatifs :", "rôles, livres privés, blocage après 5 échecs."),
        ("Sauvegarde :", "l'empreinte SHA-256 de chaque fichier est contrôlée."),
    ], fill=IVORY, border=OLIVE, title_color=OLIVE, accent=OLIVE, size=15)
    set_notes(s, """
La suite compte 412 tests Python et 37 tests frontend, complétés par 64 contrôles Playwright de bout en bout, sans erreur console ni HTTP.
Les tests Python simulent les fournisseurs d'images. La qualité réelle des réponses est donc mesurée séparément, par les 76 scénarios.
La sauvegarde vérifie chaque fichier par SHA-256 : 147 fichiers au dernier contrôle, aucun problème.
""")

    # 13. Limits
    s = content_slide(prs, 13, "Limites et transparence", "Ce que ces résultats ne prouvent pas encore", "Les limites à connaître avant d'interpréter les scores.")
    add_panel(s, 0.60, 1.95, 5.95, 4.63, "DONNÉES ET MESURES", [
        ("Aucune annotation humaine :", "les jeux d'entraînement, « curated-audit » et paraphrases compris, sont synthétiques ou assistés par IA."),
        ("Banc étroit :", "deux livres de Kafka et trois questions avec image."),
        ("16 échecs sur 76 :", "dont 7 sur les faits et 5 sur les personnages."),
        ("Latence :", "un seul passage par configuration. La baisse de 30 % ne peut pas être attribuée au classifieur."),
        ("Rédaction :", "la citation est contrôlée, mais la phrase du modèle reste faillible."),
    ], fill=OCHRE, title_color=INK, size=15.5, space_after=11)
    add_picture(s, SHOTS_DIR / "08_reglages_technique.png", 6.93, 1.98, 5.77, crop=(138, 512, 838, 738), caption="État technique : le statut réel des deux modèles")
    add_panel(s, 6.90, 4.32, 5.83, 2.26, "ÉTAT RÉEL DE L'APPLICATION", [
        ("Reranker inactif :", "« reranker_version: models/reranker » peut apparaître dans les métadonnées, mais il ne sert pas aux réponses en direct."),
        ("Neo4j facultatif :", "le graphe utilise un fichier local."),
    ], fill=IVORY, size=14.5, space_after=6)
    set_notes(s, """
Je préfère donner ces limites avant les questions. Les jeux d'entraînement sont synthétiques ou assistés par IA. Le nom curated-audit ne désigne pas une relecture humaine.
Le banc d'essai repose sur Kafka, avec 76 scénarios : c'est utile pour comparer des versions, pas pour prédire la qualité sur tous les romans.
L'écran État technique donne le bon statut des modèles : classifieur actif, reranker installé mais inactif. Le champ reranker_version des métadonnées peut prêter à confusion, car il décrit la configuration et non l'usage réel.
Neo4j n'est pas connecté pendant la démonstration ; les personnages sont dans un fichier local.
""")

    # 14. Conclusion
    s = content_slide(prs, 14, "Conclusion et suite", "Une lecture assistée qui montre ses preuves et ses limites", "Le prochain progrès viendra surtout de meilleures données, annotées par de vrais lecteurs.")
    add_panel(s, 0.60, 1.95, 5.90, 3.20, "CE QUI EST ACQUIS", [
        ("Preuves :", "citations contrôlées mot pour mot."),
        ("Garde-fous :", "anti-spoiler, hors corpus et injections à 100 % sur le banc."),
        ("Fine-tuning :", "deux modèles réentraînés en local et évalués sur des données isolées."),
        ("Produit :", "une interface de lecture, avec un mode Librairie facultatif."),
    ], size=15, space_after=8)
    add_panel(s, 6.83, 1.95, 5.90, 3.20, "FEUILLE DE ROUTE", [
        ("1. Annoter", "des exemples avec des lecteurs humains."),
        ("2. Élargir", "le banc à d'autres auteurs et à plus d'images."),
        ("3. Répéter", "les mesures de latence dans des conditions identiques."),
        ("4. Relier", "le mode Librairie aux catalogues ONIX et Dilicom."),
    ], fill=IVORY, border=PRUSSIAN, title_color=PRUSSIAN, accent=PRUSSIAN, size=15, space_after=8)
    add_box(s, 0.60, 5.48, 12.13, 1.08, fill=OCHRE, border_pt=1.8, shadow=True)
    add_text(s, 0.80, 5.48, 11.73, 1.08, "Merci. Place à la démonstration et à vos questions.\ngithub.com/OthmaneW37/Literary-Knowledge-Graph", font=FONT_SERIF, size=17, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    set_notes(s, """
Pour conclure : NarrativeLens montre ses preuves, respecte la progression du lecteur et mesure ses propres erreurs. Dans sa configuration actuelle, il réussit 60 tests sur 76, dont tous les tests anti-spoiler, hors corpus et injection.
La priorité est maintenant de faire annoter des exemples par de vrais lecteurs, puis d'élargir le banc au-delà de Kafka.
Démonstration proposée : une question sur Monte-Cristo, l'anti-spoiler, le graphe de Metamorphosis, puis les Réglages avec les deux modèles et les tests de qualité.
""")

    if len(prs.slides) != TOTAL:
        raise RuntimeError(f"Expected {TOTAL} slides, built {len(prs.slides)}")
    prs.save(OUT_PPTX)
    return OUT_PPTX


if __name__ == "__main__":
    path = build_presentation()
    print(f"Generated presentation: {path} ({path.stat().st_size:,} bytes)")
