"""Build the narrated 1080p HD defense demonstration video for NarrativeLens.

Produces: output/demo/NarrativeLens_Demo_Soutenance.mp4
- French neural voiceover (edge-tts, fr-FR-HenriNeural)
- 12 paced scenes (~3 min 20 s) with real live app captures
- Smooth supersampled Ken Burns motion on the UI viewport
- Rock-steady "Edition Brochee & Ligne Claire" editorial HUD, callouts & subtitles
  (the build fails rather than truncating a text that overflows its box)
- Seamless xfade transitions + subtle warm ambient audio bed (-28 dB under voice)
"""
from __future__ import annotations

import asyncio
import math
import os
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "output" / "demo"
OUT_MP4 = OUT_DIR / "NarrativeLens_Demo_Soutenance.mp4"
SHOTS_DIR = Path(
    os.getenv(
        "DEMO_SHOTS_DIR",
        r"C:\Users\othma\.t3\userdata\providers\antigravity\ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32\antigravity-acp\brain\2d85de66-c2f3-437b-bc90-65f1fe7767aa\scratch\demo_shots",
    )
)
WORK_DIR = Path(
    os.getenv(
        "DEMO_WORK_DIR",
        r"C:\Users\othma\.t3\userdata\providers\antigravity\ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32\antigravity-acp\brain\2d85de66-c2f3-437b-bc90-65f1fe7767aa\scratch\video_build",
    )
)

VOICE = "fr-FR-HenriNeural"
VOICE_RATE = "+5%"
FPS = 30
XFADE = 0.45

# Palette (DESIGN.md)
DESK = "#EAE1CE"
IVORY = "#FAF6EC"
MANILA = "#DFD4BC"
INK = "#161412"
CARMINE = "#9E2424"
PRUSSIAN = "#1B435D"
OCHRE = "#F1D683"
GRAPHITE = "#575046"
RULE_SOFT = "#C8BCA4"
OLIVE = "#2B5B3F"


def _font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    paths = {
        "serif": "C:/Windows/Fonts/georgia.ttf",
        "serif_bold": "C:/Windows/Fonts/georgiab.ttf",
        "serif_italic": "C:/Windows/Fonts/georgiai.ttf",
        "mono": "C:/Windows/Fonts/consola.ttf",
        "mono_bold": "C:/Windows/Fonts/consolab.ttf",
        "body": "C:/Windows/Fonts/calibri.ttf",
        "body_bold": "C:/Windows/Fonts/calibrib.ttf",
    }
    return ImageFont.truetype(paths[kind], size)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    # French typography: never break before ": ; ? ! » %", after "«", or inside "2 821"
    text = re.sub(r" (?=[:;?!»%])|(?<=«) |(?<=\d) (?=\d{3}\b)", "\u00a0", text)
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = f"{cur} {word}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _fit_font(
    draw: ImageDraw.ImageDraw, text: str, kind: str, sizes: range, max_w: int, max_h: int
) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    """Pick the largest size whose wrapped text fits max_w x max_h; returns (font, lines, line height)."""
    for size in sizes:
        font = _font(kind, size)
        lines = _wrap_text(draw, text, font, max_w)
        line_h = round(size * 1.32)
        if len(lines) * line_h <= max_h and all(draw.textlength(line, font=font) <= max_w for line in lines):
            return font, lines, line_h
    raise ValueError(f"Text overflows its box ({max_w}x{max_h}px): {text!r}")


def _fit_lines(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int, max_lines: int = 1
) -> list[str]:
    """Wrap text, and fail loudly instead of truncating it when it overflows its box."""
    lines = _wrap_text(draw, text, font, max_w)
    if len(lines) > max_lines or any(draw.textlength(line, font=font) > max_w for line in lines):
        raise ValueError(f"Text overflows its box ({max_w}px x {max_lines} line(s)): {text!r}")
    return lines


@dataclass
class Scene:
    slug: str
    chapter: str
    title: str
    narration: str
    subtitle: str
    kind: str  # "title" | "ui" | "outro"
    image_name: str | None = None
    callouts: tuple[tuple[str, str, str], ...] = ()  # (tag, body, accent_hex)
    focal: tuple[float, float] = (0.5, 0.45)  # normalized (fx, fy) for Ken Burns focus
    zoom: float = 1.055  # final Ken Burns zoom factor
    transition: str = "fade"


SCENES: list[Scene] = [
    Scene(
        slug="01_intro",
        chapter="INTRODUCTION",
        title="NarrativeLens — Compagnon de lecture IA local",
        narration=(
            "Voici NarrativeLens, un compagnon de lecture dont l’intelligence artificielle tourne sur cet ordinateur. "
            "Il répond à vos questions sur un roman en citant le texte mot pour mot, sans dévoiler la suite. "
            "Un mode librairie est proposé en option."
        ),
        subtitle="IA locale · Réponses sourcées mot pour mot · Sans spoiler · Mode Librairie facultatif",
        kind="title",
        transition="fade",
    ),
    Scene(
        slug="02_mes_livres",
        chapter="01 · MES LIVRES",
        title="Une interface pensée d’abord pour le lecteur",
        narration=(
            "L’interface a été entièrement revue autour du lecteur. Trois entrées suffisent : Mes livres, Trouver un livre, et Réglages. "
            "Onze classiques sont déjà prêts, soit plus de sept mille six cents passages et trente-cinq visuels."
        ),
        subtitle="3 entrées : Mes livres · Trouver un livre · Réglages — 11 classiques, 7 604 passages, 35 visuels",
        kind="ui",
        image_name="01_mes_livres.png",
        callouts=(
            ("TROIS ENTRÉES, PAS PLUS", "Mes livres, Trouver un livre, Réglages. Les écrans techniques sont rangés dans Réglages.", CARMINE),
            ("11 CLASSIQUES PRÉINDEXÉS", "7 604 passages et 35 visuels, en français et en anglais : Dumas, Kafka, Dostoïevski, Voltaire, Verne…", PRUSSIAN),
            ("VOTRE PROGRESSION", "Chaque livre retient le chapitre où vous en êtes. C’est ce repère qui règle l’anti-spoiler.", OLIVE),
        ),
        focal=(0.50, 0.35),
        transition="fade",
    ),
    Scene(
        slug="03_questions_monte_cristo",
        chapter="02 · QUESTIONS SOURCÉES",
        title="Chaque réponse montre les extraits qui la prouvent",
        narration=(
            "Demandons qui est Edmond Dantès au début du Comte de Monte-Cristo. "
            "La réponse renvoie à deux extraits du chapitre un. On ouvre l’extrait, et la phrase citée est surlignée. "
            "C’est le programme, et non le modèle, qui vérifie que chaque citation existe mot pour mot."
        ),
        subtitle="« Qui est Edmond Dantès au début du livre ? » → 2 extraits du chapitre 1, citation surlignée dans le texte",
        kind="ui",
        image_name="02_monte_cristo_questions.png",
        callouts=(
            ("CITATIONS NUMÉROTÉES", "Les repères 1 et 2 ouvrent les extraits du chapitre 1 sur lesquels la réponse s’appuie.", PRUSSIAN),
            ("CONTRÔLE MOT POUR MOT", "Le code compare chaque citation au texte du livre. Une citation introuvable est retirée.", CARMINE),
            ("PASSAGE SURLIGNÉ", "La phrase citée apparaît en jaune dans son contexte : le lecteur peut juger par lui-même.", OLIVE),
        ),
        focal=(0.50, 0.60),
        zoom=1.14,
        transition="smoothleft",
    ),
    Scene(
        slug="04_antisp",
        chapter="03 · PROTECTION ANTI-SPOILER",
        title="La fin du livre reste cachée tant qu’elle n’est pas lue",
        narration=(
            "Le lecteur en est au chapitre un, et demande ce que devient Dantès à la fin. L’application refuse poliment et explique pourquoi. "
            "Les chapitres suivants sont écartés avant la recherche, et un classifieur d’intention reconnaît les questions sur le dénouement."
        ),
        subtitle="« Que devient Edmond Dantès à la fin du livre ? » → Suite du livre cachée · 11/11 scénarios anti-spoiler réussis",
        kind="ui",
        image_name="03_monte_cristo_antisp.png",
        callouts=(
            ("REFUS CLAIR ET POLI", "« Vous en êtes au chapitre 1 : cette question porte sur la suite du livre, je ne la dévoile donc pas. »", PRUSSIAN),
            ("BARRIÈRE MÉCANIQUE", "Les passages situés après votre chapitre sont exclus avant la recherche : le modèle ne les reçoit pas.", CARMINE),
            ("CLASSIFIEUR EN RENFORT", "Il repère les questions sur la fin. Au banc d’essai : 11 scénarios anti-spoiler sur 11, aucune fuite.", OLIVE),
        ),
        focal=(0.50, 0.60),
        zoom=1.14,
        transition="fade",
    ),
    Scene(
        slug="05_lire_chateau_if",
        chapter="04 · LIRE ET RECHERCHER",
        title="Une recherche hybride qui comprend le français",
        narration=(
            "Dans l’onglet Lire, on cherche château d’If, et le passage du chapitre huit apparaît. "
            "Le moteur gère désormais l’apostrophe, et combine la recherche par mots et la recherche par sens."
        ),
        subtitle="« château d’If » retrouvé au chapitre 8 · Élision française + BM25 + embeddings locaux",
        kind="ui",
        image_name="04_lire_chateau_if.png",
        callouts=(
            ("ÉLISION FRANÇAISE", "« d’If » est lu comme le nom « If ». La requête donnait 0 passage avant correction, 6 ensuite.", CARMINE),
            ("MOTS + SENS", "BM25 pour les termes exacts, embeddings locaux qwen3-embedding:0.6b pour les idées proches.", PRUSSIAN),
            ("UN ROMAN ENTIER", "Le Comte de Monte-Cristo : 117 chapitres et 2 821 passages, importés depuis Wikisource.", OLIVE),
        ),
        focal=(0.50, 0.50),
        transition="smoothleft",
    ),
    Scene(
        slug="06_personnages",
        chapter="05 · GRAPHE DES PERSONNAGES",
        title="Chaque relation s’ouvre sur l’extrait qui la montre",
        narration=(
            "L’onglet Personnages dessine le graphe de La Métamorphose : onze personnages et treize relations. "
            "Un clic sur un lien affiche l’extrait source exact. Ici, la femme de ménage menace Gregor avec une chaise."
        ),
        subtitle="Metamorphosis : 11 personnages · 1 groupe · 13 relations — un clic sur un lien ouvre l’extrait source",
        kind="ui",
        image_name="05_personnages_graphe.png",
        callouts=(
            ("LA PREUVE AU CLIC", "Relation « menace » : le panneau de droite affiche l’extrait exact, tiré du chapitre 3.", CARMINE),
            ("LES NOMS DU ROMAN", "Anna, par exemple, est la bonne des Samsa dans le texte de Kafka.", PRUSSIAN),
            ("STOCKAGE LOCAL", "Le graphe est gardé dans un fichier local. Neo4j est facultatif, et n’est pas connecté ici.", OLIVE),
        ),
        focal=(0.50, 0.45),
        transition="fade",
    ),
    Scene(
        slug="07_catalogue",
        chapter="06 · TROUVER UN LIVRE",
        title="Un catalogue limité au domaine public",
        narration=(
            "Pour ajouter un livre, on interroge Wikisource et Project Gutenberg, ici avec Zola. "
            "Un bouton télécharge le texte et le prépare pour la lecture. "
            "La source Anna’s Archive a été entièrement retirée : seul reste le domaine public."
        ),
        subtitle="Wikisource + Project Gutenberg · Recherche « Zola » · Source Anna’s Archive entièrement retirée",
        kind="ui",
        image_name="07_livres_gratuits.png",
        callouts=(
            ("DEUX SOURCES LIBRES", "Wikisource pour les textes en français, Project Gutenberg surtout pour l’anglais.", OLIVE),
            ("AJOUTER ET OUVRIR", "Le livre est téléchargé, découpé en passages, puis ouvert. Un fichier personnel s’importe aussi.", PRUSSIAN),
            ("SOURCE RETIRÉE", "Anna’s Archive a été supprimée du code. Seuls restent les catalogues du domaine public.", CARMINE),
        ),
        focal=(0.50, 0.45),
        transition="smoothleft",
    ),
    Scene(
        slug="08_modeles_entraines",
        chapter="07 · MODÈLES LOCAUX RÉENTRAÎNÉS",
        title="Deux modèles réentraînés : l’un actif, l’autre en réserve",
        narration=(
            "Voici l’état technique. Ollama fait tourner sur place le modèle de réponse et celui de recherche. "
            "Neo4j, facultatif, n’est pas connecté : un fichier local suffit. "
            "Deux petits modèles ont été réentraînés. Le classifieur d’intention est actif : son score F1 passe de zéro virgule vingt-six, "
            "avec les règles d’origine, à zéro virgule quatre-vingt-deux. "
            "Le reranker est installé, mais inactif par défaut, car le modèle de langue fait déjà ce classement. "
            "Il place le bon passage en tête dans quatre-vingt-trois pour cent des cas, contre soixante-sept auparavant. "
            "Ces données d’entraînement sont synthétiques ou assistées par IA, sans annotation humaine."
        ),
        subtitle=(
            "Classifieur d’intention : ACTIF · Reranker cross-encoder : INSTALLÉ, inactif par défaut · "
            "Données synthétiques ou assistées par IA, non annotées par des humains"
        ),
        kind="ui",
        image_name="08_reglages_technique.png",
        callouts=(
            ("CLASSIFIEUR D’INTENTION : ACTIF", "Jeu de 1 301 exemples. Macro-F1 : 0,260 (règles d’origine), 0,551 (règles de secours), puis 0,823. 8,55 ms par question, 0 fausse alerte sur 44 questions légitimes.", OLIVE),
            ("RERANKER : INSTALLÉ, INACTIF PAR DÉFAUT", "Jeu de 647 exemples. Hit@1 : 66,7 % → 83,3 %. En réserve tant que le LLM reclasse les passages ; activable avec RAG_LLM_RERANK=false.", INK),
            ("DONNÉES SANS ANNOTATION HUMAINE", "Exemples synthétiques ou assistés par IA. Tests isolés : un livre jamais vu pour le reranker, des familles de questions séparées pour le classifieur.", CARMINE),
        ),
        focal=(0.36, 0.74),
        zoom=1.32,
        transition="fade",
    ),
    Scene(
        slug="09_qualite",
        chapter="08 · BANC D’ESSAI",
        title="76 scénarios rejouables, réussites et échecs affichés",
        narration=(
            "Le banc d’essai compte soixante-seize scénarios. Soixante réussissent, en onze secondes de temps médian et sans erreur d’exécution. "
            "L’anti-spoiler, le hors corpus et l’injection de consignes sont réussis à cent pour cent. "
            "Les points faibles restent visibles : les faits très précis et les personnages."
        ),
        subtitle="60/76 réussis · Médiane 11,1 s · Anti-spoiler 11/11 · Hors corpus 8/8 · Injection de consignes 8/8 · 0 erreur",
        kind="ui",
        image_name="09_reglages_qualite.png",
        callouts=(
            ("GARDE-FOUS : 27 SUR 27", "Anti-spoiler 11/11, hors corpus 8/8, injection de consignes 8/8. Aucune erreur d’exécution.", OLIVE),
            ("TEMPS MÉDIAN : 11,1 s", "Contre 15,8 s lors du passage avec règles (−30 %). Le classifieur refuse 5 injections en 0,0 s, sans appel au LLM.", PRUSSIAN),
            ("ÉCHECS ASSUMÉS", "Faits du texte 13/20, personnages 9/14. La configuration de référence obtient 61/76, soit un scénario de plus.", CARMINE),
        ),
        focal=(0.50, 0.42),
        zoom=1.10,
        transition="smoothleft",
    ),
    Scene(
        slug="10_librairie_comptoir",
        chapter="09 · MODE LIBRAIRIE (FACULTATIF)",
        title="Conseiller un client à partir d’une simple envie",
        narration=(
            "Le mode Librairie s’active dans les Réglages. Un client cherche une histoire de vengeance : "
            "Le Comte de Monte-Cristo arrive en tête, en moins d’un dixième de seconde. "
            "Les extraits s’arrêtent au chapitre quatre, pour ne rien gâcher."
        ),
        subtitle="« une histoire de vengeance » → n° 1 : Le Comte de Monte-Cristo · 0,08 s · Extraits jusqu’au chapitre 4",
        kind="ui",
        image_name="10_librairie_comptoir.png",
        callouts=(
            ("MODE FACULTATIF", "Désactivé, il disparaît du menu : le lecteur garde ses trois entrées.", PRUSSIAN),
            ("CONSEIL AU COMPTOIR", "4 livres conseillés sur 11, en 0,08 s sur cet écran. Durée, mots et part de dialogues sont comptés sur le texte.", OLIVE),
            ("DÉBUT DU LIVRE SEULEMENT", "Pour ce roman, les extraits montrés au client ne dépassent pas le chapitre 4.", CARMINE),
        ),
        focal=(0.50, 0.55),
        transition="fade",
    ),
    Scene(
        slug="11_librairie_carton",
        chapter="10 · CARTON « COUP DE CŒUR »",
        title="Un carton de table prêt à imprimer",
        narration=(
            "Le libraire prépare aussi son carton Coup de cœur. Pour La Métamorphose, cinq extraits sont proposés, tous tirés du chapitre un. "
            "Il choisit, signe, imprime, puis suit le livre dans son rayonnage."
        ),
        subtitle="Metamorphosis : 5 extraits, tous du chapitre 1 · Aperçu fidèle · Impression / PDF · Suivi du rayonnage",
        kind="ui",
        image_name="11_librairie_carton.png",
        callouts=(
            ("5 EXTRAITS DU CHAPITRE 1", "Le libraire choisit celui qui figurera sur le carton, sans dévoiler la suite du récit.", OLIVE),
            ("PRÊT À IMPRIMER", "Aperçu à droite, puis impression ou PDF. Typographie agrandie, 13 px au minimum.", CARMINE),
            ("SUIVI DU RAYONNAGE", "À lire, En lecture, Coup de cœur, En rayon : le statut de chaque livre est suivi.", PRUSSIAN),
        ),
        focal=(0.62, 0.42),
        transition="smoothleft",
    ),
    Scene(
        slug="12_outro",
        chapter="CONCLUSION",
        title="NarrativeLens — Local, vérifié et reproductible",
        narration=(
            "Pour conclure : quatre cent douze tests Python, trente-sept tests frontend, et soixante-quatre contrôles Playwright, sans erreur. "
            "S’y ajoutent un serveur MCP, Docker, et une sauvegarde vérifiée. "
            "Une IA locale, au service de la lecture. Merci pour votre attention."
        ),
        subtitle="IA 100 % locale · Entraînements et banc d’essai reproductibles · Prochaine étape : des exemples annotés par de vrais lecteurs",
        kind="outro",
        transition="fade",
    ),
]


def ffprobe_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


async def generate_voices(audio_dir: Path) -> dict[str, tuple[Path, float]]:
    import edge_tts

    audio_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, tuple[Path, float]] = {}
    for scene in SCENES:
        mp3_path = audio_dir / f"{scene.slug}.mp3"
        comm = edge_tts.Communicate(scene.narration, VOICE, rate=VOICE_RATE)
        await comm.save(str(mp3_path))
        dur = ffprobe_duration(mp3_path)
        results[scene.slug] = (mp3_path, dur)
    return results


def make_ambient_bed(wav_path: Path, total_seconds: float, sample_rate: int = 44100) -> None:
    """Synthesize a gentle, warm editorial harmonic pad (C major 9 / F major 7) at low volume."""
    n = int(total_seconds * sample_rate)
    t = np.linspace(0.0, total_seconds, n, endpoint=False, dtype=np.float32)

    # Slow 8-second chord cycle: Cmaj9 -> Am9 -> Fmaj7 -> G6
    chords = [
        [130.81, 196.00, 246.94, 293.66],
        [110.00, 164.81, 220.00, 246.94],
        [87.31, 174.61, 220.00, 261.63],
        [98.00, 196.00, 246.94, 329.63],
    ]
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)
    seg_sec = 8.0
    seg_len = int(seg_sec * sample_rate)
    fade_len = int(1.4 * sample_rate)

    for idx in range(int(math.ceil(total_seconds / seg_sec))):
        start = idx * seg_len
        end = min(n, start + seg_len)
        length = end - start
        if length <= 0:
            break
        lt = t[start:end]
        chord = chords[idx % len(chords)]
        env = np.ones(length, dtype=np.float32)
        f = min(fade_len, length // 2)
        if f > 0:
            ramp = np.linspace(0.0, 1.0, f, dtype=np.float32)
            env[:f] *= ramp
            env[-f:] *= ramp[::-1]
        sig_l = np.zeros(length, dtype=np.float32)
        sig_r = np.zeros(length, dtype=np.float32)
        for j, freq in enumerate(chord):
            detune = 1.0 + (j - 1.5) * 0.0012
            wave_l = np.sin(2.0 * np.pi * freq * lt) + 0.18 * np.sin(4.0 * np.pi * freq * lt)
            wave_r = np.sin(2.0 * np.pi * (freq * detune) * lt + 0.4) + 0.18 * np.sin(4.0 * np.pi * (freq * detune) * lt)
            weight = 0.28 if j == 0 else 0.18
            sig_l += weight * wave_l
            sig_r += weight * wave_r
        left[start:end] += sig_l * env
        right[start:end] += sig_r * env

    # Master fade in/out & soft volume (~ -27 dB)
    master = np.ones(n, dtype=np.float32) * 0.042
    mf = min(int(2.5 * sample_rate), n // 3)
    master[:mf] *= np.linspace(0.0, 1.0, mf, dtype=np.float32)
    master[-mf:] *= np.linspace(1.0, 0.0, mf, dtype=np.float32)
    stereo = np.stack([left * master, right * master], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def render_title_card(scene: Scene, out_path: Path, is_outro: bool = False) -> None:
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h), DESK)
    d = ImageDraw.Draw(img)

    # Subtle dot pattern on desk
    for yy in range(20, h, 28):
        for xx in range(20, w, 28):
            d.point((xx, yy), fill="#D8CEB9")

    # Offset drop shadow + ivory sheet
    d.rectangle([82, 72, w - 62, h - 52], fill=INK)
    d.rectangle([70, 60, w - 74, h - 64], fill=IVORY, outline=INK, width=4)
    d.rectangle([94, 84, w - 98, h - 88], outline=CARMINE, width=2)

    f_badge = _font("mono_bold", 22)
    f_huge = _font("serif_bold", 96 if not is_outro else 66)
    f_sub = _font("serif_italic", 36 if not is_outro else 30)
    f_body = _font("body", 28)
    f_kpi_v = _font("serif_bold", 48)
    f_kpi_l = _font("mono_bold", 19)
    f_kpi_s = _font("body", 20)
    f_foot = _font("mono", 20)

    if not is_outro:
        # Badge
        badge = "DÉMONSTRATION DE SOUTENANCE · IA MULTIMODALE"
        d.rectangle([140, 130, 184 + int(d.textlength(badge, font=f_badge)), 186], fill=INK)
        d.text((162, 146), badge, fill=IVORY, font=f_badge)

        d.text((140, 224), "NarrativeLens", fill=INK, font=f_huge)
        d.multiline_text(
            (140, 355),
            "Le compagnon de lecture IA local,\nsourcé mot pour mot et sans spoiler",
            fill=CARMINE,
            font=f_sub,
            spacing=12,
        )
        d.line([(140, 475), (w - 140, 475)], fill=INK, width=4)
        d.line([(140, 484), (w - 140, 484)], fill=CARMINE, width=2)

        d.text(
            (140, 515),
            "Questions sourcées · Anti-spoiler · Recherche hybride · Graphe des personnages · Modèles réentraînés · Mode Librairie facultatif",
            fill=GRAPHITE,
            font=f_body,
        )

        kpis = [
            ("11", "CLASSIQUES PRÉINDEXÉS", "7 604 passages · 35 visuels"),
            ("60 / 76", "BANC D’ESSAI", "Anti-spoiler : 11 / 11"),
            ("2", "MODÈLES RÉENTRAÎNÉS", "Classifieur actif · reranker en réserve"),
            ("412 + 37", "TESTS AUTOMATISÉS", "Python + frontend"),
        ]
    else:
        badge = "CONCLUSION · SYNTHÈSE DE SOUTENANCE"
        d.rectangle([140, 130, 184 + int(d.textlength(badge, font=f_badge)), 186], fill=CARMINE)
        d.text((162, 146), badge, fill=IVORY, font=f_badge)

        d.text((140, 224), "NarrativeLens", fill=INK, font=_font("serif_bold", 82))
        d.text(
            (140, 336),
            "Local, vérifié et reproductible, au service de la lecture",
            fill=CARMINE,
            font=_font("serif_italic", 38),
        )
        d.line([(140, 412), (w - 140, 412)], fill=INK, width=4)

        # Highlight ochre cartouche
        d.rectangle([146, 446, w - 134, 578], fill=INK)
        d.rectangle([140, 440, w - 140, 572], fill=OCHRE, outline=INK, width=3)
        d.multiline_text(
            (175, 466),
            "Banc d’essai : 60/76 · anti-spoiler 11/11 · hors corpus 8/8 · injection de consignes 8/8\n"
            "Classifieur d’intention : actif   ·   Reranker cross-encoder : installé, inactif par défaut",
            fill=INK,
            font=_font("body_bold", 28),
            spacing=14,
        )

        kpis = [
            ("412 + 37", "TESTS AUTOMATISÉS", "Python + frontend"),
            ("64 / 64", "CONTRÔLES PLAYWRIGHT", "0 erreur · onglets mobiles à 241,4 px"),
            ("147", "FICHIERS SAUVEGARDÉS", "Contrôle SHA-256 : 0 problème"),
            ("MCP", "SERVEUR D’OUTILS", "Déploiement Docker inclus"),
        ]

    kx = 140
    ky = 620
    kw = 385
    kh = 210
    for val, lbl, sub in kpis:
        d.rectangle([kx + 7, ky + 7, kx + kw + 7, ky + kh + 7], fill=INK)
        d.rectangle([kx, ky, kx + kw, ky + kh], fill=MANILA, outline=INK, width=3)
        for text, font in ((val, f_kpi_v), (lbl, f_kpi_l), (sub, f_kpi_s)):
            _fit_lines(d, text, font, kw - 40)
        d.text((kx + 24, ky + 22), val, fill=CARMINE, font=f_kpi_v)
        d.text((kx + 24, ky + 102), lbl, fill=INK, font=f_kpi_l)
        d.text((kx + 24, ky + 136), sub, fill=GRAPHITE, font=f_kpi_s)
        kx += kw + 30

    _fit_lines(d, scene.subtitle, f_foot, w - 280)
    d.text((140, h - 142), scene.subtitle, fill=GRAPHITE, font=f_foot)
    img.save(out_path)


def render_ui_scene_layers(
    scene: Scene,
    index: int,
    total_scenes: int,
    bg_plate_path: Path,
    hud_overlay_path: Path,
) -> tuple[int, int, int, int]:
    """Build two layers for a crisp UI scene:
    1) A high-res screenshot plate for smooth Ken Burns inside the viewport window.
    2) A transparent 1920x1080 editorial HUD overlay (header, progress bar, right callouts, lower-third subtitle).
    Returns viewport rect (vx, vy, vw, vh).
    """
    w, h = 1920, 1080
    # Viewport window on left (1260x788, exact 16:10 match to 1280x800 captures!)
    vx, vy, vw, vh = 48, 128, 1260, 788

    # 1. Prepare 2x supersampled screenshot plate for jitter-free Ken Burns
    src = Image.open(SHOTS_DIR / scene.image_name).convert("RGB")
    plate = src.resize((vw * 2, vh * 2), Image.Resampling.LANCZOS)
    plate.save(bg_plate_path)

    # 2. Build RGBA overlay: opaque desk frame everywhere EXCEPT transparent window [vx, vy, vx+vw, vy+vh]
    hud = Image.new("RGBA", (w, h), (*tuple(int(DESK[i:i+2], 16) for i in (1, 3, 5)), 255))
    d = ImageDraw.Draw(hud)

    # Subtle desk dots
    for yy in range(18, h, 26):
        for xx in range(18, w, 26):
            d.point((xx, yy), fill=(216, 206, 185, 255))

    # Top progress bar
    prog_w = int(w * ((index + 1) / total_scenes))
    d.rectangle([0, 0, w, 8], fill=MANILA)
    d.rectangle([0, 0, prog_w, 8], fill=CARMINE)

    # Top editorial header bar
    d.rectangle([0, 8, w, 104], fill=IVORY)
    d.line([(0, 104), (w, 104)], fill=INK, width=3)
    d.line([(0, 109), (w, 109)], fill=CARMINE, width=1)

    f_chap = _font("mono_bold", 20)
    f_title = _font("serif_bold", 34)
    f_brand = _font("mono_bold", 20)
    f_tag = _font("mono_bold", 19)

    d.text((48, 20), scene.chapter, fill=CARMINE, font=f_chap)
    _fit_lines(d, scene.title, f_title, w - 370 - 48 - 30)
    d.text((48, 50), scene.title, fill=INK, font=f_title)
    d.rectangle([w - 370, 28, w - 48, 80], fill=INK)
    d.text((w - 348, 43), "NARRATIVELENS · DÉMO", fill=IVORY, font=f_brand)

    # Viewport drop shadow + frame border + transparent punch-out
    d.rectangle([vx + 8, vy + 8, vx + vw + 8, vy + vh + 8], fill=INK)
    d.rectangle([vx - 3, vy - 3, vx + vw + 3, vy + vh + 3], fill=INK)
    # Punch transparent cutout for the animated UI video layer
    d.rectangle([vx, vy, vx + vw, vy + vh], fill=(0, 0, 0, 0))

    # Right-hand editorial callout column (x = 1344..1872)
    cx = 1344
    cw = 528
    cy = 128
    card_h = 242
    gap = 31
    for tag, body, accent in scene.callouts:
        d.rectangle([cx + 7, cy + 7, cx + cw + 7, cy + card_h + 7], fill=INK)
        d.rectangle([cx, cy, cx + cw, cy + card_h], fill=IVORY, outline=INK, width=3)
        d.rectangle([cx, cy, cx + cw, cy + 48], fill=accent, outline=INK, width=2)
        _fit_lines(d, tag, f_tag, cw - 36)
        d.text((cx + 18, cy + 13), tag, fill=IVORY, font=f_tag)
        f_cbody, lines, line_h = _fit_font(d, body, "body", range(28, 22, -1), cw - 38, card_h - 48 - 28)
        ly = cy + 48 + (card_h - 48 - len(lines) * line_h) // 2
        for line in lines:
            d.text((cx + 18, ly), line, fill=INK, font=f_cbody)
            ly += line_h
        cy += card_h + gap

    # Lower-third subtitle banner (y = 944..1052)
    d.rectangle([54, 950, w - 42, 1056], fill=INK)
    d.rectangle([48, 944, w - 48, 1050], fill=OCHRE, outline=INK, width=3)
    d.rectangle([48, 944, 64, 1050], fill=CARMINE)
    f_sub, sub_lines, sub_h = _fit_font(d, scene.subtitle, "body_bold", range(30, 23, -1), w - 160, 84)
    sy = 944 + (106 - len(sub_lines) * sub_h) // 2
    for line in sub_lines:
        d.text((86, sy), line, fill=INK, font=f_sub)
        sy += sub_h

    hud.save(hud_overlay_path)
    return vx, vy, vw, vh


def run_ffmpeg(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    subprocess.run(cmd, check=True)


def build_video() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    print("1/4 Generating French neural voiceover (fr-FR-HenriNeural)...")
    voices = asyncio.run(generate_voices(WORK_DIR / "audio"))

    print("2/4 Rendering editorial scene plates & individual clips...")
    clips_dir = WORK_DIR / "clips"
    plates_dir = WORK_DIR / "plates"
    clips_dir.mkdir()
    plates_dir.mkdir()

    clip_paths: list[Path] = []
    clip_durations: list[float] = []

    for idx, scene in enumerate(SCENES):
        mp3_path, voice_dur = voices[scene.slug]
        # Give clean breathing room before/after speech
        pad_start = 0.35
        pad_end = 0.75 if idx < len(SCENES) - 1 else 1.4
        # Whole number of frames, so xfade offsets and audio stay in sync
        frames = max(FPS, math.ceil((voice_dur + pad_start + pad_end) * FPS))
        dur = frames / FPS
        clip_out = clips_dir / f"{scene.slug}.mp4"

        if scene.kind in ("title", "outro"):
            card_path = plates_dir / f"{scene.slug}.png"
            render_title_card(scene, card_path, is_outro=(scene.kind == "outro"))
            run_ffmpeg([
                "-loop", "1", "-i", str(card_path),
                "-i", str(mp3_path),
                "-filter_complex",
                f"[0:v]fps={FPS},scale=1920:1080,format=yuv420p[v];"
                f"[1:a]adelay={int(pad_start * 1000)}|{int(pad_start * 1000)},apad=whole_dur={dur:.3f}[a]",
                "-map", "[v]", "-map", "[a]",
                "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                str(clip_out),
            ])
        else:
            bg_plate = plates_dir / f"{scene.slug}_plate.png"
            hud_overlay = plates_dir / f"{scene.slug}_hud.png"
            vx, vy, vw, vh = render_ui_scene_layers(scene, idx, len(SCENES), bg_plate, hud_overlay)
            fx, fy = scene.focal
            # Smooth zoom 1.00 -> scene.zoom centered around (fx, fy) on 2x supersampled plate
            zoom_step = (scene.zoom - 1.0) / max(1, frames)
            zp = (
                f"zoompan=z='min(1.0+{zoom_step:.7f}*on,{scene.zoom:.3f})':"
                f"x='max(0,min(iw-iw/zoom,(iw*{fx:.2f})-(iw/zoom/2)))':"
                f"y='max(0,min(ih-ih/zoom,(ih*{fy:.2f})-(ih/zoom/2)))':"
                f"d={frames}:s={vw}x{vh}:fps={FPS}"
            )
            run_ffmpeg([
                "-loop", "1", "-i", str(bg_plate),
                "-loop", "1", "-i", str(hud_overlay),
                "-i", str(mp3_path),
                "-filter_complex",
                f"color=c=#EAE1CE:s=1920x1080:r={FPS}:d={dur:.3f}[canvas];"
                f"[0:v]{zp}[ui];"
                f"[canvas][ui]overlay={vx}:{vy}:shortest=1[stage];"
                f"[stage][1:v]overlay=0:0:shortest=1,format=yuv420p[v];"
                f"[2:a]adelay={int(pad_start * 1000)}|{int(pad_start * 1000)},apad=whole_dur={dur:.3f}[a]",
                "-map", "[v]", "-map", "[a]",
                "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                str(clip_out),
            ])

        clip_paths.append(clip_out)
        clip_durations.append(dur)
        print(f"   ✓ {scene.slug} ({dur:.1f}s)")

    print("3/4 Stitching transitions (xfade + acrossfade) & ambient audio bed...")
    total_dur = sum(clip_durations) - XFADE * (len(clip_durations) - 1)
    bed_wav = WORK_DIR / "ambient_bed.wav"
    make_ambient_bed(bed_wav, total_dur + 1.0)

    # Build chained xfade & acrossfade filtergraph
    ff_inputs: list[str] = []
    for p in clip_paths:
        ff_inputs.extend(["-i", str(p)])
    ff_inputs.extend(["-i", str(bed_wav)])
    bed_idx = len(clip_paths)

    v_filters: list[str] = []
    a_filters: list[str] = []
    cur_v = "[0:v]"
    cur_a = "[0:a]"
    offset = clip_durations[0] - XFADE
    for i in range(1, len(clip_paths)):
        trans = SCENES[i].transition
        next_v = f"[v{i}]"
        next_a = f"[a{i}]"
        v_filters.append(
            f"{cur_v}[{i}:v]xfade=transition={trans}:duration={XFADE:.2f}:offset={offset:.3f}{next_v}"
        )
        a_filters.append(f"{cur_a}[{i}:a]acrossfade=d={XFADE:.2f}:c1=tri:c2=tri{next_a}")
        cur_v = next_v
        cur_a = next_a
        offset += clip_durations[i] - XFADE

    # Mix voiceover track + subtle ambient bed + fade in/out on video
    v_filters.append(f"{cur_v}fade=t=in:st=0:d=0.5,fade=t=out:st={max(0.5, total_dur - 0.8):.2f}:d=0.8,format=yuv420p[vout]")
    a_filters.append(
        f"{cur_a}[{bed_idx}:a]amix=inputs=2:duration=first:dropout_transition=2,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )

    filter_complex = ";".join(v_filters + a_filters)
    print("4/4 Encoding final 1080p MP4 (H.264 faststart)...")
    run_ffmpeg([
        *ff_inputs,
        "-filter_complex", filter_complex,
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        str(OUT_MP4),
    ])

    final_dur = ffprobe_duration(OUT_MP4)
    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"Done! {OUT_MP4} -> {final_dur:.1f}s, {size_mb:.2f} MB")
    return OUT_MP4


if __name__ == "__main__":
    build_video()
