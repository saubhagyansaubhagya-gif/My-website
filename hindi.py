# -*- coding: utf-8 -*-
"""Hindi naam -> Latin (English Alphabetical soochi ke liye) aur Hindi varnamala kram."""

C = {"क":"K","ख":"KH","ग":"G","घ":"GH","ङ":"N","च":"CH","छ":"CHH","ज":"J","झ":"JH","ञ":"N",
     "ट":"T","ठ":"TH","ड":"D","ढ":"DH","ण":"N","त":"T","थ":"TH","द":"D","ध":"DH","न":"N",
     "प":"P","फ":"PH","ब":"B","भ":"BH","म":"M","य":"Y","र":"R","ल":"L","व":"V","श":"SH",
     "ष":"SH","स":"S","ह":"H","ळ":"L","क़":"K","ख़":"KH","ग़":"G","ज़":"Z","ड़":"R","ढ़":"RH",
     "फ़":"F","ऱ":"R"}
M = {"ा":"A","ि":"I","ी":"I","ु":"U","ू":"U","ृ":"RI","े":"E","ै":"AI","ो":"O","ौ":"AU",
     "ॉ":"O","ॅ":"E"}
IND = {"अ":"A","आ":"AA","इ":"I","ई":"EE","उ":"U","ऊ":"OO","ऋ":"RI","ए":"E","ऐ":"AI",
       "ओ":"O","औ":"AU","ऑ":"O","ॐ":"OM"}
SCHWA = "\x01"          # andar ka 'a' -- shabd ke ant me hat jaata hai
NAS = {"ं":"N", "ँ":"N", "ः":"H"}
VIRAM = "्"
DIG = {"०":"0","१":"1","२":"2","३":"3","४":"4","५":"5","६":"6","७":"7","८":"8","९":"9"}


def to_latin(s):
    """Mota-moti lipyantaran -- English soochi ke kram aur chhapai dono ke liye."""
    if not s:
        return ""
    out, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        nxt = s[i + 1] if i + 1 < n else ""
        if ch in C:
            out.append(C[ch])
            if nxt == VIRAM:
                i += 2; continue
            if nxt in M:
                out.append(M[nxt]); i += 2
            elif nxt in NAS:
                out.append("A" + NAS[nxt]); i += 2
            else:
                out.append(SCHWA); i += 1
            continue
        if ch in IND:
            out.append(IND[ch]); i += 1; continue
        if ch in NAS:
            out.append(NAS[ch]); i += 1; continue
        if ch in DIG:
            out.append(DIG[ch]); i += 1; continue
        if ch == VIRAM or ch == "़":
            i += 1; continue
        if ch.isascii():
            out.append(ch.upper()); i += 1; continue
        if ch.isspace():
            out.append(" "); i += 1; continue
        i += 1
    words = []
    for w in "".join(out).split():
        while w.endswith(SCHWA):          # RAMA -> RAM, par SHARMA -> SHARMA
            w = w[:-1]
        words.append(w.replace(SCHWA, "A"))
    return " ".join(words).strip()


# ---- Hindi varnamala kram (shabdkosh jaisa: क, कं, कः, का, कि, की ...) ----
_MARK = {"्": 1, "ं": 2, "ँ": 2, "ः": 3, "ा": 4, "ि": 5, "ी": 6, "ु": 7, "ू": 8,
         "ृ": 9, "े": 10, "ै": 11, "ो": 12, "ौ": 13, "ॉ": 12, "ॅ": 10}
_LETTERS = "ॐअआइईउऊऋएऐओऔकखगघङचछजझञटठडढणतथदधनपफबभमयरलळवशषसह"
_RANK = {c: 20 + i for i, c in enumerate(_LETTERS)}
_FOLD = {"क़":"क","ख़":"ख","ग़":"ग","ज़":"ज","ड़":"ड","ढ़":"ढ","फ़":"फ","ऱ":"र","ऑ":"ओ","़":""}


def hi_key(s):
    """Hindi varnamala kram ke liye sorting key."""
    s = (s or "").strip()
    out = []
    for ch in s:
        ch = _FOLD.get(ch, ch)
        if not ch:
            continue
        if ch in _RANK:
            out.append(_RANK[ch])
        elif ch in _MARK:
            out.append(_MARK[ch])
        elif ch.isdigit():
            out.append(900 + int(ch))
        elif ch.isspace():
            out.append(15)
        elif ch.isascii() and ch.isalpha():
            out.append(800 + ord(ch.upper()))
    return (out, s)


def en_key(s):
    t = to_latin(s)
    return (t, s)
