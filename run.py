# -*- coding: utf-8 -*-
"""नमूना वोटर स्लिप वेबसाइट — यहीं से चालू होती है।

    python run.py                 → चालू करके ब्राउज़र खोल दो
    python run.py --no-browser    → सिर्फ़ चालू करो
"""
import os, sys, threading, time, webbrowser

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from app import config                                        # noqa: E402

URL = "http://127.0.0.1:%d/" % config.PORT


def already_running():
    import urllib.request
    try:
        with urllib.request.urlopen(URL + "health", timeout=0.8) as r:
            return r.status == 200
    except Exception:
        return False


def open_browser(delay=1.2):
    time.sleep(delay)
    try:
        webbrowser.open(URL)
    except Exception:
        pass


if __name__ == "__main__":
    if already_running():
        print(u"[i] नमूना ऐप पहले से चालू है — ब्राउज़र खोल रहा हूँ: %s" % URL)
        if "--no-browser" not in sys.argv:
            open_browser(0)
        sys.exit(0)

    from app import server                                    # noqa: E402
    import uvicorn

    print("=" * 62)
    print(u"  %s" % config.APP_TITLE)
    print(u"  %s   (नमूना / Sample Mode)" % config.APP_TITLE_HI)
    print("=" * 62)
    for what, path, ok in config.check():
        print("  [%s] %-22s %s" % ("OK" if ok else "!!", what, path))
    try:
        from app import fonts
        print(u"  [OK] हिंदी फ़ॉन्ट           %s" % fonts.pick()[0])
    except Exception as e:                                    # noqa: BLE001
        print(u"  [!!] हिंदी फ़ॉन्ट           %s" % e)
    print(u"\n  XLSX की सिर्फ़ पहली %d पंक्तियाँ पढ़ी जाएँगी (Sample Mode)."
          % config.MAX_SAMPLE_ROWS)
    print(u"  भुगतान / QR कोड: इस ऐप में है ही नहीं।")
    print(u"\n  ब्राउज़र:  %s" % URL)
    print(u"  बंद करने के लिए इस विंडो में Ctrl+C दबाएँ।\n")
    if "--no-browser" not in sys.argv:
        threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run(server.app, host=os.environ.get("APP_HOST", config.HOST),
                port=config.PORT, log_level="warning")
