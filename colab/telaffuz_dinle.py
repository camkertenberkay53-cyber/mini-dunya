"""Seslendirmede bir adın nasıl okunduğunu Gemini'ye dinletir. Kullanım: python3 colab/telaffuz_dinle.py SES.wav|mp3"""
import base64, json, sys, urllib.request
y = sys.argv[1]; key = open("/root/.gemini_anahtar").read().strip()
soru = ("Türkçe ses kaydını dikkatle dinle. Yıldırım'dan sonra gelen padişah adı tam olarak hangi hecelerle okunuyor? Harfi harfine duyduğunu yaz: "
        "birinci hecenin ünlüsü a mı e mi, ikinci hecenin ünlüsü e mi a mı, üçüncü hecenin ünlüsü i mi ı mı? Yazım kuralına göre değil, kulağına göre cevap ver. En fazla 3 satır.")
g = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/mp3" if y.endswith("mp3") else "audio/wav", "data": base64.b64encode(open(y, "rb").read()).decode()}}, {"text": soru}]}]}
for m in ("gemini-flash-latest", "gemini-2.5-flash"):
    try:
        r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", json.dumps(g).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
        print(m, "→", json.load(urllib.request.urlopen(r, timeout=90))["candidates"][0]["content"]["parts"][-1]["text"]); break
    except Exception as e: print(m, type(e).__name__, getattr(e, "code", ""))
