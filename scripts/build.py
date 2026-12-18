"""Draw the images of the profile page from the public data of the site. Nothing is typed in by hand.

Text is turned into outlines, so the images look the same everywhere and load no font.
Usage: uv run --no-project --with fonttools --with brotli python scripts/build.py
"""

from __future__ import annotations

import io
import json
import math
import re
import urllib.request
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

SITE = "https://raw.githubusercontent.com/ampaduchris/ampaduchris.github.io/main/"
OUT = Path(__file__).resolve().parent.parent / "img"
THEMES = {
    "light": dict(tile="#F4F6FA", edge="#DCE2EA", text="#0B1F3A", soft="#4A5A70", line="#CBD3DE", iris=("#1549D6", "#0C69A6", "#007070"), warn="#B4690E", ok="#0B6B45", paper="#FFFFFF", mark="#FBEBD3"),
    "dark": dict(tile="#0F1522", edge="#232C3D", text="#E8ECF3", soft="#9AA6B8", line="#2E394D", iris=("#8FB0FF", "#5CC8F0", "#4FE0D0"), warn="#F2B45A", ok="#7FE0B0", paper="#172033", mark="#4A3512"),
}


def get(path: str) -> bytes:
    with urllib.request.urlopen(SITE + path, timeout=60) as r:
        return r.read()


@lru_cache
def font(kind: str, weight: int):
    name = {"sans": "inter-latin-opsz-normal", "mono": "jetbrains-mono-latin-wght-normal"}[kind]
    f = TTFont(io.BytesIO(get(f"public/fonts/{name}.woff2")))
    axes = {a.axisTag: a for a in f["fvar"].axes}
    pins = {"wght": min(max(weight, axes["wght"].minValue), axes["wght"].maxValue)} if "wght" in axes else {}
    if "opsz" in axes:
        pins["opsz"] = axes["opsz"].maxValue if weight >= 600 else axes["opsz"].minValue
    f = instantiateVariableFont(f, pins)
    return f, f.getGlyphSet(), f.getBestCmap()


def measure(s: str, size: float, weight: int = 400, kind: str = "sans", track: float = 0) -> float:
    f, glyphs, cmap = font(kind, weight)
    return sum(glyphs[cmap[ord(c)]].width for c in s) * size / f["head"].unitsPerEm + track * size * len(s)


def text(x: float, y: float, s: str, size: float, fill: str, weight: int = 400, kind: str = "sans", track: float = 0, anchor: str = "start") -> str:
    f, glyphs, cmap = font(kind, weight)
    k = size / f["head"].unitsPerEm
    if anchor != "start":
        x -= measure(s, size, weight, kind, track) / (2 if anchor == "middle" else 1)
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for c in s:
        g = glyphs[cmap[ord(c)]]
        g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += g.width * k + track * size
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def polar(r: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg - 90)
    return round(300 + r * math.cos(a), 1), round(300 + r * math.sin(a), 1)


def mark(data: dict, t: dict) -> str:
    """The proof mark, with the geometry of src/lib/mark.ts in the site repository."""
    projects = data["projects"]
    out = [f'<circle cx="300" cy="300" r="266" fill="none" stroke="{t["line"]}"/>']
    for n, p in enumerate(projects):
        r = 92 + n * 130 / max(1, len(projects) - 1)
        raw = [(s["minutes"] or 1) * 0.62 for s in p["sessions"]]
        gaps = 3.4 * len(raw)
        k = (360 - gaps) / sum(raw) if sum(raw) + gaps > 360 else 1
        a, body = n * 47, ""
        for s, w in zip(p["sessions"], raw):
            b = a + w * k
            (x0, y0), (x1, y1) = polar(r, a), polar(r, b)
            width = {"low": 4, "high": 10, "xhigh": 13, "max": 13}.get(s["effort"], 7)
            dash = "" if s["merged_by_owner"] else ' stroke-dasharray="6 4"'
            body += f'<path d="M{x0} {y0}A{r:.1f} {r:.1f} 0 {int(b - a > 180)} 1 {x1} {y1}" stroke-width="{width}"{dash}/>'
            for d in range(s["not_verified"] or 0):
                x, y = polar(r + width / 2 + 6 + d * 8.5, (a + b) / 2)
                body += f'<circle cx="{x}" cy="{y}" r="3.2"/>'
            a = b + 3.4
        out.append(f'<circle cx="300" cy="300" r="{r:.1f}" fill="none" stroke="{t["line"]}"/>')
        out.append(f'<g class="ring" style="animation-duration:{240 + n * 60}s;animation-direction:{"reverse" if n % 2 else "normal"}">{body}</g>')
    out.append(f'<circle cx="300" cy="300" r="24" fill="none" stroke="{t["text"]}" stroke-width="1.5"/><circle cx="300" cy="300" r="7" fill="{t["text"]}"/>')
    return "".join(out)


def svg(w: int, h: int, label: str, t: dict, body: str, css: str = "") -> str:
    i = t["iris"]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}"><title>{label}</title>'
        f'<defs><linearGradient id="i" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{i[0]}"/><stop offset=".5" stop-color="{i[1]}"/><stop offset="1" stop-color="{i[2]}"/></linearGradient>'
        f'<linearGradient id="u" gradientUnits="userSpaceOnUse" x1="60" y1="60" x2="540" y2="540"><stop stop-color="{i[0]}"/><stop offset=".5" stop-color="{i[1]}"/><stop offset="1" stop-color="{i[2]}"/></linearGradient></defs>'
        f"<style>{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>"
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="{t["tile"]}" stroke="{t["edge"]}"/>{body}</svg>\n'
    )


def hero(t: dict, data: dict, stats: list[tuple[str, str]], date: str, narrow: bool) -> str:
    css = (f'.ring{{transform-origin:300px 300px;animation:d linear infinite}}.ring path{{fill:none;stroke:url(#u)}}.ring circle{{fill:{t["warn"]}}}'
           "@keyframes d{to{transform:rotate(360deg)}}")
    lines = ["Agents write the code.", "I decide what would", "prove it wrong."]
    label = "Chris Nana Ampadu. Agents write the code. I decide what would prove it wrong. " + ", ".join(f"{v} {l}" for v, l in stats) + f". Counted from public logs, {date}."
    body = ""
    if narrow:
        w, h = 400, 640
        body += f'<g transform="translate(60 16) scale(.4667)">{mark(data, t)}</g>'
        for n, s in enumerate(lines):
            body += text(26, 346 + n * 38, s, 32, "url(#i)" if n else t["text"], 650, track=-0.025)
        for n, (v, l) in enumerate(stats):
            body += text(26, 480 + n * 44, v, 28, t["text"], 650, track=-0.02) + text(152, 479 + n * 44, l, 15, t["soft"])
        body += text(26, 614, f"From public logs, {date}", 13, t["soft"])
    else:
        w, h = 848, 400
        body += f'<g transform="translate(462 14) scale(.62)">{mark(data, t)}</g>'
        body += text(36, 58, "Chris Nana Ampadu", 16, t["soft"], 500)
        for n, s in enumerate(lines):
            body += text(36, 122 + n * 47, s, 40, "url(#i)" if n else t["text"], 650, track=-0.028)
        for n, (v, l) in enumerate(stats):
            x = 36 + n * 142
            body += text(x, 304, v, 30, t["text"], 650, track=-0.02)
            for m, part in enumerate(l.split("|")):
                body += text(x, 326 + m * 18, part, 13.5, t["soft"])
        body += text(36, 376, f"Arc: one agent session. Dot: one check not verified. {date}.", 11.5, t["soft"])
    return svg(w, h, label.replace("|", " "), t, body, css)


def card(t: dict, name: str, pitch: list[str], action: str, art: str, css: str = "") -> str:
    body = art + text(20, 168, name, 19, t["text"], 650, track=-0.02)
    for n, s in enumerate(pitch):
        body += text(20, 191 + n * 18, s, 13.5, t["soft"])
    body += text(20, 238, action, 13.5, t["iris"][0], 600)
    return svg(272, 256, f"{name}: {' '.join(pitch)} {action}", t, body, css)


def bar(x: float, y: float, w: float, fill: str, h: float = 7, extra: str = "") -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{fill}"{extra}/>'


def art_case(t: dict) -> str:
    out = f'<rect x="20" y="20" width="232" height="116" rx="10" fill="{t["paper"]}" stroke="{t["edge"]}"/>'
    rows = [("Build", 4), ("Compute", 5), ("Insight", 3)]  # three of the nine rubric rows; example scores
    for n, (l, v) in enumerate(rows):
        y = 48 + n * 32
        out += text(36, y + 4, l, 13, t["text"], 500)
        for d in range(5):
            out += f'<rect x="{124 + d * 23}" y="{y - 6}" width="18" height="12" rx="4" fill="{"url(#i)" if d < v else t["line"]}"/>'
    return out


def art_paste(t: dict) -> str:
    def slide(x: int, y: int, cls: str) -> str:
        s = f'<g{cls}><rect x="{x}" y="{y}" width="124" height="78" rx="6" fill="{t["paper"]}" stroke="{t["soft"]}"/>' + bar(x + 12, y + 12, 62, t["text"], 5)
        for n, h in enumerate((16, 26, 20, 36)):
            s += f'<rect x="{x + 14 + n * 26}" y="{y + 68 - h}" width="17" height="{h}" rx="2" fill="url(#i)"/>'
        return s + "</g>"
    return slide(20, 20, "") + slide(128, 58, ' class="p"')


def art_ink(t: dict) -> str:
    out = f'<rect x="20" y="20" width="232" height="116" rx="10" fill="{t["paper"]}" stroke="{t["edge"]}"/>'
    for n, (a, b) in enumerate(((58, 78), (88, 60), (40, 96))):
        y = 40 + n * 22
        out += bar(36, y, a, t["line"]) + f'<rect class="k" x="{42 + a}" y="{y - 4}" width="{b + 4}" height="15" rx="2" fill="{t["text"]}"/>'
        out += bar(52 + a + b, y, 236 - 52 - a - b, t["line"])
    return out + text(36, 122, "re-read: no leak found", 12.5, t["ok"], 500, "mono")


def main() -> None:
    data = json.loads(get("src/data/mark.json"))
    sessions = [s for p in data["projects"] for s in p["sessions"]]
    method = {s["id"]: s for s in json.loads(get("src/data/method.json"))["stats"]}
    merged = method["prs_merged"]
    first, last = (datetime.fromisoformat(d[:10]) for d in (data["cutoff"], data["generated_at"]))
    date = f"{first:%-d %b} to {last:%-d %b %Y}"
    released = dict(re.findall(r"repo: (\S+).*?released_on: (\S+)", get("src/data/projects.yml").decode(), re.S))
    data["projects"].sort(key=lambda p: released.get(p["repo"], "9999"))  # oldest innermost, the site last
    unproven = sum(s["not_verified"] or 0 for s in sessions)
    wide = [(str(len(sessions)), "agent sessions,|all logged"), (str(merged["value"]), "pull requests|merged by me"), (str(unproven), "checks I report|as not verified")]
    small = [(str(len(sessions)), "agent sessions, all logged"), (str(merged["value"]), "pull requests merged by me"), (str(unproven), "checks reported not verified")]
    OUT.mkdir(exist_ok=True)
    for theme, t in THEMES.items():
        files = {
            "hero": hero(t, data, wide, date, False),
            "hero-narrow": hero(t, data, small, date, True),
            "case-academy": card(t, "case-academy", ["Practise case interviews. See the", "words behind every score."], "Open the app", art_case(t)),
            "pasteproof": card(t, "pasteproof", ["PowerPoint decks built to keep", "their look when you paste them."], "See 44 slide types", art_paste(t), ".p{animation:p 5s ease-in-out infinite}@keyframes p{0%,15%,100%{transform:none}50%,65%{transform:translate(-14px,-10px)}}"),
            "inkproof": card(t, "inkproof", ["Removes words from a PDF, then", "proves they are gone."], "Watch the demo", art_ink(t), ".k{transform-box:fill-box;animation:k 6s ease-in-out infinite}@keyframes k{0%,45%,100%{transform:none}12%,24%{transform:scaleX(0)}}"),
        }
        for name, body in files.items():
            (OUT / f"{name}-{theme}.svg").write_text(body, encoding="utf-8")
            print(f"img/{name}-{theme}.svg {len(body) // 1024} KiB")


if __name__ == "__main__":
    main()
