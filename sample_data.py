# -*- coding: utf-8 -*-
"""बिना फ़ाइल के भी नमूना दिखाया जा सके — इसके लिए बने-बनाए नक़ली मतदाता।

ये सब काल्पनिक हैं। किसी असली व्यक्ति की जानकारी यहाँ नहीं है।
गिनती config.MAX_SAMPLE_ROWS जितनी ही रहती है।
"""
import random
from . import config

PEHLE = [u"राधा", u"गोपाल", u"विमला", u"निर्मला", u"प्रकाश", u"राजेन्द्र",
         u"सोनिया", u"रेणु", u"कैलाश", u"सुनीता", u"महेश", u"अनिता",
         u"दिनेश", u"सरिता", u"मुकेश", u"पुष्पा", u"हरीश", u"कमला",
         u"जितेन्द्र", u"शारदा", u"नरेश", u"गीता", u"अशोक", u"सुमन",
         u"विजय", u"रेखा", u"संजय", u"आशा", u"मनोज", u"लक्ष्मी",
         u"दीपक", u"सीता", u"रमेश", u"मीना", u"अनिल", u"उषा"]
BAAD = [u"शर्मा", u"वर्मा", u"मीणा", u"जैन", u"अग्रवाल", u"सोनी", u"यादव",
        u"रावत", u"गुप्ता", u"सैनी", u"चौधरी", u"माली", u"कुमावत", u"प्रजापत"]
PITA = [u"रामलाल", u"श्यामसुंदर", u"मोहनलाल", u"भँवरलाल", u"किशनलाल",
        u"घीसालाल", u"नाथूराम", u"जगदीश", u"बाबूलाल", u"हीरालाल"]

BOOTH = u"राजकीय उच्च माध्यमिक विद्यालय, वार्ड कार्यालय के पास"
BODY = u"अजमेर नगर निगम"
WARD = "7"

# जान-बूझकर रखे गए कठिन नमूने — लंबा नाम, खाली मकान सं., खाली EPIC
HARD = {
    3:  {"name": u"श्रीमती कृष्णकुमारी देवी चौधरी शेखावत",
         "relname": u"स्वर्गीय श्री रामेश्वरलाल चौधरी शेखावत"},
    7:  {"house": "", "epic": ""},
    11: {"sex": "O"},
}


def voters(n=None, ward=WARD):
    """n नक़ली मतदाता — हर बार बिल्कुल वही (seed तय है)।"""
    n = int(n or config.MAX_SAMPLE_ROWS)
    rnd = random.Random(7)
    out, house = [], 1
    for i in range(1, n + 1):
        stri = rnd.random() < 0.49
        if i % 3 == 1:
            house += 1
        rec = {
            "sno": str(i),
            "name": u"%s %s" % (rnd.choice(PEHLE), rnd.choice(BAAD)),
            "rel": u"पति" if stri else u"पिता",
            "relname": u"%s %s" % (rnd.choice(PITA), rnd.choice(BAAD)),
            "sex": "F" if stri else "M",
            "age": str(rnd.randint(19, 78)),
            "house": str(house),
            "epic": "NMN%07d" % rnd.randint(1000000, 9999999),
            "ward": str(ward), "part": "1",
            "booth_no": "1", "booth": BOOTH,
            "district": u"अजमेर", "body": BODY,
            "mohalla": u"नमूना मोहल्ला",
            "latin": "",
        }
        rec.update(HARD.get(i, {}))
        out.append(rec)
    return out


HEADERS = [u"क्रम संख्या", u"नाम", u"संबंध", u"पिता/पति का नाम", u"लिंग",
           u"आयु", u"मकान संख्या", u"पहचान पत्र क्रमांक", u"वार्ड नं.",
           u"भाग सं.", u"बूथ नं.", u"बूथ का पता", u"जिला", u"नगर निगम",
           u"मोहल्ला / क्षेत्र"]
KEYS = ["sno", "name", "rel", "relname", "sex", "age", "house", "epic",
        "ward", "part", "booth_no", "booth", "district", "body", "mohalla"]
SEX_HI = {"M": u"पुरुष", "F": u"स्त्री", "O": u"अन्य"}


def workbook(rows=30):
    """नमूना XLSX बनाकर लौटाता है (openpyxl Workbook)।

    जान-बूझकर 24 से ज़्यादा पंक्तियाँ — ताकि "सिर्फ़ पहली 24" वाला
    नियम भी दिखकर जाँचा जा सके।
    """
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = u"मतदाता"
    ws.append(HEADERS)
    for v in voters(rows):
        ws.append([SEX_HI.get(v[k], v[k]) if k == "sex" else v[k] for k in KEYS])
    for i, w in enumerate([10, 28, 10, 30, 8, 7, 11, 20, 10, 9, 9, 44, 14, 20, 20], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    return wb
