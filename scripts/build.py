"""Build the profile SVGs (banner, project cards, chequered band) into assets/.

Run: uv run --with fonttools --with brotli python scripts/build.py
GitHub shows README images as <img>, which cannot load web fonts, so every SVG
carries its own subset fonts as base64 woff2.
"""
import base64
import io
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Tokens from lights-out docs/DESIGN.md. Light = ivory theme, dark = red theme.
THEMES = {
    "light": dict(bg="#FBF8F4", surface="#F3ECE6", line="#E7DDD5", text="#2A0A0E", muted="#7A4B50",
                  accent="#B3121B", lamp_on="#C8141F", lamp_off="#7A4B50", pod="#2A0A0E", kerb_a="#C8141F", kerb_b="#FBF8F4"),
    "dark": dict(bg="#A3121C", surface="#8C0F18", line="#B9464E", text="#FBF7F1", muted="#F1C7C3",
                 accent="#FFD5CE", lamp_on="#FBF7F1", lamp_off="#B9464E", pod="#8C0F18", kerb_a="#FBF7F1", kerb_b="#A3121C"),
}

# role: (file, axis location)
FACES = {
    "display": ("Archivo-VF.woff2", {"wght": 800, "wdth": 125}),
    "label": ("Archivo-VF.woff2", {"wght": 600, "wdth": 75}),
    "body": ("Archivo-VF.woff2", {"wght": 400, "wdth": 100}),
    "accent": ("BodoniModa-Italic-VF.woff2", {"wght": 500}),
    "mono": ("MartianMono-VF.woff2", {"wght": 400}),
    "monob": ("MartianMono-VF.woff2", {"wght": 500}),
}
_static = {}


def face(role):
    if role not in _static:
        file, loc = FACES[role]
        _static[role] = instantiateVariableFont(TTFont(ROOT / "fonts" / file), loc)
    return _static[role]


def width(role, text, size, tracking=0.0):
    """Advance width in px (no kerning; close enough for layout)."""
    f = face(role)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    units = sum(hmtx[cmap[ord(c)]][0] for c in text)
    return units / upm * size + tracking * size * len(text)


def font_css(used):
    """@font-face rules with each role subset to the characters it draws."""
    rules = []
    for role, chars in used.items():
        buf = io.BytesIO()  # copy via save/load so subsetting does not touch the cache
        face(role).save(buf)
        buf.seek(0)
        f = TTFont(buf)
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "liga"]
        sub = subset.Subsetter(opts)
        sub.populate(text="".join(sorted(set(chars))))
        sub.subset(f)
        out = io.BytesIO()
        f.flavor = "woff2"
        f.save(out)
        b64 = base64.b64encode(out.getvalue()).decode()
        rules.append(f"@font-face{{font-family:p-{role};src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    return "".join(rules)


class Doc:
    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.body, self.used, self.css = [], {}, []

    def text(self, x, y, s, role, size, fill, tracking=0.0, anchor="start", cls=""):
        self.used.setdefault(role, set()).update(s)
        esc = s.replace("&", "&amp;").replace("<", "&lt;")
        ls = f' letter-spacing="{tracking * size:.2f}"' if tracking else ""
        c = f' class="{cls}"' if cls else ""
        self.body.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="p-{role}" font-size="{size}" fill="{fill}"'
                         f' text-anchor="{anchor}"{ls}{c}>{esc}</text>')

    def raw(self, s):
        self.body.append(s)

    def save(self, name):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}"'
               f' role="img" aria-label="{self.title}"><title>{self.title}</title>'
               f'<style>{font_css(self.used)}{"".join(self.css)}</style>{"".join(self.body)}</svg>')
        (ASSETS / name).write_text(svg, encoding="utf-8")
        return len(svg)


def wrap(role, text, size, max_w, tracking=0.0):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and width(role, trial, size, tracking) > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


def kerb(d, t, y, h, block=40):
    for i, x in enumerate(range(0, d.w, block)):
        d.raw(f'<rect x="{x}" y="{y}" width="{block}" height="{h}" fill="{t["kerb_a"] if i % 2 == 0 else t["kerb_b"]}"/>')


EASE = "cubic-bezier(0.16,1,0.3,1)"


def banner(theme):
    t = THEMES[theme]
    d = Doc(1200, 360, "Hemang Singh, full-stack developer and AI builder")
    d.raw(f'<rect width="1200" height="360" fill="{t["bg"]}"/>')
    if theme == "light":
        d.raw(f'<rect x="0.5" y="0.5" width="1199" height="359" fill="none" stroke="{t["line"]}"/>')

    # Start gantry: five pods of two lamps. Each column lights 0.7 s apart, then all go out together.
    first, step, out = 0.6, 0.7, 4.3
    pod_w, pod_h, gap = 54, 104, 14
    x0, y0 = 1136 - (5 * pod_w + 4 * gap), 44
    d.raw(f'<rect x="{x0 - 10}" y="{y0 + pod_h / 2 - 3}" width="{5 * pod_w + 4 * gap + 20}" height="6" fill="{t["pod"]}"/>')
    for i in range(5):
        px = x0 + i * (pod_w + gap)
        d.raw(f'<rect x="{px}" y="{y0}" width="{pod_w}" height="{pod_h}" rx="10" fill="{t["pod"]}"/>')
        for row in range(2):
            d.raw(f'<circle class="l{i}" cx="{px + pod_w / 2}" cy="{y0 + 27 + row * 50}" r="17" fill="{t["lamp_off"]}"/>')
        pct = (first + i * step) / out * 100
        d.css.append(f'@keyframes k{i}{{0%,{pct - 0.01:.2f}%{{fill:{t["lamp_off"]}}}{pct:.2f}%,100%{{fill:{t["lamp_on"]}}}}}'
                     f'.l{i}{{animation:k{i} {out}s linear 1}}')
    d.text(1136, y0 + pod_h + 32, "LIGHTS OUT  ·  SEASON 2026", "mono", 13, t["muted"], 0.04, "end", "r r5")

    # Name block, hung from the left gutter. Resting state is the finished frame.
    d.text(64, 84, "FULL-STACK DEVELOPER  ·  AI BUILDER", "label", 17, t["muted"], 0.1, cls="r r1")
    d.text(60, 196, "HEMANG", "display", 118, t["text"], -0.02, cls="r r2")
    d.text(60, 300, "SINGH", "display", 118, t["text"], -0.02, cls="r r3")
    sx = 60 + width("display", "SINGH", 118, -0.02) + 28
    d.text(sx, 300, "building fast, shipping clean.", "accent", 42, t["accent"], cls="r r4")
    kerb(d, t, 344, 16)

    d.css.append(f".r{{animation:rise .9s {EASE} both;transform-box:fill-box}}"
                 f"@keyframes rise{{from{{opacity:0;transform:translateY(28px)}}}}")
    for n, delay in enumerate([out + 0.1, out + 0.16, out + 0.24, out + 0.34, out + 0.42], 1):
        d.css.append(f".r{n}{{animation-delay:{delay:.2f}s}}")
    d.css.append("@media (prefers-reduced-motion:reduce){.r,circle{animation:none!important}}")
    return d.save(f"banner-{theme}.svg")


PROJECTS = [
    dict(n="01", name="Content OS 2.0", link="REPOSITORY",
         desc="Instagram research from one chat window. Each request goes to competitor analysis, location discovery or reel hook analysis.",
         stack="React · TypeScript · Supabase · Gemini", pre="", value="608+", label="unit tests"),
    dict(n="02", name="Cellulo", link="LIVE SITE",
         desc="Stores any file inside Google Sheets cells and restores it byte for byte, checked by SHA-256.",
         stack="Python · Sheets API · JavaScript", pre="up to", value="100 MB", label="file size"),
    dict(n="03", name="Silvée", link="LIVE SITE",
         desc="Quiet-luxury Mulberry silk store: a Next.js front end on a headless Shopify checkout.",
         stack="Next.js 16 · Shopify · Vercel", pre="", value="LIVE", label="silveeparis.com"),
    dict(n="04", name="Campaign Context Agent", link="REPOSITORY",
         desc="Finds a replacement influencer an agency can defend. A local model picks the tools; code checks every rule.",
         stack="FalkorDB · Ollama · FastAPI · React", pre="", value="9", label="rule checks per creator"),
]


def card(p, theme):
    t = THEMES[theme]
    W, H, notch, pad = 600, 390, 34, 36  # 390 fits the two-line name of card 04 above its stat
    d = Doc(W, H, f"Round {p['n']}: {p['name']}. {p['desc']}")
    # Pit board: tab cut from the top-right corner.
    d.raw(f'<path d="M1 1H{W - notch}L{W - 1} {notch}V{H - 1}H1Z" fill="{t["surface"]}" stroke="{t["line"]}" stroke-width="1.5"/>')
    d.raw(f'<rect x="{pad}" y="{pad}" width="28" height="6" fill="{t["lamp_on"] if theme == "light" else t["text"]}"/>')
    d.text(pad + 40, pad + 7, f"ROUND {p['n']}", "label", 15, t["muted"], 0.1)

    # Oversized outline numeral, bottom right.
    d.used.setdefault("display", set()).update(p["n"])
    d.raw(f'<text x="{W - 24}" y="{H - 26}" font-family="p-display" font-size="190" fill="none" stroke="{t["line"] if theme == "dark" else t["muted"]}"'
          f' stroke-opacity="{1 if theme == "dark" else 0.35}" stroke-width="1.5" text-anchor="end" letter-spacing="-6">{p["n"]}</text>')

    col = 392
    size = 40
    name_lines = wrap("display", p["name"].upper(), size, W - 2 * pad, -0.02)
    y = 108
    for line in name_lines:
        d.text(pad - 2, y, line, "display", size, t["text"], -0.02)
        y += size * 0.95
    y += 14
    for line in wrap("body", p["desc"], 18, col):
        d.text(pad, y, line, "body", 18, t["text"] if theme == "dark" else t["muted"])
        y += 26
    y += 10
    d.text(pad, y, p["stack"], "mono", 12.5, t["muted"])

    base = H - pad - 4
    if p["pre"]:
        d.text(pad, base - 50, p["pre"].upper(), "label", 14, t["muted"], 0.1)
    d.text(pad, base - 18, p["value"], "monob", 34, t["accent"])
    d.text(pad, base + 4, p["label"].upper(), "label", 14, t["muted"], 0.1)
    # Link hint with a drawn arrow (the fonts have no arrow glyph).
    lx = W - pad - 140
    d.text(lx, pad + 7, p["link"], "label", 15, t["text"], 0.1)
    ax = lx + width("label", p["link"], 15, 0.1) + 8
    d.raw(f'<path d="M{ax} {pad + 7}l10-10M{ax + 3} {pad - 3}h7v7" fill="none" stroke="{t["text"]}" stroke-width="1.6"/>')
    return d.save(f"card-{p['n']}-{theme}.svg")


def chequer(theme):
    t = THEMES[theme]
    d = Doc(1200, 32, "Chequered flag band")
    a, b = (t["text"], t["bg"]) if theme == "light" else (t["text"], t["bg"])
    d.raw(f'<rect width="1200" height="32" fill="{b}"/>')
    for row in range(2):
        for i in range(0, 75):
            if (i + row) % 2 == 0:
                d.raw(f'<rect x="{i * 16}" y="{row * 16}" width="16" height="16" fill="{a}"/>')
    return d.save(f"chequer-{theme}.svg")


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    for th in THEMES:
        print("banner", th, banner(th))
        for p in PROJECTS:
            print("card", p["n"], th, card(p, th))
        print("chequer", th, chequer(th))
