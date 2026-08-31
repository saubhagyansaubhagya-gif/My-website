# -*- coding: utf-8 -*-
"""नमूना ऐप की सारी सेटिंग एक ही जगह — यहीं बदलिए, कहीं और नहीं।

Sample Mode की सबसे ज़रूरी सेटिंग: MAX_SAMPLE_ROWS
"""
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_env():
    p = os.path.join(BASE, ".env")
    if not os.path.exists(p):
        return None
    import io
    for line in io.open(p, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())
    return ".env"


ENV_FILE = _load_env()


def _p(key, default):
    v = os.environ.get(key, "").strip() or default
    return v if os.path.isabs(v) else os.path.join(BASE, v)


# ---------------------------------------------------------------- नमूना सेटिंग
# XLSX की सिर्फ़ इतनी data rows पढ़ी जाएँगी (header row अलग से)। यही "Sample Mode" है।
MAX_SAMPLE_ROWS = int(os.environ.get("MAX_SAMPLE_ROWS", "24") or 24)

# अपलोड की गई फ़ाइल की अधिकतम साइज़ (MB)
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "12") or 12)

VERSION = "2.0"          # पन्ने के नीचे दिखता है — कौन सा संस्करण चल रहा है
SAMPLE_MODE = True

# चुनाव चिन्हों में से कौन-से नहीं दिखाने — "chairman" = अध्यक्ष पद के मुक्त प्रतीक।
# फिर से दिखाने हों तो नीचे की सूची खाली कर दीजिए: SYMBOL_HIDE_KINDS = ()
SYMBOL_HIDE_KINDS = ("chairman",)
APP_TITLE = os.environ.get("APP_TITLE", "").strip() or \
    u"Rajasthan Voter Slip — Sample Creation"
APP_TITLE_HI = os.environ.get("APP_TITLE_HI", "").strip() or \
    u"राजस्थान वोटर स्लिप — नमूना निर्माण"

# ---------------------------------------------------------------- रास्ते
OUT_DIR    = _p("OUT_DIR", "out")
DATA_DIR   = os.path.join(BASE, "data")
ASSET_DIR  = os.path.join(BASE, "assets")
FONT_DIR   = os.path.join(ASSET_DIR, "fonts")
SYMBOL_DIR = os.path.join(ASSET_DIR, "symbols")
BANNER_DIR = os.path.join(ASSET_DIR, "banners")
UPLOAD_DIR = _p("UPLOAD_DIR", os.path.join("assets", "uploads"))

# ---------------------------------------------------------------- बंद डेटा
# साथ रखा हुआ मतदाता बंडल — बाहर से कोई फ़ाइल नहीं चाहिए।
BUNDLE_DAT = os.path.join(DATA_DIR, "bundle.dat")
BUNDLE_IDX = os.path.join(DATA_DIR, "bundle.idx")
# बंडल की चाबी — यह यहाँ नहीं, `.env` फ़ाइल में रहती है (और किसी को नहीं दी जाती)।
# .env न हो तो नीचे वाली बेकार चाबी लगती है और बंडल खुलेगा ही नहीं — यही ठीक है।
DATA_KEY = os.environ.get("DATA_KEY", "").strip() or "CHABI-.env-ME-RAKHIYE"
KEY_SET = DATA_KEY != "CHABI-.env-ME-RAKHIYE"

# ---------------------------------------------------------------- ऑर्डर
# ग्राहक का ऑर्डर इसी WhatsApp नंबर पर जाता है (देश कोड के बिना — 10 अंक)।
WHATSAPP_NUMBER = (os.environ.get("WHATSAPP_NUMBER", "").strip()
                   or "9983333119")
WHATSAPP_CC = os.environ.get("WHATSAPP_CC", "91").strip() or "91"
ORDER_ON = (os.environ.get("ORDER_ON", "1").strip() or "1") not in ("0", "no")

# ऑर्डर कहाँ लिखे जाएँ — hosting पर persistent disk हो तो उसका रास्ता दीजिए
ORDERS_FILE = _p("ORDERS_FILE", os.path.join("data", "orders.jsonl"))

# ऑर्डर शीट (/admin) का पासवर्ड — .env में अपना रखिए
ADMIN_PASS = os.environ.get("ADMIN_PASS", "").strip()
# 1 = /admin सिर्फ़ उसी कंप्यूटर से खुलेगा जहाँ वेबसाइट चल रही है
ADMIN_LOCAL_ONLY = (os.environ.get("ADMIN_LOCAL_ONLY", "1").strip()
                    or "1") not in ("0", "no")

BRAND         = os.environ.get("BRAND_NAME", "").strip() or u"नमूना"
PORT          = int(os.environ.get("APP_PORT", "8200") or 8200)
HOST          = os.environ.get("APP_HOST", "127.0.0.1")
ELECTION_YEAR = os.environ.get("ELECTION_YEAR", "2026").strip() or "2026"

# पुरानी फ़ाइलें कितनी देर बाद अपने-आप हटें (मिनट) — 0 = कभी नहीं
CLEAN_AFTER_MIN = int(os.environ.get("CLEAN_AFTER_MIN", "180") or 0)

for d in (OUT_DIR, BANNER_DIR, UPLOAD_DIR):
    os.makedirs(d, exist_ok=True)


def check():
    """क्या-क्या मौजूद है, उसकी रिपोर्ट (जाँच पन्ने के लिए)।"""
    out = []
    out.append((u"मतदाता बंडल", BUNDLE_DAT, os.path.exists(BUNDLE_DAT)))
    out.append((u"फ़ॉन्ट फ़ोल्डर", FONT_DIR, os.path.isdir(FONT_DIR)))
    out.append((u"symbols.json", os.path.join(DATA_DIR, "symbols.json"),
                os.path.exists(os.path.join(DATA_DIR, "symbols.json"))))
    n = len(os.listdir(SYMBOL_DIR)) if os.path.isdir(SYMBOL_DIR) else 0
    out.append((u"चुनाव चिन्ह (png)", SYMBOL_DIR, n > 0))
    out.append((u"आउटपुट फ़ोल्डर", OUT_DIR, os.path.isdir(OUT_DIR)))
    return out
