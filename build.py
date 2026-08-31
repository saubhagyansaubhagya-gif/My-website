# -*- coding: utf-8 -*-
"""नमूना PDF बनाने का काम — मूल ऐप के generate.run_order का हल्का रूप।

यहाँ न कोई masters.sqlite है, न कार्यक्रम, न भुगतान/QR।
सिर्फ़: मतदाता + विकल्प  ->  PDF
"""
import os, re, time

from . import config, layout, pdfgen, symbols as SY
from .voters import DataError

SAFE = re.compile(r"[^\wऀ-ॿ .\-]+")
LIST_LABEL = {"hindi": u"हिंदी_वर्णमाला", "english": u"English_Alphabetical",
              "family": u"परिवार_वार"}


def safe(s, n=60):
    s = SAFE.sub("", str(s or "")).strip().replace(" ", "_")
    return (s[:n] or "file")


def norm_template(t):
    """'P-12', 'at-8', 'A4=12' — किसी भी नाम से सही टेम्पलेट।"""
    t = str(t or "").strip()
    if t in layout.BY_ID:
        return t
    up = t.upper().replace("_", "-").replace(" ", "")
    if up in layout.BY_ID:
        return up
    m = re.match(r"^(P|AT|AL|AR|SL|SR)-?(\d+)$", up)
    if m and ("%s-%s" % (m.group(1), m.group(2))) in layout.BY_ID:
        return "%s-%s" % (m.group(1), m.group(2))
    m = re.search(r"a4[^0-9]*(\d+)([ab]?)", t.lower())
    if m and ("A4=%s%s" % (m.group(1), m.group(2))) in layout.BY_ID:
        return "A4=%s%s" % (m.group(1), m.group(2))
    return "P-12"


def resolve_symbol(name_or_id="", file_hint=""):
    """चिन्ह/लोगो का PNG ढूँढो — अपलोड की गई तस्वीर, id, फ़ाइल-नाम या हिंदी नाम।
    कुछ न दिया हो तो ("", "") — यानी खाली, कोई डिफ़ॉल्ट नहीं।"""
    if file_hint:
        base = os.path.basename(file_hint)
        up = os.path.join(config.UPLOAD_DIR, base)      # उपयोगकर्ता का अपना लोगो
        if os.path.exists(up):
            return up, ""
        p = os.path.join(config.SYMBOL_DIR, base)       # अंदर रखे चुनाव चिन्ह
        if os.path.exists(p):
            nm = next((s["name"] for s in SY.all() if s["file"] == base), "")
            return p, nm
    q = (name_or_id or "").strip()
    if not q:
        return "", ""
    for s in SY.all():
        if q in (s["id"], s["file"]) or q == s["name"]:
            return os.path.join(config.SYMBOL_DIR, s["file"]), s["name"]
    for s in SY.all():
        if q and (q in s["name"] or s["name"] in q):
            return os.path.join(config.SYMBOL_DIR, s["file"]), s["name"]
    return "", q


def make_ctx(p):
    """UI से आए विकल्पों को slip के ctx में बदलो।

    ज़रूरी नियम: जो खाना उपयोगकर्ता ने खाली छोड़ा है वह खाली ही रहेगा —
    न कोई डिफ़ॉल्ट नाम, न 'N/A', न नक़ली चिन्ह/बैनर/EVM.
    """
    sym_path, sym_name = ("", "")
    if p.get("symbol_file") or p.get("symbol_name"):
        sym_path, sym_name = resolve_symbol(p.get("symbol_name", ""),
                                            p.get("symbol_file", ""))
    ban = (p.get("banner_file") or "").strip()
    if ban:
        ban = ban if os.path.isabs(ban) else os.path.join(config.UPLOAD_DIR,
                                                          os.path.basename(ban))
    tpl = norm_template(p.get("template") or "P-12")
    return dict(
        body_name=(p.get("body_name") or "").strip(),
        ward=str(p.get("ward", "") or "").strip(),
        poll_date=(p.get("poll_date") or "").strip(),
        poll_day=(p.get("poll_day") or "").strip(),
        cand_name=(p.get("cand_name") or "").strip(),
        symbol_name=(sym_name or "").strip(),
        evm=str(p.get("evm", "") or "").strip(),
        symbol=sym_path if (sym_path and os.path.exists(sym_path)) else "",
        banner=ban if (ban and os.path.exists(ban)) else "",
        template=tpl,
    )


def run(voters, ctx, meta, kinds=("slip",), outdir="", stem=""):
    """PDF बनाओ। लौटाता है: [{kind, name, path, size, label}]"""
    if not voters:
        raise DataError(u"कोई मतदाता नहीं — पहले XLSX चुनिए या नमूना डेटा लीजिए।")
    tpl = layout.BY_ID[ctx["template"]]
    outdir = outdir or os.path.join(config.OUT_DIR, "s%d" % int(time.time() * 1000))
    os.makedirs(outdir, exist_ok=True)
    stem = stem or (u"%s_वार्ड-%s" % (safe(ctx.get("body_name") or u"नमूना", 30),
                                      safe(ctx.get("ward") or "0", 6)))
    files = []
    for i, kind in enumerate(kinds, 1):
        if kind == "slip":
            name = u"%d_%s_स्लिप_%s.pdf" % (i, stem, safe(tpl["id"], 10))
            f = os.path.join(outdir, name)
            pdfgen.slip_pdf(voters, ctx, f, meta=meta)
            label = u"वोटर स्लिप — %s" % tpl["label"].split(u"—")[0].strip()
        else:
            name = u"%d_%s_%s.pdf" % (i, stem, LIST_LABEL[kind])
            f = os.path.join(outdir, name)
            pdfgen.list_pdf(voters, ctx, meta, kind, f)
            label = dict((x["id"], x["label"]) for x in layout.LISTS)[kind]
        files.append({"kind": kind, "name": name, "label": label, "path": f,
                      "size": os.path.getsize(f)})
    return files


def clean_old(minutes=None):
    """पुराने नमूने अपने-आप हटाओ — hosting पर डिस्क न भरे।"""
    mins = config.CLEAN_AFTER_MIN if minutes is None else minutes
    if not mins:
        return 0
    import shutil
    cut, n = time.time() - mins * 60, 0
    for d in (config.OUT_DIR, config.UPLOAD_DIR):
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            p = os.path.join(d, f)
            try:
                if os.path.getmtime(p) < cut:
                    shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) \
                        else os.remove(p)
                    n += 1
            except OSError:
                pass
    return n
