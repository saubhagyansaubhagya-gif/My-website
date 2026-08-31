# -*- coding: utf-8 -*-
"""हिंदी के लिए सही फ़ॉन्ट ढूँढता है।

क्रम:
  1. .env का FONT_FILE / FONT_FILE_BOLD
  2. Windows की Nirmala UI / Mangal / Utsaah  (मूल ऐप जैसा ही रूप)
  3. साथ रखा हुआ assets/fonts वाला फ़ॉन्ट  (Linux/hosting पर यही चलेगा)
  4. सिस्टम में पड़ा कोई Devanagari फ़ॉन्ट
"""
import os, glob
from . import config

WIN = r"C:\Windows\Fonts"

CANDIDATES = [
    (u"Nirmala UI", os.path.join(WIN, "Nirmala.ttf"), os.path.join(WIN, "NirmalaB.ttf")),
    (u"Mangal",     os.path.join(WIN, "mangal.ttf"),  os.path.join(WIN, "mangalb.ttf")),
    (u"Utsaah",     os.path.join(WIN, "utsaah.ttf"),  os.path.join(WIN, "utsaahb.ttf")),
]

LINUX_GUESS = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
    "/usr/share/fonts/truetype/Sarai/Sarai.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Regular.ttf",
]


def _pair(reg):
    """Regular के साथ का Bold ढूँढो (नाम में Regular->Bold बदलकर)।"""
    base = os.path.basename(reg)
    for a, b in (("Regular", "Bold"), ("regular", "bold"), ("-R.", "-B.")):
        cand = os.path.join(os.path.dirname(reg), base.replace(a, b))
        if base != os.path.basename(cand) and os.path.exists(cand):
            return cand
    hits = [p for p in glob.glob(os.path.join(os.path.dirname(reg), "*"))
            if "bold" in os.path.basename(p).lower()
            and p.lower().endswith((".ttf", ".otf"))]
    return hits[0] if hits else reg


def _bundled():
    """assets/fonts में रखा फ़ॉन्ट — hosting पर यही काम आता है।"""
    files = sorted(glob.glob(os.path.join(config.FONT_DIR, "*.ttf")) +
                   glob.glob(os.path.join(config.FONT_DIR, "*.otf")))
    if not files:
        return None
    reg = None
    for f in files:                       # पहले Regular ढूँढो
        n = os.path.basename(f).lower()
        if "bold" in n or "italic" in n:
            continue
        if "regular" in n:
            reg = f
            break
        reg = reg or f
    if not reg:
        return None
    name = os.path.basename(reg).split("-")[0].split(".")[0]
    return (name, reg, _pair(reg))


def pick():
    """(नाम, regular_path, bold_path) लौटाता है।"""
    force = os.environ.get("FONT_FILE", "").strip()
    if force and os.path.exists(force):
        b = os.environ.get("FONT_FILE_BOLD", "").strip() or force
        return (os.path.basename(force), force, b if os.path.exists(b) else force)
    for name, r, b in CANDIDATES:              # Windows
        if os.path.exists(r):
            return (name, r, b if os.path.exists(b) else r)
    u = _bundled()                             # साथ रखा हुआ
    if u:
        return u
    for p in LINUX_GUESS:                      # सिस्टम
        if os.path.exists(p):
            return (os.path.basename(p), p, _pair(p))
    raise RuntimeError(
        u"हिंदी फ़ॉन्ट नहीं मिला। assets/fonts में कोई Devanagari .ttf/.otf रखें "
        u"(जैसे Noto Sans Devanagari)।")
