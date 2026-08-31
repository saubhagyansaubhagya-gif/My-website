# -*- coding: utf-8 -*-
"""डेटा को ताला लगाना / खोलना।

बंडल (data/bundle.dat + bundle.idx) में मतदाता जानकारी **encrypted** रहती है —
AES-256-GCM. फ़ाइल को notepad/Excel में खोलने पर कुछ नहीं दिखता, और बिना
चाबी के पढ़ा भी नहीं जा सकता।

ईमानदारी से एक बात: चाबी ऐप के साथ ही जाती है (सर्वर को डेटा खोलना ही है)।
यानी यह ताला **फ़ाइल चुराकर पढ़ लेने** से बचाता है — सर्वर तक पहुँच रखने वाले
से नहीं। असली सुरक्षा के लिए चाबी `.env` की `DATA_KEY` में अपनी रखिए और
`.env` को किसी के साथ साझा मत कीजिए।
"""
import gzip, json, os, struct

SALT = b"saubhagya-namuna-v1"
ITER = 200000
MAGIC = b"SNB1"                       # बंडल की पहचान


def _key(passphrase):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=SALT,
                     iterations=ITER)
    return kdf.derive(passphrase.encode("utf-8"))


_KC = {}


def key(passphrase):
    """चाबी बनाना महँगा है — एक बार बनाकर रख लो।"""
    k = _KC.get(passphrase)
    if k is None:
        k = _KC[passphrase] = _key(passphrase)
    return k


def seal(obj, passphrase):
    """python चीज़ -> दबाया हुआ + encrypted bytes"""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = gzip.compress(json.dumps(obj, ensure_ascii=False,
                                   separators=(",", ":")).encode("utf-8"), 6)
    nonce = os.urandom(12)
    return nonce + AESGCM(key(passphrase)).encrypt(nonce, raw, None)


def open_(blob, passphrase):
    """encrypted bytes -> वही python चीज़"""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if len(blob) < 13:
        raise ValueError("बंडल का टुकड़ा अधूरा है")
    raw = AESGCM(key(passphrase)).decrypt(blob[:12], blob[12:], None)
    return json.loads(gzip.decompress(raw).decode("utf-8"))


# ---------------------------------------------------------------- बंडल लिखना
class Writer(object):
    """हर वार्ड का टुकड़ा अलग-अलग encrypt करके एक ही फ़ाइल में जोड़ता जाता है।

    इससे चलते समय सिर्फ़ चुना हुआ वार्ड खोलना पड़ता है — पूरी फ़ाइल नहीं।
    """

    def __init__(self, path, passphrase):
        self.f = open(path, "wb")
        self.f.write(MAGIC)
        self.pos = len(MAGIC)
        self.pw = passphrase

    def add(self, obj):
        b = seal(obj, self.pw)
        self.f.write(struct.pack("<I", len(b)))
        self.f.write(b)
        off = self.pos
        self.pos += 4 + len(b)
        return off, len(b)

    def close(self):
        self.f.close()


class Reader(object):
    def __init__(self, path, passphrase):
        self.path = path
        self.pw = passphrase
        with open(path, "rb") as f:
            if f.read(4) != MAGIC:
                raise ValueError("यह नमूना-बंडल नहीं है: %s" % os.path.basename(path))

    def get(self, off, ln):
        with open(self.path, "rb") as f:
            f.seek(off)
            n = struct.unpack("<I", f.read(4))[0]
            if n != ln:
                raise ValueError("बंडल का सूचकांक मेल नहीं खाता")
            return open_(f.read(n), self.pw)
