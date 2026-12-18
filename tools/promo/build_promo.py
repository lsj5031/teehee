#!/usr/bin/env python3
"""Build the teehee promo video from the real desktop-app screenshots.

There is no mocked UI here. Every app frame in the video is one of the real
screenshots in `docs/screenshots/` (captured from the NSH desktop app). The
composer only adds the title, the two-device signal diagram, short captions
and the protocol strip around those real frames.

Outputs (in docs/media/):
  teehee-promo.mp4        1920x1080, 30 fps, silent, H.264
  teehee-promo.webm       1920x1080, 30 fps, silent, VP9
  teehee-promo-poster.png 1920x1080 poster frame
  teehee-promo.gif        880x495, 10 fps preview

Needs: Python with Pillow and numpy, and ffmpeg/ffprobe on PATH.

    python tools/promo/build_promo.py
    python tools/promo/build_promo.py --stills   # also write key frames
"""
from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent
SHOTS = ROOT / "docs" / "screenshots"
OUT_MEDIA = ROOT / "docs" / "media"
FONT_SANS = ROOT / "gui" / "assets" / "fonts" / "InstrumentSans.ttf"
FONT_DIRS = (Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts"))
MONO_FILES = ["consola.ttf", "DejaVuSansMono.ttf", "Menlo.ttc"]
MONOB_FILES = ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "Menlo.ttc"]

W, H, FPS = 1920, 1080, 30
DURATION = 33.0

BG = (247, 248, 248)
INK = (18, 21, 22)
MUTED = (95, 107, 109)
FAINT = (138, 150, 152)
LINE = (217, 224, 223)
CARD = (255, 255, 255)
TEAL = (15, 143, 134)
TEAL_DARK = (11, 107, 100)
TEAL_SOFT = (226, 244, 241)
TEAL_MID = (94, 234, 212)
SHADOW = (22, 44, 42)

_fonts: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key in _fonts:
        return _fonts[key]
    if kind in ("sans", "sansb") and FONT_SANS.exists():
        f = ImageFont.truetype(str(FONT_SANS), size)
        _fonts[key] = f
        return f
    names = MONOB_FILES if kind in ("monob", "sansb") else (MONO_FILES if kind == "mono" else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"])
    for base in FONT_DIRS:
        for name in names:
            p = base / name
            if p.exists():
                f = ImageFont.truetype(str(p), size)
                _fonts[key] = f
                return f
    f = ImageFont.load_default()
    _fonts[key] = f
    return f


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def text(draw: ImageDraw.ImageDraw, xy, s: str, kind: str, size: int, fill, anchor="la"):
    draw.text(xy, s, font=font(kind, size), fill=fill, anchor=anchor)


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return m


_shot_cache: dict[str, Image.Image] = {}


def load_shot(name: str) -> Image.Image:
    if name not in _shot_cache:
        im = Image.open(SHOTS / name).convert("RGB")
        if name != "stream-live.png":
            # The non-stream screenshots include a thin strip of the desktop around
            # the app window. Trim it so only the real app content is shown.
            w, h = im.size
            im = im.crop((16, 8, w - 16, h - 8))
        _shot_cache[name] = im
    return _shot_cache[name]


def paste_window(
    canvas: Image.Image,
    name: str,
    box: tuple[int, int, int, int],
    radius: int = 18,
    shadow: bool = True,
    border: bool = True,
    flip_trim: bool = False,
):
    """Scale a real screenshot to fit `box` (centered), with rounded corners and a shadow."""
    src = load_shot(name)
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = min(bw / src.width, bh / src.height)
    tw, th = max(1, int(src.width * scale)), max(1, int(src.height * scale))
    im = src.resize((tw, th), Image.LANCZOS)
    x = box[0] + (bw - tw) // 2
    y = box[1] + (bh - th) // 2
    if shadow:
        pad = 60
        sh = Image.new("L", (tw + pad * 2, th + pad * 2), 0)
        ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 14, pad + tw, pad + th + 14), radius=radius, fill=80)
        sh = sh.filter(ImageFilter.GaussianBlur(22))
        canvas.paste(SHADOW, (x - pad, y - pad), sh)
    mask = rounded_mask((tw, th), radius)
    canvas.paste(im, (x, y), mask)
    if border:
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle((x, y, x + tw - 1, y + th - 1), radius=radius, outline=LINE, width=2)
    return (x, y, tw, th)


def device_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, kind: str, color, scale=1.0):
    s = int(56 * scale)
    lw = max(3, int(4 * scale))
    if kind == "pc":
        draw.rounded_rectangle((cx - int(s * 0.45), cy - s, cx + int(s * 0.45), cy + int(s * 0.8)), radius=int(s * 0.14), outline=color, width=lw)
        draw.line((cx, cy - int(s * 0.5), cx, cy + int(s * 0.35)), fill=color, width=lw)
        draw.line((cx - int(s * 0.22), cy + int(s * 0.35), cx + int(s * 0.22), cy + int(s * 0.35)), fill=color, width=lw)
        draw.line((cx - int(s * 0.3), cy + s, cx + int(s * 0.3), cy + s), fill=color, width=lw)
    else:
        draw.rounded_rectangle((cx - s, cy - int(s * 0.65), cx + s, cy + int(s * 0.4)), radius=int(s * 0.16), outline=color, width=lw)
        draw.line((cx - int(s * 1.15), cy + int(s * 0.72), cx + int(s * 1.15), cy + int(s * 0.72)), fill=color, width=lw)


def scene_cover(draw: ImageDraw.ImageDraw, tag: str, title: str, sub: str):
    draw.rectangle((0, 0, W, H), fill=BG)
    text(draw, (W // 2, 78), tag.upper(), "sansb", 24, TEAL, anchor="ma")
    text(draw, (W // 2, 118), title, "sansb", 54, INK, anchor="ma")
    text(draw, (W // 2, 188), sub, "sans", 28, MUTED, anchor="ma")


# ---- scenes ----------------------------------------------------------------

def scene_intro(t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # subtle bench grid
    for x in range(0, W, 64):
        d.line((x, 0, x, H), fill=(240, 243, 243), width=1)
    for y in range(0, H, 64):
        d.line((0, y, W, y), fill=(240, 243, 243), width=1)
    a = ease_out(t / 0.9)
    dy = int((1 - a) * 26)
    # mark: rounded teal square with signal wave
    mark = 112
    mx, my = W // 2 - mark // 2, 250 + dy
    d.rounded_rectangle((mx, my, mx + mark, my + mark), radius=28, fill=TEAL)
    pts = []
    for i in range(9):
        px = mx + 20 + i * 9
        py = my + mark // 2 + (int(math.sin(i * 1.15) * 16) if 1 <= i <= 7 else 0)
        pts.append((px, py))
    d.line(pts, fill=(255, 255, 255), width=7, joint="curve")
    text(d, (W // 2, 400 + dy), "teehee", "sansb", 132, INK, anchor="ma")
    text(d, (W // 2, 560 + dy), "Play Windows sound on your Mac.", "sansb", 62, INK, anchor="ma")
    text(d, (W // 2, 652 + dy), "System audio over your LAN. One small Rust tool. No AirPlay.", "sans", 32, MUTED, anchor="ma")
    # animated ribbon
    y0 = 782 + dy
    x0, x1 = W // 2 - 380, W // 2 + 380
    d.line((x0, y0, x1, y0), fill=LINE, width=4)
    progress = ease_in_out(min(1.0, t / 1.6))
    d.line((x0, y0, x0 + int((x1 - x0) * progress), y0), fill=TEAL, width=5)
    if progress > 0.05:
        hx = x0 + int((x1 - x0) * progress)
        for i in range(5):
            bh = [26, 44, 64, 44, 26][i]
            d.rounded_rectangle((hx - 4 - i * 12, y0 - bh // 2, hx - i * 12, y0 + bh // 2), radius=3, fill=TEAL)
    text(d, (W // 2, 850 + dy), "PC  →  LAN  →  Mac", "mono", 26, FAINT, anchor="ma")
    return im


def scene_two_sides(t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    scene_cover(d, "two sides", "A Windows PC sends. A Mac plays.", "Same network, one small tool on each side.")

    cy = 605
    # left card
    lx, ly, lw, lh = 150, cy - 190, 560, 380
    d.rounded_rectangle((lx, ly, lx + lw, ly + lh), radius=26, fill=CARD, outline=LINE, width=2)
    device_icon(d, lx + 86, ly + 96, "pc", TEAL, 0.9)
    text(d, (lx + 170, ly + 56), "Windows PC", "sansb", 44, INK)
    text(d, (lx + 170, ly + 112), "Sender", "sansb", 24, TEAL)
    text(d, (lx + 44, ly + 196), "Captures everything this PC plays", "sans", 28, INK)
    text(d, (lx + 44, ly + 238), "WASAPI loopback · no cable or Stereo Mix", "sans", 24, MUTED)
    text(d, (lx + 44, ly + 286), "system audio · mic · test tone", "mono", 21, MUTED)

    # right card
    rx, ry, rw, rh = W - 150 - 560, cy - 190, 560, 380
    d.rounded_rectangle((rx, ry, rx + rw, ry + rh), radius=26, fill=CARD, outline=LINE, width=2)
    device_icon(d, rx + 86, ry + 96, "mac", TEAL, 0.9)
    text(d, (rx + 170, ry + 56), "Mac", "sansb", 44, INK)
    text(d, (rx + 170, ry + 112), "Receiver", "sansb", 24, TEAL)
    text(d, (rx + 44, ry + 196), "Plays it on the default output", "sans", 28, INK)
    text(d, (rx + 44, ry + 238), "Also runs on Linux and Windows", "sans", 24, MUTED)
    text(d, (rx + 44, ry + 286), "48 kHz stereo  ·  jitter buffer 200 ms", "mono", 21, MUTED)

    # path
    x0, x1 = lx + lw + 30, rx - 30
    y0 = cy
    # dashed base line
    for x in range(x0, x1, 26):
        d.line((x, y0, min(x + 13, x1), y0), fill=LINE, width=5)
    travel = (t * 0.9) % 1.0
    n = 14
    for i in range(n):
        p = (i / n + travel * 0.35) % 1.0
        px = x0 + int((x1 - x0) * p)
        fade = math.sin(p * math.pi)
        col = tuple(int(BG[c] + (TEAL[c] - BG[c]) * fade) for c in range(3))
        h = int(10 + 26 * fade)
        d.rounded_rectangle((px - 5, y0 - h, px + 5, y0 + h), radius=4, fill=col)
    # moving packet dot
    px = x0 + int((x1 - x0) * ease_in_out(min(1.0, max(0.0, (t - 0.3) / 2.2))))
    d.ellipse((px - 15, y0 - 15, px + 15, y0 + 15), fill=TEAL)
    d.ellipse((px - 6, y0 - 6, px + 6, y0 + 6), fill=(255, 255, 255))
    text(d, (W // 2, y0 - 92), "UDP · port 5000", "monob", 27, INK, anchor="ma")
    text(d, (W // 2, y0 + 76), "raw f32 PCM · 25-byte header", "mono", 22, MUTED, anchor="ma")
    text(d, (W // 2, y0 + 112), "no codec · no cloud", "mono", 22, MUTED, anchor="ma")

    # bottom trust line
    d.rounded_rectangle((W // 2 - 470, 900, W // 2 + 470, 980), radius=18, fill=TEAL_SOFT, outline=(190, 228, 222), width=2)
    text(d, (W // 2, 940), "Use on a network you trust. The stream is unencrypted.", "sans", 27, TEAL_DARK, anchor="mm")
    return im


def scene_shot(t: float, tag: str, title: str, sub: str, shot: str, box=(140, 250, 1780, 1000), zoom_from=1.025) -> Image.Image:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    scene_cover(d, tag, title, sub)
    # gentle zoom on the real screenshot
    a = ease_out(min(1.0, t / 1.2))
    src = load_shot(shot)
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = min(bw / src.width, bh / src.height) * (zoom_from - (zoom_from - 1.0) * ease_in_out(min(1.0, t / 4.5)))
    tw, th = max(1, int(src.width * scale)), max(1, int(src.height * scale))
    crop = src.resize((tw, th), Image.LANCZOS)
    cl, ct = max(0, (tw - bw) // 2), max(0, (th - bh) // 2)
    cr, cb = min(tw, cl + bw), min(th, ct + bh)
    if cl or ct or cr < tw or cb < th:
        crop = crop.crop((cl, ct, cr, cb))
    x = box[0] + (bw - crop.width) // 2
    y = box[1] + (bh - crop.height) // 2 + int((1 - a) * 24)
    # shadow + rounded clip
    pad = 70
    sh = Image.new("L", (crop.width + pad * 2, crop.height + pad * 2), 0)
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 16, pad + crop.width, pad + crop.height + 16), radius=18, fill=75)
    sh = sh.filter(ImageFilter.GaussianBlur(24))
    im.paste(SHADOW, (x - pad, y - pad), sh)
    mask = rounded_mask(crop.size, 18)
    im.paste(crop, (x, y), mask)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x, y, x + crop.width - 1, y + crop.height - 1), radius=18, outline=LINE, width=2)
    return im


def scene_pair(t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    scene_cover(d, "screen by screen", "Find the Mac. Pick the source.", "Receivers, audio source, quality preset — each in plain words.")
    a = ease_out(min(1.0, t / 1.0))
    dy = int((1 - a) * 30)
    # two real screenshots side by side
    paste_window(im, "receivers.png", (70, 250 + dy, 930, 840 + dy), radius=16)
    paste_window(im, "audio.png", (990, 250 + dy, 1850, 840 + dy), radius=16)
    d = ImageDraw.Draw(im)
    text(d, (500, 870 + dy), "Receivers: mDNS discovery or a manual IP", "sans", 27, MUTED, anchor="ma")
    text(d, (1420, 870 + dy), "Audio: system audio, microphone or test tone", "sans", 27, MUTED, anchor="ma")
    return im


def scene_protocol(t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    scene_cover(d, "how it works", "Small on the wire. Quiet in the background.", "A 25-byte header and raw audio samples over UDP.")
    # packet strip
    x, y, h = 150, 330, 110
    fields = [("TEHE", "magic · 4 B", 150), ("ver", "1 B", 110), ("seq", "4 B", 150), ("timestamp", "8 B", 250),
              ("rate", "4 B", 150), ("ch", "1 B", 100), ("fmt", "1 B", 100), ("len", "2 B", 120)]
    cx = x
    for i, (name, note, w) in enumerate(fields):
        a = ease_out(min(1.0, max(0.0, (t - i * 0.08) / 0.5)))
        fill = TEAL_SOFT if i == 0 else CARD
        d.rounded_rectangle((cx, y, cx + w - 8, y + h), radius=14, fill=fill, outline=LINE if i else (190, 228, 222), width=2)
        text(d, (cx + (w - 8) // 2, y + 34), name, "sansb", 28 if len(name) < 6 else 24, INK, anchor="ma")
        text(d, (cx + (w - 8) // 2, y + 72), note, "mono", 18, MUTED, anchor="ma")
        cx += w
    # PCM payload
    px0, px1 = cx + 6, W - 150
    d.rounded_rectangle((px0, y, px1, y + h), radius=14, fill=CARD, outline=LINE, width=2)
    text(d, (px0 + 26, y + 34), "f32 PCM samples", "sansb", 28, INK)
    text(d, (px0 + 26, y + 72), "raw audio, interleaved", "mono", 18, MUTED)
    text(d, (x, y - 44), "One UDP packet", "sansb", 26, TEAL)
    text(d, (W - 150, y - 44), "default chunk 3 ms in the app · 48 kHz stereo", "mono", 20, MUTED, anchor="ra")

    # facts row
    cards = [
        ("No codec", "Nothing to encode or decode.\nThe receiver plays raw samples."),
        ("Stable for hours", "Jitter buffer, prebuffer gate and\nclock-drift compensation on both ends."),
        ("Finds each other", "Optional mDNS discovery, or\npass the Mac's IP directly."),
    ]
    cw, gap = 500, 40
    total = cw * 3 + gap * 2
    start = (W - total) // 2
    for i, (head, body) in enumerate(cards):
        a = ease_out(min(1.0, max(0.0, (t - 0.8 - i * 0.15) / 0.6)))
        ox = start + i * (cw + gap)
        oy = 560 + int((1 - a) * 22)
        d.rounded_rectangle((ox, oy, ox + cw, oy + 250), radius=22, fill=CARD, outline=LINE, width=2)
        d.ellipse((ox + 44, oy + 48, ox + 62, oy + 66), fill=TEAL)
        text(d, (ox + 82, oy + 36), head, "sansb", 34, INK)
        for j, ln in enumerate(body.split("\n")):
            text(d, (ox + 44, oy + 118 + j * 42), ln, "sans", 26, MUTED)

    d.rounded_rectangle((W // 2 - 520, 880, W // 2 + 520, 960), radius=18, fill=TEAL_SOFT, outline=(190, 228, 222), width=2)
    text(d, (W // 2, 920), "Not encrypted or authenticated. Keep it on a trusted LAN.", "sans", 27, TEAL_DARK, anchor="mm")
    return im


def scene_outro(t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 64):
        d.line((x, 0, x, H), fill=(240, 243, 243), width=1)
    for y in range(0, H, 64):
        d.line((0, y, W, y), fill=(240, 243, 243), width=1)
    a = ease_out(t / 0.8)
    dy = int((1 - a) * 24)
    mark = 96
    mx, my = W // 2 - mark // 2, 250 + dy
    d.rounded_rectangle((mx, my, mx + mark, my + mark), radius=24, fill=TEAL)
    pts = [(mx + 17 + i * 8, my + mark // 2 + (int(math.sin(i * 1.15) * 14) if 1 <= i <= 7 else 0)) for i in range(9)]
    d.line(pts, fill=(255, 255, 255), width=6, joint="curve")
    text(d, (W // 2, 380 + dy), "teehee", "sansb", 118, INK, anchor="ma")
    text(d, (W // 2, 532 + dy), "Windows sound on your Mac speakers.", "sansb", 52, INK, anchor="ma")
    text(d, (W // 2, 620 + dy), "Free and open source · MIT · Windows → macOS, Linux, Windows", "sans", 29, MUTED, anchor="ma")
    # chips
    chips = ["github.com/lsj5031/teehee", "cargo install teehee-audio", "Releases: CLI + desktop app"]
    f = font("mono", 25)
    widths = [d.textlength(c, font=f) + 64 for c in chips]
    total = sum(widths) + 24 * 2
    cx = (W - total) // 2
    for c, w in zip(chips, widths):
        d.rounded_rectangle((cx, 716 + dy, cx + w, 782 + dy), radius=33, fill=CARD, outline=LINE, width=2)
        text(d, (cx + w // 2, 749 + dy), c, "mono", 25, INK, anchor="mm")
        cx += w + 24
    text(d, (W // 2, 868 + dy), "Silent promo built from the app's real screens.", "sans", 24, FAINT, anchor="ma")
    return im


# ---- timeline --------------------------------------------------------------

SCENES = [
    (3.5, scene_intro),
    (4.5, scene_two_sides),
    (5.0, lambda t: scene_shot(t, "desktop app · send", "See the signal path at a glance.", "Live level, packets per second, drift and capture ring — all sender-side.", "stream-live.png", box=(260, 230, 1660, 1030))),
    (4.5, lambda t: scene_shot(t, "desktop app · receive", "Listening on the Mac.", "Pick Receive, wait for a sender, and play on the system output.", "receive-listening.png", box=(200, 240, 1720, 1010))),
    (4.0, scene_pair),
    (4.5, lambda t: scene_shot(t, "desktop app · diagnostics", "Plain-language health checks.", "Send errors, MTU checks and capture-ring headroom, with live counters.", "diagnostics.png", box=(260, 230, 1660, 1030))),
    (4.0, scene_protocol),
    (3.0, scene_outro),
]
assert abs(sum(d for d, _ in SCENES) - DURATION) < 1e-6, sum(d for d, _ in SCENES)

FADE = 0.35


def frame_at(t: float) -> Image.Image:
    start = 0.0
    for dur, fn in SCENES:
        if t < start + dur or (dur, fn) == SCENES[-1]:
            local = max(0.0, min(dur, t - start))
            im = fn(local)
            # fade from/to the background at scene edges
            edge = min(local, dur - local)
            if edge < FADE:
                k = 1 - edge / FADE
                im = Image.blend(im, Image.new("RGB", (W, H), BG), k * 0.9)
            return im
        start += dur
    return Image.new("RGB", (W, H), BG)


def run(cmd: list[str]):
    print("$", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true", help="also write key frames to out/promo/stills/")
    ap.add_argument("--no-gif", action="store_true")
    args = ap.parse_args()

    if not FONT_SANS.exists():
        sys.exit(f"missing font: {FONT_SANS}")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH")
    OUT_MEDIA.mkdir(parents=True, exist_ok=True)
    total_frames = int(DURATION * FPS)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        raw = td / "frames.rgb"
        with open(raw, "wb") as f:
            for i in range(total_frames):
                im = frame_at(i / FPS)
                f.write(im.tobytes())
                if i % 60 == 0:
                    print(f"frame {i}/{total_frames}", flush=True)
        mp4 = OUT_MEDIA / "teehee-promo.mp4"
        webm = OUT_MEDIA / "teehee-promo.webm"
        poster = OUT_MEDIA / "teehee-promo-poster.png"
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", str(raw), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", "-an", str(mp4)])
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", str(raw), "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-row-mt", "1", "-pix_fmt", "yuv420p",
             "-an", str(webm)])
        hero = frame_at(3.5 + 4.5 + 2.0)
        hero.save(poster)
        if args.stills:
            sd = ROOT / "out" / "promo" / "stills"
            sd.mkdir(parents=True, exist_ok=True)
            for name, ts in [("intro", 2.0), ("sides", 6.5), ("send", 10.5), ("recv", 15.5), ("pair", 20.0), ("diag", 24.0), ("protocol", 27.0), ("outro", 30.5)]:
                frame_at(ts).save(sd / f"{name}.png")
    if not args.no_gif:
        gif = OUT_MEDIA / "teehee-promo.gif"
        palette = OUT_MEDIA.parent / "media" / "teehee-promo-palette.png"
        # two-pass palette gif (960x540, 12 fps) from the MP4
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf", "fps=10,scale=880:495:flags=lanczos,palettegen=stats_mode=diff", str(palette)])
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-i", str(palette), "-lavfi",
             "fps=10,scale=880:495:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4", "-loop", "0", str(gif)])
        palette.unlink(missing_ok=True)
    for p in sorted(OUT_MEDIA.glob("teehee-promo*")):
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size/1024:.0f} KB")


if __name__ == "__main__":
    main()
