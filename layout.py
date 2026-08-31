# -*- coding: utf-8 -*-
"""Slip templates -- naam wahi jo aapke purane PDF me hain."""

# id = wahi code jo grahak ko dikhta hai (P-12, AT-8, AL-8 ...) -- ek hi naam
# har jagah: desk, PDF ka naam, WhatsApp aur grahak ka apna app.
TEMPLATES = [
    dict(id="P-16", old="A4=16", file="A4=16.pdf",
         label=u"P-16 — 16 स्लिप, बिना विज्ञापन (चौड़ा पेज)",
         cols=4, rows=4, land=True, art=None, per=16),
    dict(id="P-12", old="A4=12", file="A4=12.pdf",
         label=u"P-12 — 12 स्लिप, बिना विज्ञापन",
         cols=2, rows=6, land=False, art=None, per=12),
    dict(id="SR-10", old="A4=5", file="A4=5_Right Side Design.pdf",
         label=u"SR-10 — 10 स्लिप, चुनाव चिन्ह दायीं ओर",
         cols=2, rows=5, land=False, art="symbol-right", per=10),
    dict(id="SL-10", old="A4=10", file="A4=10 Left Design.pdf",
         label=u"SL-10 — 10 स्लिप, चुनाव चिन्ह बायीं ओर",
         cols=2, rows=5, land=False, art="symbol-left", per=10),
    dict(id="AT-9", old="A4=9", file="A4=9.pdf",
         label=u"AT-9 — 9 स्लिप, विज्ञापन ऊपर",
         cols=3, rows=3, land=False, art="banner", per=9),
    dict(id="AT-8", old="A4=8", file="A4=8.pdf",
         label=u"AT-8 — 8 स्लिप, विज्ञापन ऊपर",
         cols=2, rows=4, land=False, art="banner", per=8),
    dict(id="AL-8", old="A4=8a", file="A4=8a.pdf",
         label=u"AL-8 — 8 स्लिप, विज्ञापन बायीं ओर",
         cols=1, rows=8, land=False, art="banner-left", per=8),
    dict(id="AR-8", old="A4=8b", file="A4=8a.pdf",
         label=u"AR-8 — 8 स्लिप, विज्ञापन दायीं ओर",
         cols=1, rows=8, land=False, art="banner-right", per=8),
]
BY_ID = {t["id"]: t for t in TEMPLATES}
# purane naam (A4=12 aadi) bhi chalte rahein -- purane order na tootein
for _t in TEMPLATES:
    BY_ID.setdefault(_t["old"], _t)
BY_ID.setdefault("A4=9a", BY_ID["AT-9"])
BY_ID.setdefault("A4=8b", BY_ID["AR-8"])

# ---- Banner Maker ke nape hue design box (mm me, image ka asli area) ----
# Srot: Templet/Banner Maker/"बैनर मेकर - कैसे चलाएँ.txt"
DESIGNS = {
    "a8":  {"w": 94.6, "h": 34.2, "label": "A-8 (ऊपर की पट्टी)"},
    "s9":  {"w": 63.9, "h": 51.2, "label": "S-9 (ऊपर का बड़ा बैनर)"},
    "s10": {"w": 33.5, "h": 44.1, "label": "S-10 (बगल का डिज़ाइन)"},
}
DESIGN_OF = {"AT-8": "a8", "AL-8": "a8", "AR-8": "a8", "AT-9": "s9",
             "SR-10": "s10", "SL-10": "s10",
             # purane naam
             "A4=8": "a8", "A4=8a": "a8", "A4=8b": "a8",
             "A4=9": "s9", "A4=9a": "s9", "A4=5": "s10", "A4=10": "s10"}


def design_info(tid):
    """Template ke design/banner ka naap -- mm, cm, inch, px (200/300 DPI)."""
    code = DESIGN_OF.get(tid)
    if not code:
        return None
    d = DESIGNS[code]
    w, h = d["w"], d["h"]
    px = lambda mm, dpi: int(round(mm / 25.4 * dpi))
    return {
        "code": code, "label": d["label"],
        "mm":   "%.1f × %.1f mm" % (w, h),
        "cm":   "%.2f × %.2f cm" % (w / 10, h / 10),
        "inch": "%.2f × %.2f inch" % (w / 25.4, h / 25.4),
        "px200": "%d × %d px (200 DPI)" % (px(w, 200), px(h, 200)),
        "px300": "%d × %d px (300 DPI)" % (px(w, 300), px(h, 300)),
        "w_mm": w, "h_mm": h,
    }

LISTS = [
    dict(id="slip",   label="वोटर स्लिप (चुने हुए टेम्पलेट में)"),
    dict(id="hindi",  label="हिंदी वर्णमाला क्रम सूची"),
    dict(id="english", label="English Alphabetical सूची"),
    dict(id="family", label="परिवार वार (Family wise) सूची"),
]


def needs_banner(tid):
    t = BY_ID.get(tid) or {}
    return (t.get("art") or "").startswith("banner")


def needs_symbol(tid):
    return (BY_ID.get(tid) or {}).get("art") in ("symbol-left", "symbol-right")
