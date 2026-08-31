# -*- coding: utf-8 -*-
"""राशि का हिसाब — पैसे (पूर्णांक) में, कभी float में नहीं।

दर **कुल मतदाता** की संख्या से तय होती है — जितने ज़्यादा मतदाता, उतनी कम दर:

    10,000 से कम          →  15 पैसे प्रति मतदाता
    10,000 – 20,000 तक    →  14 पैसे
    20,000 – 30,000 तक    →  13 पैसे
    30,000 – 40,000 तक    →  12 पैसे
    40,000 – 50,000 तक    →  11 पैसे
    50,000 और उससे ऊपर    →  10 पैसे

यही नियम एक वार्ड, कई वार्ड और पूरे निकाय — तीनों पर लगता है।
बदलना हो तो `.env` में एक ही पंक्ति:

    PRICE_SLABS=10000:15,20000:14,30000:13,40000:12,50000:11,*:10

(हर टुकड़ा "जिससे कम:दर"; आख़िरी `*:दर` = उससे ऊपर सबके लिए)
यहाँ कोई QR / online payment नहीं है — सिर्फ़ राशि बताई जाती है।
"""
import os
from . import config                          # noqa: F401  (.env पहले लोड हो)

DEFAULT_SLABS = "10000:15,20000:14,30000:13,40000:12,50000:11,*:10"


def _parse(s):
    """'10000:15,...,*:10' -> ([(10000,15), …], 10)"""
    out, last = [], 10
    for bit in str(s or "").split(","):
        bit = bit.strip()
        if not bit or ":" not in bit:
            continue
        upto, rate = bit.split(":", 1)
        upto, rate = upto.strip(), rate.strip()
        try:
            r = int(rate)
        except ValueError:
            continue
        if upto in ("*", "", "-"):
            last = r
        else:
            try:
                out.append((int(upto), r))
            except ValueError:
                pass
    out.sort()
    return out, last


SLABS, LAST_RATE = _parse(os.environ.get("PRICE_SLABS", "") or DEFAULT_SLABS)


def rate(voters):
    """इतने मतदाता पर कितने पैसे प्रति मतदाता।"""
    try:
        v = int(voters or 0)
    except (TypeError, ValueError):
        v = 0
    for upto, r in SLABS:
        if v < upto:
            return r
    return LAST_RATE


def paise(voters):
    try:
        v = max(0, int(voters or 0))
    except (TypeError, ValueError):
        v = 0
    return v * rate(v)


def ind(n):
    """भारतीय अल्पविराम — 432488 -> '4,32,488'"""
    s = str(abs(int(n or 0)))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if int(n or 0) < 0 else "") + s


def rs(p):
    """108615 -> '1,086.15'  (भारतीय अल्पविराम के साथ)"""
    p = int(p or 0)
    return "%s.%02d" % (ind(p // 100), p % 100)


def rs_hi(p):
    return u"₹" + rs(p)


def line(voters):
    """'7,241 मतदाता × 15 पैसे = ₹1,086.15'"""
    v = int(voters or 0)
    return u"%s मतदाता × %d पैसे = %s" % (ind(v), rate(v), rs_hi(paise(v)))


def table():
    """दर की सूची — फ़ॉर्म में दिखाने के लिए।"""
    out, lo = [], 0
    for upto, r in SLABS:
        out.append({"from": lo, "upto": upto, "rate": r,
                    "label": (u"%s से कम" % ind(upto)) if lo == 0 else
                             (u"%s – %s" % (ind(lo), ind(upto)))})
        lo = upto
    out.append({"from": lo, "upto": 0, "rate": LAST_RATE,
                "label": u"%s और ऊपर" % ind(lo)})
    return out


def one(voters, wards=0, scope="ward"):
    """किसी एक विकल्प का पूरा हिसाब।"""
    v = int(voters or 0)
    return {"scope": scope, "voters": v, "wards": int(wards or 0),
            "rate": rate(v), "paise": paise(v), "rs": rs(paise(v)),
            "line": line(v)}


def quote(ward_voters, body_voters, wards=0):
    """दोनों विकल्पों की राशि — फ़ॉर्म में दिखाने के लिए।"""
    return {"ward": one(ward_voters, 1, "ward"),
            "body": one(body_voters, wards, "body")}
