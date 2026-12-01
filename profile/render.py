#!/usr/bin/env python3
"""Generate animated SVG profile cards for Krishna Hosmani (Krishna199399).

Zero-JavaScript, GitHub-image-sandbox compliant SVG generator using:
- GitHub GraphQL API (with GITHUB_TOKEN) + public REST/contributions fallback + sample fallback
- Live scraping of github.com/<username>?tab=achievements (with 404 safety)
- Avatar sampling into ~450 colored mosaic tiles via Pillow
- Font metrics (hmtx) layout measurement and per-card WOFF subsetting via fontTools
- CSS @keyframes + SMIL animations, prefers-reduced-motion support, and STATIC=1 mode
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import io
import json
import math
import os
from pathlib import Path
import random
import re
import urllib.error
import urllib.request
from xml.sax.saxutils import escape as xml_escape

from fontTools import subset as ft_subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# Paths & Environment Config
# ---------------------------------------------------------------------------

PROFILE_DIR = Path(__file__).resolve().parent
FONTS_DIR = PROFILE_DIR / "fonts"
CARDS_DIR = PROFILE_DIR / "cards"
ICONS_PATH = PROFILE_DIR / "icons.json"

USERNAME = os.environ.get("GITHUB_USERNAME", "Krishna199399").strip() or "Krishna199399"
STATIC_MODE = os.environ.get("STATIC", "").strip().lower() in ("1", "true", "yes")
REQUEST_HEADERS = {
    "User-Agent": "Krishna199399-Profile-Card-Renderer/1.0",
    "Accept": "application/vnd.github+json",
}

# ---------------------------------------------------------------------------
# Design Tokens (Strict Warm Charcoal Palette — Never Purple or Cyan Neon)
# ---------------------------------------------------------------------------

BG_CARD = "#0F1012"
BG_ELEVATED = "#16181D"
BG_PILL = "#1B1E24"
BORDER = "#26292E"
TEXT = "#F3EEE6"
MUTED = "#A29C94"
INK_DARK = "#121316"
INK_SUBTLE = "#2B241E"

TANGERINE = "#FF8A3D"
BUTTER = "#FFD45C"
SAGE = "#8FD694"
BLUSH = "#FF9EB1"

HEAT_COLORS = [
    "#1C1E22",  # level 0 (empty)
    "#2E4429",  # level 1
    "#4C7A38",  # level 2
    "#8FD694",  # level 3
    "#FFD45C",  # level 4
    "#FF8A3D",  # level 5 (peak)
]

LANG_PALETTE = [
    TANGERINE,
    BUTTER,
    SAGE,
    BLUSH,
    "#D9B48F",
    "#8A929E",
]

FONT_FILES = {
    ("Bricolage Grotesque", 500): FONTS_DIR / "bricolage-grotesque-latin-500-normal.woff",
    ("Bricolage Grotesque", 700): FONTS_DIR / "bricolage-grotesque-latin-700-normal.woff",
    ("Bricolage Grotesque", 800): FONTS_DIR / "bricolage-grotesque-latin-800-normal.woff",
    ("Fragment Mono", 400): FONTS_DIR / "fragment-mono-latin-400-normal.woff",
}

# ---------------------------------------------------------------------------
# Personal Profile Details (Resume + Verified Links)
# ---------------------------------------------------------------------------

PROFILE = {
    "name": "Krishna Hosmani",
    "username": USERNAME,
    "github_url": f"https://github.com/{USERNAME}",
    "linkedin_url": "https://www.linkedin.com/in/krishna-hosmani-199sk",
    "website_url": "https://krishnacodes.in",
    "email": "krishnavhosmani1911@gmail.com",
    "lms_url": "https://letslearnandlead.com",
    "location": "Belagavi, Karnataka, India",
    "college": "GEC Nargund · B.E. AI & DS (2022–2026) · 8.5 CGPA",
    "learning": "Learning: Agentic AI, System Design & Scalable Full-Stack",
    "status": "Open to AI & Full-Stack",
    "roles": [
        "AI & Full-Stack Developer",
        "ML Systems · PyTorch & TensorFlow",
        "React.js & Node.js Engineer",
        "B.E. AI & Data Science · 8.5 CGPA",
    ],
    "chat": [
        ("in", "Hey Krishna! What are you building right now?"),
        ("out", "Shipping full-stack React & Node.js apps as an Intern at Dark Elite Creations."),
        ("in", "What is your favorite AI + backend build so far?"),
        ("out", "A CNN Breast Cancer detector with Flask APIs and role-based patient tracking."),
        ("in", "Any live production work out in the wild?"),
        ("out", "Yes — Let's L-Earn & Lead (letslearnandlead.com) with OAuth, Razorpay & quizzes."),
        ("in", "Where are you studying and what comes next?"),
        ("out", "B.E. AI & DS at GEC Nargund (8.5 CGPA) — scaling AI Agents & System Design!"),
    ],
    "rings": [
        {
            "title": "01 · AI / ML & DATA",
            "color": TANGERINE,
            "dir": 1,
            "dur": 26,
            "tools": [
                ("python", "Python"),
                ("tensorflow", "TensorFlow"),
                ("pytorch", "PyTorch"),
                ("scikitlearn", "Scikit-Learn"),
                ("numpy", "NumPy"),
                ("pandas", "Pandas"),
                ("opencv", "OpenCV"),
                ("keras", "Keras"),
                ("huggingface", "HuggingFace"),
                ("jupyter", "Jupyter"),
                ("fastapi", "FastAPI"),
                ("flask", "Flask"),
            ],
        },
        {
            "title": "02 · FRONTEND & FULL-STACK",
            "color": BUTTER,
            "dir": -1,
            "dur": 30,
            "tools": [
                ("react", "React.js"),
                ("javascript", "JavaScript"),
                ("typescript", "TypeScript"),
                ("nodedotjs", "Node.js"),
                ("express", "Express"),
                ("nextdotjs", "Next.js"),
                ("html5", "HTML5"),
                ("css", "CSS3"),
                ("tailwindcss", "Tailwind"),
                ("bootstrap", "Bootstrap"),
                ("vite", "Vite"),
                ("openjdk", "Java"),
            ],
        },
        {
            "title": "03 · DATABASES, AUTH & CLOUD",
            "color": SAGE,
            "dir": 1,
            "dur": 28,
            "tools": [
                ("postgresql", "PostgreSQL"),
                ("mongodb", "MongoDB"),
                ("mysql", "MySQL"),
                ("redis", "Redis"),
                ("docker", "Docker"),
                ("git", "Git"),
                ("github", "GitHub"),
                ("linux", "Linux"),
                ("postman", "Postman"),
                ("razorpay", "Razorpay"),
                ("jsonwebtokens", "JWT"),
                ("vercel", "Vercel"),
            ],
        },
    ],
    "orbit_icons": [
        "python",
        "react",
        "tensorflow",
        "pytorch",
        "nodedotjs",
        "typescript",
        "docker",
        "postgresql",
    ],
    "highlights": [
        {
            "kicker": "DARK ELITE CREATIONS",
            "title": "Full-Stack Intern",
            "sub": "Jan 2026 – Present · React & Node",
            "metric": "ACTIVE",
            "progress": 0.88,
            "color": TANGERINE,
            "icon": "react",
        },
        {
            "kicker": "GEC NARGUND · B.E. AI & DS",
            "title": "8.5 / 10 CGPA",
            "sub": "Dec 2022 – Apr 2026 · Belagavi",
            "metric": "85%",
            "progress": 0.85,
            "color": BLUSH,
            "icon": "graduation",
        },
        {
            "kicker": "ACADEMIC RESEARCH",
            "title": "CNN Medical AI",
            "sub": "Flask REST APIs · RBAC Portal",
            "metric": "CNN",
            "progress": 0.92,
            "color": SAGE,
            "icon": "tensorflow",
        },
        {
            "kicker": "OPEN SOURCE BUILDER",
            "title": "Production Stack",
            "sub": "TypeScript · JavaScript · Python",
            "metric": "LIVE",
            "progress": 0.80,
            "color": BUTTER,
            "icon": "github",
        },
    ],
    "projects": [
        {
            "filename": "11a-project-1.svg",
            "name": "Let's L-Earn and Lead",
            "badge": "Live",
            "url": "https://letslearnandlead.com",
            "desc": "Full-stack LMS with JWT, Google OAuth, Razorpay checkout, live quizzes and watermarked PDFs.",
            "lang": "JavaScript",
            "tech": ["react", "nodedotjs", "razorpay"],
            "color": TANGERINE,
        },
        {
            "filename": "11b-project-2.svg",
            "name": "CNN-Breast-Cancer-Detection",
            "badge": "Public",
            "url": f"https://github.com/{USERNAME}/CNN-Breast-Cancer-Detection",
            "desc": "CNN breast histology classifier served over Flask REST APIs with role-based doctor & admin portals.",
            "lang": "Python",
            "tech": ["tensorflow", "flask", "opencv"],
            "color": BLUSH,
        },
        {
            "filename": "11c-project-3.svg",
            "name": "TeachPrep-AI",
            "badge": "Public",
            "url": f"https://github.com/{USERNAME}/TeachPrep-AI",
            "desc": "AI-powered educator workspace for generating, organizing and refining smart lesson plans.",
            "lang": "TypeScript",
            "tech": ["typescript", "react", "python"],
            "color": SAGE,
        },
        {
            "filename": "11d-project-4.svg",
            "name": "Grabit-E-Commerce",
            "badge": "Public",
            "url": f"https://github.com/{USERNAME}/Grabit-E-Commerce",
            "desc": "Full-stack e-commerce storefront featuring catalog browsing, cart state and checkout workflows.",
            "lang": "JavaScript",
            "tech": ["react", "nodedotjs", "mongodb"],
            "color": BUTTER,
        },
    ],
    "buttons": [
        {"filename": "12a-btn-github.svg", "label": "GitHub", "icon": "github", "color": TANGERINE, "url": f"https://github.com/{USERNAME}"},
        {"filename": "12b-btn-linkedin.svg", "label": "LinkedIn", "icon": "linkedin", "color": BUTTER, "url": "https://www.linkedin.com/in/krishna-hosmani-199sk"},
        {"filename": "12c-btn-portfolio.svg", "label": "Portfolio", "icon": "globe", "color": SAGE, "url": "https://krishnacodes.in"},
        {"filename": "12d-btn-email.svg", "label": "Email", "icon": "mail", "color": BLUSH, "url": "mailto:krishnavhosmani1911@gmail.com"},
        {"filename": "12e-btn-lms.svg", "label": "LMS Live", "icon": "sparkles", "color": TANGERINE, "url": "https://letslearnandlead.com"},
        {"filename": "12f-btn-repos.svg", "label": "Repos", "icon": "folder", "color": BUTTER, "url": f"https://github.com/{USERNAME}?tab=repositories"},
        {"filename": "12g-btn-code.svg", "label": "Projects", "icon": "code", "color": SAGE, "url": f"https://github.com/{USERNAME}?tab=repositories&sort=stargazers"},
    ],
}

# ---------------------------------------------------------------------------
# Helpers: XML, Colors, Icons & Font Measurement / Subsetting
# ---------------------------------------------------------------------------


def esc(text: object) -> str:
    """Escape text for safe inclusion inside XML attributes and element bodies."""
    return xml_escape(str(text), {'"': "&quot;", "'": "&apos;"})


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(r: float, g: float, b: float) -> str:
    return f"#{max(0, min(255, int(round(r)))):02X}{max(0, min(255, int(round(g)))):02X}{max(0, min(255, int(round(b)))):02X}"


def rel_luminance(hex_color: str) -> float:
    r, g, b = [c / 255.0 for c in hex_to_rgb(hex_color)]
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def darken_for_cream(hex_color: str) -> str:
    """Darken bright brand colors so logos stay legible on glossy cream 3D spheres."""
    r, g, b = hex_to_rgb(hex_color)
    lum = rel_luminance(hex_color)
    if lum <= 0.36:
        if r < 24 and g < 24 and b < 24:
            return "#1D1E22"
        return hex_color
    factor = 0.42 if lum > 0.65 else 0.58
    return rgb_to_hex(r * factor, g * factor, b * factor)


def mix_hex(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    t = max(0.0, min(1.0, t))
    return rgb_to_hex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t)


@lru_cache(maxsize=1)
def load_icons() -> dict[str, dict[str, str]]:
    with open(ICONS_PATH, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=8)
def load_font_meta(family: str, weight: int):
    path = FONT_FILES[(family, weight)]
    tt = TTFont(path)
    return tt, tt["head"].unitsPerEm, tt.getBestCmap(), tt["hmtx"].metrics


def measure_text(text: str, family: str, weight: int, size: float) -> float:
    """Measure exact advance width of a string from the font's hmtx table."""
    _, upm, cmap, hmtx = load_font_meta(family, weight)
    space_gid = cmap.get(ord(" "))
    fallback_adv = hmtx[space_gid][0] if space_gid else int(upm * 0.5)
    total = 0
    for ch in text:
        gid = cmap.get(ord(ch))
        if gid and gid in hmtx:
            total += hmtx[gid][0]
        else:
            total += fallback_adv
    return (total / upm) * size


def wrap_text(text: str, max_width: float, family: str, weight: int, size: float, max_lines: int = 3) -> list[str]:
    """Word-wrap text using exact hmtx advance widths."""
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        candidate = f"{cur} {w}".strip() if cur else w
        if measure_text(candidate, family, weight, size) <= max_width or not cur:
            cur = candidate
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines - 1:
                break
    if cur:
        rem_idx = len(" ".join(lines + [cur]).split())
        if len(lines) == max_lines - 1 and rem_idx < len(words):
            tail = " ".join(words[len(" ".join(lines).split()):])
            lines.append(truncate_text(tail, max_width, family, weight, size))
        else:
            lines.append(truncate_text(cur, max_width, family, weight, size))
    return lines[:max_lines]


def truncate_text(text: str, max_width: float, family: str, weight: int, size: float) -> str:
    """Truncate text with ellipsis so rendered width never exceeds max_width."""
    if measure_text(text, family, weight, size) <= max_width:
        return text
    out = text
    while len(out) > 1 and measure_text(out + "…", family, weight, size) > max_width:
        out = out[:-1]
    return out.rstrip() + "…"


def subset_font_b64(family: str, weight: int, chars: set[str]) -> str:
    """Subset a WOFF font to the exact characters used on one card and return base64."""
    path = FONT_FILES[(family, weight)]
    tt = TTFont(path)
    opts = ft_subset.Options(flavor="woff")
    opts.layout_features = ["*"]
    subsetter = ft_subset.Subsetter(opts)
    text_pool = "".join(sorted(chars | set(" .,:;-/0123456789…")))
    subsetter.populate(text=text_pool)
    subsetter.subset(tt)
    buf = io.BytesIO()
    tt.save(buf)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def fmt_num(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1_000:.1f}k"
    return f"{n:,}"


# ---------------------------------------------------------------------------
# SVG Canvas Builder
# ---------------------------------------------------------------------------


@dataclass
class SvgCanvas:
    width: int
    height: int
    title: str
    card_bg: str = BG_CARD
    border: str = BORDER
    radius: int = 18
    defs: list[str] = field(default_factory=list)
    styles: list[str] = field(default_factory=list)
    body: list[str] = field(default_factory=list)
    used_chars: dict[tuple[str, int], set[str]] = field(default_factory=dict)

    def track(self, text: str, family: str, weight: int) -> None:
        bucket = self.used_chars.setdefault((family, weight), set())
        bucket.update(text)

    def add_def(self, snippet: str) -> None:
        self.defs.append(snippet)

    def add_style(self, css: str) -> None:
        self.styles.append(css)

    def add(self, snippet: str) -> None:
        self.body.append(snippet)

    def text(
        self,
        x: float,
        y: float,
        content: str,
        *,
        family: str = "Bricolage Grotesque",
        weight: int = 500,
        size: float = 14,
        fill: str = TEXT,
        anchor: str = "start",
        cls: str = "",
        extra: str = "",
    ) -> None:
        self.track(content, family, weight)
        cls_attr = f' class="{esc(cls)}"' if cls else ""
        ex = f" {extra}" if extra else ""
        self.body.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="&#39;{esc(family)}&#39;, sans-serif" '
            f'font-weight="{weight}" font-size="{size:g}" fill="{esc(fill)}" '
            f'text-anchor="{anchor}"{cls_attr}{ex}>{esc(content)}</text>'
        )

    def icon(
        self,
        slug: str,
        x: float,
        y: float,
        size: float,
        color: str | None = None,
        opacity: float = 1.0,
        extra: str = "",
    ) -> None:
        icons = load_icons()
        info = icons[slug]
        fill = color or info["hex"]
        scale = size / 24.0
        op = f' opacity="{opacity:.2f}"' if opacity < 1.0 else ""
        ex = f" {extra}" if extra else ""
        self.body.append(
            f'<g transform="translate({x:.2f},{y:.2f}) scale({scale:.5f})"{op}{ex}>'
            f'<path d="{esc(info["path"])}" fill="{esc(fill)}"/></g>'
        )

    def render(self) -> str:
        font_css: list[str] = []
        for (fam, wt), chars in sorted(self.used_chars.items()):
            b64 = subset_font_b64(fam, wt, chars)
            font_css.append(
                f"@font-face {{\n"
                f"  font-family: '{fam}';\n"
                f"  font-weight: {wt};\n"
                f"  font-style: normal;\n"
                f"  src: url('data:font/woff;base64,{b64}') format('woff');\n"
                f"}}"
            )
        reduced_css = (
            "@media (prefers-reduced-motion: reduce) {\n"
            "  *, *::before, *::after {\n"
            "    animation: none !important;\n"
            "    transition: none !important;\n"
            "  }\n"
            "}"
        )
        all_css = "\n".join(font_css + self.styles + [reduced_css])
        defs_xml = "<defs>\n" + "\n".join(self.defs) + "\n</defs>" if self.defs else ""
        card_frame = (
            f'<rect x="1" y="1" width="{self.width - 2}" height="{self.height - 2}" '
            f'rx="{self.radius}" fill="{esc(self.card_bg)}" stroke="{esc(self.border)}" stroke-width="1.5"/>'
            if self.card_bg
            else ""
        )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{self.width}" height="{self.height}" viewBox="0 0 {self.width} {self.height}" '
            f'role="img" aria-label="{esc(self.title)}">\n'
            f'<title>{esc(self.title)}</title>\n'
            f'<style>\n{all_css}\n</style>\n'
            f'{defs_xml}\n'
            f'{card_frame}\n'
            + "\n".join(self.body)
            + "\n</svg>\n"
        )


# ---------------------------------------------------------------------------
# GitHub Data Acquisition (GraphQL + Public REST/Calendar + Sample Fallback)
# ---------------------------------------------------------------------------


def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers=headers or REQUEST_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _http_post_json(url: str, payload: dict, headers: dict[str, str], timeout: int = 25) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_streaks(days: list[dict]) -> dict:
    """Compute total, current streak, longest streak and exact date ranges."""
    if not days:
        return {
            "total": 0,
            "current_streak": 0,
            "current_range": "—",
            "longest_streak": 0,
            "longest_range": "—",
            "busiest": {"date": date.today().isoformat(), "count": 0},
            "year_range": "—",
        }

    ordered = sorted(days, key=lambda d: d["date"])
    total = sum(d["count"] for d in ordered)
    busiest = max(ordered, key=lambda d: (d["count"], d["date"]))

    # Longest streak across the calendar
    best_len = 0
    best_start = best_end = ordered[0]["date"]
    cur_len = 0
    cur_start = ordered[0]["date"]
    for d in ordered:
        if d["count"] > 0:
            if cur_len == 0:
                cur_start = d["date"]
            cur_len += 1
            if cur_len >= best_len:
                best_len = cur_len
                best_start = cur_start
                best_end = d["date"]
        else:
            cur_len = 0

    # Current streak (allow today to be 0 if yesterday was active)
    idx = len(ordered) - 1
    if idx >= 0 and ordered[idx]["count"] == 0 and idx > 0 and ordered[idx - 1]["count"] > 0:
        idx -= 1
    curr_len = 0
    curr_end = ordered[idx]["date"] if idx >= 0 else ordered[-1]["date"]
    curr_start = curr_end
    while idx >= 0 and ordered[idx]["count"] > 0:
        curr_start = ordered[idx]["date"]
        curr_len += 1
        idx -= 1

    def fmt_span(d1: str, d2: str) -> str:
        a = datetime.strptime(d1, "%Y-%m-%d")
        b = datetime.strptime(d2, "%Y-%m-%d")
        if a.year != b.year:
            return f"{a.strftime('%b %d, %Y')} – {b.strftime('%b %d, %Y')}"
        return f"{a.strftime('%b %d')} – {b.strftime('%b %d, %Y')}"

    return {
        "total": total,
        "current_streak": curr_len,
        "current_range": fmt_span(curr_start, curr_end) if curr_len > 0 else "No active streak",
        "longest_streak": best_len,
        "longest_range": fmt_span(best_start, best_end) if best_len > 0 else "No contributions yet",
        "busiest": busiest,
        "year_range": fmt_span(ordered[0]["date"], ordered[-1]["date"]),
    }


def scrape_achievements(username: str) -> list[dict]:
    """Scrape earned achievements and tiers from GitHub profile; never crash on 404."""
    items: list[dict] = []
    seen: set[str] = set()
    urls = [
        f"https://github.com/{username}?tab=achievements",
        f"https://github.com/{username}",
    ]
    for url in urls:
        try:
            html = _http_get(url, headers={"User-Agent": REQUEST_HEADERS["User-Agent"]}).decode(
                "utf-8", errors="replace"
            )
        except Exception:
            continue

        # Parse achievement cards or links with optional tier badges
        blocks = re.findall(
            r'achievement=([a-z0-9-]+)(.*?)(?=achievement=[a-z0-9-]+|</details>|</div>\s*</div>)',
            html,
            flags=re.DOTALL,
        )
        for slug, frag in blocks:
            if slug in seen:
                continue
            seen.add(slug)
            tier_m = re.search(r'achievement-tier-label[^>]*>\s*(x\d+)\s*<', frag)
            tier = tier_m.group(1) if tier_m else "x1"
            items.append({"slug": slug, "name": slug.replace("-", " ").title(), "tier": tier, "unlocked": True})
        if items:
            break
    return items


def build_avatar_assets(avatar_url: str | None) -> dict:
    """Download avatar into Pillow, crop circle, and sample ~450 mosaic tiles."""
    img: Image.Image | None = None
    if avatar_url:
        try:
            raw = _http_get(avatar_url, headers={"User-Agent": REQUEST_HEADERS["User-Agent"]})
            img = Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception:
            img = None

    if img is None:
        # Procedural warm portrait fallback when offline
        img = Image.new("RGB", (240, 240), (22, 24, 29))
        draw = ImageDraw.Draw(img)
        draw.ellipse((14, 14, 226, 226), fill=(36, 39, 46), outline=(255, 138, 61), width=4)
        draw.ellipse((82, 54, 158, 130), fill=(255, 138, 61))
        draw.chord((48, 136, 192, 248), 180, 360, fill=(255, 212, 92))

    size = 240
    img = img.resize((size, size), Image.Resampling.LANCZOS)

    # Create circular-masked PNG for clean photo cross-fade
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    rgba = img.convert("RGBA")
    rgba.putalpha(mask)
    buf = io.BytesIO()
    rgba.save(buf, format="PNG")
    photo_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    # Sample ~450 tiles inside unit circle (grid step 10px over 240x240 gives ~449 tiles)
    tiles = []
    rng = random.Random(199399)
    half = size / 2.0
    radius = 109.0
    step = 10
    for py in range(12, size - 8, step):
        for px in range(12, size - 8, step):
            dx_c = px - half
            dy_c = py - half
            if dx_c * dx_c + dy_c * dy_c <= radius * radius:
                r, g, b = img.getpixel((px, py))
                angle = math.atan2(dy_c, dx_c) + rng.uniform(-0.7, 0.7)
                dist = rng.uniform(52, 132)
                tiles.append({
                    "px": px,
                    "py": py,
                    "color": f"#{r:02X}{g:02X}{b:02X}",
                    "sx": math.cos(angle) * dist,
                    "sy": math.sin(angle) * dist,
                    "rot": rng.uniform(-160, 160),
                    "delay": ((px + py) / (2.0 * size)) * 1.15 + rng.uniform(0, 0.35),
                })

    return {"photo_b64": photo_b64, "tiles": tiles[:460]}


def build_sample_data(username: str) -> dict:
    """Clearly labelled fallback dataset used only when offline/API unavailable."""
    today = date(2026, 12, 1)
    start = today - timedelta(days=364)
    rng = random.Random(42)
    days = []
    for i in range(365):
        d = start + timedelta(days=i)
        c = rng.choices([0, 1, 3, 6, 11], weights=[55, 18, 14, 8, 5])[0]
        days.append({"date": d.isoformat(), "count": c})
    weeks = [days[i : i + 7] for i in range(0, len(days), 7)]
    streaks = compute_streaks(days)
    return {
        "source": "sample",
        "source_label": "SAMPLE DATA (OFFLINE FALLBACK)",
        "username": username,
        "avatar_url": None,
        "followers": 4,
        "repos": 18,
        "stars": 0,
        "commits": 148,
        "prs": 12,
        "issues": 6,
        "contributed_to": 5,
        "years": 2.8,
        "created_at": "2024-02-03T05:46:52Z",
        "total_contributions": streaks["total"],
        "days": days,
        "weeks": weeks,
        "streaks": streaks,
        "languages": [
            {"name": "TypeScript", "bytes": 9840013, "pct": 54.3},
            {"name": "JavaScript", "bytes": 6660523, "pct": 36.7},
            {"name": "Python", "bytes": 1029930, "pct": 5.7},
            {"name": "CSS", "bytes": 339703, "pct": 1.9},
            {"name": "PLpgSQL", "bytes": 167574, "pct": 0.9},
            {"name": "Others", "bytes": 96845, "pct": 0.5},
        ],
        "achievements": [],
        "avatar": build_avatar_assets(None),
    }


def fetch_github_graphql(username: str, token: str) -> dict | None:
    query = """
    query($login: String!) {
      user(login: $login) {
        name
        avatarUrl(size: 400)
        createdAt
        followers { totalCount }
        repositories(ownerAffiliations: OWNER, isFork: false, first: 100, orderBy: {field: UPDATED_AT, direction: DESC}) {
          totalCount
          nodes {
            name
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoriesWithContributedCommits
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    headers = {
        **REQUEST_HEADERS,
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    res = _http_post_json("https://api.github.com/graphql", {"query": query, "variables": {"login": username}}, headers)
    user = (res.get("data") or {}).get("user")
    if not user:
        return None

    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days: list[dict] = []
    weeks: list[list[dict]] = []
    for wk in cal["weeks"]:
        w_days = [{"date": d["date"], "count": int(d["contributionCount"])} for d in wk["contributionDays"]]
        weeks.append(w_days)
        days.extend(w_days)

    repo_nodes = user["repositories"]["nodes"] or []
    stars = sum(int(r.get("stargazerCount", 0)) for r in repo_nodes)
    lang_bytes: dict[str, int] = {}
    for r in repo_nodes:
        for edge in (r.get("languages") or {}).get("edges") or []:
            nm = edge["node"]["name"]
            lang_bytes[nm] = lang_bytes.get(nm, 0) + int(edge["size"])

    languages = summarize_languages(lang_bytes)
    created_dt = datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    years = max(0.1, (datetime.now(timezone.utc) - created_dt).days / 365.25)
    streaks = compute_streaks(days)

    return {
        "source": "graphql",
        "source_label": "LIVE GITHUB GRAPHQL",
        "username": username,
        "avatar_url": user.get("avatarUrl"),
        "followers": int(user["followers"]["totalCount"]),
        "repos": int(user["repositories"]["totalCount"]),
        "stars": stars,
        "commits": int(cc["totalCommitContributions"]) + int(cc.get("restrictedContributionsCount", 0)),
        "prs": int(cc["totalPullRequestContributions"]),
        "issues": int(cc["totalIssueContributions"]),
        "contributed_to": int(cc["totalRepositoriesWithContributedCommits"]),
        "years": round(years, 1),
        "created_at": user["createdAt"],
        "total_contributions": int(cal["totalContributions"]),
        "days": days,
        "weeks": weeks,
        "streaks": streaks,
        "languages": languages,
        "achievements": scrape_achievements(username),
        "avatar": build_avatar_assets(user.get("avatarUrl")),
    }


def fetch_github_public_rest(username: str) -> dict | None:
    """Fetch public REST + contributions HTML fallback when GITHUB_TOKEN is unset."""
    user = json.loads(_http_get(f"https://api.github.com/users/{username}").decode("utf-8"))
    repos = json.loads(_http_get(f"https://api.github.com/users/{username}/repos?per_page=100&sort=updated").decode("utf-8"))
    contrib_html = _http_get(
        f"https://github.com/users/{username}/contributions",
        headers={"User-Agent": REQUEST_HEADERS["User-Agent"]},
    ).decode("utf-8", errors="replace")

    # Map tooltip id -> numeric count
    tip_counts: dict[str, int] = {}
    for cid, txt in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>', contrib_html):
        m = re.match(r"(\d+)\s+contribution", txt.strip())
        tip_counts[cid] = int(m.group(1)) if m else 0

    days_raw: list[dict] = []
    for tag in re.findall(r'<td[^>]*class="ContributionCalendar-day"[^>]*>', contrib_html):
        dm = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        im = re.search(r'id="([^"]+)"', tag)
        lm = re.search(r'data-level="(\d+)"', tag)
        if dm and im:
            cnt = tip_counts.get(im.group(1), int(lm.group(1)) if lm else 0)
            days_raw.append({"date": dm.group(1), "count": cnt})

    days_raw.sort(key=lambda d: d["date"])
    weeks = [days_raw[i : i + 7] for i in range(0, len(days_raw), 7)]

    lang_bytes: dict[str, int] = {}
    stars = 0
    for r in repos:
        stars += int(r.get("stargazers_count", 0))
        if r.get("fork"):
            continue
        try:
            ldata = json.loads(_http_get(r["languages_url"]).decode("utf-8"))
            for k, v in ldata.items():
                lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
        except Exception:
            pass

    prs = issues = 0
    try:
        pr_res = json.loads(_http_get(f"https://api.github.com/search/issues?q=author:{username}+type:pr").decode("utf-8"))
        prs = int(pr_res.get("total_count", 0))
        iss_res = json.loads(_http_get(f"https://api.github.com/search/issues?q=author:{username}+type:issue").decode("utf-8"))
        issues = int(iss_res.get("total_count", 0))
    except Exception:
        pass

    created_dt = datetime.fromisoformat(user["created_at"].replace("Z", "+00:00"))
    years = max(0.1, (datetime.now(timezone.utc) - created_dt).days / 365.25)
    streaks = compute_streaks(days_raw)
    total_m = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", contrib_html)
    total_contrib = int(total_m.group(1).replace(",", "")) if total_m else streaks["total"]

    return {
        "source": "public_rest",
        "source_label": "LIVE PUBLIC GITHUB DATA",
        "username": username,
        "avatar_url": user.get("avatar_url"),
        "followers": int(user.get("followers", 0)),
        "repos": int(user.get("public_repos", len(repos))),
        "stars": stars,
        "commits": total_contrib,
        "prs": prs,
        "issues": issues,
        "contributed_to": len([r for r in repos if not r.get("fork")]),
        "years": round(years, 1),
        "created_at": user["created_at"],
        "total_contributions": total_contrib,
        "days": days_raw,
        "weeks": weeks,
        "streaks": streaks,
        "languages": summarize_languages(lang_bytes),
        "achievements": scrape_achievements(username),
        "avatar": build_avatar_assets(user.get("avatar_url")),
    }


def summarize_languages(lang_bytes: dict[str, int]) -> list[dict]:
    if not lang_bytes:
        return [{"name": "TypeScript", "bytes": 1, "pct": 100.0}]
    total = sum(lang_bytes.values())
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: -kv[1])
    top5 = sorted_langs[:5]
    others_bytes = sum(v for _, v in sorted_langs[5:])
    out = [{"name": k, "bytes": v, "pct": round((v / total) * 100.0, 1)} for k, v in top5]
    if others_bytes > 0:
        out.append({"name": "Others", "bytes": others_bytes, "pct": round((others_bytes / total) * 100.0, 1)})
    return out


def fetch_profile_data(username: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        try:
            data = fetch_github_graphql(username, token)
            if data:
                return data
        except Exception as exc:
            print(f"[warn] GraphQL fetch failed, trying public REST: {exc}")
    try:
        data = fetch_github_public_rest(username)
        if data:
            return data
    except Exception as exc:
        print(f"[warn] Public REST fetch failed, using sample fallback: {exc}")
    return build_sample_data(username)


# ---------------------------------------------------------------------------
# Card 1: Header (Mosaic Avatar + Halo + Orbit + Typewriter + Metrics)
# ---------------------------------------------------------------------------


def render_header_card(data: dict) -> str:
    svg = SvgCanvas(1280, 440, f"{PROFILE['name']} — GitHub Profile Header")
    cx, cy = 235.0, 220.0
    av_r = 108.0

    svg.add_style("""
    @keyframes hdr-tile {
      0%, 10% {
        transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(0.45);
        opacity: 0;
      }
      24%, 64% {
        transform: translate(0px, 0px) rotate(0deg) scale(1);
        opacity: 1;
      }
      76%, 86% {
        transform: translate(0px, 0px) rotate(0deg) scale(1);
        opacity: 0;
      }
      96%, 100% {
        transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(0.45);
        opacity: 0;
      }
    }
    @keyframes hdr-photo {
      0%, 22% { opacity: 0; transform: scale(0.96); }
      30%, 78% { opacity: 1; transform: scale(1); }
      88%, 100% { opacity: 0; transform: scale(0.96); }
    }
    @keyframes hdr-scan {
      0%, 30% { transform: translateY(-230px); opacity: 0; }
      36%, 48% { opacity: 0.9; }
      56% { transform: translateY(230px); opacity: 0; }
      100% { transform: translateY(230px); opacity: 0; }
    }
    @keyframes hdr-pulse {
      0%, 100% { transform: scale(1); opacity: 0.95; }
      50% { transform: scale(1.25); opacity: 0.6; }
    }
    @keyframes hdr-blink {
      0%, 49% { opacity: 1; }
      50%, 100% { opacity: 0; }
    }
    .av-tile {
      transform-box: fill-box;
      transform-origin: center;
      animation: hdr-tile 14s cubic-bezier(0.22, 1, 0.36, 1) infinite;
      animation-delay: var(--d);
    }
    .av-photo {
      transform-box: fill-box;
      transform-origin: center;
      animation: hdr-photo 14s ease-in-out infinite;
    }
    .av-scan {
      animation: hdr-scan 14s ease-in-out infinite;
    }
    .status-dot {
      transform-box: fill-box;
      transform-origin: center;
      animation: hdr-pulse 2.4s ease-in-out infinite;
    }
    .cursor-blk {
      animation: hdr-blink 0.95s steps(1, end) infinite;
    }
    """)

    # Gradients & clips
    svg.add_def(
        f'<linearGradient id="hdr-ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" stop-color="{TANGERINE}"/>'
        f'<stop offset="50%" stop-color="{BUTTER}"/>'
        f'<stop offset="100%" stop-color="{SAGE}"/>'
        f'</linearGradient>'
        f'<linearGradient id="hdr-scan-grad" x1="0%" y1="0%" x2="0%" y2="100%">'
        f'<stop offset="0%" stop-color="{TEXT}" stop-opacity="0"/>'
        f'<stop offset="50%" stop-color="{BUTTER}" stop-opacity="0.55"/>'
        f'<stop offset="100%" stop-color="{TEXT}" stop-opacity="0"/>'
        f'</linearGradient>'
        f'<radialGradient id="hdr-ambient" cx="50%" cy="50%" r="50%">'
        f'<stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.16"/>'
        f'<stop offset="100%" stop-color="{TANGERINE}" stop-opacity="0"/>'
        f'</radialGradient>'
        f'<clipPath id="hdr-av-clip"><circle cx="{cx}" cy="{cy}" r="{av_r}"/></clipPath>'
    )

    # Subtle ambient glow behind avatar
    svg.add(f'<circle cx="{cx}" cy="{cy}" r="195" fill="url(#hdr-ambient)"/>')

    # 52-bar weekly contribution halo
    weeks = data["weeks"][-52:]
    while len(weeks) < 52:
        weeks.insert(0, [])
    wk_totals = [sum(d["count"] for d in wk) for wk in weeks]
    wk_max = max(wk_totals) if wk_totals and max(wk_totals) > 0 else 1

    for i, total in enumerate(wk_totals):
        ang = math.radians(-90 + (360.0 / 52.0) * i)
        norm = min(1.0, math.sqrt(total / wk_max)) if total > 0 else 0.0
        bar_len = 7.0 + norm * 25.0
        r0 = 135.0
        r1 = r0 + bar_len
        x0 = cx + math.cos(ang) * r0
        y0 = cy + math.sin(ang) * r0
        x1 = cx + math.cos(ang) * r1
        y1 = cy + math.sin(ang) * r1
        if total == 0:
            col = HEAT_COLORS[0]
        else:
            idx = 1 + min(4, int(norm * 4.99))
            col = HEAT_COLORS[idx]
        svg.add(
            f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" '
            f'stroke="{col}" stroke-width="4.2" stroke-linecap="round"/>'
        )

    # Dashed orbit track + 8 orbiting tech logos
    orbit_r = 180.0
    svg.add(
        f'<circle cx="{cx}" cy="{cy}" r="{orbit_r}" fill="none" stroke="#2A2E36" '
        f'stroke-width="1.4" stroke-dasharray="5 6"/>'
    )
    orbit_items: list[str] = []
    icons = load_icons()
    for idx, slug in enumerate(PROFILE["orbit_icons"]):
        ang = math.radians(-90 + idx * (360.0 / len(PROFILE["orbit_icons"])))
        ox = cx + math.cos(ang) * orbit_r
        oy = cy + math.sin(ang) * orbit_r
        info = icons[slug]
        col = info["hex"]
        if rel_luminance(col) < 0.2:
            col = TEXT
        counter_rot = (
            f'<animateTransform attributeName="transform" type="rotate" from="0 {ox:.1f} {oy:.1f}" '
            f'to="-360 {ox:.1f} {oy:.1f}" dur="36s" repeatCount="indefinite"/>'
            if not STATIC_MODE else ""
        )
        sc = 18.0 / 24.0
        orbit_items.append(
            f'<g>'
            f'{counter_rot}'
            f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="15" fill="{BG_ELEVATED}" stroke="{BORDER}" stroke-width="1.5"/>'
            f'<g transform="translate({ox - 9:.2f},{oy - 9:.2f}) scale({sc:.5f})">'
            f'<path d="{esc(info["path"])}" fill="{esc(col)}"/></g>'
            f'</g>'
        )
    orbit_rot = (
        f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
        f'to="360 {cx} {cy}" dur="36s" repeatCount="indefinite"/>'
        if not STATIC_MODE else ""
    )
    svg.add(f'<g>{orbit_rot}' + "".join(orbit_items) + "</g>")

    # Spinning tangerine-butter-sage gradient ring
    ring_anim = (
        f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
        f'to="360 {cx} {cy}" dur="9s" repeatCount="indefinite"/>'
        if not STATIC_MODE else ""
    )
    svg.add(
        f'<circle cx="{cx}" cy="{cy}" r="122" fill="none" stroke="url(#hdr-ring-grad)" '
        f'stroke-width="4.5" stroke-dasharray="280 50 160 40" stroke-linecap="round">{ring_anim}</circle>'
    )
    svg.add(f'<circle cx="{cx}" cy="{cy}" r="{av_r + 2}" fill="#14161A" stroke="{BORDER}" stroke-width="1"/>')

    # Avatar mosaic tiles + cross-fading portrait + light scan sweep
    av = data["avatar"]
    scale_f = (av_r * 2.0) / 240.0
    av_x0 = cx - av_r
    av_y0 = cy - av_r

    if not STATIC_MODE:
        tile_rects = []
        for t in av["tiles"]:
            tx = av_x0 + t["px"] * scale_f - 4.2
            ty = av_y0 + t["py"] * scale_f - 4.2
            tile_rects.append(
                f'<rect class="av-tile" x="{tx:.1f}" y="{ty:.1f}" width="8.6" height="8.6" rx="2.2" '
                f'fill="{t["color"]}" style="--dx:{t["sx"]:.1f}px;--dy:{t["sy"]:.1f}px;'
                f'--r:{t["rot"]:.1f}deg;--d:{t["delay"]:.2f}s"/>'
            )
        svg.add(f'<g clip-path="url(#hdr-av-clip)">' + "".join(tile_rects) + "</g>")

    photo_cls = "" if STATIC_MODE else ' class="av-photo"'
    svg.add(
        f'<g clip-path="url(#hdr-av-clip)">'
        f'<image{photo_cls} href="data:image/png;base64,{av["photo_b64"]}" '
        f'x="{av_x0:.1f}" y="{av_y0:.1f}" width="{av_r * 2:.1f}" height="{av_r * 2:.1f}"/>'
    )
    if not STATIC_MODE:
        svg.add(
            f'<rect class="av-scan" x="{av_x0:.1f}" y="{cy - 20:.1f}" '
            f'width="{av_r * 2:.1f}" height="42" fill="url(#hdr-scan-grad)"/>'
        )
    svg.add("</g>")

    # Status bubble bottom-right of avatar
    st_text = PROFILE["status"]
    st_w = measure_text(st_text, "Fragment Mono", 400, 11.5) + 34
    st_x = cx - st_w / 2.0
    st_y = 326.0
    svg.add(f'<rect x="{st_x:.1f}" y="{st_y:.1f}" width="{st_w:.1f}" height="28" rx="14" fill="#15171C" stroke="{BORDER}" stroke-width="1.4"/>')
    dot_cls = "" if STATIC_MODE else "status-dot"
    svg.add(f'<circle cx="{st_x + 15:.1f}" cy="{st_y + 14:.1f}" r="4.5" fill="{SAGE}" class="{dot_cls}"/>')
    svg.text(st_x + 26, st_y + 18, st_text, family="Fragment Mono", weight=400, size=11.5, fill=TEXT)

    # Right side info column
    rx = 475.0
    svg.text(rx, 64, "~/github", family="Fragment Mono", weight=400, size=14, fill=TANGERINE)
    w_gh = measure_text("~/github ", "Fragment Mono", 400, 14)
    svg.text(rx + w_gh, 64, "$ whoami", family="Fragment Mono", weight=400, size=14, fill=SAGE)

    # Source label pill top-right
    src_txt = data["source_label"]
    src_w = measure_text(src_txt, "Fragment Mono", 400, 10.5) + 22
    svg.add(f'<rect x="{1240 - src_w:.1f}" y="44" width="{src_w:.1f}" height="24" rx="12" fill="{BG_PILL}" stroke="{BORDER}"/>')
    svg.text(1240 - src_w / 2.0, 60, src_txt, family="Fragment Mono", weight=400, size=10.5, fill=MUTED, anchor="middle")

    # Name in Bricolage 800 at 70px
    svg.text(rx, 134, PROFILE["name"], family="Bricolage Grotesque", weight=800, size=70, fill=TEXT)

    # Monospace typewriter cycling 4 roles with tangerine block cursor
    roles = PROFILE["roles"]
    char_w = measure_text("M", "Fragment Mono", 400, 20)
    ty_y = 180.0
    svg.text(rx, ty_y, ">", family="Fragment Mono", weight=400, size=20, fill=BUTTER)
    type_x = rx + char_w * 1.6

    if STATIC_MODE:
        role = roles[0]
        svg.text(type_x, ty_y, role, family="Fragment Mono", weight=400, size=20, fill=TANGERINE)
        cur_x = type_x + len(role) * char_w + 7
        svg.add(f'<rect x="{cur_x:.1f}" y="{ty_y - 16:.1f}" width="11" height="21" rx="2" fill="{TANGERINE}"/>')
    else:
        total_dur = 16.0
        slot_dur = total_dur / len(roles)
        for i, role in enumerate(roles):
            svg.track(role, "Fragment Mono", 400)
            full_w = len(role) * char_w + 6
            t0 = (i * slot_dur) / total_dur
            t1 = ((i * slot_dur) + 1.2) / total_dur
            t2 = (((i + 1) * slot_dur) - 0.5) / total_dur
            t3 = min(0.999, ((i + 1) * slot_dur) / total_dur)
            cid = f"role-clip-{i}"
            svg.add_def(
                f'<clipPath id="{cid}"><rect x="{type_x:.1f}" y="{ty_y - 22:.1f}" width="0" height="30">'
                f'<animate attributeName="width" dur="{total_dur}s" repeatCount="indefinite" '
                f'keyTimes="0;{t0:.4f};{t1:.4f};{t2:.4f};{t3:.4f};1" '
                f'values="0;0;{full_w:.1f};{full_w:.1f};0;0"/>'
                f'</rect></clipPath>'
            )
            svg.add(
                f'<text x="{type_x:.1f}" y="{ty_y:.1f}" clip-path="url(#{cid})" '
                f'font-family="&#39;Fragment Mono&#39;, monospace" font-size="20" fill="{TANGERINE}">{esc(role)}</text>'
            )

        # Synchronized cursor tracking the active role length with a crisp breathing gap
        kt = ["0"]
        xv = [f"{type_x + 4:.1f}"]
        for i, role in enumerate(roles):
            full_x = type_x + len(role) * char_w + 7
            t0 = (i * slot_dur) / total_dur
            t1 = ((i * slot_dur) + 1.2) / total_dur
            t2 = (((i + 1) * slot_dur) - 0.5) / total_dur
            t3 = min(0.999, ((i + 1) * slot_dur) / total_dur)
            if t0 > 0:
                kt.append(f"{t0:.4f}")
                xv.append(f"{type_x + 4:.1f}")
            kt.extend([f"{t1:.4f}", f"{t2:.4f}", f"{t3:.4f}"])
            xv.extend([f"{full_x:.1f}", f"{full_x:.1f}", f"{type_x + 4:.1f}"])
        kt.append("1")
        xv.append(f"{type_x + 4:.1f}")
        svg.add(
            f'<rect class="cursor-blk" x="{type_x + 4:.1f}" y="{ty_y - 16:.1f}" width="11" height="21" rx="2" fill="{TANGERINE}">'
            f'<animate attributeName="x" dur="{total_dur}s" repeatCount="indefinite" '
            f'keyTimes="{";".join(kt)}" values="{";".join(xv)}"/>'
            f'</rect>'
        )

    # Location, college and learning lines with drawn icons
    info_rows = [
        ("pin", BLUSH, PROFILE["location"]),
        ("graduation", BUTTER, PROFILE["college"]),
        ("sparkles", SAGE, PROFILE["learning"]),
    ]
    for idx, (ic, col, txt) in enumerate(info_rows):
        iy = 224.0 + idx * 30.0
        svg.icon(ic, rx, iy - 13, 16, col)
        svg.text(rx + 25, iy, txt, family="Bricolage Grotesque", weight=500, size=14.5, fill=TEXT if idx < 2 else MUTED)

    # Bottom 4 metric boxes (followers, stars, repos, yearly contributions)
    metrics = [
        ("FOLLOWERS", fmt_num(data["followers"]), TANGERINE),
        ("STARS", fmt_num(data["stars"]), BUTTER),
        ("PUBLIC REPOS", fmt_num(data["repos"]), SAGE),
        ("YEARLY CONTRIBS", fmt_num(data["total_contributions"]), BLUSH),
    ]
    box_w = 178.0
    gap = 14.0
    by = 324.0
    for idx, (lbl, val, acc) in enumerate(metrics):
        bx = rx + idx * (box_w + gap)
        svg.add(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{box_w:.1f}" height="76" rx="12" fill="{BG_ELEVATED}" stroke="{BORDER}" stroke-width="1.2"/>')
        svg.add(f'<rect x="{bx + 14:.1f}" y="{by + 12:.1f}" width="24" height="3" rx="1.5" fill="{acc}"/>')
        svg.text(bx + 14, by + 44, val, family="Bricolage Grotesque", weight=800, size=24, fill=TEXT)
        svg.text(bx + 14, by + 63, lbl, family="Fragment Mono", weight=400, size=10.5, fill=MUTED)

    return svg.render()


# ---------------------------------------------------------------------------
# Card 2: About Chat App
# ---------------------------------------------------------------------------


def render_about_card() -> str:
    svg = SvgCanvas(1280, 650, f"About {PROFILE['name']} — Chat View")

    # Header bar
    svg.add(f'<rect x="1" y="1" width="1278" height="76" rx="18" fill="#15171C"/>')
    svg.add(f'<rect x="1" y="56" width="1278" height="22" fill="#15171C"/>')
    svg.add(f'<line x1="1" y1="78" x2="1279" y2="78" stroke="{BORDER}" stroke-width="1.5"/>')

    # Mini avatar + online dot
    svg.add(f'<circle cx="48" cy="40" r="20" fill="#21242B" stroke="{TANGERINE}" stroke-width="2"/>')
    svg.text(48, 46, "KH", family="Bricolage Grotesque", weight=800, size=14, fill=TEXT, anchor="middle")
    svg.add(f'<circle cx="62" cy="54" r="6" fill="#15171C"/>')
    svg.add(f'<circle cx="62" cy="54" r="4.5" fill="{SAGE}"/>')

    svg.text(82, 36, PROFILE["name"], family="Bricolage Grotesque", weight=700, size=17, fill=TEXT)
    svg.text(82, 56, "online · usually replies in a commit", family="Fragment Mono", weight=400, size=12, fill=SAGE)

    pill_txt = f"@{PROFILE['username']} · Dark Elite Creations"
    pw = measure_text(pill_txt, "Fragment Mono", 400, 11.5) + 26
    svg.add(f'<rect x="{1250 - pw:.1f}" y="25" width="{pw:.1f}" height="28" rx="14" fill="{BG_PILL}" stroke="{BORDER}"/>')
    svg.text(1250 - pw / 2.0, 43, pill_txt, family="Fragment Mono", weight=400, size=11.5, fill=MUTED, anchor="middle")

    svg.add_style("""
    @keyframes dot-bounce {
      0%, 80%, 100% { transform: translateY(0); opacity: 0.45; }
      40% { transform: translateY(-4px); opacity: 1; }
    }
    .tdot-1 { animation: dot-bounce 0.9s infinite 0.0s; }
    .tdot-2 { animation: dot-bounce 0.9s infinite 0.15s; }
    .tdot-3 { animation: dot-bounce 0.9s infinite 0.30s; }
    """)

    loop_dur = 22.0
    y_cursor = 100.0
    msg_slots: list[dict] = []

    for i, (side, msg) in enumerate(PROFILE["chat"]):
        lines = wrap_text(msg, 670, "Bricolage Grotesque", 500, 14.5, max_lines=2)
        max_lw = max(measure_text(ln, "Bricolage Grotesque", 500, 14.5) for ln in lines)
        bw = max(210.0, max_lw + 38.0)
        bh = 24.0 + len(lines) * 21.0
        bx = 38.0 if side == "in" else 1242.0 - bw
        by = y_cursor
        msg_slots.append({"idx": i, "side": side, "lines": lines, "bw": bw, "bh": bh, "bx": bx, "by": by})
        y_cursor += bh + 18.0

    # Keyframes per message & typing indicator
    css_parts: list[str] = []
    for s in msg_slots:
        i = s["idx"]
        t_type_start = (i * 2.1) / loop_dur
        t_type_end = (i * 2.1 + 0.85) / loop_dur
        t_pop = (i * 2.1 + 0.90) / loop_dur
        t_hold_end = 0.89
        t_fade = 0.96

        css_parts.append(
            f"@keyframes msg-in-{i} {{\n"
            f"  0%, {t_type_end * 100:.2f}% {{ opacity: 0; transform: translateY(10px) scale(0.96); }}\n"
            f"  {t_pop * 100:.2f}%, {t_hold_end * 100:.2f}% {{ opacity: 1; transform: translateY(0) scale(1); }}\n"
            f"  {t_fade * 100:.2f}%, 100% {{ opacity: 0; transform: translateY(-6px) scale(0.98); }}\n"
            f"}}\n"
            f"@keyframes type-in-{i} {{\n"
            f"  0%, {max(0.0, t_type_start - 0.005) * 100:.2f}% {{ opacity: 0; }}\n"
            f"  {(t_type_start + 0.005) * 100:.2f}%, {(t_type_end - 0.005) * 100:.2f}% {{ opacity: 1; }}\n"
            f"  {t_type_end * 100:.2f}%, 100% {{ opacity: 0; }}\n"
            f"}}\n"
            f".chat-msg-{i} {{ transform-box: fill-box; transform-origin: {'left' if s['side'] == 'in' else 'right'} center; "
            f"animation: msg-in-{i} {loop_dur}s cubic-bezier(0.22, 1, 0.36, 1) infinite; }}\n"
            f".chat-type-{i} {{ animation: type-in-{i} {loop_dur}s linear infinite; }}"
        )

    if not STATIC_MODE:
        svg.add_style("\n".join(css_parts))

    for s in msg_slots:
        i = s["idx"]
        side = s["side"]
        is_out = side == "out"
        bg = TANGERINE if is_out else "#1B1E24"
        fg = INK_DARK if is_out else TEXT
        stroke = "#FF9E5E" if is_out else BORDER

        # Bouncing 3-dot typing indicator in matching corner
        if not STATIC_MODE:
            tx = 38.0 if not is_out else 1242.0 - 66.0
            ty = s["by"] + 6.0
            dot_col = TANGERINE if is_out else MUTED
            svg.add(
                f'<g class="chat-type-{i}">'
                f'<rect x="{tx:.1f}" y="{ty:.1f}" width="66" height="32" rx="16" fill="#1B1E24" stroke="{BORDER}"/>'
                f'<circle class="tdot-1" cx="{tx + 20:.1f}" cy="{ty + 16:.1f}" r="3.4" fill="{dot_col}"/>'
                f'<circle class="tdot-2" cx="{tx + 33:.1f}" cy="{ty + 16:.1f}" r="3.4" fill="{dot_col}"/>'
                f'<circle class="tdot-3" cx="{tx + 46:.1f}" cy="{ty + 16:.1f}" r="3.4" fill="{dot_col}"/>'
                f'</g>'
            )

        cls_wrap = "" if STATIC_MODE else f' class="chat-msg-{i}"'
        svg.add(f'<g{cls_wrap}>')
        svg.add(
            f'<rect x="{s["bx"]:.1f}" y="{s["by"]:.1f}" width="{s["bw"]:.1f}" height="{s["bh"]:.1f}" '
            f'rx="16" fill="{bg}" stroke="{stroke}" stroke-width="1"/>'
        )
        for li, line in enumerate(s["lines"]):
            svg.text(
                s["bx"] + 19,
                s["by"] + 27 + li * 21,
                line,
                family="Bricolage Grotesque",
                weight=700 if is_out else 500,
                size=14.5,
                fill=fg,
            )
        svg.add("</g>")

    return svg.render()


# ---------------------------------------------------------------------------
# Card 3: Tech Stack — 36 Glossy 3D Spheres on 3 Tilted 3D Rings
# ---------------------------------------------------------------------------


def render_tech_stack_card() -> str:
    svg = SvgCanvas(1280, 540, "Tech Stack — 36 Tools in 3D Orbit")
    icons = load_icons()

    svg.text(36, 46, "TECH STACK", family="Fragment Mono", weight=400, size=12, fill=TANGERINE)
    svg.text(36, 76, "36 Tools Across 3 Tilted 3D Rings", family="Bricolage Grotesque", weight=700, size=24, fill=TEXT)
    svg.text(1244, 58, "GLOSSY CREAM SPHERES · REAL BRAND PATHS", family="Fragment Mono", weight=400, size=11, fill=MUTED, anchor="end")

    # Glossy cream radial gradient + rim + drop shadow shared across all 36 spheres
    svg.add_def(
        '<radialGradient id="cream-ball" cx="34%" cy="28%" r="72%">'
        '<stop offset="0%" stop-color="#FFFFFF"/>'
        '<stop offset="48%" stop-color="#F1EAE0"/>'
        '<stop offset="82%" stop-color="#D2C8B8"/>'
        '<stop offset="100%" stop-color="#B7AD9E"/>'
        '</radialGradient>'
        '<radialGradient id="ball-shadow" cx="50%" cy="50%" r="50%">'
        '<stop offset="0%" stop-color="#000000" stop-opacity="0.55"/>'
        '<stop offset="100%" stop-color="#000000" stop-opacity="0"/>'
        '</radialGradient>'
    )

    centers = [235.0, 640.0, 1045.0]
    cy = 278.0
    rx, ry = 160.0, 68.0
    tilts = [-13.0, 11.0, -13.0]

    for r_idx, ring in enumerate(PROFILE["rings"]):
        cx = centers[r_idx]
        tilt = tilts[r_idx]
        col = ring["color"]
        tools = ring["tools"]
        dur = ring["dur"]
        direction = ring["dir"]

        # Ring title above each tilted ellipse
        svg.text(cx, 118, ring["title"], family="Fragment Mono", weight=400, size=12.5, fill=col, anchor="middle")

        # Clip paths in rotated ring coordinate space: back half (y <= cy) vs front half (y >= cy)
        svg.add_def(
            f'<clipPath id="clip-back-{r_idx}">'
            f'<rect x="{cx - 230:.1f}" y="{cy - 170:.1f}" width="460" height="170"/>'
            f'</clipPath>'
            f'<clipPath id="clip-front-{r_idx}">'
            f'<rect x="{cx - 230:.1f}" y="{cy:.1f}" width="460" height="170"/>'
            f'</clipPath>'
        )

        # Build animated spheres inside a reusable <g> in <defs> so back/front halves share motion cleanly
        n_tools = len(tools)
        steps = 24
        balls_xml: list[str] = []

        for t_idx, (slug, label) in enumerate(tools):
            phase0 = (t_idx / n_tools) * 2.0 * math.pi
            pts_x: list[float] = []
            pts_y: list[float] = []
            scales: list[str] = []
            opacs: list[str] = []
            key_times: list[str] = []

            for s in range(steps + 1):
                frac = s / steps
                ang = phase0 + direction * frac * 2.0 * math.pi
                px = cx + rx * math.cos(ang)
                py = cy + ry * math.sin(ang)
                depth = math.sin(ang)  # -1 = far back, +1 = closest front
                sc = 0.68 + 0.44 * ((depth + 1.0) / 2.0)
                op = 0.44 + 0.56 * ((depth + 1.0) / 2.0)
                pts_x.append(f"{px:.1f}")
                pts_y.append(f"{py:.1f}")
                scales.append(f"{sc:.3f} {sc:.3f}")
                opacs.append(f"{op:.3f}")
                key_times.append(f"{frac:.4f}")

            kt_str = ";".join(key_times)
            info = icons[slug]
            brand_col = darken_for_cream(info["hex"])

            # Counter-tilt icon so ball remains upright relative to card
            ball_core = (
                f'<ellipse cx="0" cy="21" rx="15" ry="5" fill="url(#ball-shadow)"/>'
                f'<circle cx="0" cy="0" r="19" fill="url(#cream-ball)" stroke="#8F8679" stroke-width="0.9"/>'
                f'<ellipse cx="-6.5" cy="-7.5" rx="7" ry="4" transform="rotate(-25 -6.5 -7.5)" fill="#FFFFFF" opacity="0.65"/>'
                f'<g transform="rotate({-tilt}) translate(-10,-10) scale(0.8333)">'
                f'<path d="{esc(info["path"])}" fill="{esc(brand_col)}"/>'
                f'</g>'
            )

            if STATIC_MODE:
                px0, py0 = float(pts_x[0]), float(pts_y[0])
                sc0 = scales[0].split()[0]
                op0 = opacs[0]
                balls_xml.append(
                    f'<g transform="translate({px0:.1f},{py0:.1f}) scale({sc0})" opacity="{op0}">{ball_core}</g>'
                )
            else:
                path_d = "M " + " L ".join(f"{x},{y}" for x, y in zip(pts_x, pts_y)) + " Z"
                balls_xml.append(
                    f'<g>'
                    f'<animateMotion dur="{dur}s" repeatCount="indefinite" path="{path_d}"/>'
                    f'<animate attributeName="opacity" dur="{dur}s" repeatCount="indefinite" keyTimes="{kt_str}" values="{";".join(opacs)}"/>'
                    f'<g>'
                    f'<animateTransform attributeName="transform" type="scale" dur="{dur}s" repeatCount="indefinite" keyTimes="{kt_str}" values="{";".join(scales)}"/>'
                    f'{ball_core}'
                    f'</g>'
                    f'</g>'
                )

        gid = f"ring-items-{r_idx}"
        svg.add_def(f'<g id="{gid}">\n' + "\n".join(balls_xml) + "\n</g>")

        # Tilted ring container: back track -> back balls -> center core -> front track -> front balls
        svg.add(f'<g transform="rotate({tilt} {cx} {cy})">')
        # Back track arc
        svg.add(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{BORDER}" '
            f'stroke-width="2" stroke-dasharray="4 6" clip-path="url(#clip-back-{r_idx})"/>'
        )
        # Back-half balls
        svg.add(f'<use href="#{gid}" clip-path="url(#clip-back-{r_idx})"/>')
        # Center ring core hub
        svg.add(
            f'<g transform="rotate({-tilt} {cx} {cy})">'
            f'<circle cx="{cx}" cy="{cy}" r="36" fill="{BG_ELEVATED}" stroke="{col}" stroke-opacity="0.55" stroke-width="1.6"/>'
            f'<text x="{cx}" y="{cy + 4:.1f}" font-family="&#39;Bricolage Grotesque&#39;, sans-serif" '
            f'font-weight="800" font-size="16" fill="{col}" text-anchor="middle">12</text>'
            f'<text x="{cx}" y="{cy + 18:.1f}" font-family="&#39;Fragment Mono&#39;, monospace" '
            f'font-size="9.5" fill="{MUTED}" text-anchor="middle">TOOLS</text>'
            f'</g>'
        )
        svg.track("12", "Bricolage Grotesque", 800)
        svg.track("TOOLS", "Fragment Mono", 400)
        # Front track arc
        svg.add(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{col}" '
            f'stroke-opacity="0.45" stroke-width="2" clip-path="url(#clip-front-{r_idx})"/>'
        )
        # Front-half balls
        svg.add(f'<use href="#{gid}" clip-path="url(#clip-front-{r_idx})"/>')
        svg.add("</g>")

        # Crisp 3-line readable legend directly beneath each ring (hmtx-checked inside 376px box)
        names = [lbl for _, lbl in tools]
        rows = [" · ".join(names[0:4]), " · ".join(names[4:8]), " · ".join(names[8:12])]
        box_w = 376.0
        svg.add(f'<rect x="{cx - box_w / 2:.1f}" y="416" width="{box_w:.1f}" height="92" rx="12" fill="{BG_ELEVATED}" stroke="{BORDER}"/>')
        for r_line_i, row_txt in enumerate(rows):
            fsize = 10.5
            while measure_text(row_txt, "Fragment Mono", 400, fsize) > box_w - 28 and fsize > 8.0:
                fsize -= 0.4
            svg.text(
                cx,
                442 + r_line_i * 22,
                row_txt,
                family="Fragment Mono",
                weight=400,
                size=round(fsize, 1),
                fill=TEXT if r_line_i != 1 else MUTED,
                anchor="middle",
            )

    return svg.render()


# ---------------------------------------------------------------------------
# Card 4a: GitHub Stats (Isometric 3D Bars + Flipping Gold Rank Coin)
# ---------------------------------------------------------------------------


def compute_rank(data: dict) -> str:
    score = (
        data["commits"] * 1.0
        + data["prs"] * 4.0
        + data["issues"] * 2.0
        + data["stars"] * 5.0
        + data["followers"] * 4.0
        + data["repos"] * 3.0
    )
    if score >= 1200:
        return "S"
    if score >= 700:
        return "A+"
    if score >= 350:
        return "A"
    if score >= 180:
        return "A-"
    if score >= 90:
        return "B+"
    return "B"


def render_stats_half_card(data: dict) -> str:
    svg = SvgCanvas(630, 380, "GitHub Stats — Isometric 3D Bars & Rank Coin")

    svg.text(28, 42, "GITHUB STATS", family="Fragment Mono", weight=400, size=11.5, fill=TANGERINE)
    svg.text(28, 70, "Engineering Output", family="Bricolage Grotesque", weight=700, size=22, fill=TEXT)

    svg.add_style("""
    @keyframes coin-flip {
      0%, 74% { transform: rotateY(0deg); }
      87% { transform: rotateY(180deg); }
      100% { transform: rotateY(360deg); }
    }
    .rank-coin {
      transform-box: fill-box;
      transform-origin: center;
      animation: coin-flip 6s ease-in-out infinite;
    }
    """)

    # Isometric floor platform
    svg.add(
        f'<polygon points="36,292 246,244 432,292 222,340" fill="#15171C" stroke="{BORDER}" stroke-width="1.2"/>'
    )
    for frac in (0.25, 0.5, 0.75):
        lx1 = 36 + (246 - 36) * frac
        ly1 = 292 + (244 - 292) * frac
        lx2 = 222 + (432 - 222) * frac
        ly2 = 340 + (292 - 340) * frac
        svg.add(f'<line x1="{lx1:.1f}" y1="{ly1:.1f}" x2="{lx2:.1f}" y2="{ly2:.1f}" stroke="#20232A" stroke-width="1"/>')

    # 5 Log-scaled isometric 3D bars
    bars = [
        ("Commits", data["commits"], 500, TANGERINE),
        ("PRs", data["prs"], 80, BUTTER),
        ("Issues", data["issues"], 60, BLUSH),
        ("Stars", data["stars"], 50, "#F6B951"),
        ("Repos", data["repos"], 40, SAGE),
    ]
    bw = 26.0
    dx, dy = 14.0, 8.0
    max_h = 152.0

    for i, (lbl, val, cap, col) in enumerate(bars):
        bx = 64.0 + i * 74.0
        base_y = 294.0
        h = 18.0 if val <= 0 else max(22.0, min(max_h, (math.log1p(val) / math.log1p(cap)) * max_h))
        top_col = mix_hex(col, "#FFFFFF", 0.25)
        right_col = mix_hex(col, "#000000", 0.35)

        if STATIC_MODE:
            ty = base_y - h
            svg.add(
                f'<polygon points="{bx:.1f},{ty:.1f} {bx + dx:.1f},{ty - dy:.1f} '
                f'{bx + bw + dx:.1f},{ty - dy:.1f} {bx + bw:.1f},{ty:.1f}" fill="{top_col}"/>'
                f'<polygon points="{bx:.1f},{ty:.1f} {bx + bw:.1f},{ty:.1f} '
                f'{bx + bw:.1f},{base_y:.1f} {bx:.1f},{base_y:.1f}" fill="{col}"/>'
                f'<polygon points="{bx + bw:.1f},{ty:.1f} {bx + bw + dx:.1f},{ty - dy:.1f} '
                f'{bx + bw + dx:.1f},{base_y - dy:.1f} {bx + bw:.1f},{base_y:.1f}" fill="{right_col}"/>'
            )
            svg.text(bx + bw / 2 + 5, ty - 14, fmt_num(val), family="Bricolage Grotesque", weight=800, size=14, fill=TEXT, anchor="middle")
        else:
            delay = i * 0.16
            top_pts_0 = f"{bx:.1f},{base_y:.1f} {bx + dx:.1f},{base_y - dy:.1f} {bx + bw + dx:.1f},{base_y - dy:.1f} {bx + bw:.1f},{base_y:.1f}"
            top_pts_1 = f"{bx:.1f},{base_y - h:.1f} {bx + dx:.1f},{base_y - h - dy:.1f} {bx + bw + dx:.1f},{base_y - h - dy:.1f} {bx + bw:.1f},{base_y - h:.1f}"
            fr_pts_0 = f"{bx:.1f},{base_y:.1f} {bx + bw:.1f},{base_y:.1f} {bx + bw:.1f},{base_y:.1f} {bx:.1f},{base_y:.1f}"
            fr_pts_1 = f"{bx:.1f},{base_y - h:.1f} {bx + bw:.1f},{base_y - h:.1f} {bx + bw:.1f},{base_y:.1f} {bx:.1f},{base_y:.1f}"
            sd_pts_0 = f"{bx + bw:.1f},{base_y:.1f} {bx + bw + dx:.1f},{base_y - dy:.1f} {bx + bw + dx:.1f},{base_y - dy:.1f} {bx + bw:.1f},{base_y:.1f}"
            sd_pts_1 = f"{bx + bw:.1f},{base_y - h:.1f} {bx + bw + dx:.1f},{base_y - h - dy:.1f} {bx + bw + dx:.1f},{base_y - dy:.1f} {bx + bw:.1f},{base_y:.1f}"

            svg.add(
                f'<polygon points="{top_pts_0}" fill="{top_col}">'
                f'<animate attributeName="points" dur="0.9s" begin="{delay:.2f}s" fill="freeze" from="{top_pts_0}" to="{top_pts_1}"/></polygon>'
                f'<polygon points="{fr_pts_0}" fill="{col}">'
                f'<animate attributeName="points" dur="0.9s" begin="{delay:.2f}s" fill="freeze" from="{fr_pts_0}" to="{fr_pts_1}"/></polygon>'
                f'<polygon points="{sd_pts_0}" fill="{right_col}">'
                f'<animate attributeName="points" dur="0.9s" begin="{delay:.2f}s" fill="freeze" from="{sd_pts_0}" to="{sd_pts_1}"/></polygon>'
            )
            val_y = base_y - h - 14
            svg.track(fmt_num(val), "Bricolage Grotesque", 800)
            svg.add(
                f'<text x="{bx + bw / 2 + 5:.1f}" y="{val_y:.1f}" font-family="&#39;Bricolage Grotesque&#39;, sans-serif" '
                f'font-weight="800" font-size="14" fill="{TEXT}" text-anchor="middle" opacity="0">{esc(fmt_num(val))}'
                f'<animate attributeName="opacity" from="0" to="1" dur="0.25s" begin="{delay + 0.72:.2f}s" fill="freeze"/>'
                f'</text>'
            )
        svg.text(bx + bw / 2 + 2, 355, lbl, family="Fragment Mono", weight=400, size=11, fill=MUTED, anchor="middle")

    # Gold 3D Rank Coin on right
    rank = compute_rank(data)
    ccx, ccy = 524.0, 200.0
    svg.add_def(
        '<linearGradient id="gold-coin" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#FFF2B8"/>'
        '<stop offset="45%" stop-color="#FFD45C"/>'
        '<stop offset="100%" stop-color="#B97B18"/>'
        '</linearGradient>'
        '<radialGradient id="gold-face" cx="35%" cy="30%" r="70%">'
        '<stop offset="0%" stop-color="#FFE896"/>'
        '<stop offset="65%" stop-color="#F2B83A"/>'
        '<stop offset="100%" stop-color="#AA6F14"/>'
        '</radialGradient>'
    )
    coin_cls = "" if STATIC_MODE else ' class="rank-coin"'
    svg.add(f'<g{coin_cls}>')
    svg.add(f'<circle cx="{ccx}" cy="{ccy}" r="66" fill="url(#gold-coin)" stroke="#FFF0B0" stroke-width="1.5"/>')
    svg.add(f'<circle cx="{ccx}" cy="{ccy}" r="56" fill="url(#gold-face)" stroke="#8F5C0D" stroke-width="2"/>')
    svg.add(f'<circle cx="{ccx}" cy="{ccy}" r="49" fill="none" stroke="#FFF1B8" stroke-opacity="0.45" stroke-dasharray="4 4"/>')
    svg.text(ccx, ccy + 14, rank, family="Bricolage Grotesque", weight=800, size=44, fill=INK_DARK, anchor="middle")
    svg.add("</g>")
    svg.text(ccx, 294, "DEV RANK", family="Fragment Mono", weight=400, size=11, fill=BUTTER, anchor="middle")
    svg.text(ccx, 314, f"{data['contributed_to']} repos active", family="Fragment Mono", weight=400, size=10.5, fill=MUTED, anchor="middle")

    return svg.render()


# ---------------------------------------------------------------------------
# Card 4b: Most Used Languages (Tilted 3D Donut + Legend)
# ---------------------------------------------------------------------------


def render_languages_half_card(data: dict) -> str:
    svg = SvgCanvas(630, 380, "Most Used Languages — 3D Donut")

    svg.text(28, 42, "LANGUAGES", family="Fragment Mono", weight=400, size=11.5, fill=BUTTER)
    svg.text(28, 70, "Codebase Breakdown", family="Bricolage Grotesque", weight=700, size=22, fill=TEXT)

    svg.add_style("""
    @keyframes slice-lift {
      0%, 20% { transform: translateY(0px); }
      45%, 70% { transform: translateY(-11px); }
      90%, 100% { transform: translateY(0px); }
    }
    .top-slice {
      animation: slice-lift 5.5s ease-in-out infinite;
    }
    """)

    langs = data["languages"][:6]
    total_b = max(1, sum(l["bytes"] for l in langs))
    cx, cy = 185.0, 210.0
    rx, ry = 120.0, 68.0
    irx, iry = 56.0, 31.0
    depth = 24.0

    # Compute start/end angles (radians) starting from front-right for dramatic 3D front extrusion
    cur_a = -math.pi * 0.65
    slices: list[dict] = []
    for idx, lg in enumerate(langs):
        span = max(0.08, (lg["bytes"] / total_b) * 2.0 * math.pi)
        slices.append({
            "idx": idx,
            "name": lg["name"],
            "pct": lg["pct"],
            "a0": cur_a,
            "a1": cur_a + span,
            "color": LANG_PALETTE[idx % len(LANG_PALETTE)],
        })
        cur_a += span

    # Helper for elliptical arc points
    def arc_pts(a0: float, a1: float, erx: float, ery: float, steps: int = 24, y_off: float = 0.0) -> list[tuple[float, float]]:
        return [
            (cx + erx * math.cos(a0 + (a1 - a0) * k / steps), cy + y_off + ery * math.sin(a0 + (a1 - a0) * k / steps))
            for k in range(steps + 1)
        ]

    # Soft shadow beneath donut
    svg.add(f'<ellipse cx="{cx}" cy="{cy + depth + 16:.1f}" rx="{rx + 6:.1f}" ry="{ry + 6:.1f}" fill="#050608" opacity="0.65"/>')

    # Painter's order: draw back slices first, front slices last
    def slice_depth_key(s: dict) -> float:
        mid = (s["a0"] + s["a1"]) / 2.0
        return math.sin(mid)

    for s in sorted(slices, key=slice_depth_key):
        is_top = s["idx"] == 0
        col = s["color"]
        wall_col = mix_hex(col, "#000000", 0.38)
        top_col = mix_hex(col, "#FFFFFF", 0.12)
        cls_attr = ' class="top-slice"' if (is_top and not STATIC_MODE) else ""
        drop_anim = ""
        if not STATIC_MODE and not is_top:
            dly = s["idx"] * 0.12
            drop_anim = (
                f'<animateTransform attributeName="transform" type="translate" '
                f'from="0 -26" to="0 0" dur="0.7s" begin="{dly:.2f}s" fill="freeze"/>'
            )

        svg.add(f'<g{cls_attr}>{drop_anim}')
        # Extruded outer cylindrical wall (for front-facing segments sin(a) > -0.15)
        n_seg = 22
        for k in range(n_seg):
            sa = s["a0"] + (s["a1"] - s["a0"]) * k / n_seg
            sb = s["a0"] + (s["a1"] - s["a0"]) * (k + 1) / n_seg
            if math.sin((sa + sb) / 2.0) > -0.05:
                x0, y0 = cx + rx * math.cos(sa), cy + ry * math.sin(sa)
                x1, y1 = cx + rx * math.cos(sb), cy + ry * math.sin(sb)
                svg.add(
                    f'<polygon points="{x0:.1f},{y0:.1f} {x1:.1f},{y1:.1f} '
                    f'{x1:.1f},{y1 + depth:.1f} {x0:.1f},{y0 + depth:.1f}" fill="{wall_col}"/>'
                )

        # Top ring face
        outer = arc_pts(s["a0"], s["a1"], rx, ry, steps=24)
        inner = list(reversed(arc_pts(s["a0"], s["a1"], irx, iry, steps=24)))
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in outer + inner)
        svg.add(f'<polygon points="{poly}" fill="{top_col}" stroke="{BG_CARD}" stroke-width="1.4"/>')
        svg.add("</g>")

    # Center label inside donut hole
    svg.text(cx, cy + 4, f"{langs[0]['pct']}%", family="Bricolage Grotesque", weight=800, size=18, fill=TEXT, anchor="middle")
    svg.text(cx, cy + 19, langs[0]["name"][:10], family="Fragment Mono", weight=400, size=9.5, fill=TANGERINE, anchor="middle")

    # Right-side legend
    lx = 344.0
    for idx, s in enumerate(slices):
        ly = 114.0 + idx * 41.0
        svg.add(f'<circle cx="{lx + 7:.1f}" cy="{ly - 4:.1f}" r="5.5" fill="{s["color"]}"/>')
        svg.text(lx + 21, ly, s["name"], family="Bricolage Grotesque", weight=700, size=13.5, fill=TEXT)
        svg.text(598, ly, f"{s['pct']:.1f}%", family="Fragment Mono", weight=400, size=12.5, fill=s["color"], anchor="end")
        bar_w = 240.0
        fill_w = max(6.0, bar_w * (s["pct"] / 100.0))
        svg.add(f'<rect x="{lx + 21:.1f}" y="{ly + 8:.1f}" width="{bar_w:.1f}" height="5" rx="2.5" fill="#1C1E22"/>')
        svg.add(f'<rect x="{lx + 21:.1f}" y="{ly + 8:.1f}" width="{fill_w:.1f}" height="5" rx="2.5" fill="{s["color"]}"/>')

    return svg.render()


# ---------------------------------------------------------------------------
# Card 5: Streak Card (Total, Current Streak + Flame + Ring, Longest Streak)
# ---------------------------------------------------------------------------


def render_streak_card(data: dict) -> str:
    svg = SvgCanvas(1280, 260, "Contribution Streaks")
    st = data["streaks"]

    svg.add_style("""
    @keyframes flame-flicker {
      0%, 100% { transform: scaleY(1) skewX(0deg); }
      35% { transform: scaleY(1.08) skewX(-3deg); }
      70% { transform: scaleY(0.95) skewX(3deg); }
    }
    .flame {
      transform-box: fill-box;
      transform-origin: center bottom;
      animation: flame-flicker 1.6s ease-in-out infinite;
    }
    """)

    # Column dividers
    svg.add(f'<line x1="426" y1="34" x2="426" y2="226" stroke="{BORDER}" stroke-width="1.4"/>')
    svg.add(f'<line x1="854" y1="34" x2="854" y2="226" stroke="{BORDER}" stroke-width="1.4"/>')

    # Left: Total Contributions
    svg.text(213, 56, "TOTAL CONTRIBUTIONS", family="Fragment Mono", weight=400, size=12, fill=MUTED, anchor="middle")
    svg.text(213, 134, fmt_num(data["total_contributions"]), family="Bricolage Grotesque", weight=800, size=56, fill=TEXT, anchor="middle")
    svg.add(f'<rect x="148" y="156" width="130" height="24" rx="12" fill="#231914" stroke="{TANGERINE}" stroke-opacity="0.4"/>')
    svg.text(213, 172, "LAST 365 DAYS", family="Fragment Mono", weight=400, size=10.5, fill=TANGERINE, anchor="middle")
    svg.text(213, 212, st["year_range"], family="Fragment Mono", weight=400, size=11.5, fill=MUTED, anchor="middle")

    # Center: Current Streak with animated flame & progress ring
    cx, cy = 640.0, 122.0
    ring_r = 58.0
    circ = 2.0 * math.pi * ring_r
    progress = min(1.0, max(0.08, st["current_streak"] / max(1, st["longest_streak"], 7)))
    dash_on = circ * progress

    svg.add(f'<circle cx="{cx}" cy="{cy}" r="{ring_r}" fill="none" stroke="#1E2026" stroke-width="7"/>')
    svg.add(
        f'<circle cx="{cx}" cy="{cy}" r="{ring_r}" fill="none" stroke="{TANGERINE}" stroke-width="7" '
        f'stroke-linecap="round" stroke-dasharray="{dash_on:.1f} {circ:.1f}" transform="rotate(-90 {cx} {cy})"/>'
    )

    # Flame badge at top of ring
    fl_cls = "" if STATIC_MODE else ' class="flame"'
    svg.add(
        f'<g{fl_cls}>'
        f'<circle cx="{cx}" cy="{cy - ring_r:.1f}" r="16" fill="{BG_CARD}"/>'
        f'<path d="M{cx} {cy - ring_r - 14:.1f} C{cx + 10} {cy - ring_r - 4:.1f} {cx + 11} {cy - ring_r + 6:.1f} {cx} {cy - ring_r + 10:.1f} '
        f'C{cx - 11} {cy - ring_r + 6:.1f} {cx - 10} {cy - ring_r - 4:.1f} {cx} {cy - ring_r - 14:.1f} Z" fill="{TANGERINE}"/>'
        f'<path d="M{cx} {cy - ring_r - 5:.1f} C{cx + 5} {cy - ring_r + 1:.1f} {cx + 5} {cy - ring_r + 7:.1f} {cx} {cy - ring_r + 9:.1f} '
        f'C{cx - 5} {cy - ring_r + 7:.1f} {cx - 5} {cy - ring_r + 1:.1f} {cx} {cy - ring_r - 5:.1f} Z" fill="{BUTTER}"/>'
        f'</g>'
    )
    svg.text(cx, cy + 14, str(st["current_streak"]), family="Bricolage Grotesque", weight=800, size=42, fill=TANGERINE, anchor="middle")
    svg.text(cx, 206, "CURRENT STREAK (DAYS)", family="Fragment Mono", weight=400, size=11.5, fill=TEXT, anchor="middle")
    svg.text(cx, 228, st["current_range"], family="Fragment Mono", weight=400, size=11, fill=MUTED, anchor="middle")

    # Right: Longest Streak
    svg.text(1067, 56, "LONGEST STREAK", family="Fragment Mono", weight=400, size=12, fill=MUTED, anchor="middle")
    svg.text(1067, 134, str(st["longest_streak"]), family="Bricolage Grotesque", weight=800, size=56, fill=BUTTER, anchor="middle")
    svg.add(f'<rect x="1008" y="156" width="118" height="24" rx="12" fill="#232014" stroke="{BUTTER}" stroke-opacity="0.4"/>')
    svg.text(1067, 172, "PERSONAL BEST", family="Fragment Mono", weight=400, size=10.5, fill=BUTTER, anchor="middle")
    svg.text(1067, 212, st["longest_range"], family="Fragment Mono", weight=400, size=11.5, fill=MUTED, anchor="middle")

    return svg.render()


# ---------------------------------------------------------------------------
# Card 6: Contribution Tetris (53x7 Grid + Synced Gantry Crane + Mask Sweep)
# ---------------------------------------------------------------------------


def heat_color_for_count(count: int, max_count: int) -> str:
    if count <= 0:
        return HEAT_COLORS[0]
    ratio = count / max(1, max_count)
    if ratio >= 0.78:
        return HEAT_COLORS[5]
    if ratio >= 0.50:
        return HEAT_COLORS[4]
    if ratio >= 0.28:
        return HEAT_COLORS[3]
    if ratio >= 0.12:
        return HEAT_COLORS[2]
    return HEAT_COLORS[1]


def render_tetris_card(data: dict) -> str:
    svg = SvgCanvas(1280, 410, "Contribution Tetris — 53x7 Contribution Calendar")

    svg.text(36, 42, "CONTRIBUTION TETRIS", family="Fragment Mono", weight=400, size=11.5, fill=TANGERINE)
    svg.text(36, 70, f"{data['total_contributions']} Contributions Stacked Over 53 Weeks", family="Bricolage Grotesque", weight=700, size=22, fill=TEXT)

    weeks = data["weeks"][-53:]
    while len(weeks) < 53:
        weeks.insert(0, [])
    all_counts = [d["count"] for wk in weeks for d in wk]
    max_c = max(all_counts) if all_counts and max(all_counts) > 0 else 1

    gx0 = 68.0
    gy0 = 148.0
    cell = 17.5
    gap = 4.0
    step = cell + gap
    rail_y = 92.0
    loop_dur = 16.0

    # Weekday labels
    for r_idx, lbl in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        svg.text(28, gy0 + r_idx * step + 13, lbl, family="Fragment Mono", weight=400, size=10.5, fill=MUTED)

    # Month labels (ensure minimum horizontal spacing so labels never collide)
    last_mx = -100.0
    last_month = ""
    for col, wk in enumerate(weeks):
        if not wk:
            continue
        m_name = datetime.strptime(wk[0]["date"], "%Y-%m-%d").strftime("%b")
        mx = gx0 + col * step
        if m_name != last_month and mx - last_mx > 46:
            svg.text(mx, gy0 - 12, m_name, family="Fragment Mono", weight=400, size=10.5, fill=MUTED)
            last_month = m_name
            last_mx = mx

    # Gantry crane overhead rail
    svg.add(f'<rect x="{gx0 - 6:.1f}" y="{rail_y:.1f}" width="{53 * step + 10:.1f}" height="5" rx="2.5" fill="#2A2E37"/>')

    # Determine busiest cell & today cell
    busiest = data["streaks"]["busiest"]
    b_col, b_row = 26, 3
    today_col, today_row = 52, 6
    active_mask_rects: list[str] = []

    if not STATIC_MODE:
        # CSS keyframes per column so columns drop smoothly 0..52, hold, swell & clear on 16s loop
        col_css: list[str] = []
        for col in range(53):
            p_start = (col / 53.0) * 48.0
            p_drop = p_start + 5.5
            p_bounce = p_start + 7.0
            col_css.append(
                f"@keyframes tcol-{col} {{\n"
                f"  0%, {p_start:.2f}% {{ transform: translateY(-76px) scale(0.85); opacity: 0; }}\n"
                f"  {p_start + 0.8:.2f}% {{ opacity: 1; }}\n"
                f"  {p_drop:.2f}% {{ transform: translateY(4px) scale(1); opacity: 1; }}\n"
                f"  {p_bounce:.2f}%, 80% {{ transform: translateY(0px) scale(1); opacity: 1; }}\n"
                f"  88% {{ transform: translateY(0px) scale(1.16); opacity: 0.9; }}\n"
                f"  94%, 100% {{ transform: translateY(0px) scale(0.2); opacity: 0; }}\n"
                f"}}\n"
                f".tc-{col} {{ transform-box: fill-box; transform-origin: center; "
                f"animation: tcol-{col} {loop_dur}s cubic-bezier(0.22, 1, 0.36, 1) infinite; }}"
            )
        svg.add_style("\n".join(col_css))
        svg.add_style("""
        @keyframes tetris-sweep {
          0%, 54% { transform: translateX(-260px); opacity: 0; }
          60%, 76% { opacity: 0.95; }
          82%, 100% { transform: translateX(1320px); opacity: 0; }
        }
        @keyframes today-pulse {
          0%, 100% { stroke-opacity: 1; }
          50% { stroke-opacity: 0.25; }
        }
        .t-sweep { animation: tetris-sweep 16s ease-in-out infinite; }
        .today-ring { animation: today-pulse 1.8s ease-in-out infinite; }
        """)

    # Draw grid cells
    for col, wk in enumerate(weeks):
        cls_c = "" if STATIC_MODE else f' class="tc-{col}"'
        svg.add(f'<g{cls_c}>')
        for row in range(7):
            cx = gx0 + col * step
            cy = gy0 + row * step
            day = wk[row] if row < len(wk) else None
            cnt = day["count"] if day else 0
            fill = heat_color_for_count(cnt, max_c)
            svg.add(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="4" fill="{fill}"/>')
            if cnt > 0:
                active_mask_rects.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="4" fill="#FFFFFF"/>')
            if day and day["date"] == busiest["date"]:
                b_col, b_row = col, row
            if day and col == len(weeks) - 1 and row == len(wk) - 1:
                today_col, today_row = col, row
        svg.add("</g>")

    # Masked light sweep strictly over active cells
    if not STATIC_MODE and active_mask_rects:
        svg.add_def(
            '<mask id="tetris-active-mask">'
            + "".join(active_mask_rects)
            + "</mask>"
            '<linearGradient id="tetris-sweep-grad" x1="0%" y1="0%" x2="100%" y2="0%">'
            '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
            '<stop offset="50%" stop-color="#FFF2B8" stop-opacity="0.72"/>'
            '<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
            '</linearGradient>'
        )
        svg.add(
            f'<g mask="url(#tetris-active-mask)">'
            f'<rect class="t-sweep" x="0" y="{gy0 - 10:.1f}" width="210" height="175" '
            f'transform="skewX(-18)" fill="url(#tetris-sweep-grad)"/>'
            f'</g>'
        )

    # Today cell pulse outline
    tx = gx0 + today_col * step - 1.5
    ty = gy0 + today_row * step - 1.5
    t_cls = "" if STATIC_MODE else ' class="today-ring"'
    svg.add(f'<rect{t_cls} x="{tx:.1f}" y="{ty:.1f}" width="{cell + 3:.1f}" height="{cell + 3:.1f}" rx="5" fill="none" stroke="{TANGERINE}" stroke-width="2"/>')

    # Gantry crane trolley + cable + claw + held block riding across rail in sync
    crane_x0 = gx0 + 4.0
    crane_x1 = gx0 + 52 * step + 4.0
    park_x = gx0 + b_col * step + 4.0
    crane_anim = (
        f'<animateTransform attributeName="transform" type="translate" dur="{loop_dur}s" repeatCount="indefinite" '
        f'keyTimes="0;0.48;0.82;0.95;1" values="{crane_x0:.1f},0;{crane_x1:.1f},0;{crane_x1:.1f},0;{crane_x0:.1f},0;{crane_x0:.1f},0"/>'
        if not STATIC_MODE else f''
    )
    cx_base = 0.0 if not STATIC_MODE else park_x
    svg.add(
        f'<g transform="translate({cx_base:.1f},0)">{crane_anim}'
        f'<rect x="-14" y="{rail_y - 11:.1f}" width="28" height="14" rx="4" fill="{BUTTER}" stroke="{INK_DARK}" stroke-width="1.2"/>'
        f'<circle cx="-7" cy="{rail_y + 2:.1f}" r="3" fill="{INK_DARK}"/>'
        f'<circle cx="7" cy="{rail_y + 2:.1f}" r="3" fill="{INK_DARK}"/>'
        f'<line x1="0" y1="{rail_y + 3:.1f}" x2="0" y2="{rail_y + 22:.1f}" stroke="{MUTED}" stroke-width="1.8"/>'
        f'<path d="M-8,{rail_y + 25:.1f} L0,{rail_y + 20:.1f} L8,{rail_y + 25:.1f}" fill="none" stroke="{BUTTER}" stroke-width="2"/>'
        f'<rect x="-6" y="{rail_y + 24:.1f}" width="12" height="12" rx="3" fill="{TANGERINE}"/>'
        f'</g>'
    )

    # Busiest day tooltip (clamped safely within card bounds)
    bx = gx0 + b_col * step + cell / 2.0
    b_label = f"Peak: {busiest['count']} on {datetime.strptime(busiest['date'], '%Y-%m-%d').strftime('%b %d')}"
    bw = measure_text(b_label, "Fragment Mono", 400, 11) + 22
    tip_x = max(36.0, min(1244.0 - bw, bx - bw / 2.0))
    tip_y = 312.0
    svg.add(f'<rect x="{tip_x:.1f}" y="{tip_y:.1f}" width="{bw:.1f}" height="28" rx="8" fill="{BG_ELEVATED}" stroke="{TANGERINE}" stroke-width="1.2"/>')
    svg.text(tip_x + bw / 2.0, tip_y + 18, b_label, family="Fragment Mono", weight=400, size=11, fill=BUTTER, anchor="middle")

    # Legend Less -> More
    lx = 1044.0
    ly = 358.0
    svg.text(lx - 10, ly + 12, "Less", family="Fragment Mono", weight=400, size=10.5, fill=MUTED, anchor="end")
    for idx, c in enumerate(HEAT_COLORS):
        svg.add(f'<rect x="{lx + idx * 20:.1f}" y="{ly:.1f}" width="15" height="15" rx="3.5" fill="{c}"/>')
    svg.text(lx + len(HEAT_COLORS) * 20 + 6, ly + 12, "More", family="Fragment Mono", weight=400, size=10.5, fill=MUTED)
    svg.text(36, ly + 12, "Today highlighted · Auto-rebuilds on 16s loop", family="Fragment Mono", weight=400, size=10.5, fill=MUTED)

    return svg.render()


# ---------------------------------------------------------------------------
# Card 7: Contribution Activity (Last 60 Days 3D Extruded Ribbon)
# ---------------------------------------------------------------------------


def render_activity_card(data: dict) -> str:
    svg = SvgCanvas(1280, 360, "Contribution Activity — Last 60 Days 3D Ribbon")

    svg.text(36, 42, "CONTRIBUTION ACTIVITY", family="Fragment Mono", weight=400, size=11.5, fill=TANGERINE)
    svg.text(36, 70, "Last 60 Days — 3D Extruded Ribbon", family="Bricolage Grotesque", weight=700, size=22, fill=TEXT)

    days60 = data["days"][-60:]
    if len(days60) < 60:
        pad = [{"date": "2026-01-01", "count": 0}] * (60 - len(days60))
        days60 = pad + days60

    counts = [d["count"] for d in days60]
    max_c = max(counts) if max(counts) > 0 else 1
    peak_idx = max(range(len(counts)), key=lambda i: counts[i])

    # Isometric / oblique 3D ribbon coordinates
    x0 = 76.0
    x1 = 1148.0
    dx_ob = 54.0
    dy_ob = 32.0
    base_y = 294.0
    max_h = 152.0
    n = len(days60)
    step_x = (x1 - x0) / (n - 1)

    # Perspective / isometric floor grid
    svg.add(
        f'<polygon points="{x0 - 16:.1f},{base_y + 4:.1f} {x0 + dx_ob - 16:.1f},{base_y - dy_ob - 4:.1f} '
        f'{x1 + dx_ob + 16:.1f},{base_y - dy_ob - 4:.1f} {x1 + 16:.1f},{base_y + 4:.1f}" '
        f'fill="#14161B" stroke="{BORDER}" stroke-width="1.2"/>'
    )
    for k in range(1, 5):
        f = k / 5.0
        gy = base_y - dy_ob * f
        gx_l = x0 + dx_ob * f - 12
        gx_r = x1 + dx_ob * f + 12
        svg.add(f'<line x1="{gx_l:.1f}" y1="{gy:.1f}" x2="{gx_r:.1f}" y2="{gy:.1f}" stroke="#1F2229" stroke-width="1"/>')
    for k in range(0, n, 10):
        px = x0 + k * step_x
        svg.add(f'<line x1="{px:.1f}" y1="{base_y:.1f}" x2="{px + dx_ob:.1f}" y2="{base_y - dy_ob:.1f}" stroke="#1F2229" stroke-width="1"/>')

    # Front wall gradient
    svg.add_def(
        f'<linearGradient id="act-wall" x1="0%" y1="0%" x2="0%" y2="100%">'
        f'<stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.92"/>'
        f'<stop offset="65%" stop-color="#7B3B18" stop-opacity="0.72"/>'
        f'<stop offset="100%" stop-color="#191B21" stop-opacity="0.25"/>'
        f'</linearGradient>'
    )

    # Compute points along front ridge
    pts: list[tuple[float, float]] = []
    for i, c in enumerate(counts):
        px = x0 + i * step_x
        h = 6.0 if c == 0 else 10.0 + (c / max_c) * max_h
        pts.append((px, base_y - h))

    # Front extruded polygon + back side cap
    front_poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f" {x1:.1f},{base_y:.1f} {x0:.1f},{base_y:.1f}"
    ridge_path = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    # Roof quads shaded Butter -> Tangerine by normalized height
    roof_quads: list[str] = []
    for i in range(n - 1):
        xa, ya = pts[i]
        xb, yb = pts[i + 1]
        avg_h = ((base_y - ya) + (base_y - yb)) * 0.5
        t = min(1.0, max(0.0, avg_h / max_h))
        qcol = mix_hex(TANGERINE, BUTTER, t)
        roof_quads.append(
            f'<polygon points="{xa:.1f},{ya:.1f} {xb:.1f},{yb:.1f} '
            f'{xb + dx_ob:.1f},{yb - dy_ob:.1f} {xa + dx_ob:.1f},{ya - dy_ob:.1f}" '
            f'fill="{qcol}" stroke="{qcol}" stroke-width="0.6"/>'
        )

    # Right end cap
    xr, yr = pts[-1]
    right_cap = (
        f'<polygon points="{xr:.1f},{yr:.1f} {xr + dx_ob:.1f},{yr - dy_ob:.1f} '
        f'{x1 + dx_ob:.1f},{base_y - dy_ob:.1f} {x1:.1f},{base_y:.1f}" fill="#5F2E14"/>'
    )

    if not STATIC_MODE:
        svg.add_style(f"""
        @keyframes ribbon-rise {{
          0% {{ transform: scaleY(0.03); opacity: 0.35; }}
          100% {{ transform: scaleY(1); opacity: 1; }}
        }}
        .ribbon-grp {{
          transform-box: view-box;
          transform-origin: 640px {base_y:.1f}px;
          animation: ribbon-rise 1.15s cubic-bezier(0.22, 1, 0.36, 1) both;
        }}
        """)

    grp_cls = "" if STATIC_MODE else ' class="ribbon-grp"'
    svg.add(f'<g{grp_cls}>')
    svg.add("".join(roof_quads))
    svg.add(right_cap)
    svg.add(f'<polygon points="{front_poly}" fill="url(#act-wall)"/>')
    svg.add(f'<path id="ribbon-ridge" d="{ridge_path}" fill="none" stroke="{BUTTER}" stroke-width="2.4" stroke-linejoin="round"/>')

    # Glowing dot riding the ridge via animateMotion
    if STATIC_MODE:
        px, py = pts[peak_idx]
        svg.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="9" fill="{BUTTER}" opacity="0.3"/>')
        svg.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="#FFFFFF" stroke="{TANGERINE}" stroke-width="2"/>')
    else:
        svg.add(
            f'<g>'
            f'<animateMotion dur="7s" repeatCount="indefinite" path="{ridge_path}"/>'
            f'<circle cx="0" cy="0" r="10" fill="{BUTTER}" opacity="0.32"/>'
            f'<circle cx="0" cy="0" r="4.5" fill="#FFFFFF" stroke="{TANGERINE}" stroke-width="2"/>'
            f'</g>'
        )
    svg.add("</g>")

    # Peak tag callout
    pk_x, pk_y = pts[peak_idx]
    pk_date = datetime.strptime(days60[peak_idx]["date"], "%Y-%m-%d").strftime("%b %d")
    pk_txt = f"Peak: {counts[peak_idx]} on {pk_date}"
    pw = measure_text(pk_txt, "Fragment Mono", 400, 11) + 22
    tag_x = max(36.0, min(1240.0 - pw, pk_x - pw / 2.0))
    tag_y = max(84.0, pk_y - 46.0)
    svg.add(f'<line x1="{pk_x:.1f}" y1="{pk_y - 6:.1f}" x2="{pk_x:.1f}" y2="{tag_y + 26:.1f}" stroke="{BUTTER}" stroke-dasharray="3 3"/>')
    svg.add(f'<rect x="{tag_x:.1f}" y="{tag_y:.1f}" width="{pw:.1f}" height="26" rx="8" fill="{BG_ELEVATED}" stroke="{BUTTER}" stroke-width="1.2"/>')
    svg.text(tag_x + pw / 2.0, tag_y + 17, pk_txt, family="Fragment Mono", weight=400, size=11, fill=BUTTER, anchor="middle")

    # Axis date range labels
    d_start = datetime.strptime(days60[0]["date"], "%Y-%m-%d").strftime("%b %d")
    d_mid = datetime.strptime(days60[30]["date"], "%Y-%m-%d").strftime("%b %d")
    d_end = datetime.strptime(days60[-1]["date"], "%Y-%m-%d").strftime("%b %d")
    svg.text(x0, 330, d_start, family="Fragment Mono", weight=400, size=11, fill=MUTED)
    svg.text((x0 + x1) / 2.0, 330, d_mid, family="Fragment Mono", weight=400, size=11, fill=MUTED, anchor="middle")
    svg.text(x1, 330, d_end, family="Fragment Mono", weight=400, size=11, fill=TANGERINE, anchor="end")

    return svg.render()


# ---------------------------------------------------------------------------
# Card 8: Trophy Cabinet (7 Auto-Ranked 3D Metal Trophies on Pedestals)
# ---------------------------------------------------------------------------


def render_trophies_card(data: dict) -> str:
    svg = SvgCanvas(1280, 360, "Trophy Cabinet — 7 Auto-Ranked 3D Metal Trophies")

    svg.text(36, 42, "TROPHY CABINET", family="Fragment Mono", weight=400, size=11.5, fill=BUTTER)
    svg.text(36, 70, "7 Milestone Trophies", family="Bricolage Grotesque", weight=700, size=22, fill=TEXT)
    svg.text(1244, 58, "AUTO-RANKED · GOLD / SILVER / BRONZE", family="Fragment Mono", weight=400, size=11, fill=MUTED, anchor="end")

    # Thresholds: (label, value, display, gold_th, silver_th)
    specs = [
        ("Commits", data["commits"], fmt_num(data["commits"]), 500, 100),
        ("Stars", data["stars"], fmt_num(data["stars"]), 50, 10),
        ("PRs", data["prs"], fmt_num(data["prs"]), 40, 10),
        ("Repos", data["repos"], fmt_num(data["repos"]), 25, 10),
        ("Followers", data["followers"], fmt_num(data["followers"]), 50, 10),
        ("Issues", data["issues"], fmt_num(data["issues"]), 25, 5),
        ("Years", data["years"], f"{data['years']}y", 4.0, 2.0),
    ]

    metal_palettes = {
        "GOLD": ("#9E6A12", "#FFD45C", "#FFF2B2", "S"),
        "SILVER": ("#59616E", "#C6CEDB", "#FFFFFF", "A"),
        "BRONZE": ("#6E3E24", "#D4885E", "#F7C5A6", "B"),
    }

    svg.add_def(
        '<linearGradient id="spot-cone" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#FFF2C8" stop-opacity="0.16"/>'
        '<stop offset="100%" stop-color="#FFF2C8" stop-opacity="0"/>'
        '</linearGradient>'
    )

    if not STATIC_MODE:
        svg.add_style("""
        @keyframes trophy-float {
          0%, 100% { transform: translateY(0px); }
          50% { transform: translateY(-7px); }
        }
        .tr-float { animation: trophy-float 3.6s ease-in-out infinite; }
        """)

    col_w = (1280.0 - 72.0) / 7.0
    for idx, (lbl, val, disp, g_th, s_th) in enumerate(specs):
        cx = 36.0 + col_w * (idx + 0.5)
        if val >= g_th:
            tier = "GOLD"
            prog = 1.0
        elif val >= s_th:
            tier = "SILVER"
            prog = min(1.0, max(0.25, val / g_th))
        else:
            tier = "BRONZE"
            prog = min(0.95, max(0.08, val / s_th))

        dark_m, mid_m, light_m, rank_ch = metal_palettes[tier]
        gid = f"cyl-metal-{idx}"

        # Cylindrical turntable gradient sliding smoothly via SMIL
        anim_grad = (
            f'<animate attributeName="x1" values="-100%;0%;-100%" dur="5s" begin="{idx * 0.35:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="x2" values="100%;200%;100%" dur="5s" begin="{idx * 0.35:.2f}s" repeatCount="indefinite"/>'
            if not STATIC_MODE else ""
        )
        svg.add_def(
            f'<linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="0%">'
            f'<stop offset="0%" stop-color="{dark_m}"/>'
            f'<stop offset="30%" stop-color="{mid_m}"/>'
            f'<stop offset="50%" stop-color="{light_m}"/>'
            f'<stop offset="72%" stop-color="{mid_m}"/>'
            f'<stop offset="100%" stop-color="{dark_m}"/>'
            f'{anim_grad}'
            f'</linearGradient>'
        )

        # Ceiling spotlight cone
        svg.add(
            f'<polygon points="{cx - 18:.1f},88 {cx + 18:.1f},88 {cx + 56:.1f},258 {cx - 56:.1f},258" '
            f'fill="url(#spot-cone)"/>'
        )

        # 3D Pedestal
        ped_y = 248.0
        svg.add(
            f'<path d="M{cx - 46:.1f},{ped_y} L{cx - 46:.1f},{ped_y + 18:.1f} '
            f'A46,12 0 0 0 {cx + 46:.1f},{ped_y + 18:.1f} L{cx + 46:.1f},{ped_y} Z" '
            f'fill="#1A1D23" stroke="{BORDER}"/>'
            f'<ellipse cx="{cx:.1f}" cy="{ped_y:.1f}" rx="46" ry="12" fill="#252932" stroke="#363B47"/>'
            f'<ellipse cx="{cx:.1f}" cy="{ped_y:.1f}" rx="28" ry="7" fill="#0B0C0E" opacity="0.55"/>'
        )

        # Floating 3D Trophy Cup
        dly_style = "" if STATIC_MODE else f' style="animation-delay:{idx * 0.28:.2f}s"'
        f_cls = "" if STATIC_MODE else ' class="tr-float"'
        cy_cup = 158.0
        svg.add(f'<g{f_cls}{dly_style}>')
        # Handles
        svg.add(
            f'<path d="M{cx - 24:.1f},{cy_cup - 20:.1f} C{cx - 42:.1f},{cy_cup - 20:.1f} '
            f'{cx - 42:.1f},{cy_cup + 6:.1f} {cx - 20:.1f},{cy_cup + 6:.1f}" '
            f'fill="none" stroke="url(#{gid})" stroke-width="4.5" stroke-linecap="round"/>'
            f'<path d="M{cx + 24:.1f},{cy_cup - 20:.1f} C{cx + 42:.1f},{cy_cup - 20:.1f} '
            f'{cx + 42:.1f},{cy_cup + 6:.1f} {cx + 20:.1f},{cy_cup + 6:.1f}" '
            f'fill="none" stroke="url(#{gid})" stroke-width="4.5" stroke-linecap="round"/>'
        )
        # Cup bowl + stem + foot
        svg.add(
            f'<path d="M{cx - 26:.1f},{cy_cup - 28:.1f} L{cx + 26:.1f},{cy_cup - 28:.1f} '
            f'C{cx + 26:.1f},{cy_cup + 8:.1f} {cx + 12:.1f},{cy_cup + 20:.1f} {cx + 6:.1f},{cy_cup + 26:.1f} '
            f'L{cx + 6:.1f},{cy_cup + 44:.1f} L{cx + 18:.1f},{cy_cup + 54:.1f} L{cx - 18:.1f},{cy_cup + 54:.1f} '
            f'L{cx - 6:.1f},{cy_cup + 44:.1f} L{cx - 6:.1f},{cy_cup + 26:.1f} '
            f'C{cx - 12:.1f},{cy_cup + 20:.1f} {cx - 26:.1f},{cy_cup + 8:.1f} {cx - 26:.1f},{cy_cup - 28:.1f} Z" '
            f'fill="url(#{gid})" stroke="{light_m}" stroke-opacity="0.5" stroke-width="1"/>'
            f'<ellipse cx="{cx:.1f}" cy="{cy_cup - 28:.1f}" rx="26" ry="5" fill="{light_m}" opacity="0.65"/>'
        )
        # Engraved rank letter
        svg.text(cx, cy_cup + 2, rank_ch, family="Bricolage Grotesque", weight=800, size=20, fill=INK_DARK, anchor="middle")
        svg.add("</g>")

        # Metric + Label + Progress bar below pedestal
        svg.text(cx, 288, disp, family="Bricolage Grotesque", weight=800, size=18, fill=TEXT, anchor="middle")
        svg.text(cx, 306, f"{lbl} · {tier}", family="Fragment Mono", weight=400, size=10, fill=mid_m, anchor="middle")
        bar_w = 104.0
        svg.add(f'<rect x="{cx - bar_w / 2:.1f}" y="318" width="{bar_w:.1f}" height="6" rx="3" fill="#1C1E22"/>')
        svg.add(f'<rect x="{cx - bar_w / 2:.1f}" y="318" width="{max(6.0, bar_w * prog):.1f}" height="6" rx="3" fill="{mid_m}"/>')

    return svg.render()


# ---------------------------------------------------------------------------
# Card 9: GitHub Achievements (Hexagon Badges + Original Glyphs + Tier Chips)
# ---------------------------------------------------------------------------


def hex_points(cx: float, cy: float, r: float) -> str:
    pts = []
    for k in range(6):
        ang = math.radians(-90 + k * 60)
        pts.append(f"{cx + r * math.cos(ang):.1f},{cy + r * math.sin(ang):.1f}")
    return " ".join(pts)


def achievement_glyph(slug: str, cx: float, cy: float, col: str) -> str:
    """Original vector glyph inside each achievement hexagon."""
    if "shark" in slug:
        return (
            f'<path d="M{cx - 18},{cy + 10} Q{cx - 8},{cy - 18} {cx + 12},{cy - 14} '
            f'Q{cx + 2},{cy - 2} {cx + 18},{cy + 10} Z" fill="{col}"/>'
        )
    if "quickdraw" in slug:
        return (
            f'<polygon points="{cx + 4},{cy - 18} {cx - 12},{cy + 2} {cx - 1},{cy + 2} '
            f'{cx - 5},{cy + 18} {cx + 13},{cy - 3} {cx + 2},{cy - 3}" fill="{col}"/>'
        )
    if "yolo" in slug:
        return (
            f'<circle cx="{cx}" cy="{cy}" r="14" fill="none" stroke="{col}" stroke-width="3.2"/>'
            f'<polygon points="{cx},{cy - 9} {cx + 8},{cy + 6} {cx - 8},{cy + 6}" fill="{col}"/>'
        )
    # Default starburst (Starstruck / Pair / etc.)
    return (
        f'<polygon points="{cx},{cy - 18} {cx + 5},{cy - 5} {cx + 18},{cy - 5} {cx + 8},{cy + 4} '
        f'{cx + 12},{cy + 17} {cx},{cy + 9} {cx - 12},{cy + 17} {cx - 8},{cy + 4} '
        f'{cx - 18},{cy - 5} {cx - 5},{cy - 5}" fill="{col}"/>'
    )


def render_achievements_card(data: dict) -> str:
    svg = SvgCanvas(1280, 280, "GitHub Achievements")

    earned = data["achievements"]
    svg.text(36, 42, "GITHUB ACHIEVEMENTS", family="Fragment Mono", weight=400, size=11.5, fill=SAGE)
    if earned:
        headline = f"{len(earned)} Earned Badges"
        sub = "SCRAPED LIVE FROM PROFILE"
        items = earned[:6]
    else:
        headline = "Achievement Targets Ready"
        sub = "0 UNLOCKED ON GITHUB YET · AUTO-UPDATES ON UNLOCK"
        items = [
            {"slug": "pull-shark", "name": "Pull Shark", "tier": "LOCKED", "unlocked": False},
            {"slug": "quickdraw", "name": "Quickdraw", "tier": "LOCKED", "unlocked": False},
            {"slug": "yolo", "name": "YOLO", "tier": "LOCKED", "unlocked": False},
            {"slug": "starstruck", "name": "Starstruck", "tier": "LOCKED", "unlocked": False},
        ]

    svg.text(36, 70, headline, family="Bricolage Grotesque", weight=700, size=22, fill=TEXT)
    svg.text(1244, 58, sub, family="Fragment Mono", weight=400, size=11, fill=MUTED, anchor="end")

    if not STATIC_MODE:
        svg.add_style("""
        @keyframes hex-flip {
          0%, 72% { transform: rotateY(0deg) scale(1); }
          85% { transform: rotateY(180deg) scale(1.06); }
          100% { transform: rotateY(360deg) scale(1); }
        }
        .hex-badge {
          transform-box: fill-box;
          transform-origin: center;
          animation: hex-flip 7.5s ease-in-out infinite;
        }
        """)

    palette = [TANGERINE, BUTTER, SAGE, BLUSH]
    n = len(items)
    span = 1208.0 / max(1, n)
    for i, item in enumerate(items):
        cx = 36.0 + span * (i + 0.5)
        cy = 162.0
        col = palette[i % len(palette)] if item["unlocked"] else "#4B505A"
        fill_hex = "#181B21" if item["unlocked"] else "#14161A"
        cls_attr = "" if STATIC_MODE else ' class="hex-badge"'
        dly = "" if STATIC_MODE else f' style="animation-delay:{i * 0.45:.2f}s"'

        svg.add(f'<g{cls_attr}{dly}>')
        svg.add(f'<polygon points="{hex_points(cx, cy, 52)}" fill="{fill_hex}" stroke="{col}" stroke-width="2.4"/>')
        svg.add(f'<polygon points="{hex_points(cx, cy, 44)}" fill="none" stroke="{col}" stroke-opacity="0.3" stroke-width="1"/>')
        svg.add(achievement_glyph(item["slug"], cx, cy, col if item["unlocked"] else MUTED))
        svg.add("</g>")

        # Tier chip (x2 / x3 / LOCKED)
        chip = item["tier"]
        cw = measure_text(chip, "Fragment Mono", 400, 10.5) + 16
        chip_bg = col if item["unlocked"] else BG_PILL
        chip_fg = INK_DARK if item["unlocked"] else MUTED
        svg.add(
            f'<rect x="{cx + 20:.1f}" y="{cy + 26:.1f}" width="{cw:.1f}" height="21" rx="10.5" '
            f'fill="{chip_bg}" stroke="{BG_CARD}" stroke-width="2"/>'
        )
        svg.text(cx + 20 + cw / 2.0, cy + 40, chip, family="Fragment Mono", weight=400, size=10.5, fill=chip_fg, anchor="middle")
        svg.text(cx, 244, item["name"], family="Bricolage Grotesque", weight=700, size=14.5, fill=TEXT if item["unlocked"] else MUTED, anchor="middle")

    return svg.render()


# ---------------------------------------------------------------------------
# Shared Helper for Solid-Color Cards (Card 10 & Card 11)
# ---------------------------------------------------------------------------


def add_shine_sweep_def(svg: SvgCanvas, grad_id: str = "card-shine") -> None:
    svg.add_def(
        f'<linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        f'<stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.28"/>'
        f'<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        f'</linearGradient>'
    )
    if not STATIC_MODE:
        svg.add_style("""
        @keyframes solid-shine {
          0%, 55% { transform: translateX(-300px) skewX(-20deg); opacity: 0; }
          65% { opacity: 1; }
          85%, 100% { transform: translateX(920px) skewX(-20deg); opacity: 0; }
        }
        @keyframes solid-float {
          0%, 100% { transform: translateY(0px); }
          50% { transform: translateY(-4px); }
        }
        .shine-bar { animation: solid-shine 6.5s ease-in-out infinite both; opacity: 0; }
        .card-float { animation: solid-float 4.6s ease-in-out infinite both; }
        """)


# ---------------------------------------------------------------------------
# Card 10: Highlights (Option A — 4 Solid-Color Cards with Watermarks)
# ---------------------------------------------------------------------------


def render_highlights_card() -> str:
    svg = SvgCanvas(1280, 290, "Engineering Highlights & Milestones")
    add_shine_sweep_def(svg, "hl-shine")
    icons = load_icons()

    svg.text(36, 40, "EXPERIENCE & MILESTONES", family="Fragment Mono", weight=400, size=11.5, fill=TANGERINE)
    svg.text(36, 67, "Verified Academic & Engineering Track", family="Bricolage Grotesque", weight=700, size=21, fill=TEXT)

    card_w = 290.0
    card_h = 182.0
    gap = 16.0
    y0 = 86.0

    for idx, item in enumerate(PROFILE["highlights"]):
        x0 = 36.0 + idx * (card_w + gap)
        cid = f"hl-clip-{idx}"
        svg.add_def(f'<clipPath id="{cid}"><rect x="{x0:.1f}" y="{y0:.1f}" width="{card_w:.1f}" height="{card_h:.1f}" rx="16"/></clipPath>')

        f_cls = "" if STATIC_MODE else ' class="card-float"'
        dly = "" if STATIC_MODE else f' style="animation-delay:{idx * 0.35:.2f}s"'
        svg.add(f'<g{f_cls}{dly}>')
        svg.add(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{card_w:.1f}" height="{card_h:.1f}" rx="16" fill="{item["color"]}"/>')

        # Clipped watermark logo + shine sweep
        svg.add(f'<g clip-path="url(#{cid})">')
        info = icons[item["icon"]]
        wm_x = x0 + card_w - 118.0
        wm_y = y0 + 28.0
        wm_sc = 138.0 / 24.0
        svg.add(
            f'<g transform="translate({wm_x:.1f},{wm_y:.1f}) scale({wm_sc:.4f})" opacity="0.14">'
            f'<path d="{esc(info["path"])}" fill="{INK_DARK}"/></g>'
        )
        if not STATIC_MODE:
            svg.add(
                f'<rect class="shine-bar" x="{x0:.1f}" y="{y0 - 20:.1f}" width="110" height="{card_h + 40:.1f}" '
                f'fill="url(#hl-shine)" style="animation-delay:{idx * 0.6:.2f}s"/>'
            )
        svg.add("</g>")

        # Top badge + metric pill
        svg.text(x0 + 20, y0 + 30, item["kicker"], family="Fragment Mono", weight=400, size=10, fill=INK_SUBTLE)
        mw = measure_text(item["metric"], "Fragment Mono", 400, 10.5) + 16
        svg.add(f'<rect x="{x0 + card_w - 18 - mw:.1f}" y="{y0 + 14:.1f}" width="{mw:.1f}" height="22" rx="11" fill="{INK_DARK}" fill-opacity="0.14"/>')
        svg.text(x0 + card_w - 18 - mw / 2.0, y0 + 29, item["metric"], family="Fragment Mono", weight=400, size=10.5, fill=INK_DARK, anchor="middle")

        # Main title + subtitle
        svg.text(x0 + 20, y0 + 78, item["title"], family="Bricolage Grotesque", weight=800, size=24, fill=INK_DARK)
        svg.text(x0 + 20, y0 + 106, item["sub"], family="Bricolage Grotesque", weight=500, size=13, fill=INK_SUBTLE)

        # Progress bar
        bar_w = card_w - 40.0
        fill_w = bar_w * item["progress"]
        svg.add(f'<rect x="{x0 + 20:.1f}" y="{y0 + 144:.1f}" width="{bar_w:.1f}" height="8" rx="4" fill="{INK_DARK}" fill-opacity="0.16"/>')
        if STATIC_MODE:
            svg.add(f'<rect x="{x0 + 20:.1f}" y="{y0 + 144:.1f}" width="{fill_w:.1f}" height="8" rx="4" fill="{INK_DARK}"/>')
        else:
            svg.add(
                f'<rect x="{x0 + 20:.1f}" y="{y0 + 144:.1f}" width="{fill_w:.1f}" height="8" rx="4" fill="{INK_DARK}">'
                f'<animate attributeName="width" from="0" to="{fill_w:.1f}" dur="1.1s" begin="{idx * 0.15:.2f}s" fill="freeze"/>'
                f'</rect>'
            )
        svg.add("</g>")

    return svg.render()


# ---------------------------------------------------------------------------
# Card 11: 4 Pinned-Repo Style Project Cards (630x245 Each, Clickable Pairs)
# ---------------------------------------------------------------------------


def render_project_card(proj: dict, idx: int) -> str:
    svg = SvgCanvas(630, 245, f"Project — {proj['name']}", card_bg=proj["color"], border="#0F1012", radius=18)
    add_shine_sweep_def(svg, f"pr-shine-{idx}")
    icons = load_icons()

    svg.add_def(f'<clipPath id="pr-clip-{idx}"><rect x="1" y="1" width="628" height="243" rx="18"/></clipPath>')

    svg.add(f'<g clip-path="url(#pr-clip-{idx})">')
    # Subtle watermark icon in bottom right
    wm_slug = proj["tech"][0]
    svg.add(
        f'<g transform="translate(474,94) scale(5.6)" opacity="0.10">'
        f'<path d="{esc(icons[wm_slug]["path"])}" fill="{INK_DARK}"/></g>'
    )
    if not STATIC_MODE:
        svg.add(
            f'<rect class="shine-bar" x="0" y="-20" width="130" height="290" '
            f'fill="url(#pr-shine-{idx})" style="animation-delay:{idx * 0.7:.2f}s"/>'
        )
    svg.add("</g>")

    # Repo header icon + title + Public/Live chip
    svg.icon("folder", 28, 28, 22, INK_DARK)
    title_str = truncate_text(proj["name"], 440, "Bricolage Grotesque", 800, 23)
    svg.text(58, 47, title_str, family="Bricolage Grotesque", weight=800, size=23, fill=INK_DARK)

    bw = measure_text(proj["badge"], "Fragment Mono", 400, 11) + 20
    svg.add(f'<rect x="{602 - bw:.1f}" y="26" width="{bw:.1f}" height="24" rx="12" fill="{INK_DARK}" fill-opacity="0.14"/>')
    svg.text(602 - bw / 2.0, 42, proj["badge"], family="Fragment Mono", weight=400, size=11, fill=INK_DARK, anchor="middle")

    # 2-line hmtx-wrapped description
    lines = wrap_text(proj["desc"], 570, "Bricolage Grotesque", 500, 15.5, max_lines=2)
    for li, line in enumerate(lines):
        svg.text(28, 92 + li * 24, line, family="Bricolage Grotesque", weight=500, size=15.5, fill=INK_SUBTLE)

    # Bottom row: Primary language pill + 3 tech logo chips
    lang_w = measure_text(proj["lang"], "Fragment Mono", 400, 11.5) + 34
    svg.add(f'<rect x="28" y="180" width="{lang_w:.1f}" height="32" rx="16" fill="{INK_DARK}"/>')
    svg.add(f'<circle cx="44" cy="196" r="4.5" fill="{proj["color"]}"/>')
    svg.text(55, 200, proj["lang"], family="Fragment Mono", weight=400, size=11.5, fill=TEXT)

    cx_chip = 602.0
    for slug in reversed(proj["tech"]):
        info = icons[slug]
        lbl = info["title"]
        if len(lbl) > 11:
            lbl = lbl.split()[0]
        cw = measure_text(lbl, "Fragment Mono", 400, 11) + 34
        cx_chip -= cw
        svg.add(f'<rect x="{cx_chip:.1f}" y="180" width="{cw:.1f}" height="32" rx="16" fill="{INK_DARK}" fill-opacity="0.13"/>')
        svg.icon(slug, cx_chip + 10, 189, 14, INK_DARK)
        svg.text(cx_chip + 29, 200, lbl, family="Fragment Mono", weight=400, size=11, fill=INK_DARK)
        cx_chip -= 8.0

    return svg.render()


# ---------------------------------------------------------------------------
# Card 12: 7 Link Buttons + Card 13: Monospace Typing Footer
# ---------------------------------------------------------------------------


def render_link_button(btn: dict, idx: int) -> str:
    svg = SvgCanvas(170, 64, f"Link — {btn['label']}", radius=14)
    if not STATIC_MODE:
        svg.add_style(f"""
        @keyframes btn-glow-{idx} {{
          0%, 100% {{ opacity: 0.45; transform: scaleX(0.75); }}
          50% {{ opacity: 1; transform: scaleX(1); }}
        }}
        .ul-{idx} {{
          transform-box: fill-box;
          transform-origin: center;
          animation: btn-glow-{idx} 2.8s ease-in-out infinite {idx * 0.25:.2f}s;
        }}
        """)

    # Center icon + label cleanly using hmtx width
    lbl = btn["label"]
    tw = measure_text(lbl, "Bricolage Grotesque", 700, 14.5)
    total_w = 18 + 8 + tw
    sx = (170.0 - total_w) / 2.0
    svg.icon(btn["icon"], sx, 20, 18, btn["color"])
    svg.text(sx + 26, 34, lbl, family="Bricolage Grotesque", weight=700, size=14.5, fill=TEXT)

    # Glowing underline
    ul_cls = "" if STATIC_MODE else f' class="ul-{idx}"'
    svg.add(f'<rect{ul_cls} x="22" y="51" width="126" height="4" rx="2" fill="{btn["color"]}" opacity="0.35"/>')
    svg.add(f'<rect{ul_cls} x="30" y="52" width="110" height="2.5" rx="1.25" fill="{btn["color"]}"/>')

    return svg.render()


def render_footer_card() -> str:
    svg = SvgCanvas(1280, 88, "Footer Signoff")
    msg = "Thanks for stopping by — let's build something that scales."
    svg.track(msg, "Fragment Mono", 400)

    char_w = measure_text("M", "Fragment Mono", 400, 18)
    full_w = len(msg) * char_w
    tx = (1280.0 - full_w) / 2.0
    ty = 50.0

    if not STATIC_MODE:
        svg.add_style("""
        @keyframes ft-blink {
          0%, 49% { opacity: 1; }
          50%, 100% { opacity: 0; }
        }
        .ft-cur { animation: ft-blink 0.9s steps(1, end) infinite; }
        """)

    if STATIC_MODE:
        svg.text(tx, ty, msg, family="Fragment Mono", weight=400, size=18, fill=TEXT)
        svg.add(f'<rect x="{tx + full_w + 5:.1f}" y="{ty - 15:.1f}" width="10" height="19" rx="2" fill="{TANGERINE}"/>')
    else:
        dur = 10.0
        svg.add_def(
            f'<clipPath id="ft-clip"><rect x="{tx:.1f}" y="{ty - 20:.1f}" width="0" height="28">'
            f'<animate attributeName="width" dur="{dur}s" repeatCount="indefinite" '
            f'keyTimes="0;0.38;0.86;0.96;1" values="0;{full_w + 4:.1f};{full_w + 4:.1f};0;0"/>'
            f'</rect></clipPath>'
        )
        svg.add(
            f'<text x="{tx:.1f}" y="{ty:.1f}" clip-path="url(#ft-clip)" '
            f'font-family="&#39;Fragment Mono&#39;, monospace" font-size="18" fill="{TEXT}">{esc(msg)}</text>'
        )
        svg.add(
            f'<rect class="ft-cur" x="{tx:.1f}" y="{ty - 15:.1f}" width="10" height="19" rx="2" fill="{TANGERINE}">'
            f'<animate attributeName="x" dur="{dur}s" repeatCount="indefinite" '
            f'keyTimes="0;0.38;0.86;0.96;1" '
            f'values="{tx + 2:.1f};{tx + full_w + 6:.1f};{tx + full_w + 6:.1f};{tx + 2:.1f};{tx + 2:.1f}"/>'
            f'</rect>'
        )

    return svg.render()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------


def write_card(filename: str, content: str) -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    path = CARDS_DIR / filename
    path.write_text(content, encoding="utf-8")
    print(f"Wrote {path.relative_to(PROFILE_DIR.parent)} ({len(content):,} chars)")


def main() -> None:
    print(f"Rendering GitHub profile cards for @{USERNAME} (STATIC={int(STATIC_MODE)})")
    data = fetch_profile_data(USERNAME)
    print(f"Data source: {data['source_label']} | followers={data['followers']} repos={data['repos']} contribs={data['total_contributions']}")

    write_card("01-header.svg", render_header_card(data))
    write_card("02-about.svg", render_about_card())
    write_card("03-tech-stack.svg", render_tech_stack_card())
    write_card("04a-stats.svg", render_stats_half_card(data))
    write_card("04b-languages.svg", render_languages_half_card(data))
    write_card("05-streak.svg", render_streak_card(data))
    write_card("06-tetris.svg", render_tetris_card(data))
    write_card("07-activity.svg", render_activity_card(data))
    write_card("08-trophies.svg", render_trophies_card(data))
    write_card("09-achievements.svg", render_achievements_card(data))
    write_card("10-highlights.svg", render_highlights_card())

    for idx, proj in enumerate(PROFILE["projects"]):
        write_card(proj["filename"], render_project_card(proj, idx))

    for idx, btn in enumerate(PROFILE["buttons"]):
        write_card(btn["filename"], render_link_button(btn, idx))

    write_card("13-footer.svg", render_footer_card())
    print("Done rendering all 22 SVG cards.")


if __name__ == "__main__":
    main()
