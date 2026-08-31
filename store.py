# -*- coding: utf-8 -*-
"""साथ रखा हुआ (encrypted) मतदाता बंडल — जिला / निकाय / वार्ड और उनका डेटा।

बाहर से कोई फ़ाइल नहीं चाहिए। पूरा डेटा `data/bundle.dat` + `data/bundle.idx`
में बंद है और सिर्फ़ चुने हुए वार्ड का टुकड़ा ही खोला जाता है।
"""
import os, threading
from . import config, safe

_lock = threading.Lock()
_c = {}


class NoBundle(Exception):
    """बंडल है ही नहीं / खुल नहीं रहा।"""


def _load():
    if "idx" in _c:
        return _c
    with _lock:
        if "idx" in _c:
            return _c
        if not (os.path.exists(config.BUNDLE_IDX) and
                os.path.exists(config.BUNDLE_DAT)):
            raise NoBundle(
                u"मतदाता बंडल नहीं मिला (data/bundle.dat)। "
                u"इसे बनाने के लिए एक बार `tools/data_banao.py` चलाइए।")
        try:
            with open(config.BUNDLE_IDX, "rb") as f:
                idx = safe.open_(f.read(), config.DATA_KEY)
        except Exception as e:                                # noqa: BLE001
            if not getattr(config, "KEY_SET", True):
                raise NoBundle(
                    u"बंडल की चाबी नहीं मिली। `.env` फ़ाइल बनाइए और उसमें "
                    u"DATA_KEY=आपकी-चाबी लिखिए (नमूना: .env.example)।")
            raise NoBundle(u"बंडल खुल नहीं रहा — DATA_KEY शायद अलग है। (%s)" % e)
        _c["idx"] = idx
        _c["rd"] = safe.Reader(config.BUNDLE_DAT, config.DATA_KEY)
    return _c


def ready():
    try:
        _load()
        return True
    except NoBundle:
        return False


def info():
    c = _load()
    m = c["idx"].get("meta", {})
    return {"districts": len(c["idx"].get("tree", [])),
            "bodies": m.get("bodies", 0), "wards": m.get("wards", 0),
            "rows_per_ward": m.get("rows_per_ward", config.MAX_SAMPLE_ROWS),
            "built": m.get("built", ""), "year": m.get("year", "")}


def districts():
    return [{"code": d["c"], "name": d["n"], "name_hi": d.get("h") or d["n"],
             "bodies": len(d.get("b", []))} for d in _load()["idx"]["tree"]]


def _dist(dcode):
    for d in _load()["idx"]["tree"]:
        if str(d["c"]) == str(dcode):
            return d
    return None


def bodies(dcode):
    d = _dist(dcode) or {}
    return [{"code": b["c"], "name": b["n"], "name_hi": b.get("h") or b["n"],
             "kind": b.get("k", ""), "wards": len(b.get("w", [])),
             "voters": b.get("v", 0), "poll_date": b.get("pd", ""),
             "poll_day": b.get("pdy", ""), "phase": b.get("ph", "")}
            for b in d.get("b", [])]


def _body(dcode, bcode):
    d = _dist(dcode) or {}
    for b in d.get("b", []):
        if str(b["c"]) == str(bcode):
            return b
    return None


def wards(dcode, bcode):
    b = _body(dcode, bcode) or {}
    return [{"code": w["c"], "ward_no": w.get("no", ""), "name": w.get("n", ""),
             "voters": w.get("v", 0), "male": w.get("m", 0),
             "female": w.get("f", 0), "rows": w.get("r", 0)}
            for w in b.get("w", [])]


def _ward(dcode, bcode, ucode):
    b = _body(dcode, bcode) or {}
    for w in b.get("w", []):
        if str(w["c"]) == str(ucode):
            return w
    return None


def voters(dcode, bcode, ucode):
    """(मतदाता सूची, meta) — सिर्फ़ इसी वार्ड का टुकड़ा खोला जाता है।"""
    c = _load()
    d, b, w = _dist(dcode), _body(dcode, bcode), _ward(dcode, bcode, ucode)
    if not w:
        raise NoBundle(u"यह वार्ड बंडल में नहीं है।")
    rec = c["rd"].get(w["o"], w["l"])
    vs = rec.get("v", [])
    meta = {
        "_dcode": str(dcode), "_bcode": str(bcode), "_ucode": str(ucode),
        "district": (d or {}).get("h") or (d or {}).get("n", ""),
        "body": (b or {}).get("h") or (b or {}).get("n", ""),
        "ward": str(w.get("no", "") or ""),
        "booth": rec.get("booth", ""), "booth_no": rec.get("booth_no", ""),
        "total": len(vs),
        "ward_total": w.get("v", 0), "ward_male": w.get("m", 0),
        "ward_female": w.get("f", 0),
        "male": sum(1 for x in vs if x.get("sex") == "M"),
        "female": sum(1 for x in vs if x.get("sex") == "F"),
        "other": sum(1 for x in vs if x.get("sex") not in ("M", "F")),
        "parts": sorted({x.get("part", "") for x in vs if x.get("part")}),
        "poll_date": (b or {}).get("pd", ""), "poll_day": (b or {}).get("pdy", ""),
    }
    for v in vs:
        v.setdefault("latin", "")
    return vs, meta
