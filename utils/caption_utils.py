"""Builds an ASS subtitle file with rounded caption boxes, borders and animations."""
import re
from PIL import ImageFont

THEMES = {
    "classic": {"label": "Classic", "text_color": "#FFFFFF", "box_color": "#000000", "border_color": "#FFFFFF", "corner_radius": 24},
    "neon":    {"label": "Neon",    "text_color": "#00F0FF", "box_color": "#0A0A23", "border_color": "#00F0FF", "corner_radius": 18},
    "sunset":  {"label": "Sunset",  "text_color": "#FFFFFF", "box_color": "#FF5E3A", "border_color": "#FFD166", "corner_radius": 32},
    "minimal": {"label": "Minimal", "text_color": "#111111", "box_color": "#FFFFFF", "border_color": "#DDDDDD", "corner_radius": 12},
    "hacker":  {"label": "Hacker",  "text_color": "#39FF14", "box_color": "#000000", "border_color": "#39FF14", "corner_radius": 4},
    "royal":   {"label": "Royal",   "text_color": "#FFD700", "box_color": "#2A1A5E", "border_color": "#FFD700", "corner_radius": 28},
}
ANIMATIONS = {"pop": "Pop", "typewriter": "Typewriter", "slide-up": "Slide up", "fade": "Fade", "none": "None"}

CX, CY = 540, 1380  # caption centre on a 1080x1920 canvas


def split_sentences(text):
    parts = re.split(r"(?<=[.!?\u06d4\u061f\u0964])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def hex_to_ass(hexcolor, alpha=0):
    h = hexcolor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return "&H%02X%02X%02X%02X&" % (alpha, b, g, r)


def ass_time(t):
    cs = int(round(max(t, 0) * 100))
    return "%d:%02d:%02d.%02d" % (cs // 360000, cs // 6000 % 60, cs // 100 % 60, cs % 100)


def _font(family, size):
    fam = family.strip()
    low = fam.lower().replace(" ", "")
    mapped = {"segoeui": "segoeuib.ttf", "nirmalaui": "NirmalaB.ttf", "tahoma": "tahomabd.ttf",
              "dejavusans": "DejaVuSans-Bold.ttf"}.get(low)
    for name in ([mapped] if mapped else []) + [low + "bd.ttf", low + "b.ttf", fam + "-Bold.ttf", fam + ".ttf", low + ".ttf",
                 "arialbd.ttf", "DejaVuSans-Bold.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return None


def _measure(font, text, size):
    return font.getlength(text) if font else len(text) * size * 0.6


def _esc(t):
    return t.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def _rounded_rect(w, h, r):
    r = min(r, w / 2, h / 2)
    if r < 1:
        return "m 0 0 l %.1f 0 %.1f %.1f 0 %.1f" % (w, w, h, h)
    c = r * 0.4477
    f = lambda *v: " ".join("%.1f" % x for x in v)
    return ("m " + f(r, 0) + " l " + f(w - r, 0) +
            " b " + f(w - c, 0, w, c, w, r) + " l " + f(w, h - r) +
            " b " + f(w, h - c, w - c, h, w - r, h) + " l " + f(r, h) +
            " b " + f(c, h, 0, h - c, 0, h - r) + " l " + f(0, r) +
            " b " + f(0, c, c, 0, r, 0))


def _anim(anim):
    if anim == "pop":
        return "\\pos(%d,%d)\\fscx70\\fscy70\\t(0,140,\\fscx100\\fscy100)" % (CX, CY)
    if anim == "slide-up":
        return "\\move(%d,%d,%d,%d,0,180)\\fad(120,0)" % (CX, CY + 70, CX, CY)
    if anim in ("fade", "typewriter"):
        return "\\pos(%d,%d)\\fad(100,80)" % (CX, CY)
    return "\\pos(%d,%d)" % (CX, CY)


def _chunks(words, font, size, max_w=880, max_words=4):
    out, cur = [], []
    for i, w in enumerate(words):
        trial = " ".join(x for _, x in cur + [(i, w)])
        if cur and (len(cur) >= max_words or _measure(font, trial, size) > max_w):
            out.append(cur)
            cur = []
        cur.append((i, w))
    if cur:
        out.append(cur)
    return out


def build_ass(timings, s):
    """timings: list of (sentence_text, start_seconds, duration_seconds)."""
    size = int(s["font_size"])
    family = s["font_family"]
    font = _font(family, size)
    padx, pady = size * 0.45, size * 0.28
    balpha = int(round(255 * (1 - float(s["box_opacity"]))))
    text_c, box_c, bor_c = hex_to_ass(s["text_color"]), hex_to_ass(s["box_color"]), hex_to_ass(s["border_color"])
    bw, radius, anim = float(s["border_width"]), float(s["corner_radius"]), s["animation"]
    a = _anim(anim)
    lang = s.get("language", "en")

    head = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 2", "",
        "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,"
        "Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,"
        "MarginV,Encoding",
        "Style: Default,%s,%d,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1"
        % (family, size), "",
        "[Events]", "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text",
    ]
    ev = []
    for sent, start, dur in timings:
        words = sent.split()
        if not words:
            continue
        weights = [len(w) + 1 + (3 if w[-1] in ",.!?;:\u060c\u06d4\u061f\u0964" else 0) for w in words]
        cum = [0]
        for w in weights:
            cum.append(cum[-1] + w)
        total = cum[-1]
        for ch in _chunks(words, font, size):
            a0, a1 = ch[0][0], ch[-1][0]
            cs = start + dur * cum[a0] / total
            ce = start + dur * cum[a1 + 1] / total
            text = _esc(" ".join(w for _, w in ch))
            w = _measure(font, text, size) * 1.06
            bwid, bhei = w + 2 * padx, size * 1.2 + 2 * pady
            box_tags = ("{\\an5" + a + "\\p1\\1c" + box_c + "\\1a&H%02X&" % balpha + "\\3c" + bor_c +
                        "\\bord%g\\shad0}" % bw)
            ev.append("Dialogue: 0,%s,%s,Default,,0,0,0,,%s%s{\\p0}" % (
                ass_time(cs), ass_time(ce), box_tags, _rounded_rect(bwid, bhei, radius)))
            txt_tags = ("{\\an5" + a + "\\fn" + family + "\\fs%d" % size + "\\b1\\1c" + text_c +
                        "\\bord0\\shad0}")
            if anim == "typewriter":
                if lang == "en":
                    cuts = list(range(1, len(text) + 1))
                else:  # Urdu/Hindi: reveal word by word (letters join / combine, so per-letter looks broken)
                    cuts, pos = [], 0
                    for wd in text.split():
                        pos = text.index(wd, pos) + len(wd)
                        cuts.append(pos)
                m = max(len(cuts), 1)
                for j, cut in enumerate(cuts):
                    t0 = cs + (ce - cs) * 0.6 * j / m
                    t1 = cs + (ce - cs) * 0.6 * (j + 1) / m if j < m - 1 else ce
                    shown = text[:cut] + "{\\alpha&HFF&}" + text[cut:]
                    ev.append("Dialogue: 1,%s,%s,Default,,0,0,0,,%s%s" % (
                        ass_time(t0), ass_time(t1), txt_tags, shown))
            else:
                ev.append("Dialogue: 1,%s,%s,Default,,0,0,0,,%s%s" % (
                    ass_time(cs), ass_time(ce), txt_tags, text))
    return "\n".join(head + ev) + "\n"
