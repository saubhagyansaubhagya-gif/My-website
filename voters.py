# -*- coding: utf-8 -*-
"""अपलोड की गई XLSX से मतदाता पढ़ता है — Sample Mode में सिर्फ़ पहली
config.MAX_SAMPLE_ROWS (डिफ़ॉल्ट 24) data rows।

स्तंभों का मिलान मूल ऐप जैसा ही है; साथ में कुछ English नाम भी चल जाते हैं
ताकि नमूना बनाना आसान रहे।
"""
import os
from . import config

# XLSX का शीर्ष -> अंदर का नाम   (मूल ऐप के COLS जैसे ही)
COLS = {
    u"चुनाव": "election", u"जिला": "district", u"ग्राम पंचायत": "gp",
    u"वार्ड नं.": "ward", u"भाग सं.": "part", u"विधानसभा क्षेत्र": "vidhansabha",
    u"बूथ नं.": "booth_no", u"बूथ का पता": "booth", u"अर्हता दिनांक": "qual_date",
    u"अंतिम प्रकाशन दिनांक": "pub_date", u"मोहल्ला / क्षेत्र": "mohalla",
    u"क्रम संख्या": "sno", u"नाम": "name", u"संबंध": "rel",
    u"पिता/पति का नाम": "relname", u"लिंग": "sex", u"आयु": "age",
    u"मकान संख्या": "house", u"पहचान पत्र क्रमांक": "epic",
    u"सूची प्रकार": "list_type", u"पृष्ठ": "page",
    u"वार्ड_पुरुष": "w_m", u"वार्ड_स्त्री": "w_f", u"वार्ड_अन्य": "w_o",
    u"वार्ड_कुल": "w_t",
}
# नमूना बनाने वालों की सुविधा के लिए कुछ और नाम भी चलेंगे
ALIAS = {
    "sno": ["क्रम", "क्र.सं.", "क्रमांक", "sno", "s.no", "sr", "sr no", "serial"],
    "name": ["मतदाता का नाम", "वोटर का नाम", "name", "voter name", "elector name"],
    "rel": ["रिश्ता", "संबन्ध", "relation", "rel"],
    "relname": ["पिता / पति का नाम", "पिता का नाम", "पति का नाम",
                "father/husband", "father name", "relative name", "relname"],
    "sex": ["लिँग", "gender", "sex"],
    "age": ["उम्र", "age"],
    "house": ["मकान सं.", "मकान नं.", "house", "house no", "house number"],
    "epic": ["वोटर आई.डी.", "voter id", "epic", "epic no", "id card"],
    "ward": ["वार्ड", "वार्ड संख्या", "ward", "ward no"],
    "part": ["भाग", "भाग संख्या", "part", "part no"],
    "booth": ["मतदान केन्द्र", "मतदान केंद्र", "booth", "polling station"],
    "booth_no": ["मतदान केन्द्र सं.", "booth no", "polling station no"],
    "district": ["district", "जिला"],
    "body": ["निकाय", "नगर निकाय", "body", "ulb"],
    "mohalla": ["मोहल्ला", "क्षेत्र", "mohalla", "area"],
    "pub_date": ["प्रकाशन दिनांक", "publish date"],
}
_ALIAS_FLAT = {}
for _k, _vs in ALIAS.items():
    for _v in _vs:
        _ALIAS_FLAT[_v.strip().lower()] = _k

FILL = ("election", "district", "body", "gp", "ward", "part", "vidhansabha",
        "booth_no", "booth", "qual_date", "pub_date", "mohalla",
        "w_m", "w_f", "w_o", "w_t", "sex", "age")
NEVER_FILL = {"name", "sno", "relname", "rel", "epic", "house"}
SEXMAP = {u"पुरूष": "M", u"पुरुष": "M", u"स्त्री": "F", u"महिला": "F",
          u"अन्य": "O", "MALE": "M", "FEMALE": "F", "M": "M", "F": "F", "O": "O"}
NO_NAME = u"———"


class DataError(Exception):
    """उपयोगकर्ता को दिखाने लायक साफ़ ग़लती।"""


def _s(v):
    if v is None:
        return ""
    if isinstance(v, float) and v == int(v):
        v = int(v)
    return str(v).strip()


def _head_key(h):
    h = _s(h)
    if not h:
        return ""
    if h in COLS:
        return COLS[h]
    if u"नगर न" in h or u"पंचायत समिति" in h:
        return "body"
    return _ALIAS_FLAT.get(h.lower(), "")


def _fill_cols(wb):
    if "_भरें" not in wb.sheetnames:
        return set(FILL) - NEVER_FILL
    out = set(FILL)
    for r in wb["_भरें"].iter_rows(values_only=True):
        k = _head_key(r[0] if r else "")
        if k:
            out.add(k)
    return out - NEVER_FILL


def read(path, limit=None):
    """(मतदाता_सूची, meta) लौटाता है। limit = कितनी data rows लेनी हैं।

    meta में total_rows_in_file भी आता है — तभी बता पाते हैं कि
    "फ़ाइल में 5000 थे, नमूने में 24 लिए गए"।
    """
    if limit is None:
        limit = config.MAX_SAMPLE_ROWS
    if not path or not os.path.exists(path):
        raise DataError(u"XLSX फ़ाइल नहीं मिली।")
    if os.path.getsize(path) == 0:
        raise DataError(u"फ़ाइल खाली है — इसमें कुछ भी नहीं है।")

    import openpyxl
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception:
        raise DataError(u"यह मान्य XLSX फ़ाइल नहीं है (या फ़ाइल ख़राब है)। "
                        u"कृपया .xlsx फ़ाइल चुनें।")
    try:
        fill = _fill_cols(wb)
        ws = wb[wb.sheetnames[0]]
        rows = ws.iter_rows(values_only=True)
        try:
            head = [_s(h) for h in next(rows)]
        except StopIteration:
            raise DataError(u"फ़ाइल खाली है — कोई पंक्ति नहीं मिली।")

        idx = {}
        for i, h in enumerate(head):
            k = _head_key(h)
            if k and k not in idx:
                idx[k] = i
        if not idx:
            raise DataError(
                u"शीर्ष पंक्ति (header) पहचान में नहीं आई। पहली पंक्ति में "
                u"स्तंभों के नाम होने चाहिए — जैसे: क्रम संख्या, नाम, संबंध, "
                u"पिता/पति का नाम, लिंग, आयु, मकान संख्या, पहचान पत्र क्रमांक।")
        if "name" not in idx:
            raise DataError(u"ज़रूरी स्तंभ नहीं मिला: “नाम”। "
                            u"बाक़ी स्तंभ न हों तो चलेगा, पर नाम ज़रूरी है।")

        out, prev, seen = [], {}, 0
        for r in rows:
            if not r:
                continue
            rec = {}
            for k, i in idx.items():
                rec[k] = _s(r[i]) if i < len(r) else ""
            if not (rec.get("name") or rec.get("epic") or rec.get("sno")):
                continue                       # पूरी तरह खाली पंक्ति
            seen += 1
            if len(out) >= limit:
                continue                       # गिनते रहो, पर आगे मत जोड़ो
            if not rec.get("name"):
                rec["name"] = NO_NAME
            for k in fill:
                if not rec.get(k) and prev.get(k):
                    rec[k] = prev[k]
            rec["sex"] = SEXMAP.get(rec.get("sex", "").upper(),
                                    SEXMAP.get(rec.get("sex", ""),
                                               rec.get("sex", "")[:1].upper()))
            rec["latin"] = ""
            out.append(rec)
            prev = rec
    finally:
        try:
            wb.close()
        except Exception:
            pass

    if not out:
        raise DataError(u"इस फ़ाइल में कोई मतदाता नहीं मिला "
                        u"(शीर्ष पंक्ति के बाद कोई पंक्ति नहीं)।")
    return out, summarise(out, total_rows=seen)


def summarise(out, total_rows=None):
    f = out[0] if out else {}
    return {
        "district": f.get("district", ""), "body": f.get("body", ""),
        "gp": f.get("gp", ""), "ward": f.get("ward", ""),
        "election": f.get("election", ""), "pub_date": f.get("pub_date", ""),
        "total": len(out),
        "total_rows_in_file": int(total_rows if total_rows is not None else len(out)),
        "male": sum(1 for x in out if x.get("sex") == "M"),
        "female": sum(1 for x in out if x.get("sex") == "F"),
        "other": sum(1 for x in out if x.get("sex") not in ("M", "F")),
        "no_name": sum(1 for x in out if x.get("name") == NO_NAME),
        "parts": sorted({x.get("part", "") for x in out if x.get("part")},
                        key=lambda z: (len(z), z)),
    }


def group_parts(vs):
    """भाग-वार समूह; भाग न हो तो पूरा वार्ड एक ही समूह।"""
    g = {}
    for v in vs:
        g.setdefault(v.get("part", "") or "1", []).append(v)
    return [(k, g[k]) for k in sorted(g, key=lambda z: (len(str(z)), str(z)))]
