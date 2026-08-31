# -*- coding: utf-8 -*-
"""ऑर्डर रजिस्टर — एक सादी फ़ाइल: `data/orders.jsonl`

हर ऑर्डर एक पंक्ति (JSON)। कोई डेटाबेस नहीं, इसलिए यह हर जगह चलती है —
Windows, Linux hosting, नेटवर्क ड्राइव, shared hosting… कहीं भी।
फ़ाइल को Notepad में खोलकर भी पढ़ा जा सकता है, और CSV बनाकर Excel में भी।

यहाँ कोई भुगतान/QR नहीं होता। ग्राहक फ़ॉर्म भरता है →
  1. ऑर्डर यहाँ दर्ज हो जाता है
  2. उसी की एक WhatsApp चिट्ठी बनकर आपके नंबर पर चली जाती है

ऑर्डर शीट सिर्फ़ /admin पन्ने पर दिखती है (पासवर्ड से)।
"""
import io, json, os, shutil, threading, time

from . import config

PATH = getattr(config, "ORDERS_FILE", None) or \
       os.path.join(config.DATA_DIR, "orders.jsonl")
_lock = threading.RLock()

STATUS_HI = {
    "new": u"नया", "seen": u"देख लिया", "quoted": u"रेट भेजा",
    "paid": u"पेमेंट मिला", "done": u"भेज दी ✅", "cancelled": u"रद्द",
}
STATUS = tuple(STATUS_HI.keys())

FIELDS = ("cust_name", "cust_phone", "note", "scope", "dcode", "bcode", "ucode",
          "district", "body", "ward", "wards_count", "voters", "rate_paise",
          "amount_paise", "poll_date", "template", "cand_name", "symbol_name",
          "symbol_file", "banner_file", "ward_banners", "evm", "lists")
NUMS = ("wards_count", "voters", "rate_paise", "amount_paise")


def _read():
    if not os.path.exists(PATH):
        return []
    out = []
    for line in io.open(PATH, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def _write_all(rows):
    """पूरी फ़ाइल दोबारा लिखो (हालत/नोट बदलने पर) — पहले नक़ल रख लो।"""
    if os.path.exists(PATH):
        try:
            shutil.copyfile(PATH, PATH + ".bak")
        except OSError:
            pass
    with io.open(PATH, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _append(rec):
    os.makedirs(os.path.dirname(PATH) or ".", exist_ok=True)
    with io.open(PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _code(n):
    """SV-3108-0007 — तारीख़ + क्रम।"""
    return "SV-%s-%04d" % (time.strftime("%d%m"), n)


def add(d):
    """नया ऑर्डर दर्ज करो, पूरा रिकॉर्ड लौटाओ।"""
    now = time.time()
    rec = {k: d.get(k, "") for k in FIELDS}
    for k in NUMS:
        try:
            rec[k] = int(rec.get(k) or 0)
        except (TypeError, ValueError):
            rec[k] = 0
    if isinstance(rec.get("lists"), (list, tuple)):
        rec["lists"] = ",".join(rec["lists"])
    if not isinstance(rec.get("ward_banners"), dict):
        rec["ward_banners"] = {}
    with _lock:
        have = _read()
        used = {r.get("code") for r in have}
        n = len(have) + 1
        while _code(n) in used:
            n += 1
        rec.update(code=_code(n), created_at=now, updated_at=now,
                   status="new", admin_note="")
        _append(rec)
    return rec


def one(code):
    return next((r for r in _read() if r.get("code") == code), None)


def rows(status="", limit=500, q=""):
    out = _read()
    if status:
        out = [r for r in out if r.get("status") == status]
    if q:
        ql = q.lower()
        out = [r for r in out if any(ql in str(r.get(k, "")).lower() for k in
                                     ("code", "cust_name", "cust_phone",
                                      "body", "ward", "district"))]
    out.sort(key=lambda r: r.get("created_at", 0), reverse=True)
    return out[:int(limit)]


def counts():
    all_ = _read()
    out = {k: 0 for k in STATUS}
    for r in all_:
        s = r.get("status", "new")
        out[s] = out.get(s, 0) + 1
    out["total"] = len(all_)
    out["earned_paise"] = sum(int(r.get("amount_paise") or 0) for r in all_
                              if r.get("status") in ("paid", "done"))
    return out


def update(code, **kw):
    ok = {k: v for k, v in kw.items() if k in ("status", "admin_note")}
    if not ok:
        return one(code)
    with _lock:
        rows_ = _read()
        hit = None
        for r in rows_:
            if r.get("code") == code:
                r.update(ok)
                r["updated_at"] = time.time()
                hit = r
        if hit is None:
            return None
        _write_all(rows_)
    return hit


CSV_COLS = [
    ("code", u"ऑर्डर नं."), ("created", u"दिनांक"), ("cust_name", u"नाम"),
    ("cust_phone", u"मोबाइल"), ("district", u"जिला"), ("body", u"निकाय"),
    ("ward", u"वार्ड"), ("scope_hi", u"काम"), ("voters", u"मतदाता"),
    ("rate_paise", u"दर (पैसे)"), ("amount_rs", u"राशि ₹"),
    ("template", u"डिज़ाइन"), ("cand_name", u"प्रत्याशी"),
    ("symbol_name", u"चुनाव चिन्ह"), ("evm", u"EVM क्रम"),
    ("banner_file", u"बैनर"), ("ward_banner_n", u"वार्ड-वार बैनर"),
    ("lists", u"PDF"), ("note", u"संदेश"),
    ("status_hi", u"हालत"), ("admin_note", u"अपना नोट"),
]


def show(r):
    """तालिका/CSV के लिए तैयार पंक्ति।"""
    from . import money
    r = dict(r)
    r.setdefault("status", "new")
    r["created"] = time.strftime("%d.%m.%Y %H:%M",
                                 time.localtime(r.get("created_at") or 0))
    sc = r.get("scope")
    r["scope_hi"] = (u"पूरा निकाय (%d वार्ड)" % (r.get("wards_count") or 0)
                     if sc == "body" else
                     (u"चुने हुए %d वार्ड" % (r.get("wards_count") or 0)
                      if sc == "some" else u"सिर्फ़ यह वार्ड"))
    r["amount_rs"] = money.rs(r.get("amount_paise"))
    r["status_hi"] = STATUS_HI.get(r.get("status", ""), r.get("status", ""))
    wb = r.get("ward_banners") or {}
    if isinstance(wb, str):
        try:
            wb = json.loads(wb)
        except ValueError:
            wb = {}
    r["ward_banners"] = wb
    r["ward_banner_n"] = len(wb)
    return r


def csv_text(status="", q=""):
    import csv
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([t for _k, t in CSV_COLS])
    for r in rows(status, 5000, q):
        s = show(r)
        w.writerow([s.get(k, "") for k, _t in CSV_COLS])
    return buf.getvalue()
