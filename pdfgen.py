# -*- coding: utf-8 -*-
"""Chaaron PDF banata hai -- voter slip + 3 soochiyan."""
import os, io
from fpdf import FPDF

_IMG_SIZES = {}


def _img_size(path):
    v = _IMG_SIZES.get(path)
    if v is None:
        from PIL import Image
        with Image.open(path) as im:
            v = _IMG_SIZES[path] = im.size
    return v


def img_fit(d, path, x, y, w, h):
    """Tasveer ko box ke ANDAR poora fit karo (crop nahi, khinchav nahi)."""
    try:
        iw, ih = _img_size(path)
        r = min(w / iw, h / ih)
        dw, dh = iw * r, ih * r
        d.image(path, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh)
    except Exception:
        pass
from . import config, fonts, layout
from .hindi import to_latin, hi_key, en_key

FN = "hi"
GREY = (238, 238, 238)
DARK = (25, 25, 25)
LINE = (120, 120, 120)

# ---- padhne me aasan rakhne ke liye rang ----------------------------------
# Hindi me har cheez bold kar dene se matraayein (ि ी ौ ़) aapas me mil jaati
# hain aur aankh thak jaati hai. Isliye: label patla + halka, value gehri.
MUT  = (112, 121, 136)     # label -- halka slate
SOFT = (176, 184, 197)     # bindi / bareek nishan
INK  = (58, 66, 80)        # doosre darje ki jaankari (EPIC, makan, kendra)
HEAD = (23, 48, 90)        # upar ki patti ka gehra neela
BAND = (239, 244, 250)     # upar ki patti ka halka bhara rang


def _kv(d, x, y, lab, val, size, maxw, vbold=True, vcolor=DARK, lsz=0.80):
    """Halka label + gehri value, ek line me. Lauta-ta hai kitni chaudai lagi."""
    val = str(val or "").strip()
    if not val:                     # khaali khaana -- label bhi mat chhapo
        return 0.0
    ls = max(3.2, size * lsz)
    lw = (d.width(lab, ls) + size * 0.22) if lab else 0.0
    v, vs = d.fit(val, size, max(maxw - lw, size * 0.8), bold=vbold)
    if lab:
        d.txt(x, y + (size - ls) * 0.21, lab, ls, False, color=MUT)
    d.txt(x + lw, y, v, vs, vbold, color=vcolor)
    return lw + d.width(v, vs, vbold)


def _kv_row(d, x, y, segs, size, maxw, minsize=3.6):
    """क्रमांक 1 · वार्ड 2 · भाग 1  -- naam halke, ank gehre."""
    sep = "  ·  "

    def total(s):
        ls, w = s * 0.86, 0.0
        for i, (k, v) in enumerate(segs):
            if i:
                w += d.width(sep, ls)
            w += d.width(k + " ", ls) + d.width(v, s, True)
        return w

    while size > minsize and total(size) > maxw:
        size -= 0.2
    ls = size * 0.86
    dy = (size - ls) * 0.21
    cx = x
    for i, (k, v) in enumerate(segs):
        if i:
            d.txt(cx, y + dy, sep, ls, False, color=SOFT)
            cx += d.width(sep, ls)
        d.txt(cx, y + dy, k + " ", ls, False, color=MUT)
        cx += d.width(k + " ", ls)
        d.txt(cx, y, v, size, True)
        cx += d.width(v, size, True)
    return size


class Doc(FPDF):
    def __init__(self, land=False):
        super().__init__(orientation="L" if land else "P", unit="mm", format="A4")
        name, reg, bold = fonts.pick()
        self.font_name = name
        self.add_font(FN, "", reg)
        self.add_font(FN, "B", bold)
        self.set_text_shaping(True)
        self.set_auto_page_break(False)
        self.set_margin(0)
        self.set_text_color(*DARK)
        self._wc = {}          # width cache -- ek hi text baar-baar aata hai
        self._fc = {}          # fit cache
        self._pc = {}          # wrap cache

    def txt(self, x, y, s, size=8, bold=False, w=0, align="L", color=DARK):
        if s is None:
            s = ""
        self.set_font(FN, "B" if bold else "", size)
        self.set_text_color(*color)
        self.set_xy(x, y)
        self.cell(w if w else self.get_string_width(s), size * 0.42, str(s), align=align)

    def width(self, s, size, bold=False):
        s = str(s or "")
        k = (s, round(size, 3), bold)
        v = self._wc.get(k)
        if v is None:
            self.set_font(FN, "B" if bold else "", size)
            v = self._wc[k] = self.get_string_width(s)
        return v

    def fit(self, s, size, maxw, bold=False, minsize=4.2):
        """Font chhota karke ya kaat kar line fit karo."""
        s = str(s or "")
        ck = (s, round(size, 3), round(maxw, 2), bold, minsize)
        got = self._fc.get(ck)
        if got is not None:
            return got
        while size > minsize and self.width(s, size, bold) > maxw:
            size -= 0.25
        if self.width(s, size, bold) > maxw:
            while s and self.width(s + "…", size, bold) > maxw:
                s = s[:-1]
            s += "…"
        self._fc[ck] = (s, size)
        return s, size

    def wrap(self, s, size, maxw, lines=2, bold=False):
        s = str(s or "").strip()
        ck = (s, round(size, 3), round(maxw, 2), lines, bold)
        got = self._pc.get(ck)
        if got is not None:
            return got
        out, cur = [], ""
        for w in s.split():
            t = (cur + " " + w).strip()
            if self.width(t, size, bold) <= maxw or not cur:
                cur = t
            else:
                out.append(cur); cur = w
                if len(out) >= lines:
                    break
        if cur and len(out) < lines:
            out.append(cur)
        if len(out) == lines:
            last, _ = self.fit(out[-1], size, maxw, bold)
            out[-1] = last
        out = out[:lines]
        self._pc[ck] = out
        return out


# ---------------------------------------------------------------- slip
def _art_box(x, y, w, h, art):
    """(text_x, text_y, text_w, text_h, art_rect|None)
    Art box Banner Maker ke nape hue design ke anupat me banta hai,
    taaki lagayi hui tasveer bina khinchav ke poora box bhare."""
    from . import layout as L
    if art in ("symbol-left", "symbol-right"):
        d = L.DESIGNS["s10"]
        aw = min(w * 0.38, d["w"] + 1.6)
        ah = min(h - 1.2, aw * d["h"] / d["w"] + 1.6)
        ay = y + (h - ah) / 2                      # bich me
        if art == "symbol-left":
            return x + aw, y, w - aw, h, (x, ay, aw, ah)
        return x, y, w - aw, h, (x + w - aw, ay, aw, ah)
    if art in ("banner-left", "banner-right"):
        # poori chaudai wali patti -- aadha vigyapan, aadha matdata
        d = L.DESIGNS["a8"]
        aw = min(w * 0.5 - 0.6, d["w"] + 1.6)
        ah = min(h - 1.2, aw * d["h"] / d["w"] + 1.6)
        ay = y + (h - ah) / 2
        if art == "banner-left":
            return x + aw + 1.2, y, w - aw - 1.2, h, (x, ay, aw, ah)
        return x, y, w - aw - 1.2, h, (x + w - aw, ay, aw, ah)
    if art in ("banner", "banner-wide"):
        d = L.DESIGNS["a8" if w > 80 else "s9"]
        aw = w - 1.2
        ah = min(h * 0.58, (aw - 1.6) * d["h"] / d["w"] + 1.6)
        return x, y + ah, w, h - ah, (x + 0.6, y, aw, ah)
    return x, y, w, h, None


def draw_slip(d, x, y, w, h, v, ctx):
    # NOTE: design ki jagah kabhi nahi sikudti. Banner ya chinh na diya ho to
    # bhi wahi khaana khaali chhoda jaata hai -- ta ki chhapi hui slip ka naap
    # wahi rahe jo namune me dikha tha.
    art = ctx["art"]
    # saade design (P-12 / P-16) -- inme prathyashi, dal ya chinh kuch nahi chhapta
    if not art:
        ctx = dict(ctx, cand_name="", symbol_name="", symbol="", evm="")
    has_banner = bool(art and art.startswith("banner"))
    d.set_draw_color(*LINE); d.set_line_width(0.22)
    d.rect(x, y, w, h)
    tx, ty, tw, th, ar = _art_box(x, y, w, h, art)

    # --- chinh / banner / design ---
    if ar:
        ax, ay, aw, ah = ar
        if art.startswith("banner"):
            img = ctx.get("banner")
        else:                            # symbol-left / symbol-right
            img = ctx.get("banner") or ctx.get("symbol")
        if img and os.path.exists(img):
            img_fit(d, img, ax + 0.8, ay + 0.8, aw - 1.6, ah - 1.6)
        d.set_draw_color(*LINE)
        if art.startswith("banner"):
            d.line(x + 0.6, ay + ah, x + w - 0.6, ay + ah)
        else:
            d.line(ax if art == "symbol-right" else ax + aw, y,
                   ax if art == "symbol-right" else ax + aw, y + h)

    pad = max(0.9, h * 0.035)
    cx, cw = tx + pad, tw - 2 * pad
    cy = ty + pad * 0.7
    S = h / 24.0                       # sab font isi paimane par

    # --- 1. upar patti: nikay + matdan dinank (banner ho to banner hi header hai) ---
    if not has_banner:
        hb = max(3.0, h * 0.135)
        d.set_fill_color(*BAND)
        d.rect(tx + 0.6, ty + 0.6, tw - 1.2, hb, "F")
        d.set_draw_color(203, 214, 230)
        d.line(tx + 0.6, ty + 0.6 + hb, tx + tw - 0.6, ty + 0.6 + hb)
        head = ctx["body_name"]
        if ctx.get("poll_date"):
            head += "  ·  मतदान " + ctx["poll_date"]
        s, sz = d.fit(head, hb * 1.72, tw - 3, bold=True)
        d.txt(tx + 1.5, ty + 0.6 + (hb - sz * 0.42) / 2, s, sz, True, tw - 3, "C",
              color=HEAD)
        cy = ty + 0.6 + hb + pad * 0.6

    # --- 2. neeche pratyashi patti ---
    fb = 0.0
    if ctx.get("cand_name") or ctx.get("evm") or (has_banner and ctx.get("poll_date")):
        fb = max(3.2, h * (0.135 if has_banner else 0.145))
        fy = y + h - fb - 0.6
        d.set_fill_color(250, 244, 214)
        d.rect(tx + 0.6, fy, tw - 1.2, fb, "F")
        d.set_draw_color(*LINE); d.line(tx + 0.6, fy, tx + tw - 0.6, fy)
        sy = fb * 1.75
        parts = []
        if has_banner and ctx.get("poll_date"):
            parts.append("मतदान " + ctx["poll_date"])
            if ctx.get("cand_name"):
                parts.append("प्रत्याशी : " + ctx["cand_name"])
        else:
            if ctx.get("cand_name"):
                parts.append("प्रत्याशी : " + ctx["cand_name"])
            if ctx.get("symbol_name") and art not in ("symbol-left", "symbol-right"):
                parts.append(ctx["symbol_name"])
        line = "   ".join(parts)
        boxw = fb * 0.92 if (ctx.get("symbol") and not has_banner
                             and art not in ("symbol-left", "symbol-right")) else 0
        evm = ""
        if ctx.get("evm"):
            evm = "क्रम सं. %s" % ctx["evm"]
        ew = d.width(evm, sy, True) + 2 if evm else 0
        s, sz = d.fit(line, sy, tw - 4 - boxw - ew, bold=True)
        d.txt(tx + 2, fy + (fb - sz * 0.42) / 2, s, sz, True)
        if boxw:
            img_fit(d, ctx["symbol"], tx + tw - 2 - ew - boxw, fy + fb * 0.05,
                    boxw, fb * 0.9)
        if evm:
            d.txt(tx + tw - 2 - ew, fy + (fb - sz * 0.42) / 2, evm, sz, True, ew, "R")

    avail = (y + h - fb - 0.8) - cy

    # --- 3. bich ka vivaran ---
    narrow = cw < 68
    # lines ke bich khuli jagah -- thodi zyada rakhi hai, ghani hindi padhne me
    # sabse badi rukawat kam leading hi hoti hai.
    nl = 4.8 if narrow else 3.9
    gap = avail / nl
    n_big = max(4.7, min(gap * 1.92, 12.0, 7.6 * S))
    n_small = max(4.2, min(gap * 1.30, 8.6, 5.2 * S))

    segs = [(k, str(x)) for k, x in (("क्रमांक", v.get("sno", "")),
                                     ("वार्ड", v.get("ward", "")),
                                     ("भाग", v.get("part", ""))) if str(x or "").strip()]
    if segs:
        _kv_row(d, cx, cy, segs, n_small, cw)
    cy += gap * 0.80

    rel = v.get("rel") or "पिता"
    ag = " / ".join(x for x in (str(v.get("age", "") or ""),
                                str(v.get("sex", "") or "")) if x)
    if narrow:
        _kv(d, cx, cy, "नाम", v.get("name", ""), n_big, cw)
        cy += gap * 1.04
        _kv(d, cx, cy, rel, v.get("relname", ""), n_big * 0.88, cw, vbold=False)
        cy += gap * 0.94
        bits = [x for x in (v.get("epic", ""),
                            ("मकान " + str(v["house"])) if v.get("house") else "",
                            ag) if x]
        if bits:
            s1, sz = d.fit("  ·  ".join(bits), n_small * 0.95, cw)
            d.txt(cx, cy, s1, sz, color=INK)
        cy += gap * 0.9
        lines = 2
    else:
        rs = n_small * 0.92
        l1, t1 = "वोटर आई.डी.", v.get("epic", "")
        t2 = "  ·  ".join(x for x in (
            ("मकान " + str(v["house"])) if v.get("house") else "", ag) if x)
        l2 = ""
        rightw = min(cw * 0.52,
                     max(d.width(l1, rs * 0.8) + d.width(t1, rs),
                         d.width(t2, rs)) + rs * 0.5)
        leftw = cw - rightw - 1.5
        rx = cx + cw - rightw
        _kv(d, cx, cy, "नाम", v.get("name", ""), n_big, leftw)
        _kv(d, rx, cy + n_big * 0.06, l1, t1, rs, rightw, vbold=False, vcolor=INK)
        cy += gap * 1.04
        _kv(d, cx, cy, rel, v.get("relname", ""), n_big * 0.88, leftw, vbold=False)
        _kv(d, rx, cy + n_big * 0.06, l2, t2, rs, rightw, vbold=False, vcolor=INK)
        cy += gap * 0.96
        lines = 2

    booth = str(v.get("booth", "") or "").strip()
    if booth:
        if v.get("booth_no"):
            booth = "%s - %s" % (v["booth_no"], booth)
        bs = n_small * 0.9
        bl = "मतदान केन्द्र"
        lw = d.width(bl, bs * 0.82) + bs * 0.24
        d.txt(cx, cy + (bs - bs * 0.82) * 0.21, bl, bs * 0.82, False, color=MUT)
        for i, ln in enumerate(d.wrap(booth, bs, cw - lw, lines=lines)):
            d.txt(cx + lw, cy + i * n_small * 0.46, ln, bs, color=INK)


def draw_info(d, x, y, w, h, ctx, meta, n_voters, tpl):
    """Pehli slip ki jagah -- nikay / ward ki jaankari.

    Copy nikalne wale ko ek nazar me dikh jaaye: kaunsa nikay, kaunsa ward,
    kitne matdata, kitne pej.
    """
    d.set_fill_color(248, 249, 251)
    d.set_draw_color(105, 118, 138)
    d.set_line_width(0.55)
    d.rect(x, y, w, h, style="DF")
    d.set_line_width(0.2)

    BW = min(w - 5, 118.0)                 # andar ka hissa, bich me
    bx = x + (w - BW) / 2.0
    pad = max(1.8, h * 0.055)

    base = max(4.6, min(BW * 0.078, h * 0.17, 9.5))
    sml = base * 0.86
    lh = sml * 0.52 + 1.15

    per = max(int(tpl.get("per") or 1), 1)
    # namune me asli ginti dikhani ho to meta["total_show"]
    show = int(meta.get("total_show") or n_voters or 0)
    pages = max(int((show + per - 1) / per) + 1, 1)
    rows = [(u"कुल मतदाता", format(show, ",d"))]
    m, f = int(meta.get("male") or 0), int(meta.get("female") or 0)
    if m or f:
        rows.append((u"पुरुष / महिला", u"%s / %s" % (format(m, ",d"), format(f, ",d"))))
    np_ = meta.get("parts") or []
    np_ = len(np_) if isinstance(np_, (list, tuple)) else int(np_ or 0)
    if np_ > 1:
        rows.append((u"भाग", u"%d" % np_))
    rows.append((u"डिज़ाइन", u"%s  ·  %d स्लिप/पेज" % (tpl.get("id", ""), per)))
    rows.append((u"कुल पेज", u"%d" % pages))
    if ctx.get("cand_name"):
        rows.append((u"प्रत्याशी", ctx["cand_name"]))
    if ctx.get("poll_date"):
        rows.append((u"मतदान", (u"%s %s" % (ctx["poll_date"], ctx.get("poll_day", ""))).strip()))

    head = base * 0.52 + 1.2 + base * 1.5 * 0.52 + 2.6
    foot = sml * 0.8 * 0.52 + 1.4
    room = h - 2 * pad - head - foot
    if len(rows) * lh > room:
        rows = rows[:max(2, int(room / lh))]

    cy = y + pad
    d.txt(bx, cy, ctx.get("body_name", ""), base, True, BW, "C")
    cy += base * 0.52 + 1.2
    d.txt(bx, cy, u"वार्ड नं. %s" % str(ctx.get("ward", "") or ""),
          base * 1.5, True, BW, "C", color=(24, 52, 98))
    cy += base * 1.5 * 0.52 + 1.9

    d.set_draw_color(198, 206, 218)
    d.line(bx + BW * 0.18, cy, bx + BW * 0.82, cy)
    cy += 1.5

    kx, kw = bx + BW * 0.12, BW * 0.35
    vx, vw = bx + BW * 0.48, BW * 0.40
    for k, v in rows:
        d.txt(kx, cy, k, sml, False, kw, "L", color=(96, 104, 118))
        d.txt(vx, cy, v, sml, True, vw, "R")
        cy += lh

    d.txt(bx, y + h - pad - sml * 0.8 * 0.52, u"सौभाग्य  ·  9983333119",
          max(3.0, sml * 0.8), True, BW, "C", color=(126, 134, 148))


def slip_pdf(voters, ctx, path, progress=None, meta=None):
    t = layout.BY_ID[ctx["template"]]
    d = Doc(land=t["land"])
    ctx = dict(ctx); ctx["art"] = t["art"]
    W, H = (297, 210) if t["land"] else (210, 297)
    mg = 5.0
    cw = (W - 2 * mg) / t["cols"]
    ch = (H - 2 * mg) / t["rows"]
    per = t["cols"] * t["rows"]

    # pehli jagah jaankari ke liye chhodo -- matdata uske baad se
    n = len(voters)
    for i in range(n + 1):
        k = i % per
        if k == 0:
            d.add_page()
        r, c = divmod(k, t["cols"])
        bx, by = mg + c * cw + 0.6, mg + r * ch + 0.6
        bw, bh = cw - 1.2, ch - 1.2
        if i == 0:
            draw_info(d, bx, by, bw, bh, ctx, meta or {}, n, t)
        else:
            draw_slip(d, bx, by, bw, bh, voters[i - 1], ctx)
        if progress and i % 500 == 0:
            progress(i, n)
    if not voters:
        pass
    d.output(path)
    return path


# ---------------------------------------------------------------- soochiyan
def _list_header(d, ctx, part, meta, cols, W, mg):
    y = mg
    d.txt(mg, y, ctx["body_name"], 12, True, W - 2 * mg, "C"); y += 5.6
    d.txt(mg, y, "निर्वाचक नामावली, %s" % config.ELECTION_YEAR, 11, True,
          W - 2 * mg, "C"); y += 5.4
    left = "वार्ड नं. : %s" % ctx.get("ward", "")
    if part:
        left += "        भाग नं. : %s" % part
    d.txt(mg, y, left, 9, True)
    if ctx.get("poll_date"):
        d.txt(mg, y, "मतदान दिनांक : %s (%s)" % (ctx["poll_date"], ctx.get("poll_day", "")),
              9, True, W - 2 * mg, "R")
    y += 4.6
    if meta.get("booth"):
        s, sz = d.fit("मतदान केन्द्र : %s%s" % (
            (meta.get("booth_no", "") + " - ") if meta.get("booth_no") else "",
            meta["booth"]), 8.5, W - 2 * mg)
        d.txt(mg, y, s, sz); y += 4.4
    if ctx.get("cand_name"):
        band = "प्रत्याशी : %s" % ctx["cand_name"]
        if ctx.get("symbol_name"):
            band += "        चुनाव चिन्ह : %s" % ctx["symbol_name"]
        if ctx.get("evm"):
            band += "        EVM क्रम सं. : %s" % ctx["evm"]
        d.set_fill_color(250, 244, 214)
        d.rect(mg, y - 0.5, W - 2 * mg, 5.4, "F")
        d.txt(mg, y + 0.6, band, 8.6, True, W - 2 * mg, "C")
        y += 6.2
    # column heads
    d.set_fill_color(*GREY)
    d.rect(mg, y, W - 2 * mg, 6.0, "F")
    d.set_draw_color(*LINE); d.set_line_width(0.2)
    x = mg
    for lbl, w, al in cols:
        d.txt(x + 1, y + 1.6, lbl, 8, True, w - 2, al)
        d.line(x, y, x, y + 6.0)
        x += w
    d.line(mg, y, W - mg, y); d.line(mg, y + 6, W - mg, y + 6)
    d.line(W - mg, y, W - mg, y + 6)
    return y + 6.0


def _row(d, y, cells, cols, mg, W, hh=5.6, fill=False):
    if fill:
        d.set_fill_color(246, 246, 246); d.rect(mg, y, W - 2 * mg, hh, "F")
    d.set_draw_color(*LINE); d.set_line_width(0.15)
    x = mg
    for (lbl, w, al), val in zip(cols, cells):
        s, sz = d.fit(val, 8.2, w - 2, minsize=5.0)
        d.txt(x + 1, y + (hh - sz * 0.42) / 2, s, sz, False, w - 2, al)
        d.line(x, y, x, y + hh)
        x += w
    d.line(W - mg, y, W - mg, y + hh)
    d.line(mg, y + hh, W - mg, y + hh)
    return y + hh


def list_pdf(voters, ctx, meta, kind, path):
    W, H, mg = 210, 297, 10
    d = Doc()
    from .voters import group_parts
    if kind == "family":
        cols = [("अनु क्र.", 14, "C"), ("वोटर का नाम", 62, "L"), ("पिता / पति", 46, "L"),
                ("वोटर कार्ड नंबर", 30, "L"), ("मकान सं.", 16, "C"), ("उम्र/लिंग", 22, "C")]
    else:
        cols = [("अनु क्र.", 14, "C"), ("मकान सं.", 17, "C"), ("वोटर का नाम", 55, "L"),
                ("पिता / पति", 48, "L"), ("उम्र/लिंग", 20, "C"), ("वोटर कार्ड नंबर", 36, "L")]
    tot = sum(w for _, w, _ in cols)
    cols = [(l, w * (W - 2 * mg) / tot, a) for l, w, a in cols]

    for part, vs in group_parts(voters):
        if kind == "hindi":
            vs = sorted(vs, key=lambda v: hi_key(v.get("name")))
        elif kind == "english":
            for v in vs:
                v["latin"] = v.get("latin") or to_latin(v.get("name"))
            vs = sorted(vs, key=lambda v: (v["latin"], v.get("name", "")))
        else:
            vs = sorted(vs, key=lambda v: (len(str(v.get("house", ""))),
                                           str(v.get("house", "")),
                                           int(v.get("sno") or 0)))
        m = dict(meta); m["booth"] = vs[0].get("booth", ""); m["booth_no"] = vs[0].get("booth_no", "")
        d.add_page()
        y = _list_header(d, ctx, part, m, cols, W, mg)
        last_house = None
        for i, v in enumerate(vs):
            if kind == "family" and str(v.get("house", "")) != last_house:
                last_house = str(v.get("house", ""))
                if y > H - mg - 14:
                    d.add_page(); y = _list_header(d, ctx, part, m, cols, W, mg)
                d.set_fill_color(226, 232, 240)
                d.rect(mg, y, W - 2 * mg, 5.6, "F")
                d.txt(mg, y + 1.2, "मकान संख्या :  %s" % (last_house or "-"), 8.4, True,
                      W - 2 * mg, "C")
                y += 5.6
            if y > H - mg - 8:
                d.add_page(); y = _list_header(d, ctx, part, m, cols, W, mg)
            nm = v.get("name", "")
            rn = v.get("relname", "")
            if kind == "english":
                nm = v.get("latin") or to_latin(nm)
                rn = to_latin(rn)
            ag = "%s / %s" % (v.get("age", ""), v.get("sex", ""))
            if kind == "family":
                cells = [v.get("sno", ""), nm, (v.get("rel", "") + " : " + rn) if rn else "",
                         v.get("epic", ""), v.get("house", ""), ag]
            else:
                cells = [v.get("sno", ""), v.get("house", ""), nm,
                         (v.get("rel", "") + " : " + rn) if rn else "", ag, v.get("epic", "")]
            y = _row(d, y, cells, cols, mg, W, fill=(i % 2 == 1))
        d.set_font(FN, "", 7.5)
        d.set_xy(mg, H - 8)
        d.cell(W - 2 * mg, 4, "कुल मतदाता : %d" % len(vs), align="C")
    if not voters:
        d.add_page()
    d.output(path)
    return path
