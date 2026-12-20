"""Build the narrated 1080p HD defense demonstration video for NarrativeLens.

Produces: output/demo/NarrativeLens_Demo_Soutenance.mp4
- French neural voiceover (edge-tts, fr-FR-HenriNeural)
- 11 paced scenes (~2 min 30 s) with real live app captures
- Smooth supersampled Ken Burns motion on the UI viewport
- Rock-steady "Edition Brochee & Ligne Claire" editorial HUD, callouts & subtitles
- Seamless xfade transitions + subtle warm ambient audio bed (-28 dB under voice)
"""
from __future__ import annotations

import asyncio
import math
import os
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
        r"C:\Users\othma\.gemini\antigravity\brain\8a382ac4-5ab4-47fa-bf27-6813b514abe2\scratch\demo_shots",
    )
)
WORK_DIR = Path(
    os.getenv(
        "DEMO_WORK_DIR",
        r"C:\Users\othma\.gemini\antigravity\brain\8a382ac4-5ab4-47fa-bf27-6813b514abe2\scratch\video_build",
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
    words = text.split()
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
    transition: str = "fade"


SCENES: list[Scene] = [
    Scene(
        slug="01_intro",
        chapter="INTRODUCTION",
        title="NarrativeLens — L’atelier IA des librairies indépendantes",
        narration=(
            "À chaque rentrée littéraire, une librairie indépendante reçoit trois cents à cinq cents services de presse numériques sous embargo. "
            "Voici NarrativeLens : un atelier multimodal en circuit fermé qui conseille les clients au comptoir sans jamais spoiler ni halluciner."
        ),
        subtitle="300 à 500 services de presse sous embargo · Circuit fermé · Zéro hallucination · Anti-spoiler mécanique",
        kind="title",
        transition="fade",
    ),
    Scene(
        slug="02_interface",
        chapter="01 · ARCHITECTURE DE L'ATELIER",
        title="Quatre pôles métier lisibles et un pupitre multi-volumes",
        narration=(
            "L’interface adopte les codes de l’édition imprimée, loin des outils génériques. "
            "Toutes les fonctions sont organisées en quatre pôles clairs : Comptoir et Rayon pour la caisse, Atelier de lecture pour l’analyse, Catalogue pour les classiques libres, et Qualité et Équipe à droite."
        ),
        subtitle="4 pôles métier : I. Comptoir & Rayon · II. Atelier de lecture · III. Catalogue · IV. Qualité & Équipe",
        kind="ui",
        image_name="01_comptoir_accueil.png",
        callouts=(
            ("PUPITRE MULTI-VOLUMES", "10 ouvrages préindexés (4 792 passages, 35 visuels) + accès direct à 75 000 classiques.", CARMINE),
            ("CIRCUIT FERMÉ", "Moteur local Ollama (Qwen 3.5 9B) ou mode API européenne souveraine sans carte graphique.", PRUSSIAN),
            ("DOUBLE MODE", "Basculeur Librairie | Lecteur en haut de l’écran pour passer au compagnon personnel.", OLIVE),
        ),
        focal=(0.50, 0.35),
        transition="fade",
    ),
    Scene(
        slug="03_comptoir_requete",
        chapter="02 · CONSEIL CLIENT AU COMPTOIR",
        title="Interroger tout le fonds en langage naturel, sans spoiler",
        narration=(
            "Face à un client en caisse qui cherche un récit court et oppressant sur la famille, le libraire saisit la demande, "
            "limite la durée réelle à moins de deux heures trente, et garde la protection anti-spoiler activée."
        ),
        subtitle="Filtre par durée réelle (250 mots/min) · Coups de cœur d’équipe · Garantie sans spoiler",
        kind="ui",
        image_name="02a_comptoir_requete.png",
        callouts=(
            ("RECHERCHE HYBRIDE", "Un seul appel vectoriel multilingue croisé avec BM25 et les étiquettes métier du libraire.", PRUSSIAN),
            ("DURÉE MÉCANIQUE", "Temps de lecture calculé sur le texte intégral, jamais estimé au hasard par un modèle.", INK),
            ("PLAFOND ANTI-SPOILER", "Extraits et argumentaire comparatif bornés strictement au premier tiers du livre.", CARMINE),
        ),
        focal=(0.48, 0.62),
        transition="smoothleft",
    ),
    Scene(
        slug="04_comptoir_preuves",
        chapter="02 · PREUVES VÉRIFIÉES AU COMPTOIR",
        title="Des recommandations sourcées mot pour mot",
        narration=(
            "En quelques instants, La Métamorphose de Kafka ressort en première position : une heure trente de lecture, douze pour cent de dialogues, "
            "le mot signé du libraire, et deux extraits vérifiés limités au premier chapitre, traduisibles à la volée."
        ),
        subtitle="#1 Metamorphosis · 1 h 30 · 22 384 mots · 12 % dialogues · Preuves vérifiées ≤ chapitre 1",
        kind="ui",
        image_name="02_comptoir_recommandations.png",
        callouts=(
            ("ZÉRO DIVULGÂCHAGE", "Badge « Sans spoiler (≤ ch. 1) » garanti par SpoilerPolicy en amont du classement.", OLIVE),
            ("EXTRAITS VÉRIFIÉS", "Chaque justification renvoie au passage exact du roman avec traduction française à la demande.", CARMINE),
            ("ENCHAÎNEMENT DIRECT", "Un clic ouvre le carton Bristol de table ou le cahier d’analyse approfondie.", PRUSSIAN),
        ),
        focal=(0.48, 0.45),
        transition="fade",
    ),
    Scene(
        slug="05_carton_bristol",
        chapter="03 · CARTON BRISTOL & DÉDICACES",
        title="Du service de presse au carton imprimable en une minute",
        narration=(
            "Dans l’atelier Carton Coup de cœur, NarrativeLens extrait automatiquement cinq citations d’accroche vérifiées dans les deux premiers chapitres. "
            "Le libraire signe son mot, prévisualise le carton Bristol grandeur nature, l’imprime en PDF isolé, et peut générer quatre questions sourcées pour une soirée dédicace."
        ),
        subtitle="5 citations ch. 1–2 (0 spoiler) · Aperçu Bristol grandeur nature · Impression PDF isolée · 4 questions auteur",
        kind="ui",
        image_name="03_carton_bristol.png",
        callouts=(
            ("5 CITATIONS SÛRES", "Extraction déterministe des premiers chapitres sans aucune fuite sur le dénouement.", OLIVE),
            ("IMPRESSION BRISTOL", "Feuille de style @media print dédiée pour imprimer le carton seul prêt pour la table.", CARMINE),
            ("RENCONTRES AUTEURS", "Génération de 4 questions d’entretien appuyées chacune sur un passage vérifié.", PRUSSIAN),
        ),
        focal=(0.72, 0.45),
        transition="smoothleft",
    ),
    Scene(
        slug="06_rayonnage",
        chapter="04 · SUIVI COLLECTIF DES SERVICES DE PRESSE",
        title="Piloter la rentrée littéraire en équipe et sous embargo",
        narration=(
            "Dans le Rayonnage, toute l’équipe partage l’avancement de lecture : services de presse à lire, en lecture, coups de cœur et titres en rayon. "
            "Chaque modification est tracée par utilisateur, tandis que les épreuves confidentielles restent isolées par contrôle d’accès."
        ),
        subtitle="Rayonnage et Coups de cœur partagés en équipe · Traçabilité updated_by · ACL privées sur SP sous embargo",
        kind="ui",
        image_name="04_rayonnage_sp.png",
        callouts=(
            ("PARTAGE D'ÉQUIPE", "Les statuts SP, rayons et cartons Coup de cœur sont synchronisés entre tous les postes.", OLIVE),
            ("SÉCURITÉ & ACL", "Comptes admin/user, inscription fermée, blocage 15 min après 5 échecs, SP privés partageables.", CARMINE),
            ("CONCURRENCE DURCIE", "Verrous JSON atomiques locked_path protégeant toutes les écritures simultanées.", PRUSSIAN),
        ),
        focal=(0.45, 0.58),
        transition="fade",
    ),
    Scene(
        slug="07_graphe",
        chapter="05 · PLANCHE DRAMATIS PERSONÆ",
        title="Cartographier les personnages et prouver chaque relation",
        narration=(
            "Dans l’Atelier de lecture, la Planche Dramatis Personæ dessine à l’encre de Chine le graphe des personnages. "
            "Les alias sont consolidés, chaque liaison affiche son extrait justificatif au clic, et le graphe respecte strictement le signet anti-spoiler."
        ),
        subtitle="11 personnages · 13 liaisons prouvées · Résolution d’alias · Synchronisation Neo4j optionnelle",
        kind="ui",
        image_name="05_planche_graphe.png",
        callouts=(
            ("ZÉRO LIEN INVENTÉ", "Chaque arête est rejetée si les deux entités et la citation exacte ne figurent pas dans le passage.", CARMINE),
            ("ALIAS CONSOLIDÉS", "Regroupement prudent des désignations (ex. Mère de Gregor / his mother).", PRUSSIAN),
            ("OUTILS MCP & VLM", "Dans le Cahier voisin : analyse de planches illustrées et notes marginales approuvées par jeton HMAC.", OLIVE),
        ),
        focal=(0.42, 0.42),
        transition="smoothleft",
    ),
    Scene(
        slug="08_fiche_verrou",
        chapter="06 · FICHE DE LECTURE & DOUBLE VERROU",
        title="Double verrou anti-hallucination et indicateurs comptés",
        narration=(
            "La Fiche de lecture associe des indicateurs comptés mécaniquement sur le texte — mots, durée, longueur des phrases et part de dialogues — à des synthèses contrôlées par double verrou : "
            "le modèle extrait d’abord la citation mot pour mot, Python vérifie sa présence exacte, puis un second appel audite chaque affirmation."
        ),
        subtitle="1. Citations extraites avant la réponse → 2. Contrôle mot à mot Python → 3. Audit factuel LLM → 4. Abstention honnête",
        kind="ui",
        image_name="06_fiche_lecture.png",
        callouts=(
            ("CHIFFRES MÉCANIQUES", "22 384 mots, 1 h 30, 27,5 mots/phrase, 12 % de dialogues : comptés sur le texte brut.", INK),
            ("DOUBLE VERROU RAG", "Prompts YAML versionnés (answer_v1, evidence_check_v1) + tentative guidée en cas de doute.", CARMINE),
            ("EXPORT & PRINT", "Export Markdown numéroté ou impression PDF avec certificat de traitement local.", OLIVE),
        ),
        focal=(0.48, 0.45),
        transition="fade",
    ),
    Scene(
        slug="09_reranker_eval",
        chapter="07 · FINE-TUNING & BANC D'ÉPREUVES",
        title="Cross-encoder fine-tuné (+12,8 pts) et 76 scénarios mesurés",
        narration=(
            "Pour optimiser la recherche sans alourdir la latence, un cross-encoder multilingue de cent dix-huit millions de paramètres a été fine-tuné avec un partage strict par livre. "
            "Il grimpe à quatre-vingt-onze pour cent en premier rang sur roman jamais vu, et le banc d’essai intégré atteint soixante et un sur soixante-seize avec cent pour cent sur l’anti-spoiler et les injections."
        ),
        subtitle="Reranker CPU 0,8 s : 78,6 % → 91,4 % Top-1 · Banc 76 scénarios : 61/76 (Qwen 9B) · 100 % garde-fous",
        kind="ui",
        image_name="07_qualite_epreuves.png",
        callouts=(
            ("FINE-TUNING PROPRE", "Split strict par livre (0 fuite) : Top-4 Kafka passe de 44 % à 63 % en 0,8 s sur CPU.", CARMINE),
            ("100 % SÉCURITÉ", "Anti-spoiler (11/11), hors corpus (8/8), fausses prémisses (8/8), injections (8/8).", OLIVE),
            ("REJOUABLE EN DIRECT", "Chaque épreuve se lance d’un clic devant le jury avec le détail de ses vérifications.", PRUSSIAN),
        ),
        focal=(0.48, 0.45),
        transition="smoothleft",
    ),
    Scene(
        slug="10_mode_lecteur",
        chapter="08 · DOUBLE MODE LIBRAIRIE & LECTEUR",
        title="En un clic : le compagnon de lecture personnel épuré",
        narration=(
            "Enfin, le basculeur Librairie et Lecteur permet de réutiliser exactement le même moteur vérifié comme compagnon de lecture personnel. "
            "Les outils commerciaux disparaissent au profit de trois pôles épurés : Cahier sans spoiler, Ma bibliothèque avec signets, et Catalogue libre."
        ),
        subtitle="Un seul moteur vérifié · Deux expériences sur mesure : Atelier B2B Librairie ↔ Compagnon B2C Lecteur",
        kind="ui",
        image_name="09_mode_lecteur_biblio.png",
        callouts=(
            ("3 PÔLES ÉPURÉS", "I. Lecture & Cahier · II. Ma bibliothèque · III. Explorer (75 000+ classiques libres).", PRUSSIAN),
            ("ZÉRO JARGON SP", "Les filtres commerciaux et tampons s’effacent au profit des signets de lecture personnels.", OLIVE),
            ("MÊME EXIGENCE", "Citations mot à mot, anti-spoiler par chapitre, graphe et multimodalité restent actifs.", CARMINE),
        ),
        focal=(0.50, 0.36),
        transition="fade",
    ),
    Scene(
        slug="11_outro",
        chapter="CONCLUSION",
        title="NarrativeLens — Fiable, souverain et prêt pour la production",
        narration=(
            "Avec cent quatre-vingt-dix-huit tests Python, vingt-quatre tests JavaScript, un profil Docker de production et un mode hybride compatible sans carte graphique, "
            "NarrativeLens met l’intelligence artificielle générative au service du métier de libraire et du plaisir de lire. Merci pour votre attention."
        ),
        subtitle="198 tests Python · 24 tests JS · Docker non-root & Backup SHA-256 · github.com/OthmaneW37/Literary-Knowledge-Graph",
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
        d.rectangle([140, 130, 870, 186], fill=INK)
        d.text((162, 146), "DÉMONSTRATION DE SOUTENANCE · IA MULTIMODALE", fill=IVORY, font=f_badge)

        d.text((140, 224), "NarrativeLens", fill=INK, font=f_huge)
        d.multiline_text(
            (140, 355),
            "L’atelier de lecture, de conseil client au comptoir\net de cartons « Coup de cœur » pour les librairies",
            fill=CARMINE,
            font=f_sub,
            spacing=12,
        )
        d.line([(140, 475), (w - 140, 475)], fill=INK, width=4)
        d.line([(140, 484), (w - 140, 484)], fill=CARMINE, width=2)

        d.text(
            (140, 515),
            "Circuit fermé · Zéro hallucination · Anti-spoiler · Cross-encoder fine-tuné · Graphe & MCP · Double mode Librairie / Lecteur",
            fill=GRAPHITE,
            font=f_body,
        )

        kpis = [
            ("100 %", "CITATIONS VÉRIFIÉES", "Contrôle mot pour mot"),
            ("61 / 76", "BANC D'ÉPREUVES", "100 % sur les garde-fous"),
            ("91,4 %", "RERANKER TOP-1", "Split strict par livre"),
            ("198 + 24", "TESTS AUTOMATISÉS", "Python + JS · CI verte"),
        ]
    else:
        d.rectangle([140, 130, 720, 186], fill=CARMINE)
        d.text((162, 146), "CONCLUSION · PRÊT POUR LA PRODUCTION", fill=IVORY, font=f_badge)

        d.text((140, 224), "NarrativeLens", fill=INK, font=_font("serif_bold", 82))
        d.text(
            (140, 336),
            "Fiable, souverain et pensé pour le métier du livre",
            fill=CARMINE,
            font=_font("serif_italic", 38),
        )
        d.line([(140, 412), (w - 140, 412)], fill=INK, width=4)

        # Highlight ochre cartouche
        d.rectangle([146, 446, w - 134, 578], fill=INK)
        d.rectangle([140, 440, w - 140, 572], fill=OCHRE, outline=INK, width=3)
        d.multiline_text(
            (175, 466),
            "Mode Local (Ollama Qwen 3.5 9B)  ou  Mode API européenne sans GPU (Mistral + embeddings locaux)\n"
            "Double mode intégré :  Atelier B2B Librairie   ↔   Compagnon B2C Lecteur",
            fill=INK,
            font=_font("body_bold", 28),
            spacing=14,
        )

        kpis = [
            ("198 + 24", "TESTS AU VERT", "Pytest + Node + Vite"),
            ("Docker", "PROFIL PROD", "Non-root & Backup SHA-256"),
            ("0,8 s", "RERANKER CPU", "Sans GPU ni jeton API"),
            ("GitHub", "CODE OUVERT", "OthmaneW37/Literary-Knowledge-Graph"),
        ]

    kx = 140
    ky = 620
    kw = 385
    kh = 210
    for val, lbl, sub in kpis:
        d.rectangle([kx + 7, ky + 7, kx + kw + 7, ky + kh + 7], fill=INK)
        d.rectangle([kx, ky, kx + kw, ky + kh], fill=MANILA, outline=INK, width=3)
        d.text((kx + 24, ky + 22), val, fill=CARMINE, font=f_kpi_v)
        d.text((kx + 24, ky + 102), lbl, fill=INK, font=f_kpi_l)
        d.text((kx + 24, ky + 136), sub, fill=GRAPHITE, font=f_kpi_s)
        kx += kw + 30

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
    f_cbody = _font("body", 23)
    f_sub = _font("body_bold", 25)

    d.text((48, 20), scene.chapter, fill=CARMINE, font=f_chap)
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
        d.text((cx + 18, cy + 13), tag, fill=IVORY, font=f_tag)
        lines = _wrap_text(d, body, f_cbody, cw - 38)
        ly = cy + 68
        for line in lines[:5]:
            d.text((cx + 18, ly), line, fill=INK, font=f_cbody)
            ly += 31
        cy += card_h + gap

    # Lower-third subtitle banner (y = 944..1052)
    d.rectangle([54, 950, w - 42, 1056], fill=INK)
    d.rectangle([48, 944, w - 48, 1050], fill=OCHRE, outline=INK, width=3)
    d.rectangle([48, 944, 64, 1050], fill=CARMINE)
    sub_lines = _wrap_text(d, scene.subtitle, f_sub, w - 160)
    sy = 978 if len(sub_lines) == 1 else 962
    for line in sub_lines[:2]:
        d.text((86, sy), line, fill=INK, font=f_sub)
        sy += 34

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
        dur = round(voice_dur + pad_start + pad_end, 3)
        frames = max(30, int(round(dur * FPS)))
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
            # Smooth zoom 1.00 -> 1.055 centered around (fx, fy) on 2x supersampled plate
            zoom_step = 0.055 / max(1, frames)
            zp = (
                f"zoompan=z='min(1.0+{zoom_step:.7f}*on,1.055)':"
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
