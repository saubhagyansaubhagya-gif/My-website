# -*- coding: utf-8 -*-
"""नमूना डेटा बंडल बनाने वाला औज़ार (एक ही बार चलाना है)।

क्या करता है:
  1. masters.sqlite से हर नगर निगम / नगर पालिका के वार्ड की सूची लेता है
  2. हर वार्ड की XLSX खोलकर **सिर्फ़ शुरू की 24 पंक्तियाँ** पढ़ता है
  3. programme.json से निकाय का हिंदी नाम + मतदान दिनांक जोड़ता है
  4. सब कुछ **encrypt** करके `data/bundle.dat` + `data/bundle.idx` में रख देता है

चलाने का तरीक़ा (एक ही झटके में):

    python tools/data_banao.py --sec "D:\\Mudgals\\SEC Rajasthan"

बहुत सारे वार्ड हैं, इसलिए टुकड़ों में भी चलाया जा सकता है:

    python tools/data_banao.py --sec ... --scan  --start 0    --limit 3000
    python tools/data_banao.py --sec ... --scan  --start 3000 --limit 3000
    ...
    python tools/data_banao.py --sec ... --pack

--scan बीच का कच्चा माल (JSONL) बनाता है, --pack उसे encrypt करके बंडल बनाता है।
कच्चा माल डिफ़ॉल्ट रूप से बंडल बनते ही अपने-आप हटा दिया जाता है।
"""
import argparse, io, json, os, re, sqlite3, sys, time, zipfile
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, BASE)

from app import config, safe                                   # noqa: E402
from app import voters as V                                    # noqa: E402

ULB = ("Nagar Nigam", "Nagar Palika")
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


# ------------------------------------------------------------------ तेज़ XLSX
def _shared(z):
    try:
        data = z.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    return ["".join(t.text or "" for t in si.iter(NS + "t"))
            for si in ET.fromstring(data).iter(NS + "si")]


def _sheet_path(z):
    try:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    except KeyError:
        return "xl/worksheets/sheet1.xml"
    rid = None
    for sh in wb.iter(NS + "sheet"):
        rid = sh.get(REL + "id")
        break
    for r in rels:
        if r.get("Id") == rid:
            t = r.get("Target").lstrip("/")
            return t if t.startswith("xl/") else "xl/" + t
    return "xl/worksheets/sheet1.xml"


def _colno(ref):
    m = re.match(r"([A-Z]+)", ref or "")
    if not m:
        return 0
    n = 0
    for ch in m.group(1):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def head_rows(path, n):
    """पहली n पंक्तियाँ (header समेत)। पूरी फ़ाइल नहीं पढ़ता — जल्दी रुक जाता है।"""
    with zipfile.ZipFile(path) as z:
        ss, sp, rows = _shared(z), _sheet_path(z), []
        with z.open(sp) as f:
            for _ev, el in ET.iterparse(f, events=("end",)):
                if el.tag != NS + "row":
                    continue
                cells = {}
                for c in el.iter(NS + "c"):
                    i, t, v = _colno(c.get("r")), c.get("t"), c.find(NS + "v")
                    if t == "inlineStr":
                        isn = c.find(NS + "is")
                        s = "".join(x.text or "" for x in isn.iter(NS + "t")) \
                            if isn is not None else ""
                    elif v is None:
                        s = ""
                    elif t == "s":
                        k = int(v.text or 0)
                        s = ss[k] if 0 <= k < len(ss) else ""
                    else:
                        s = v.text or ""
                    cells[i] = (s or "").strip()
                el.clear()
                if cells:
                    rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
                if len(rows) >= n:
                    break
    return rows


def parse_ward(path, limit):
    """XLSX की शुरुआती पंक्तियाँ -> मतदाता सूची (वही स्तंभ-मिलान जो ऐप में है)।"""
    rows = head_rows(path, limit + 1)
    if not rows:
        return [], {}
    head = rows[0]
    idx = {}
    for i, h in enumerate(head):
        k = V._head_key(h)
        if k and k not in idx:
            idx[k] = i
    if "name" not in idx:
        return [], {}
    fill = set(V.FILL) - V.NEVER_FILL
    out, prev = [], {}
    for r in rows[1:]:
        rec = {k: (r[i].strip() if i < len(r) and r[i] else "")
               for k, i in idx.items()}
        if not (rec.get("name") or rec.get("epic") or rec.get("sno")):
            continue
        for k in fill:
            if not rec.get(k) and prev.get(k):
                rec[k] = prev[k]
        rec["sex"] = V.SEXMAP.get(rec.get("sex", "").upper(),
                                  V.SEXMAP.get(rec.get("sex", ""),
                                               rec.get("sex", "")[:1].upper()))
        out.append(rec)
        prev = rec
        if len(out) >= limit:
            break
    keep = ("sno", "name", "rel", "relname", "sex", "age", "house", "epic",
            "ward", "part", "booth_no", "booth", "mohalla")
    slim = [{k: v.get(k, "") for k in keep if v.get(k, "")} for v in out]
    m = out[0] if out else {}
    return slim, {"booth": m.get("booth", ""), "booth_no": m.get("booth_no", "")}


# ------------------------------------------------------------------ सूची
def unit_list(sec_root, db):
    c = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    c.row_factory = sqlite3.Row
    q = """select d.code dcode, d.name dname, b.code bcode, b.name bname,
                  b.kind, u.code ucode, u.name uname, u.ward_no,
                  u.male, u.female, u.other, u.voters, u.xlsx
             from unit u
             join body b on b.dcode=u.dcode and b.code=u.bcode
             join district d on d.code=u.dcode
            where b.kind in (?,?) and coalesce(u.xlsx,'')<>''
            order by d.name, b.name,
                     case when u.ward_no is null then 1 else 0 end, u.ward_no, u.code"""
    out = []
    for r in c.execute(q, ULB):
        r = dict(r)
        p = r["xlsx"].replace("\\", os.sep).replace("/", os.sep)
        r["path"] = p if os.path.isabs(p) else os.path.join(sec_root, p)
        out.append(r)
    c.close()
    return out


def hindi_map(sec_root):
    """(जिला->हिंदी, 'dcode/bcode'->(हिंदी नाम, चरण, मतदान दिनांक, दिन))"""
    d = os.path.join(sec_root, "_SLIP_APP", "data")
    try:
        rows = json.load(io.open(os.path.join(d, "programme_map.json"),
                                 encoding="utf-8"))
        prog = json.load(io.open(os.path.join(d, "programme.json"),
                                 encoding="utf-8"))
    except Exception:                                          # noqa: BLE001
        return {}, {}
    KINDS = (u"नगर निगम", u"नगर परिषद", u"नगर पालिका")

    def disp(n):
        for k in KINDS:
            if n.startswith(k):
                return (u"%s %s" % (n[len(k):].strip(), k)).strip()
        return n

    def fmt(s):
        try:
            y, m, dd = [int(x) for x in s.split("-")]
            return "%02d.%02d.%04d" % (dd, m, y)
        except Exception:                                      # noqa: BLE001
            return s or ""

    dm, bm = {}, {}
    for r in rows:
        if not r.get("bcode"):
            continue
        dm.setdefault(r.get("db_district", ""), r.get("district", ""))
        ph = prog.get("phases", {}).get(str(r.get("phase", "")), {})
        bm["%s/%s" % (r["dcode"], r["bcode"])] = (
            disp(r.get("name", "")), str(r.get("phase", "")),
            fmt(ph.get("poll_date", "")), ph.get("poll_day", ""))
    return dm, bm


# ------------------------------------------------------------------ scan
def scan(args):
    rows = unit_list(args.sec, args.db)
    lo, hi = args.start, (args.start + args.limit if args.limit else len(rows))
    part = rows[lo:hi]
    done = set()
    grow = os.path.exists(args.jsonl) and (args.resume or args.start)
    if grow:                              # बीच में रुक गया था? वहीं से आगे
        for line in io.open(args.jsonl, encoding="utf-8"):
            try:
                done.add(json.loads(line).get("i"))
            except Exception:                                  # noqa: BLE001
                pass
        print(u"पहले से हो चुके: %d" % len(done))
    f = io.open(args.jsonl, "a" if grow else "w", encoding="utf-8")
    t0, ok, empty, miss = time.time(), 0, 0, 0
    todo = [(lo + i, r) for i, r in enumerate(part) if (lo + i) not in done]

    def one(job):
        """एक वार्ड — (हालत, पंक्ति)। धीमी डिस्क पर कई साथ-साथ चलते हैं।"""
        gi, r = job
        if not os.path.exists(r["path"]):
            return "miss", None
        try:
            vs, extra = parse_ward(r["path"], args.rows)
        except Exception as e:                                 # noqa: BLE001
            sys.stderr.write("!! %s : %s\n" % (os.path.basename(r["path"]), e))
            return "miss", None
        if not vs:
            return "empty", None
        return "ok", {
            "i": gi,
            "d": r["dcode"], "dn": r["dname"], "b": r["bcode"], "bn": r["bname"],
            "k": r["kind"], "u": r["ucode"], "un": r["uname"] or "",
            "no": r["ward_no"] or "", "m": r["male"] or 0, "f": r["female"] or 0,
            "t": r["voters"] or 0, "booth": extra.get("booth", ""),
            "booth_no": extra.get("booth_no", ""), "v": vs}

    def note(rec):
        nonlocal ok, empty, miss                               # noqa: F824
        st, row = rec
        if st == "ok":
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            ok += 1
        elif st == "empty":
            empty += 1
        else:
            miss += 1

    if args.jobs > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            for rec in ex.map(one, todo):
                note(rec)
    else:
        for job in todo:
            note(one(job))
    f.close()
    dt = time.time() - t0
    print("scan %d..%d  ठीक %d  खाली %d  नहीं मिली %d  (%.1f सेकंड, %.1f/सेकंड)"
          % (lo, lo + len(part), ok, empty, miss, dt, (ok + empty + miss) / max(dt, .01)))
    print("कुल वार्ड सूची में: %d" % len(rows))
    return 0


# ------------------------------------------------------------------ pack
def pack(args):
    if not os.path.exists(args.jsonl):
        print("कच्चा माल नहीं मिला: %s  (पहले --scan चलाइए)" % args.jsonl)
        return 2
    dm, bm = hindi_map(args.sec)
    os.makedirs(os.path.dirname(config.BUNDLE_DAT), exist_ok=True)
    w = safe.Writer(config.BUNDLE_DAT, config.DATA_KEY)
    tree, dseen, nb, nw = [], {}, 0, 0
    for line in io.open(args.jsonl, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        off, ln = w.add({"v": r["v"], "booth": r.get("booth", ""),
                         "booth_no": r.get("booth_no", "")})
        d = dseen.get(r["d"])
        if d is None:
            d = dseen[r["d"]] = {"c": r["d"], "n": r["dn"],
                                 "h": dm.get(r["dn"], ""), "b": [], "_bs": {}}
            tree.append(d)
        b = d["_bs"].get(r["b"])
        if b is None:
            hi, ph, pd, pdy = bm.get("%s/%s" % (r["d"], r["b"]), ("", "", "", ""))
            b = d["_bs"][r["b"]] = {"c": r["b"], "n": r["bn"], "h": hi,
                                    "k": r["k"], "ph": ph, "pd": pd, "pdy": pdy,
                                    "v": 0, "w": []}
            d["b"].append(b)
            nb += 1
        b["w"].append({"c": r["u"], "no": r["no"], "n": r["un"],
                       "v": r["t"], "m": r["m"], "f": r["f"],
                       "r": len(r["v"]), "o": off, "l": ln})
        b["v"] += int(r["t"] or 0)
        nw += 1
    w.close()
    for d in tree:
        d.pop("_bs", None)
    idx = {"tree": tree,
           "meta": {"bodies": nb, "wards": nw, "rows_per_ward": args.rows,
                    "built": time.strftime("%Y-%m-%d %H:%M"),
                    "year": config.ELECTION_YEAR}}
    with open(config.BUNDLE_IDX, "wb") as f:
        f.write(safe.seal(idx, config.DATA_KEY))
    print(u"बंडल तैयार:  %d जिले · %d निकाय · %d वार्ड" % (len(tree), nb, nw))
    print(u"  %s  (%.1f MB)" % (config.BUNDLE_DAT,
                                os.path.getsize(config.BUNDLE_DAT) / 1048576.0))
    print(u"  %s  (%.0f KB)" % (config.BUNDLE_IDX,
                                os.path.getsize(config.BUNDLE_IDX) / 1024.0))
    if not args.keep:
        try:
            os.remove(args.jsonl)
            print(u"  कच्चा माल हटा दिया (%s)" % os.path.basename(args.jsonl))
        except OSError:
            pass
    return 0


def main():
    ap = argparse.ArgumentParser(description="नमूना डेटा बंडल बनाइए")
    ap.add_argument("--sec", default=os.environ.get("SEC_ROOT", ""),
                    help=u"SEC Rajasthan फ़ोल्डर का रास्ता")
    ap.add_argument("--db", default="", help=u"masters.sqlite (खाली = अपने-आप)")
    ap.add_argument("--jsonl", default=os.path.join(BASE, "data", "_kaccha.jsonl"))
    ap.add_argument("--rows", type=int, default=config.MAX_SAMPLE_ROWS)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--scan", action="store_true", help=u"सिर्फ़ पढ़ो")
    ap.add_argument("--pack", action="store_true", help=u"सिर्फ़ बंडल बनाओ")
    ap.add_argument("--keep", action="store_true", help=u"कच्चा माल मत हटाओ")
    ap.add_argument("--jobs", type=int, default=16,
                    help=u"कितनी फ़ाइलें साथ-साथ पढ़नी हैं (धीमी डिस्क पर बढ़ाइए)")
    ap.add_argument("--resume", action="store_true",
                    help=u"बीच में रुक गया था तो वहीं से आगे")
    a = ap.parse_args()
    if not a.sec:
        print(u"--sec चाहिए (SEC Rajasthan फ़ोल्डर)")
        return 2
    if not a.db:
        a.db = os.path.join(a.sec, "_BOT", "data", "masters.sqlite")
    if not os.path.exists(a.db):
        print(u"masters.sqlite नहीं मिली: %s" % a.db)
        return 2
    if a.scan and not a.pack:
        return scan(a)
    if a.pack and not a.scan:
        return pack(a)
    r = scan(a)
    return r or pack(a)


if __name__ == "__main__":
    sys.exit(main())
