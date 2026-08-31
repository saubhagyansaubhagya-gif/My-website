# असली वेबसाइट पर चढ़ाने के लिए (Deploy)

यह `website/` फ़ोल्डर **अपने-आप में पूरा** है। इसी को जस का तस अपलोड कीजिए —
इसके बाहर की किसी फ़ाइल की ज़रूरत नहीं।

```
website/
├── main.py               ← hosting का entry point  (main:app)
├── run.py                ← अपने कंप्यूटर पर चलाने के लिए
├── requirements.txt      ← Python packages
├── Procfile              ← Render / Railway / Heroku जैसे host के लिए
├── runtime.txt           ← Python का version
├── .env.example          ← सेटिंग का नमूना (नक़ल बनाकर नाम .env रखें)
├── .gitignore
├── app/                  ← सारा कोड
│   ├── config.py         ← सारी सेटिंग एक जगह (MAX_SAMPLE_ROWS = 24, DATA_KEY)
│   ├── layout.py         ← आठों स्लिप डिज़ाइन
│   ├── pdfgen.py         ← स्लिप/सूची की असली छपाई
│   ├── store.py          ← बंद (encrypted) बंडल से जिला/निकाय/वार्ड + डेटा
│   ├── safe.py           ← ताला लगाना/खोलना (AES-256-GCM)
│   ├── voters.py         ← स्तंभों का मिलान + 24 पंक्ति की सीमा
│   ├── build.py          ← PDF बनवाने का काम
│   ├── fonts.py          ← हिंदी फ़ॉन्ट ढूँढना
│   ├── hindi.py          ← हिंदी क्रम + लिप्यंतरण
│   ├── symbols.py
│   ├── server.py         ← वेब सर्वर (FastAPI)
│   └── ui.html           ← पूरा पन्ना — CSS/JS अंदर ही, कोई CDN नहीं
├── tools/data_banao.py   ← बंडल बनाने वाला औज़ार (एक बार चलाना है)
├── app/money.py          ← राशि का हिसाब (वार्ड 15 पैसे · निकाय 10 पैसे)
├── app/orders.py         ← ऑर्डर रजिस्टर (सादी फ़ाइल)
├── app/admin.html        ← ऑर्डर शीट का पन्ना (/admin)
├── data/orders.jsonl     ← आए हुए ऑर्डर (अपने-आप बनती है)
├── data/bundle.dat       ← 10,220 वार्ड × 24 मतदाता — encrypted (~10 MB)
├── data/bundle.idx       ← जिला/निकाय/वार्ड की सूची — encrypted
├── data/symbols.json     ← 88 चुनाव चिन्हों की सूची
└── assets/
    ├── fonts/            ← हिंदी फ़ॉन्ट (Shobhika, OFL — साथ भेजा जा सकता है)
    ├── symbols/          ← 88 चुनाव चिन्ह (PNG)
    ├── banners/          ← नमूना बैनर
    └── uploads/          ← चलते समय बनने वाली फ़ाइलें (खाली रहने दें)
```

इंटरनेट से कुछ भी नहीं मँगाया जाता — न फ़ॉन्ट, न CSS, न JS.
इसलिए बंद (offline / intranet) सर्वर पर भी पूरा चलता है।

---

## 1. सबसे आसान — कोई भी Linux सर्वर / VPS

```bash
cd website
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

हमेशा चालू रखने के लिए (systemd):

```ini
# /etc/systemd/system/voterslip-sample.service
[Unit]
Description=Rajasthan Voter Slip - Sample
After=network.target

[Service]
WorkingDirectory=/var/www/website
Environment="APP_HOST=0.0.0.0"
ExecStart=/var/www/website/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
User=www-data

[Install]
WantedBy=multi-user.target
```

आगे Nginx लगा दीजिए:

```nginx
server {
    server_name namuna.example.com;
    client_max_body_size 15M;          # बैनर/लोगो अपलोड के लिए
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 2. Render / Railway / Heroku जैसी जगह

`Procfile` पहले से रखा है:

```
web: uvicorn main:app --host 0.0.0.0 --port $PORT
```

बस repo जोड़िए — build command `pip install -r requirements.txt`,
start command अपने-आप `Procfile` से ले लिया जाता है।

## 3. cPanel / shared hosting (Python App)

* Application root — `website`
* Application startup file — `main.py`
* Application Entry point — `app`
* फिर "Run Pip Install" से `requirements.txt` लगवा दीजिए।

## 4. Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV APP_HOST=0.0.0.0
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
```

---

## ध्यान देने लायक बातें

**१. हिंदी फ़ॉन्ट**
Windows पर ऐप अपने-आप *Nirmala UI* उठा लेता है। Linux सर्वर पर वह नहीं होती,
इसलिए `assets/fonts/` में **Shobhika** (SIL OFL लाइसेंस — साथ बाँटी जा सकती है)
रखी हुई है। दूसरा फ़ॉन्ट पसंद हो — जैसे *Noto Sans Devanagari* — तो उसकी
`-Regular` और `-Bold` फ़ाइलें इसी फ़ोल्डर में डाल दीजिए; ऐप उसे उठा लेगा।
पक्का करना हो तो `.env` में लिख दीजिए:

```
FONT_FILE=/var/www/website/assets/fonts/NotoSansDevanagari-Regular.ttf
FONT_FILE_BOLD=/var/www/website/assets/fonts/NotoSansDevanagari-Bold.ttf
```

**१-क. डेटा की चाबी (DATA_KEY) — सबसे ज़रूरी**
`data/bundle.dat` और `data/bundle.idx` बंद (encrypted) हैं। चाबी **कोड में नहीं है** —
वह `.env` फ़ाइल में रहती है, और `.env` कभी ZIP/GitHub में नहीं जाती।

इसलिए सर्वर पर `.env` **हाथ से बनानी पड़ेगी**, वरना वेबसाइट पर आएगा:
*"बंडल की चाबी नहीं मिली।"*

```
cp .env.example .env
```
फिर `.env` में लिखिए:
```
DATA_KEY=<आपकी चाबी — अलग से भेजी गई>
```

Render / Railway / Heroku / cPanel जैसी जगहों पर फ़ाइल की जगह
**Environment Variable** में `DATA_KEY` भर देना भी चलता है — वही बेहतर है।

चाबी बदलनी हो तो बंडल दोबारा बनाना ज़रूरी है (पुरानी तिजोरी नई चाबी से नहीं खुलेगी):
```
python tools/data_banao.py --sec "/रास्ता/SEC Rajasthan"
```

**चाबी खो गई तो बंडल कभी नहीं खुलेगा** — उसे कहीं सुरक्षित लिख रखिए।

**१-ख. ऑर्डर शीट (/admin) — असली वेबसाइट पर**
* `.env` में `ADMIN_PASS=` अपना पासवर्ड ज़रूर रखिए (खाली होगा तो पन्ना खुलेगा ही नहीं)।
* `ADMIN_LOCAL_ONLY=1` का मतलब है "सिर्फ़ सर्वर वाली मशीन से"। असली वेबसाइट पर
  आप मोबाइल/दूसरे कंप्यूटर से देखना चाहेंगे — तब `ADMIN_LOCAL_ONLY=0` कीजिए
  (पासवर्ड तब भी लगेगा) और **HTTPS ज़रूर** लगाइए।
* ऑर्डर `data/orders.jsonl` में रहते हैं — इसी फ़ाइल का समय-समय पर बैकअप लीजिए।
* WhatsApp नंबर `.env` की `WHATSAPP_NUMBER` में; दरें
  `PRICE_PER_VOTER_PAISE_WARD` (15) और `PRICE_PER_VOTER_PAISE_BODY` (10) में।

**२. लिखने की इजाज़त**
`out/`, `assets/uploads/` और `data/` (ऑर्डर फ़ाइल) में सर्वर को लिखने की इजाज़त चाहिए।
इन्हें कहीं और रखना हो तो `.env` में `OUT_DIR` / `UPLOAD_DIR` बदल दीजिए।

**३. फ़ाइलें अपने-आप हटती हैं**
`CLEAN_AFTER_MIN` (डिफ़ॉल्ट 180 मिनट) के बाद पुराने नमूने और अपलोड हट जाते हैं,
ताकि डिस्क न भरे। `0` कर देने से कभी नहीं हटेंगे।

**४. एक साथ कई लोग**
हर व्यक्ति का डेटा सर्वर की स्मृति (memory) में `token` के नाम से रहता है,
3 घंटे तक। बहुत ज़्यादा लोग एक साथ आएँ तो 2–4 uvicorn worker चला दीजिए —
पर तब हर worker की अपनी स्मृति होगी, इसलिए session को चिपकाने वाला
(sticky session) proxy चाहिए, या एक ही worker रखिए (24 पंक्तियों का काम है,
एक worker काफ़ी है)।

**५. साइज़ की सीमा**
`MAX_UPLOAD_MB` (डिफ़ॉल्ट 12) से बड़ी XLSX नहीं ली जाती। Nginx में भी
`client_max_body_size` उतना ही रखिए।

**५-क. कोई अपलोड नहीं**
वेबसाइट बाहर से मतदाता फ़ाइल नहीं लेती — सारा नमूना डेटा साथ ही बंद है।
सिर्फ़ बैनर/लोगो की तस्वीर अपलोड होती है (वैकल्पिक)।

**६. यहाँ ऑनलाइन भुगतान/QR कुछ नहीं है**
न UPI, न QR, न कोई payment gateway, न कोई डेटाबेस। ऑर्डर सिर्फ़ WhatsApp पर
जाता है और `data/orders.jsonl` में दर्ज होता है। फिर भी HTTPS ज़रूर लगाइए।
