# -*- coding: utf-8 -*-
"""चुनाव चिन्हों की सूची।

config.SYMBOL_HIDE_KINDS में लिखे प्रकार यहाँ से छाँट दिए जाते हैं —
अभी "chairman" (अध्यक्ष पद के मुक्त प्रतीक) नहीं दिखाए जाते।
"""
import io, json, os
from . import config

_c = {}


def all():
    if not _c:
        p = os.path.join(config.DATA_DIR, "symbols.json")
        rows = json.load(io.open(p, encoding="utf-8")) if os.path.exists(p) else []
        hide = set(getattr(config, "SYMBOL_HIDE_KINDS", ()) or ())
        _c["v"] = [s for s in rows if (s.get("kind") or "") not in hide]
    return _c["v"]


def by_id(sid):
    return next((s for s in all() if s["id"] == sid), None)
