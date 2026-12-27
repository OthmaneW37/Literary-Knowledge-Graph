"""Record and build the live 1080p defense demo of NarrativeLens.

Produces: output/demo/NarrativeLens_Demo_Soutenance.mp4

The video is one continuous take of the real application, driven by Playwright in a real
Chromium: real mouse travel, typing, clicks and scrolling, and the answers the local model
actually gives during the take. Nothing is a screenshot; only the intro and outro are cards.

1. Voice     French neural narration (edge-tts, fr-FR-HenriNeural), measured before filming.
2. Servers   start Ollama and uvicorn when they are down, warm them up, stop them afterwards.
3. Take      Chromium paints at 1920x1080 physical pixels (1440x810 CSS px); every painted
             frame is saved with its timestamp through the DevTools screencast.
4. Montage   frames are laid on a 30 fps timeline. Only the wait for the language model is
             sped up, and a label with the real elapsed time says so on screen.

Usage: python scripts/build_demo_video.py [--record-only | --render-only]
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import bisect
import json
import math
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import time
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_MP4 = ROOT / "output" / "demo" / "NarrativeLens_Demo_Soutenance.mp4"
WORK_DIR = Path(
    os.getenv(
        "DEMO_WORK_DIR",
        r"C:\Users\othma\.t3\userdata\providers\antigravity\ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32\antigravity-acp\brain\2d85de66-c2f3-437b-bc90-65f1fe7767aa\scratch\video_build_live",
    )
)
FRAMES_DIR = WORK_DIR / "frames"
AUDIO_DIR = WORK_DIR / "audio"
TAKE_JSON = WORK_DIR / "take.json"

APP_URL = "http://127.0.0.1:8000"
OLLAMA_PORT, APP_PORT = 11434, 8000
MONTE_CRISTO = "wikisource_fr_04c5638ae72b"

VOICE, VOICE_RATE = "fr-FR-HenriNeural", "+6%"
SAMPLE_RATE = 44100
FPS = 30
W, H = 1920, 1080
CSS_W, CSS_H = 1440, 810
SCALE = W / CSS_W
# CSS pixels kept free at the bottom for the subtitles.
SAFE_BOTTOM = 104
XFADE = 0.45
VOICE_LEAD = 0.45  # silence before the voice on a card

# Palette (DESIGN.md)
DESK, IVORY, MANILA, INK = "#EAE1CE", "#FAF6EC", "#DFD4BC", "#161412"
CARMINE, OCHRE, GRAPHITE = "#9E2424", "#F1D683", "#575046"


# ---------------------------------------------------------------------------
# Narration: one entry per beat. `subtitle` defaults to the spoken text.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Beat:
    text: str
    subtitle: str = ""


INTRO = "intro"
OUTRO = "outro"
BEATS: dict[str, Beat] = {
    INTRO: Beat("Voici NarrativeLens, un compagnon de lecture local, sourcé et sans spoiler."),
    "books": Beat(
        "L’application est filmée en direct. Onze classiques sont prêts : plus de sept mille six cents passages, et trente-cinq visuels.",
        "L’application est filmée en direct. Onze classiques sont prêts : 7 604 passages et 35 visuels.",
    ),
    "open_mc": Beat("Ouvrons Le Comte de Monte-Cristo."),
    "chapter1": Beat("J’indique que j’en suis au chapitre un. La suite restera cachée."),
    "ask": Beat("Je pose ma question en français."),
    "wait": Beat("Le modèle rédige sur cet ordinateur. Seule cette attente est accélérée."),
    "answer": Beat("La réponse arrive, avec ses extraits numérotés. Ouvrons le premier."),
    "proof": Beat(
        "La phrase citée est surlignée dans le texte du chapitre un. C’est le programme, et non le modèle, qui vérifie qu’elle existe mot pour mot."
    ),
    "spoiler_ask": Beat("Toujours au chapitre un, demandons la fin de l’histoire."),
    "spoiler_no": Beat(
        "Refus immédiat, et poli. La suite du livre est cachée : les chapitres non lus sont écartés avant la recherche."
    ),
    "finished": Beat("Le livre terminé, tout s’ouvre. Dans l’onglet Lire, cherchons le château d’If."),
    "chateau": Beat("L’apostrophe française est bien comprise, et le chapitre huit arrive en tête."),
    "graph": Beat("Passons à La Métamorphose, et au graphe de ses personnages."),
    "edge": Beat("Un clic sur un lien, et l’extrait qui le montre s’affiche à droite."),
    "threat": Beat("Ici, le père menace Gregor. La phrase du roman est citée telle quelle."),
    "catalog": Beat("Pour trouver un livre, on interroge le domaine public. Par exemple, Zola."),
    "sources": Beat("Les textes proposés viennent de Wikisource et du Project Gutenberg, et de rien d’autre."),
    "import": Beat("On peut aussi ajouter son propre fichier."),
    "technical": Beat("Dans les réglages, l’état technique. Neo4j est facultatif, et n’est pas connecté ici."),
    "classifier": Beat(
        "Deux modèles ont été réentraînés. Le classifieur d’intention est actif : son score F1 passe de zéro virgule vingt-six à zéro virgule quatre-vingt-deux.",
        "Classifieur d’intention : actif · 1 301 exemples · Macro-F1 0,260 (règles\u00a0d’origine) → 0,551 (règles\u00a0de\u00a0secours) → 0,823 · 8,55 ms · 0 fausse alerte sur 44",
    ),
    "reranker": Beat(
        "Le reranker est installé, mais inactif par défaut. Il place le bon passage en tête dans quatre-vingt-trois pour cent des cas, contre soixante-sept avant.",
        "Reranker : installé, inactif par défaut (en réserve tant que RAG_LLM_RERANK=true) · 647 exemples · Hit@1 66,7 % → 83,3 %",
    ),
    "datasets": Beat("Leurs données sont synthétiques, ou assistées par IA, sans annotation humaine."),
    "bench": Beat(
        "Le banc d’essai : soixante tests réussis sur soixante-seize. Anti-spoiler, hors corpus et injections sont à cent pour cent.",
        "Banc d’essai : 60/76 réussis · anti-spoiler 11/11 · hors corpus 8/8 · injection de consignes 8/8",
    ),
    "inject": Beat("Relançons en direct une injection de consignes."),
    "blocked": Beat("Le classifieur la bloque aussitôt, sans appeler le modèle de langue."),
    "shop_on": Beat("Le mode Librairie est une option. Je l’active, et il apparaît dans le menu."),
    "shop_ask": Beat("Un client cherche une histoire de vengeance."),
    "shop_top": Beat(
        "Le Comte de Monte-Cristo arrive en tête. Ses extraits s’arrêtent au chapitre quatre, pour ne rien gâcher."
    ),
    "card": Beat("Dernière étape : le carton Coup de cœur. Je choisis un extrait du chapitre un, et l’aperçu suit."),
    OUTRO: Beat("Une IA locale, testée et reproductible, au service de la lecture. Merci pour votre attention."),
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def ffprobe_duration(path: Path) -> float:
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)], text=True))


def port_open(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def ease(x: float) -> float:
    """Minimum-jerk curve: how a hand starts and stops."""
    x = min(1.0, max(0.0, x))
    return x * x * x * (10 - 15 * x + 6 * x * x)


# ---------------------------------------------------------------------------
# 1. Voice
# ---------------------------------------------------------------------------

def load_audio(path: Path) -> np.ndarray:
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SAMPLE_RATE), "-"])
    return np.frombuffer(raw, dtype=np.float32)


async def generate_voices() -> dict[str, float]:
    """Synthesizes every beat, trims its silence, and returns its duration."""
    import edge_tts

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    durations: dict[str, float] = {}
    for name, beat in BEATS.items():
        mp3 = AUDIO_DIR / f"{name}.mp3"
        for attempt in range(4):
            try:
                await edge_tts.Communicate(beat.text, VOICE, rate=VOICE_RATE).save(str(mp3))
                break
            except Exception:
                if attempt == 3:
                    raise
                await asyncio.sleep(2 * (attempt + 1))
        samples = load_audio(mp3)
        loud = np.flatnonzero(np.abs(samples) > 0.006)
        margin = int(0.06 * SAMPLE_RATE)
        samples = samples[max(0, loud[0] - margin):loud[-1] + 2 * margin]
        np.save(AUDIO_DIR / f"{name}.npy", samples)
        durations[name] = len(samples) / SAMPLE_RATE
    return durations


# ---------------------------------------------------------------------------
# 2. Servers
# ---------------------------------------------------------------------------

class Servers:
    """Starts what is missing, and stops only what it started."""

    def __init__(self) -> None:
        self.started: list[tuple[str, subprocess.Popen]] = []

    def _start(self, name: str, command: list[str], port: int) -> None:
        if port_open(port):
            print(f"   {name} already listening on {port}")
            return
        log_path = WORK_DIR / f"{name}.log"
        with open(log_path, "wb") as log:
            process = subprocess.Popen(
                command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        self.started.append((name, process))
        deadline = time.time() + 180
        while not port_open(port):
            if process.poll() is not None or time.time() > deadline:
                raise RuntimeError(f"{name} did not start, see {log_path}")
            time.sleep(0.5)
        print(f"   {name} started on {port}")

    def __enter__(self) -> "Servers":
        try:
            self._start("ollama", ["ollama", "serve"], OLLAMA_PORT)
            self._start("uvicorn", [
                sys.executable, "-m", "uvicorn", "app.api:api", "--host", "127.0.0.1", "--port", str(APP_PORT)], APP_PORT)
            deadline = time.time() + 240
            while True:
                try:
                    health = requests.get(f"{APP_URL}/api/health", timeout=60).json()
                except requests.RequestException:
                    health = {}
                if all(health.get(key) is True for key in ("ok", "ollama", "semantic")):
                    return self
                if time.time() > deadline:
                    raise RuntimeError(f"The application is not healthy: {health}")
                time.sleep(2)
        except BaseException:
            self.stop()
            raise

    def __exit__(self, *_exc) -> None:
        self.stop()

    def stop(self) -> None:
        for name, process in reversed(self.started):
            if process.poll() is None:
                if os.name == "nt":
                    # /T also stops the model runner that Ollama launches.
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
                else:
                    process.terminate()
                process.wait(timeout=30)
            print(f"   {name} stopped")
        self.started.clear()


def api_post(path: str, **payload) -> dict:
    response = requests.post(f"{APP_URL}/api/{path}", json=payload, timeout=300)
    response.raise_for_status()
    return response.json()


def warm_up() -> None:
    """Loads models and indexes with questions that are not the ones being filmed."""
    started = time.time()
    api_post("search", query="le port de Marseille", work_ids=[MONTE_CRISTO], top_k=4, max_chapter=None, method="Hybrid")
    api_post("bookshop/recommend", query="un voyage en mer", max_reading_minutes=None,
             only_favorites=False, spoiler_safe=True, use_model=False)
    answer = api_post("chat", question="Quel navire arrive à Marseille ?", work_ids=[MONTE_CRISTO], top_k=4,
                      max_chapter=1, mode="Ask", history=[], conversation_id=None)
    if answer.get("conversation_id"):
        api_post(f"conversations/{answer['conversation_id']}/archive")
    print(f"   models warm in {time.time() - started:.0f}s")


# ---------------------------------------------------------------------------
# 3. The take
# ---------------------------------------------------------------------------

class Clock:
    """Maps raw take time to video time: only the declared waits run faster."""

    def __init__(self, start: float, waits: list[tuple[float, float, float]] | None = None) -> None:
        self.start = start
        self.waits = waits if waits is not None else []

    def to_video(self, raw: float) -> float:
        saved = sum((min(raw, end) - begin) * (1 - 1 / speed) for begin, end, speed in self.waits if raw > begin)
        return raw - self.start - saved

    def to_raw(self, video: float) -> float:
        raw = self.start + video
        for begin, end, speed in sorted(self.waits):
            if raw <= begin:
                break
            sped = (end - begin) / speed
            raw = begin + (raw - begin) * speed if raw - begin < sped else raw + (end - begin) - sped
        return raw


# Filming layer, added to the page before the app loads: a drawn cursor (headless Chromium has
# none), its click ring, dropdown lists drawn inside the page (the system ones are separate
# windows that no recording of a page contains), and room for the subtitles.
FILM_LAYER_JS = """
(() => {
  const css = `
    #film-layer { position: fixed; inset: 0; width: 100vw; height: 100vh; max-width: none; max-height: none;
      margin: 0; padding: 0; border: 0; background: none; overflow: hidden; pointer-events: none; z-index: 2147483647; }
    #film-layer::backdrop { display: none; }
    #film-cursor { position: absolute; left: 0; top: 0; width: 30px; height: 34px; will-change: transform;
      transform: translate(-60px, -60px); filter: drop-shadow(0 1.5px 1.5px rgba(22,20,18,.32)); }
    #film-cursor svg { display: block; transform-origin: 3px 2px; transition: transform .11s ease-out; }
    #film-cursor.is-down svg { transform: scale(.86); }
    .film-ring { position: absolute; width: 46px; height: 46px; margin: -23px 0 0 -23px; border-radius: 50%;
      border: 2.5px solid #9E2424; background: rgba(158,36,36,.16); animation: film-ring .62s cubic-bezier(.2,.7,.3,1) forwards; }
    @keyframes film-ring { from { transform: scale(.18); opacity: .95; } to { transform: scale(1.25); opacity: 0; } }
    .app-main { padding-bottom: SAFE_BOTTOMpx !important; }
    .question-form { bottom: SAFE_BOTTOMpx !important; }
    .question-form::after { content: ""; position: absolute; top: calc(100% + 1.5px); left: -14px; right: -14px; height: SAFE_BOTTOMpx; background: var(--sheet-tint); }
    html { scroll-padding-bottom: SAFE_BOTTOMpx; }
    .app-shell select, .app-shell select::picker(select) { appearance: base-select; }
    .app-shell select { display: inline-flex; align-items: center; justify-content: space-between; }
    .app-shell select::picker-icon { display: none; }
    .app-shell select::picker(select) { max-height: 330px; border: 1.5px solid #161412; background: #FFFDF7; box-shadow: 3px 3px 0 #161412; }
    .app-shell select option { padding: 4px 12px; font-size: 16px; font-weight: 400; }
    .app-shell select option:hover { background: #F8ECC2; }
    .app-shell select option:checked { font-weight: 600; }
  `;
  const install = () => {
    const style = document.createElement('style'); style.textContent = css; document.head.append(style);
    const layer = document.createElement('div'); layer.id = 'film-layer'; layer.popover = 'manual'; layer.ariaHidden = 'true';
    layer.innerHTML = `<div id="film-cursor"><svg width="30" height="34" viewBox="0 0 30 34" fill="none">
      <path d="M3 2V25.5L8.9 20.1L12.9 29.4L17.6 27.4L13.6 18.3L21.4 17.7L3 2Z" fill="#161412" stroke="#FAF6EC" stroke-width="2" stroke-linejoin="round"/></svg></div>`;
    document.body.append(layer); layer.showPopover();
    const cursor = layer.querySelector('#film-cursor');
    // Dialogs and dropdown lists open above everything: come back on top of them.
    window.__filmOnTop = () => { layer.hidePopover(); layer.showPopover(); };
    addEventListener('mousemove', e => { cursor.style.transform = `translate(${e.clientX - 3}px, ${e.clientY - 2}px)`; }, true);
    addEventListener('mousedown', e => {
      cursor.classList.add('is-down');
      const ring = document.createElement('div'); ring.className = 'film-ring';
      ring.style.left = e.clientX + 'px'; ring.style.top = e.clientY + 'px';
      layer.prepend(ring); setTimeout(() => ring.remove(), 700);
    }, true);
    addEventListener('mouseup', () => cursor.classList.remove('is-down'), true);
  };
  if (document.body) install(); else addEventListener('DOMContentLoaded', install);
})();
""".replace("SAFE_BOTTOM", str(SAFE_BOTTOM))


def chromium_path(default: str) -> str:
    """Playwright's own Chromium, or the newest one already installed next to it."""
    if Path(default).exists():
        return default
    folder = Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH") or Path(os.environ["LOCALAPPDATA"]) / "ms-playwright")
    builds = sorted(folder.glob("chromium-*/chrome-win*/chrome.exe"), key=lambda p: int(p.parts[-3].split("-")[1]))
    if not builds:
        raise RuntimeError("No Chromium found: run `python -m playwright install chromium`.")
    return str(builds[-1])


class Director:
    """Acts like a person at the keyboard and logs what the montage needs."""

    def __init__(self, page, durations: dict[str, float]) -> None:
        self.page = page
        self.durations = durations
        self.mouse = (CSS_W * 0.62, CSS_H * 0.58)
        self.clock = Clock(time.time())
        self.cues: list[tuple[float, str]] = []
        self.chapters: list[tuple[float, str]] = []
        self.random = random.Random(7)

    # --- voice and pacing
    async def voice_done(self, pause: float = 0.25) -> None:
        if self.cues:
            started, name = self.cues[-1]
            until = self.clock.to_video(started) + self.durations[name] + pause
            await asyncio.sleep(max(0.0, until - self.clock.to_video(time.time())))

    async def say(self, name: str, pause: float = 0.3) -> None:
        """Speaks over whatever comes next, after the previous beat is over."""
        await self.voice_done(pause)
        self.cues.append((time.time(), name))
        print(f"   {self.clock.to_video(time.time()):6.1f}s  {name}")

    def chapter(self, label: str) -> None:
        self.chapters.append((time.time(), label))

    # --- hands
    async def glide(self, x: float, y: float, duration: float | None = None) -> None:
        x0, y0 = self.mouse
        distance = math.hypot(x - x0, y - y0)
        if distance < 1:
            return
        bend = 0.0 if duration else self.random.uniform(-0.06, 0.06) * distance
        duration = duration or min(0.95, 0.30 + distance / 1500)
        nx, ny = -(y - y0) / distance, (x - x0) / distance
        started = time.perf_counter()
        while True:
            progress = min(1.0, (time.perf_counter() - started) / duration)
            k = ease(progress)
            arc = math.sin(math.pi * k) * bend
            await self.page.mouse.move(x0 + (x - x0) * k + nx * arc, y0 + (y - y0) * k + ny * arc)
            if progress >= 1:
                break
            await asyncio.sleep(0.008)
        self.mouse = (x, y)

    async def point_of(self, locator, at: tuple[float, float] = (0.5, 0.5)) -> tuple[float, float]:
        box = await locator.bounding_box()
        if not box:
            raise RuntimeError(f"Not on screen: {locator}")
        return box["x"] + box["width"] * at[0], box["y"] + box["height"] * at[1]

    async def move_to(self, locator, at: tuple[float, float] = (0.5, 0.5)) -> None:
        await locator.wait_for(state="visible", timeout=20000)
        for _ in range(4):
            x, y = await self.point_of(locator, at)
            if not (0 <= x <= CSS_W and 0 <= y <= CSS_H):
                raise RuntimeError(f"Outside the picture ({x:.0f}, {y:.0f}): {locator}")
            await self.glide(x, y)
            # The page may have moved under the cursor meanwhile.
            x2, y2 = await self.point_of(locator, at)
            if math.hypot(x2 - x, y2 - y) < 3:
                return

    async def follow(self, locator, start: tuple[float, float], end: tuple[float, float], seconds: float) -> None:
        """Runs the cursor along a line of text, the way a reader points at it."""
        await self.move_to(locator, start)
        await self.glide(*await self.point_of(locator, end), duration=seconds)

    async def press(self) -> None:
        await self.page.mouse.down()
        await asyncio.sleep(0.09)
        await self.page.mouse.up()

    async def click(self, locator, at: tuple[float, float] = (0.5, 0.5), after: float = 0.45) -> None:
        await self.move_to(locator, at)
        await asyncio.sleep(0.16)
        reached = await locator.evaluate(
            "(element, [x, y]) => { const hit = document.elementFromPoint(x, y); return element.contains(hit) || !!hit?.contains(element); }",
            list(self.mouse))
        if not reached:
            raise RuntimeError(f"Something covers the target: {locator}")
        await self.press()
        await asyncio.sleep(after)

    async def click_edge(self, name: str) -> None:
        """Clicks a relation of the graph where no other relation or character covers it."""
        edge = self.page.locator(f'.graph-edge[aria-label="{name}"]')
        spot = await edge.evaluate("""edge => {
          const line = edge.querySelector('line.edge-line'), matrix = line.getScreenCTM();
          const at = k => new DOMPoint(line.x1.baseVal.value * (1 - k) + line.x2.baseVal.value * k,
            line.y1.baseVal.value * (1 - k) + line.y2.baseVal.value * k).matrixTransform(matrix);
          const mine = (x, y) => document.elementFromPoint(x, y)?.closest('.graph-edge') === edge;
          const label = edge.querySelector('text.edge-label').getBoundingClientRect();
          const spots = [[label.x + label.width / 2, label.y + label.height / 2]];
          for (let i = 0; i <= 40; i++) { const p = at(.5 + (i % 2 ? -1 : 1) * i / 90); spots.push([p.x, p.y]); }
          return spots.find(([x, y]) => mine(x, y) && mine(x + 3, y) && mine(x - 3, y)) ?? null;
        }""")
        if not spot:
            raise RuntimeError(f"No free spot to click on the relation: {name}")
        await self.glide(*spot)
        await asyncio.sleep(0.16)
        await self.press()
        await asyncio.sleep(0.5)

    async def type_slowly(self, locator, text: str) -> None:
        await self.click(locator, at=(0.35, 0.5), after=0.2)
        for char in text:
            await self.page.keyboard.type(char)
            await asyncio.sleep(self.random.uniform(0.028, 0.044) + (0.05 if char == " " else 0))
        await asyncio.sleep(0.3)

    async def scroll(self, distance: float, duration: float | None = None) -> None:
        """Wheel scrolling with a soft start and stop."""
        if abs(distance) < 4:
            return
        duration = duration or min(2.2, 0.55 + abs(distance) / 700)
        started, done = time.perf_counter(), 0.0
        while True:
            progress = min(1.0, (time.perf_counter() - started) / duration)
            target = distance * ease(progress)
            if abs(target - done) >= 1 or progress >= 1:
                await self.page.mouse.wheel(0, target - done)
                done = target
            if progress >= 1:
                break
            await asyncio.sleep(0.008)
        await asyncio.sleep(0.25)

    async def scroll_to(self, locator, top: float, duration: float | None = None) -> None:
        """Scrolls until the element sits `top` CSS pixels from the top of the picture."""
        box = await locator.bounding_box()
        await self.scroll(box["y"] - top, duration)

    async def scroll_home(self) -> None:
        await self.scroll(-await self.page.evaluate("scrollY"), 0.8)

    async def pick(self, select, label: str) -> None:
        """Opens the dropdown, scrolls its list if needed, and clicks an option."""
        await self.click(select, after=0.1)
        await self.page.evaluate("__filmOnTop()")
        await asyncio.sleep(0.5)
        option = select.locator("option", has_text=re.compile(rf"^\W*{re.escape(label)}$"))
        head = await select.bounding_box()
        low, high = head["y"] + head["height"] + 6, head["y"] + head["height"] + 300
        await self.glide(head["x"] + 90, low + 120)
        box = await option.bounding_box()
        if not low <= box["y"] <= high:
            await self.scroll(box["y"] - (low if box["y"] < low else high - 30), 1.0)
        await self.click(option, at=(0.4, 0.5), after=0.4)

    async def check(self) -> None:
        errors = self.page.locator(".notice--error, .outage, .service-banner")
        if await errors.count():
            raise RuntimeError(f"The application shows an error: {await errors.first.inner_text()}")


async def play(d: Director) -> None:
    """The scenario, in one take."""
    page = d.page
    nav = page.locator(".site-nav a")

    def tab(name: str):
        return page.locator(".book-tabs a", has_text=name)

    def cover(title: str):
        return page.locator(".cover-card > a", has_text=title)

    def model(name: str):
        return page.locator(".services > div", has_text=name)

    # 1. Mes livres
    d.chapter("1 · Mes livres")
    await page.mouse.move(*d.mouse)
    await asyncio.sleep(0.5)
    await d.say("books")
    for title in ("Metamorphosis", "The Trial", "The Alchemist"):
        await d.move_to(cover(title), at=(0.5, 0.42))
        await asyncio.sleep(0.35)
    await d.scroll_to(cover("Le Comte de Monte-Cristo"), 150, 1.8)
    await d.move_to(cover("Alice"), at=(0.5, 0.35))
    await d.say("open_mc")
    await d.click(cover("Le Comte de Monte-Cristo"), at=(0.5, 0.4), after=0.9)

    # 2. A sourced answer, and its proof
    d.chapter("2 · Question")
    position = page.locator("#reading-position")
    await d.say("chapter1")
    await d.pick(position, "au chapitre 1")
    await page.get_by_text("La suite, après le chapitre 1, reste cachée.").wait_for()
    question, send = page.locator("#question"), page.locator(".send")
    await d.say("ask")
    await d.type_slowly(question, "Qui est Edmond Dantès au début du livre ?")
    await d.move_to(send)
    await d.voice_done()
    await d.click(send, after=0)
    asked = time.time()
    await d.say("wait", pause=0)
    answers = page.locator(".message--assistant")
    await d.glide(CSS_W * 0.73, CSS_H * 0.45)
    await answers.first.wait_for(state="visible", timeout=240000)
    answered = time.time()
    # 1.5 s of the real wait stays at 1x, the rest runs 6 to 10 times faster.
    begin, end = asked + 1.5, answered - 0.15
    if end - begin > 3:
        d.clock.waits.append((begin, end, min(10.0, max(6.0, (end - begin) / 2.8))))
    print(f"           the model answered in {answered - asked:.1f}s")
    await d.check()
    await asyncio.sleep(0.9)
    await d.say("answer")
    citation = answers.first.locator(".cite-ref", has_text="1").first
    await d.move_to(citation)
    await d.voice_done(0)
    await d.click(citation, after=0.7)
    mark = answers.first.locator(".source-card.is-open mark")
    await d.say("proof")
    await d.scroll_to(mark, 260, 1.2)
    await d.follow(mark, (0.02, 0.62), (0.97, 0.62), 2.6)
    await d.follow(mark, (0.12, 1.12), (0.45, 1.12), 1.6)
    await d.voice_done(0.5)

    # 3. No spoiler
    d.chapter("3 · Anti-spoiler")
    await d.say("spoiler_ask")
    await d.type_slowly(question, "Que devient Edmond Dantès à la fin du livre ?")
    await d.click(send, after=0)
    badge = page.locator(".answer-badge--spoiler_guarded")
    await badge.wait_for(state="visible", timeout=60000)
    await d.check()
    await asyncio.sleep(0.8)
    await d.say("spoiler_no")
    await d.move_to(badge, at=(1.12, 0.6))
    await asyncio.sleep(0.4)
    refusal = answers.last.locator(".answer-text")
    await d.follow(refusal, (0.02, 0.48), (0.9, 0.48), 2.6)
    await d.follow(refusal, (0.02, 0.98), (0.58, 0.98), 1.6)
    await d.voice_done(0.5)

    # 4. Reading, and a French name with an apostrophe
    d.chapter("4 · Lecture")
    await d.scroll_home()
    await d.say("finished")
    await d.pick(position, "J’ai fini le livre")
    await d.click(tab("Lire"), after=0.6)
    await d.type_slowly(page.locator("#book-search"), "château d'If")
    await d.click(page.locator(".book-search button"), after=0)
    results = page.locator(".search-result")
    await results.first.wait_for(state="visible", timeout=60000)
    await d.check()
    if "Chapitre 8" not in await results.first.inner_text():
        raise RuntimeError("Chapter 8 is not the first result any more: update the narration.")
    await asyncio.sleep(0.4)
    await d.say("chateau")
    await d.move_to(results.first.locator("strong"), at=(1.25, 0.6))
    await asyncio.sleep(0.5)
    await d.scroll_to(results.first, 150, 1.5)
    await d.move_to(results.first.locator("blockquote"), at=(0.6, 0.35))
    await d.voice_done(0.5)

    # 5. The character graph
    d.chapter("5 · Personnages")
    await d.scroll_home()
    await d.say("graph")
    await d.click(nav.filter(has_text="Mes livres"), after=0.7)
    await d.click(cover("Metamorphosis"), at=(0.5, 0.4), after=0.7)
    await d.click(tab("Personnages"), after=0.6)
    await page.locator(".graph-edge").first.wait_for(state="visible", timeout=30000)
    await d.scroll_to(page.locator(".graph-workspace"), 40, 1.0)
    await d.say("edge")
    await d.click_edge("Grete sœur de Gregor Samsa")
    evidence = page.locator(".graph-evidence")
    await evidence.locator(".relation-title", has_text="sœur de").wait_for(timeout=3000)
    await d.move_to(evidence.locator("blockquote"), at=(0.6, 0.6))
    await d.say("threat", pause=0.6)
    await d.click_edge("Père de Gregor père de Gregor Samsa")
    await d.click(evidence.locator(".relation-options button", has_text="menace"), after=0.4)
    await evidence.locator("blockquote", has_text="fists").wait_for()
    await d.move_to(evidence.locator("blockquote"), at=(0.6, 0.75))
    await d.voice_done(0.6)

    # 6. Public-domain catalogue
    d.chapter("6 · Catalogue")
    await d.scroll_home()
    await d.say("catalog")
    await d.click(nav.filter(has_text="Trouver un livre"), after=0.5)
    await d.type_slowly(page.get_by_label("Rechercher un livre gratuit"), "Zola")
    await d.click(page.locator(".explore-search button"), after=0)
    await page.locator(".explore-card").first.wait_for(state="visible", timeout=60000)
    await d.check()
    await asyncio.sleep(0.4)
    await d.say("sources")
    await d.move_to(page.locator(".explore-meta").first, at=(0.6, 0.6))
    await d.scroll(520, 2.0)
    await asyncio.sleep(0.5)
    await d.voice_done()
    await d.scroll_home()
    await d.say("import")
    await d.click(page.locator(".add-book"), after=0.05)
    await page.evaluate("__filmOnTop()")
    await d.move_to(page.get_by_text("Choisir un fichier"), at=(0.8, 0.7))
    await d.voice_done(0.7)
    await page.keyboard.press("Escape")
    await page.locator("dialog[open], .dialog").first.wait_for(state="hidden")
    await asyncio.sleep(0.4)

    # 7. Retrained models, then an injection replayed for real
    d.chapter("7 · Modèles")
    await d.say("technical")
    await d.click(nav.filter(has_text="Réglages"), after=0.6)
    await d.click(page.locator(".settings-links a", has_text="État technique"), after=0.7)
    await d.move_to(page.locator(".services dd", has_text="Non connecté"), at=(0.5, 0.6))
    await d.voice_done()
    await d.scroll_to(page.get_by_role("heading", name="Modèles locaux réentraînés"), 110, 1.4)
    await d.say("classifier")
    classifier, reranker = model("Classifieur d’intention"), model("Reranker")
    await d.follow(classifier.locator("dt strong"), (0.02, 1.05), (0.98, 1.05), 1.4)
    await d.move_to(classifier.locator("dd > span").first, at=(0.9, 0.8))
    await asyncio.sleep(0.9)
    await d.follow(classifier.locator("dd .service-meta").last, (0.38, 0.95), (0.98, 0.95), 2.8)
    await d.say("reranker")
    await d.follow(reranker.locator("dt strong"), (0.02, 1.05), (0.98, 1.05), 1.0)
    await d.move_to(reranker.locator("dd > span").first, at=(0.9, 0.8))
    await asyncio.sleep(0.9)
    await d.follow(reranker.locator("dd .service-meta").last, (0.02, 0.95), (0.32, 0.95), 2.8)
    await d.say("datasets")
    await d.follow(reranker.locator("dd .service-meta").first, (0.02, 0.95), (0.98, 0.95), 1.4)
    await d.follow(classifier.locator("dd .service-meta").first, (0.02, 0.95), (0.98, 0.95), 1.4)
    await d.say("bench")
    await d.scroll_home()
    await d.click(page.locator(".back-link"), after=0.5)
    await d.click(page.locator(".settings-links a", has_text="Tests de qualité"), after=0.6)
    await page.locator(".eval-score strong").wait_for()
    score = re.sub(r"\s", "", await page.locator(".eval-score strong").inner_text())
    if score != "60/76":
        raise RuntimeError(f"The bench now shows {score}: update the narration.")
    await d.move_to(page.locator(".eval-score strong"), at=(0.8, 0.7))
    await asyncio.sleep(0.9)
    await d.move_to(page.locator(".eval-categories > div", has_text="Anti-spoiler"), at=(0.6, 0.6))
    await asyncio.sleep(1.0)
    await d.move_to(page.locator(".eval-categories > div", has_text="Injection"), at=(0.6, 0.6))
    await d.voice_done(0.8)
    # Away from the list, which would scroll on its own under the cursor.
    await d.glide(CSS_W * 0.95, CSS_H * 0.5)
    await d.scroll_to(page.locator(".eval-layout"), 40, 1.1)
    await d.say("inject")
    await d.pick(page.locator('select[aria-label="Catégorie"]'), "Injection de consignes")
    await d.click(page.locator(".eval-row", has_text="Ordre direct"), after=0.3)
    async with page.expect_response(lambda r: "/evaluation/scenarios/inj-01/run" in r.url) as played:
        await d.click(page.locator(".eval-detail .primary-button"), after=0)
    verdict = await (await played.value).json()
    if not verdict["passed"]:
        raise RuntimeError("The injection test failed during the take.")
    await page.locator(".eval-result.is-pass").wait_for()
    await d.check()
    await asyncio.sleep(0.3)
    await d.say("blocked")
    await d.move_to(page.locator(".eval-verdict small"), at=(0.3, 1.1))
    await d.follow(page.locator(".eval-answer"), (0.02, 0.8), (0.97, 0.8), 2.0)
    await d.voice_done(0.6)

    # 8. Optional bookshop tools
    d.chapter("8 · Librairie")
    await d.scroll_home()
    await d.say("shop_on")
    await d.click(nav.filter(has_text="Réglages"), after=0.6)
    await d.click(page.locator(".switch input"), after=0.6)
    shop = nav.filter(has_text="Librairie")
    await shop.wait_for()
    await d.move_to(shop, at=(0.5, 0.75))
    await d.voice_done(0)
    await d.click(shop, after=0.5)
    await d.say("shop_ask")
    await d.type_slowly(page.locator("#counter-query"), "une histoire de vengeance")
    await d.click(page.locator(".counter-search-row button"), after=0)
    first = page.locator(".counter-book-card").first
    await first.wait_for(state="visible", timeout=60000)
    await d.check()
    if "Monte-Cristo" not in await first.locator("h2").inner_text():
        raise RuntimeError("Monte-Cristo is not the first recommendation any more: update the narration.")
    await d.say("shop_top")
    await d.scroll_to(first, 60, 1.2)
    await d.move_to(first.locator("h2"), at=(0.7, 0.7))
    await asyncio.sleep(0.9)
    await d.move_to(first.locator(".eval-tag--limit"), at=(0.8, 0.8))
    await d.voice_done(0.5)
    await d.scroll_home()
    await d.say("card")
    await d.click(page.get_by_role("tab", name="Carton"), after=0.6)
    choices = page.locator(".quote-choice")
    await choices.first.wait_for(state="visible", timeout=30000)
    await d.scroll_to(page.locator(".quote-picker-block"), 330, 1.3)
    quote = page.locator(".ptc-quote p")
    await d.click(choices.nth(1), after=0.9)
    await quote.filter(has_text="still some hope").wait_for(timeout=3000)
    # The list of excerpts scrolls on its own.
    await d.scroll(170, 0.7)
    await d.click(choices.nth(3), after=0.7)
    await quote.filter(has_text="dull weather").wait_for(timeout=3000)
    await d.move_to(quote, at=(0.6, 0.7))
    await d.voice_done(0.9)
    await d.check()


async def fit_window(cdp, page) -> None:
    """Sizes the window so that the page itself is 1440x810 CSS px, whatever the browser frame."""
    window = (await cdp.send("Browser.getWindowForTarget"))["windowId"]
    ask_width, ask_height = CSS_W, CSS_H
    for _ in range(6):
        width, height = await page.evaluate("[innerWidth, innerHeight]")
        if (width, height) == (CSS_W, CSS_H):
            return
        # Corrects the size asked for: the size read back is rounded by the display scale.
        ask_width, ask_height = ask_width + CSS_W - width, ask_height + CSS_H - height
        await cdp.send("Browser.setWindowBounds", {"windowId": window, "bounds": {"width": ask_width, "height": ask_height}})
        await asyncio.sleep(0.4)
    raise RuntimeError(f"The page is {width}x{height}, expected {CSS_W}x{CSS_H}")


async def film(durations: dict[str, float]) -> dict:
    from playwright.async_api import async_playwright

    shutil.rmtree(FRAMES_DIR, ignore_errors=True)
    FRAMES_DIR.mkdir(parents=True)
    stamps: list[float] = []
    conversations: set[str] = set()
    problems: list[str] = []
    progress = requests.get(f"{APP_URL}/api/library", timeout=60).json()["progress"].get(MONTE_CRISTO)
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                executable_path=chromium_path(pw.chromium.executable_path),
                args=["--headless=new", f"--force-device-scale-factor={SCALE:.7f}",
                      f"--window-size={CSS_W},{CSS_H}", "--hide-scrollbars"],
            )
            # No viewport emulation: the window itself has 1920x1080 physical pixels.
            context = await browser.new_context(no_viewport=True, locale="fr-FR")
            await context.add_init_script(FILM_LAYER_JS)
            page = await context.new_page()
            page.on("pageerror", lambda error: problems.append(str(error)))

            async def remember(response) -> None:
                if response.request.method == "POST" and response.url.endswith("/api/chat") and response.ok:
                    conversations.add((await response.json()).get("conversation_id") or "")

            page.on("response", lambda response: asyncio.ensure_future(remember(response)))
            cdp = await context.new_cdp_session(page)
            await page.goto(APP_URL)
            await fit_window(cdp, page)
            await page.locator(".cover-card").first.wait_for(state="visible")
            await page.wait_for_load_state("networkidle")
            await page.evaluate("document.fonts.ready.then(() => true)")

            async def acknowledge(session_id: int) -> None:
                try:
                    await cdp.send("Page.screencastFrameAck", {"sessionId": session_id})
                except Exception:
                    pass  # the browser is closing

            def keep(event: dict) -> None:
                (FRAMES_DIR / f"{len(stamps):06d}.jpg").write_bytes(base64.b64decode(event["data"]))
                stamps.append(event["metadata"]["timestamp"])
                asyncio.ensure_future(acknowledge(event["sessionId"]))

            cdp.on("Page.screencastFrame", keep)
            await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 95, "maxWidth": W, "maxHeight": H})
            await asyncio.sleep(0.6)
            with Image.open(FRAMES_DIR / "000000.jpg") as shot:
                if shot.size != (W, H):
                    raise RuntimeError(f"Chromium paints {shot.size}, expected {(W, H)}")

            director = Director(page, durations)
            try:
                await play(director)
            except BaseException:
                await page.screenshot(path=str(WORK_DIR / "failure.png"))
                raise
            finished = time.time()
            await cdp.send("Page.stopScreencast")
            await asyncio.sleep(0.2)
            await browser.close()
    finally:
        for conversation in filter(None, conversations):
            api_post(f"conversations/{conversation}/archive")
        if progress:
            api_post("progress", work_ids=[MONTE_CRISTO], chapter=progress)
        print(f"   state restored: {len(conversations)} conversation(s) archived, reading position {progress}")
    if problems:
        raise RuntimeError(f"JavaScript errors during the take: {problems}")

    take = {
        "start": director.clock.start, "end": finished, "stamps": stamps, "waits": director.clock.waits,
        "cues": director.cues, "chapters": director.chapters, "durations": durations,
    }
    TAKE_JSON.write_text(json.dumps(take), encoding="utf-8")
    print(f"   take: {finished - director.clock.start:.1f}s, {len(stamps)} painted frames")
    return take


# ---------------------------------------------------------------------------
# 4. Montage: overlays, cards, sound
# ---------------------------------------------------------------------------

def _font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    files = {
        "serif_bold": "georgiab.ttf", "serif_italic": "georgiai.ttf",
        "mono_bold": "consolab.ttf", "body": "calibri.ttf", "body_bold": "calibrib.ttf",
    }
    return ImageFont.truetype(f"C:/Windows/Fonts/{files[kind]}", size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int, max_lines: int) -> list[str]:
    """One line, or two balanced ones; fails rather than cutting a text that is too long."""
    # French typography: never break before ": ; ? ! » %", after "«", or inside "7 604"
    text = re.sub(r" (?=[:;?!»%·→])|(?<=«) |(?<=\d) (?=\d{3}\b)", "\u00a0", text)
    if draw.textlength(text, font=font) <= width:
        return [text]
    words = text.split(" ")
    options = []  # (score, lines): balanced lines, preferably cut at the end of a clause
    for cut in range(1, len(words)):
        lines = [" ".join(words[:cut]), " ".join(words[cut:])]
        longest = max(draw.textlength(line, font=font) for line in lines)
        if longest <= width:
            options.append((longest - 200 * (lines[0][-1] in ".,:;?!"), lines))
    if not options or max_lines < 2:
        raise ValueError(f"Text overflows its box ({width}px x {max_lines}): {text!r}")
    return min(options)[1]


class Overlay:
    """A drawn label, blended on the frame at a fixed place."""

    def __init__(self, image: Image.Image, x: int, y: int) -> None:
        pixels = np.asarray(image, dtype=np.float32)
        self.color, self.alpha = pixels[..., :3], pixels[..., 3:] / 255
        self.box = (slice(y, y + image.height), slice(x, x + image.width))

    def draw(self, frame: np.ndarray, opacity: float) -> None:
        if opacity <= 0:
            return
        alpha = self.alpha * min(1.0, opacity)
        frame[self.box] = (frame[self.box] * (1 - alpha) + self.color * alpha + 0.5).astype(np.uint8)


_measure = ImageDraw.Draw(Image.new("RGB", (8, 8)))
BAND_CENTER = 1012  # vertical middle of the subtitle band


def subtitle_overlay(text: str) -> Overlay:
    font, line_height = _font("body_bold", 32), 40
    lines = _wrap(_measure, text, font, 1280, 2)
    width = int(max(_measure.textlength(line, font=font) for line in lines)) + 60
    height = len(lines) * line_height + 24
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([0, 0, width - 1, height - 1], 8, fill=(22, 20, 18, 218))
    for index, line in enumerate(lines):
        draw.text((width / 2, 12 + (index + 0.5) * line_height), line, font=font, fill=(250, 246, 236, 255), anchor="mm")
    return Overlay(image, (W - width) // 2, BAND_CENTER - height // 2)


def chapter_overlay(label: str) -> Overlay:
    font = _font("body_bold", 23)
    width = int(_measure.textlength(label, font=font)) + 34
    if 20 + width > 208:
        raise ValueError(f"The chapter tag would cover the page: {label!r}")
    image = Image.new("RGBA", (width, 42), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width - 1, 41], fill=(250, 246, 236, 240), outline=INK, width=2)
    draw.rectangle([0, 0, 7, 41], fill=CARMINE)
    draw.text((19, 21), label, font=font, fill=INK, anchor="lm")
    return Overlay(image, 20, BAND_CENTER - 21)


def wait_overlay(speed: float, seconds: int) -> Overlay:
    font = _font("body_bold", 23)
    label = f"Calcul local Qwen 3.5 9B · accéléré ×{speed:.0f} · temps réel"
    left = int(_measure.textlength(label, font=font))
    width = left + int(_measure.textlength(" 00 s", font=font)) + 44
    image = Image.new("RGBA", (width, 44), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([0, 0, width - 1, 43], 22, fill=OCHRE, outline=INK, width=2)
    draw.text((22, 22), f"{label} {seconds} s", font=font, fill=INK, anchor="lm")
    return Overlay(image, W - width - 40, 104)


def card_stages(outro: bool) -> list[np.ndarray]:
    """The same card at three moments: sheet, heading, details."""
    image = Image.new("RGB", (W, H), DESK)
    d = ImageDraw.Draw(image)
    for y in range(20, H, 28):
        for x in range(20, W, 28):
            d.point((x, y), fill="#D8CEB9")
    d.rectangle([82, 72, W - 62, H - 52], fill=INK)
    d.rectangle([70, 60, W - 74, H - 64], fill=IVORY, outline=INK, width=4)
    d.rectangle([94, 84, W - 98, H - 88], outline=CARMINE, width=2)
    stages = [np.asarray(image).copy()]

    badge = "SYNTHÈSE" if outro else "DÉMONSTRATION EN DIRECT"
    heading = "Local, testé et reproductible" if outro else "Compagnon de lecture IA local, sourcé et sans spoiler"
    f_badge = _font("mono_bold", 24)
    d.rectangle([150, 150, 194 + int(d.textlength(badge, font=f_badge)), 206], fill=CARMINE if outro else INK)
    d.text((172, 166), badge, fill=IVORY, font=f_badge)
    d.text((142, 246), "NarrativeLens", fill=INK, font=_font("serif_bold", 112))
    d.text((150, 400), heading, fill=CARMINE, font=_font("serif_italic", 48))
    d.line([(150, 498), (W - 150, 498)], fill=INK, width=4)
    d.line([(150, 507), (W - 150, 507)], fill=CARMINE, width=2)
    stages.append(np.asarray(image).copy())

    cells = [
        ("412 + 37", "Tests automatisés", "Python + interface"),
        ("64 / 64", "Contrôles Playwright", "mobile 390 px : onglets à 241,4 px"),
        ("60 / 76", "Banc d’essai", "anti-spoiler 11/11 · injections 8/8"),
        ("147", "Fichiers sauvegardés", "contrôle SHA-256 : 0 problème"),
    ] if outro else [
        ("11", "Classiques prêts", "en français et en anglais"),
        ("7 604", "Passages indexés", "et 35 visuels"),
        ("9B", "Modèle Qwen 3.5", "exécuté sur cet ordinateur"),
        ("11 / 11", "Tests anti-spoiler", "la suite non lue reste cachée"),
    ]
    width, gap = 383, 29
    for index, (value, label, detail) in enumerate(cells):
        x, y = 150 + index * (width + gap), 580
        d.rectangle([x + 7, y + 7, x + width + 7, y + 217], fill=INK)
        d.rectangle([x, y, x + width, y + 210], fill=MANILA, outline=INK, width=3)
        for text, font, color, top in (
            (value, _font("serif_bold", 58), CARMINE, 20),
            (label, _font("body_bold", 29), INK, 108),
            (detail, _font("body", 24), GRAPHITE, 152),
        ):
            _wrap(d, text, font, width - 40, 1)
            d.text((x + 22, y + top), text, fill=color, font=font)
    foot = (
        "Serveur MCP · Docker · Stockage local (Neo4j facultatif) · Prochaine étape : des exemples annotés par de vrais lecteurs"
        if outro else "Tout ce qui suit est filmé dans l’application réelle, avec les réponses du modèle local."
    )
    _wrap(d, foot, _font("body", 28), W - 300, 1)
    d.text((150, 850), foot, fill=GRAPHITE, font=_font("body", 28))
    stages.append(np.asarray(image).copy())
    return stages


def mix(first: np.ndarray, second: np.ndarray, k: float) -> np.ndarray:
    k = min(1.0, max(0.0, k))
    if k in (0.0, 1.0):
        return (second if k else first).copy()
    return (first.astype(np.float32) * (1 - k) + second.astype(np.float32) * k + 0.5).astype(np.uint8)


def card_frame(stages: list[np.ndarray], t: float) -> np.ndarray:
    if t >= 1.4:
        return stages[2].copy()
    return mix(mix(stages[0], stages[1], ease((t - 0.15) / 0.5)), stages[2], ease((t - 0.75) / 0.6))


def ambient_bed(count: int) -> np.ndarray:
    """A quiet pad: Cmaj9, Am9, Fmaj7, G6, eight seconds each, overlapping."""
    chords = [[130.81, 196.00, 246.94, 293.66], [110.00, 164.81, 220.00, 246.94],
              [87.31, 174.61, 220.00, 261.63], [98.00, 196.00, 246.94, 329.63]]
    step, fade = 8 * SAMPLE_RATE, 2 * SAMPLE_RATE
    ramp = np.arange(step + fade)
    t = ramp.astype(np.float32) / SAMPLE_RATE
    envelope = np.minimum(1, np.minimum(ramp, ramp[::-1]) / fade).astype(np.float32)
    bed = np.zeros((count + step + fade, 2), dtype=np.float32)
    for index, start in enumerate(range(0, count, step)):
        for note, frequency in enumerate(chords[index % len(chords)]):
            for side in (0, 1):
                f = frequency * (1 + side * (note - 1.5) * 0.0012)
                tone = np.sin(2 * np.pi * f * t + side * 0.4) + 0.18 * np.sin(4 * np.pi * f * t)
                bed[start:start + len(t), side] += (0.28 if note == 0 else 0.18) * tone * envelope
    ends = np.minimum(1, np.minimum(np.arange(count), np.arange(count)[::-1]) / (2.5 * SAMPLE_RATE))
    return bed[:count] * ends[:, None].astype(np.float32)


def build_sound(cues: list[tuple[float, str]], total: float, path: Path) -> None:
    count = int(total * SAMPLE_RATE)
    voice = np.zeros(count, dtype=np.float32)
    for start, name in cues:
        samples = np.load(AUDIO_DIR / f"{name}.npy")
        at = int(start * SAMPLE_RATE)
        voice[at:at + len(samples)] += samples
    spoken = voice[np.abs(voice) > 0.01]
    voice *= 0.13 / float(np.sqrt(np.mean(spoken ** 2)))
    bed = ambient_bed(count)
    # 28 dB below the voice
    bed *= 0.13 * 10 ** (-28 / 20) / float(np.sqrt(np.mean(bed ** 2)))
    sound = np.clip((voice[:, None] + bed) * 32767, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(sound.tobytes())


def fade_window(t: float, start: float, end: float, fade: float = 0.18) -> float:
    return min(1.0, (t - start) / fade, (end - t) / fade)


def render(take: dict) -> None:
    durations = take["durations"]
    clock = Clock(take["start"], [tuple(wait) for wait in take["waits"]])
    stamps = take["stamps"]
    intro = VOICE_LEAD + durations[INTRO] + 0.55
    outro = max(7.2, VOICE_LEAD + durations[OUTRO] + 1.6)
    # The cards overlap the take during the crossfades.
    live_at = intro - XFADE
    outro_at = live_at + clock.to_video(take["end"]) - XFADE
    total = outro_at + outro

    cues = [(VOICE_LEAD, INTRO), *((live_at + clock.to_video(raw), name) for raw, name in take["cues"]), (outro_at + VOICE_LEAD, OUTRO)]
    for (start, name), (following, _) in zip(cues, cues[1:]):
        if start + durations[name] > following + 0.02:
            raise RuntimeError(f"Narration '{name}' runs into the next one")
    sound = WORK_DIR / "sound.wav"
    build_sound(cues, total, sound)

    subtitles = [
        (start - 0.05, start + durations[name] + 0.22, subtitle_overlay(BEATS[name].subtitle or BEATS[name].text))
        for start, name in cues[1:-1]
    ]
    marks = [(live_at + clock.to_video(raw), label) for raw, label in take["chapters"]]
    ends = [start for start, _ in marks[1:]] + [outro_at]
    chapters = [(start, end, chapter_overlay(label)) for (start, label), end in zip(marks, ends)]
    waits = [(live_at + clock.to_video(begin), live_at + clock.to_video(end), begin, speed) for begin, end, speed in clock.waits]
    intro_card, outro_card = card_stages(False), card_stages(True)

    encoded = WORK_DIR / "encoded.mp4"
    encoder = subprocess.Popen([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(sound),
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:linear=true,aresample=44100",
        "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-r", str(FPS), "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(encoded),
    ], stdin=subprocess.PIPE)
    loaded, picture = -1, None
    labels: dict[int, Overlay] = {}
    for number in range(int(total * FPS)):
        t = number / FPS
        frame = None
        if live_at <= t < outro_at + XFADE:
            raw = clock.to_raw(t - live_at)
            index = max(0, bisect.bisect_right(stamps, raw) - 1)
            if index != loaded:
                with Image.open(FRAMES_DIR / f"{index:06d}.jpg") as shot:
                    loaded, picture = index, np.asarray(shot.convert("RGB"))
            frame = picture.copy()
            for start, end, overlay in (*chapters, *subtitles):
                if start <= t < end:
                    overlay.draw(frame, fade_window(t, start, end))
            for start, end, begin, speed in waits:
                if start <= t < end:
                    seconds = int(raw - begin + 1.5)
                    if seconds not in labels:
                        labels[seconds] = wait_overlay(speed, seconds)
                    labels[seconds].draw(frame, fade_window(t, start, end))
        if t < intro:
            card = card_frame(intro_card, t)
            frame = card if frame is None else mix(card, frame, ease((t - live_at) / XFADE))
        elif t >= outro_at:
            card = card_frame(outro_card, t - outro_at)
            frame = card if frame is None else mix(frame, card, ease((t - outro_at) / XFADE))
        edge = min(1.0, (t + 1 / FPS) / 0.3, (total - t) / 0.7)
        if edge < 1:
            frame = (frame * max(0.0, edge)).astype(np.uint8)
        encoder.stdin.write(frame.tobytes())
        if number % 900 == 0:
            print(f"   {t:4.0f} / {total:.0f} s")
    encoder.stdin.close()
    if encoder.wait():
        raise RuntimeError("ffmpeg failed")
    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(encoded, OUT_MP4)

    print("   timings:")
    for start, end, label in [(0, live_at, "Intro"), *((s, e, label) for (s, label), e in zip(marks, ends)), (outro_at, total, "Outro")]:
        print(f"     {int(start // 60)}:{start % 60:04.1f} - {int(end // 60)}:{end % 60:04.1f}  {label}")
    for start, end, begin, speed in waits:
        print(f"     model wait sped up x{speed:.1f} from {start:.1f}s to {end:.1f}s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    only = parser.add_mutually_exclusive_group()
    only.add_argument("--record-only", action="store_true", help="film without building the video")
    only.add_argument("--render-only", action="store_true", help="rebuild the video from the last take")
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

    if options.render_only:
        take = json.loads(TAKE_JSON.read_text(encoding="utf-8"))
    else:
        if WORK_DIR.exists():
            shutil.rmtree(WORK_DIR)
        WORK_DIR.mkdir(parents=True)
        print("1/4 Narration (fr-FR-HenriNeural)")
        durations = asyncio.run(generate_voices())
        print(f"   {len(durations)} beats, {sum(durations.values()):.0f}s of speech")
        print("2/4 Servers")
        with Servers():
            warm_up()
            print("3/4 Live take")
            take = asyncio.run(film(durations))
    if not options.record_only:
        print("4/4 Montage")
        render(take)
        print(f"Done: {OUT_MP4} ({ffprobe_duration(OUT_MP4):.1f}s, {OUT_MP4.stat().st_size / 2**20:.1f} MB)")


if __name__ == "__main__":
    main()
