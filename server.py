# -*- coding: utf-8 -*-
"""नमूना वोटर स्लिप वेबसाइट — FastAPI सर्वर।

* डेटा साथ ही बंद (encrypted) रहता है — बाहर से कोई फ़ाइल नहीं ली जाती।
* मतदाता की जानकारी सिर्फ़ बनी हुई स्लिप/सूची (PDF) में जाती है —
  किसी API या पन्ने पर कच्चा डेटा नहीं दिखाया जाता।
* भुगतान (payment) और QR कोड का यहाँ कोई काम नहीं है — जान-बूझकर।
"""
import io, os, time, uuid, urllib.parse

from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.responses import (HTMLResponse, JSONResponse, FileResponse,
                               Response)
from fastapi.staticfiles import StaticFiles

from . import config, layout, fonts, build, store, symbols as SY
from . import money, orders
from .store import NoBundle
from .voters import DataError

app = FastAPI(title=config.APP_TITLE, docs_url=None, redoc_url=None)
HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(HERE, "ui.html")

# चालू नमूने — token -> {voters, meta, when}
SESS = {}
SESS_TTL = 3 * 3600
IMG_OK = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def _gc():
    cut = time.time() - SESS_TTL
    for k in [k for k, v in SESS.items() if v.get("when", 0) < cut]:
        SESS.pop(k, None)
    build.clean_old()


def _sess(token):
    s = SESS.get(str(token or ""))
    if not s:
        raise DataError(u"वार्ड चुना हुआ नहीं मिला — कृपया ऊपर से "
                        u"जिला / निकाय / वार्ड फिर से चुनिए।")
    return s


def _err(e, code=400):
    return JSONResponse({"error": str(e)}, status_code=code)


def _blank_list(tpl, ctx):
    """इस डिज़ाइन में जो खाने काम के हैं, उनमें से कौन-कौन खाली छोड़े गए।

    सादा डिज़ाइन (P-12 / P-16) में प्रत्याशी/चिन्ह/EVM छपते ही नहीं — इसलिए
    उन्हें “खाली” गिनने का कोई मतलब नहीं।
    """
    art = tpl.get("art") or ""
    out = []
    if art.startswith("banner") and not ctx["banner"]:
        out.append(u"बैनर")
    if art:
        if not ctx["cand_name"]:
            out.append(u"प्रत्याशी का नाम")
        if art in ("symbol-left", "symbol-right") and not ctx["symbol"]:
            out.append(u"चुनाव चिन्ह / लोगो")
        if not ctx["evm"]:
            out.append(u"EVM क्रम सं.")
    return out


# ------------------------------------------------------------------ पन्ना
@app.get("/", response_class=HTMLResponse)
def home():
    return io.open(UI, encoding="utf-8").read()


@app.get("/health")
def health():
    return {"ok": True, "app": "sample-voter-slip", "sample_mode": True,
            "max_sample_rows": config.MAX_SAMPLE_ROWS, "data": store.ready()}


@app.get("/api/boot")
def boot():
    try:
        fname = fonts.pick()[0]
        font_ok = True
    except Exception as e:                                   # noqa: BLE001
        fname, font_ok = str(e), False
    tpls = []
    for t in layout.TEMPLATES:
        t = dict(t)
        t["design"] = layout.design_info(t["id"])
        t["needs_banner"] = layout.needs_banner(t["id"])
        t["needs_symbol"] = layout.needs_symbol(t["id"])
        tpls.append(t)
    try:
        di, derr = store.info(), ""
    except NoBundle as e:
        di, derr = {}, str(e)
    return {
        "title": config.APP_TITLE, "title_hi": config.APP_TITLE_HI,
        "sample_mode": True, "max_rows": config.MAX_SAMPLE_ROWS,
        "year": config.ELECTION_YEAR, "font": fname, "font_ok": font_ok,
        "templates": tpls, "lists": layout.LISTS,
        "symbols": len(SY.all()), "data": di, "data_error": derr,
        "order_on": config.ORDER_ON, "wa": config.WHATSAPP_NUMBER,
        "version": getattr(config, "VERSION", ""),
        "checks": [{"what": a, "path": b, "ok": c} for a, b, c in config.check()],
    }


@app.get("/api/symbols")
def api_symbols():
    return SY.all()


# ------------------------------------------------------- क्षेत्र (drop-down)
@app.get("/api/districts")
def api_districts():
    try:
        return store.districts()
    except NoBundle as e:
        return _err(e, 503)


@app.get("/api/bodies")
def api_bodies(d: str):
    try:
        return store.bodies(d)
    except NoBundle as e:
        return _err(e, 503)


@app.get("/api/wards")
def api_wards(d: str, b: str):
    try:
        return store.wards(d, b)
    except NoBundle as e:
        return _err(e, 503)


@app.post("/api/pick")
async def api_pick(req: Request):
    """वार्ड चुनो — उसका नमूना डेटा सर्वर की स्मृति में रख लिया जाता है।

    लौटता सिर्फ़ गिनती और निकाय/वार्ड का नाम है — मतदाता की कोई जानकारी नहीं।
    """
    _gc()
    p = await req.json()
    if not (p.get("dcode") and p.get("bcode")):
        return _err(u"जिला और निकाय चुनना ज़रूरी है।")
    codes = [str(x) for x in (p.get("ucodes") or []) if str(x).strip()]
    if not codes and p.get("ucode"):
        codes = [str(p["ucode"])]
    if not codes:
        return _err(u"कम से कम एक वार्ड चुनिए।")
    first = str(p.get("ucode") or codes[0])
    if first not in codes:
        first = codes[0]
    try:
        vs, meta = store.voters(p["dcode"], p["bcode"], first)
        ws = store.wards(p["dcode"], p["bcode"])
    except NoBundle as e:
        return _err(e, 503)
    if not vs:
        return _err(u"इस वार्ड का नमूना डेटा बंडल में नहीं है।")
    token = uuid.uuid4().hex[:12]
    SESS[token] = {"voters": vs, "meta": meta, "ucodes": codes,
                   "when": time.time()}
    pick = [w for w in ws if str(w["code"]) in set(codes)]
    q = _sel_quote(SESS[token])
    return {
        "token": token, "loaded": len(vs), "limit": config.MAX_SAMPLE_ROWS,
        "body": meta.get("body", ""), "district": meta.get("district", ""),
        "ward": meta.get("ward", ""), "booth": meta.get("booth", ""),
        "ward_total": meta.get("ward_total", 0),
        "poll_date": meta.get("poll_date", ""), "poll_day": meta.get("poll_day", ""),
        "wards": [{"code": str(w["code"]), "ward_no": w.get("ward_no", ""),
                   "voters": w.get("voters", 0)} for w in pick],
        "quote": q, "slabs": money.table(),
        "note": (u"नमूना <b>वार्ड %s</b> का बनेगा (इस वार्ड में कुल %s मतदाता, "
                 u"नमूने में शुरू के %d)।" % (meta.get("ward", ""),
                                              money.ind(meta.get("ward_total") or 0),
                                              len(vs))),
    }


# ------------------------------------------------------------------ तस्वीरें
@app.post("/api/image")
async def api_image(f: UploadFile = File(...), kind: str = Form("banner")):
    """बैनर / चिन्ह (लोगो) की तस्वीर — वैकल्पिक। न दें तो जगह खाली रहेगी।"""
    ext = os.path.splitext(f.filename or "")[1].lower()
    if ext not in IMG_OK:
        return _err(u"सिर्फ़ PNG / JPG / WEBP तस्वीर चलेगी।")
    raw = await f.read()
    if len(raw) > config.MAX_UPLOAD_MB * 1024 * 1024:
        return _err(u"तस्वीर बहुत बड़ी है।")
    name = "%s_%s%s" % ("b" if kind == "banner" else "l",
                        uuid.uuid4().hex[:10], ext)
    io.open(os.path.join(config.UPLOAD_DIR, name), "wb").write(raw)
    return {"file": name, "url": "/uploads/" + name, "kind": kind}


# ------------------------------------------------------------------ बनाओ
@app.post("/api/generate")
async def api_generate(req: Request):
    p = await req.json()
    try:
        s = _sess(p.get("token"))
        ctx = build.make_ctx(p)
        kinds = [k for k in (p.get("lists") or ["slip"])
                 if k in ("slip", "hindi", "english", "family")] or ["slip"]
        meta = dict(s["meta"])
        meta["total_show"] = meta.get("total", 0)
        outdir = os.path.join(config.OUT_DIR, p.get("token"))
        files = build.run(s["voters"], ctx, meta, kinds, outdir=outdir)
    except DataError as e:
        return _err(e)
    except Exception as e:                                   # noqa: BLE001
        import traceback
        traceback.print_exc()
        return _err(u"नमूना बनाते समय गड़बड़ी: %s" % e, 500)
    s["when"] = time.time()
    tpl = layout.BY_ID[ctx["template"]]
    return {
        "ok": True,
        "files": [{"name": f["name"], "label": f["label"], "kind": f["kind"],
                   "size": f["size"],
                   "url": "/file/%s/%s" % (p["token"], urllib.parse.quote(f["name"]))}
                  for f in files],
        "summary": {
            "voters": len(s["voters"]), "template": tpl["id"],
            "per_page": tpl["per"],
            "pages": (len(s["voters"]) + 1 + tpl["per"] - 1) // tpl["per"],
            "blank": _blank_list(tpl, ctx),
            "ignored": ([] if tpl["art"] else
                        [k for k, v in ((u"प्रत्याशी का नाम", ctx["cand_name"]),
                                        (u"चुनाव चिन्ह", ctx["symbol"]),
                                        (u"EVM क्रम सं.", ctx["evm"])) if v]),
        },
    }


# ------------------------------------------------------------------ ऑर्डर
def _sel_quote(s):
    """जो वार्ड चुने हुए हैं उन्हीं की राशि।

    सब वार्ड चुन लें तो "पूरा निकाय" गिना जाता है; दर वैसे भी कुल मतदाता से
    तय होती है, इसलिए ज़्यादा चुनने पर अपने-आप सस्ती पड़ती है।
    """
    m = s["meta"]
    b = store._body(m.get("_dcode"), m.get("_bcode")) or {}
    ws = b.get("w", [])
    want = set(str(x) for x in (s.get("ucodes") or []))
    sel = [w for w in ws if str(w["c"]) in want]
    if not sel:
        raise DataError(u"कम से कम एक वार्ड चुनिए।")
    voters = sum(int(w.get("v") or 0) for w in sel)
    whole = len(sel) == len(ws) and len(ws) > 1
    nos = [str(w.get("no") or w["c"]) for w in sel]
    return {"scope": "body" if whole else ("some" if len(sel) > 1 else "ward"),
            "voters": voters, "rate": money.rate(voters),
            "paise": money.paise(voters), "rs": money.rs(money.paise(voters)),
            "line": money.line(voters),
            "wards": len(sel), "total_wards": len(ws), "ward_nos": nos,
            "ward_label": u", ".join(nos[:60]) + (u" …" if len(nos) > 60 else u"")}


@app.get("/api/quote")
def api_quote(token: str):
    try:
        q = _sel_quote(_sess(token))
        q["slabs"] = money.table()
        return q
    except DataError as e:
        return _err(e)


@app.post("/api/order")
async def api_order(req: Request):
    """ऑर्डर दर्ज करो और WhatsApp की चिट्ठी बनाकर लौटाओ।"""
    if not config.ORDER_ON:
        return _err(u"ऑर्डर लेना अभी बंद है।")
    p = await req.json()
    try:
        s = _sess(p.get("token"))
    except DataError as e:
        return _err(e)
    name = (p.get("cust_name") or "").strip()
    phone = "".join(ch for ch in str(p.get("cust_phone") or "") if ch.isdigit())
    if len(name) < 2:
        return _err(u"अपना नाम लिखिए।")
    if len(phone) < 10:
        return _err(u"10 अंक का मोबाइल नंबर लिखिए।")
    m = s["meta"]
    try:
        q = _sel_quote(s)
    except DataError as e:
        return _err(e)
    scope = q["scope"]
    ctx = build.make_ctx(p)
    tpl = layout.BY_ID[ctx["template"]]
    o = orders.add({
        "cust_name": name, "cust_phone": phone[-10:],
        "note": (p.get("note") or "").strip()[:500],
        "scope": scope,
        "dcode": m.get("_dcode", ""), "bcode": m.get("_bcode", ""),
        "ucode": m.get("_ucode", ""),
        "district": m.get("district", ""), "body": m.get("body", ""),
        "ward": q.get("ward_label", ""),
        "wards_count": q.get("wards", 0), "voters": q["voters"],
        "rate_paise": q["rate"], "amount_paise": q["paise"],
        "poll_date": (ctx.get("poll_date") or ""),
        "template": tpl["id"], "cand_name": ctx.get("cand_name", ""),
        "symbol_name": ctx.get("symbol_name", ""),
        "symbol_file": os.path.basename(ctx.get("symbol") or ""),
        "banner_file": os.path.basename(ctx.get("banner") or ""),
        "ward_banners": _ward_banners(p, q),
        "evm": ctx.get("evm", ""),
        "lists": ",".join(p.get("lists") or ["slip"]),
    })
    text = _wa_text(o, tpl)
    return {
        "ok": True, "code": o["code"], "amount": money.rs(o["amount_paise"]),
        "wa": "https://wa.me/%s%s?text=%s" % (
            config.WHATSAPP_CC, config.WHATSAPP_NUMBER,
            urllib.parse.quote(text)),
        "text": text,
    }


def _ward_banners(p, q):
    """वार्ड-वार बैनर — {वार्ड नं.: फ़ाइल}। सिर्फ़ वही जो सच में अपलोड हुई हों।"""
    got = p.get("ward_banners") or {}
    if not isinstance(got, dict):
        return {}
    ok = {}
    for code, fn in got.items():
        fn = os.path.basename(str(fn or ""))
        if fn and os.path.exists(os.path.join(config.UPLOAD_DIR, fn)):
            ok[str(code)] = fn
    return ok


def _wa_text(o, tpl):
    L = [u"नमस्ते 🙏  वोटर स्लिप का ऑर्डर",
         u"",
         u"ऑर्डर नं. : %s" % o["code"],
         u"नाम : %s" % o["cust_name"],
         u"मोबाइल : %s" % o["cust_phone"],
         u"",
         u"क्षेत्र : %s · %s" % (o["district"], o["body"])]
    if o["scope"] == "body":
        L.append(u"काम : पूरा निकाय — सभी %d वार्ड" % (o["wards_count"] or 0))
    elif o["scope"] == "some":
        L.append(u"काम : चुने हुए %d वार्ड" % (o["wards_count"] or 0))
        L.append(u"वार्ड : %s" % o["ward"])
    else:
        L.append(u"वार्ड : %s" % o["ward"])
        L.append(u"काम : सिर्फ़ यही वार्ड")
    L += [u"मतदाता : %s" % money.ind(o["voters"]),
          u"राशि : %s   (%s मतदाता × %d पैसे)" % (
              money.rs_hi(o["amount_paise"]),
              money.ind(o["voters"]), o["rate_paise"]),
          u"",
          u"डिज़ाइन : %s — %d स्लिप/पेज" % (o["template"], tpl["per"])]
    if o["cand_name"]:
        L.append(u"प्रत्याशी : %s" % o["cand_name"])
    if o["symbol_name"]:
        L.append(u"चुनाव चिन्ह : %s" % o["symbol_name"])
    elif o["symbol_file"]:
        L.append(u"चुनाव चिन्ह : अपना लोगो दिया है")
    if o["evm"]:
        L.append(u"EVM क्रम सं. : %s" % o["evm"])
    wb = o.get("ward_banners") or {}
    if wb and o["banner_file"]:
        L.append(u"बैनर : %d वार्ड के अलग-अलग + बाक़ी पर एक साझा" % len(wb))
    elif wb:
        L.append(u"बैनर : %d वार्ड के अलग-अलग बैनर दिए हैं" % len(wb))
    elif o["banner_file"]:
        L.append(u"बैनर : दिया है (ऑर्डर में सुरक्षित)")
    if o["poll_date"]:
        L.append(u"मतदान : %s" % o["poll_date"])
    lists = [x for x in (o["lists"] or "").split(",") if x]
    lab = dict((x["id"], x["label"]) for x in layout.LISTS)
    if lists:
        L.append(u"PDF : %s" % u", ".join(lab.get(x, x).split("(")[0].strip()
                                          for x in lists))
    if o["note"]:
        L += [u"", u"संदेश : %s" % o["note"]]
    L += [u"", u"— नमूना वेबसाइट से भेजा गया"]
    return u"\n".join(L)


# ------------------------------------------------------------ ऑर्डर शीट
ADMIN = os.path.join(HERE, "admin.html")


def _admin_ok(req, pw=""):
    """(ठीक?, वजह) — पहले कंप्यूटर, फिर पासवर्ड।"""
    if config.ADMIN_LOCAL_ONLY:
        host = (req.client.host if req.client else "") or ""
        if host not in ("127.0.0.1", "::1", "localhost"):
            return False, (u"ऑर्डर शीट सिर्फ़ उसी कंप्यूटर पर खुलती है जहाँ "
                           u"वेबसाइट चल रही है। (बदलना हो तो .env में "
                           u"ADMIN_LOCAL_ONLY=0)")
    if not config.ADMIN_PASS:
        return False, (u"पासवर्ड तय नहीं है — .env में ADMIN_PASS=... लिखिए।")
    if (pw or "") != config.ADMIN_PASS:
        return False, u"पासवर्ड ग़लत है।"
    return True, ""


@app.get("/admin", response_class=HTMLResponse)
def admin_page():
    return io.open(ADMIN, encoding="utf-8").read()


@app.get("/api/admin/orders")
def admin_orders(req: Request, pw: str = "", status: str = "", q: str = ""):
    ok, why = _admin_ok(req, pw)
    if not ok:
        return _err(why, 403)
    return {"rows": [orders.show(r) for r in orders.rows(status, 500, q)],
            "counts": orders.counts(),
            "status_hi": orders.STATUS_HI,
            "earned": money.rs(orders.counts().get("earned_paise", 0))}


@app.post("/api/admin/order")
async def admin_order_set(req: Request):
    p = await req.json()
    ok, why = _admin_ok(req, p.get("pw", ""))
    if not ok:
        return _err(why, 403)
    o = orders.update(p.get("code", ""), **{k: v for k, v in p.items()
                                            if k in ("status", "admin_note")})
    return orders.show(o) if o else _err(u"ऑर्डर नहीं मिला।", 404)


@app.get("/api/admin/orders.csv")
def admin_csv(req: Request, pw: str = "", status: str = "", q: str = ""):
    ok, why = _admin_ok(req, pw)
    if not ok:
        return _err(why, 403)
    csv = orders.csv_text(status, q)
    return Response(u"﻿" + csv, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition":
                             "attachment; filename*=UTF-8''" +
                             urllib.parse.quote(u"ऑर्डर_शीट.csv")})


@app.get("/file/{token}/{name}")
def api_file(token: str, name: str, dl: int = 0):
    root = os.path.abspath(os.path.join(config.OUT_DIR, os.path.basename(token)))
    p = os.path.abspath(os.path.join(root, os.path.basename(name)))
    if not p.startswith(root + os.sep) or not os.path.exists(p):
        return _err(u"फ़ाइल नहीं मिली।", 404)
    hdr = {"Content-Disposition": "%s; filename*=UTF-8''%s" % (
        "attachment" if dl else "inline", urllib.parse.quote(os.path.basename(p)))}
    return FileResponse(p, media_type="application/pdf", headers=hdr)


if os.path.isdir(config.SYMBOL_DIR):
    app.mount("/symbols", StaticFiles(directory=config.SYMBOL_DIR), name="symbols")
if os.path.isdir(config.UPLOAD_DIR):
    app.mount("/uploads", StaticFiles(directory=config.UPLOAD_DIR), name="uploads")
