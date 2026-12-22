"""Diyalog düzeltme: film planındaki diyalog satırlarında metin değiştirir ve yalnız değişen satırların sesini
(karakterin kendi Gemini sesiyle) yeniden üretir. Eski ses .eski.wav olarak saklanır.
Kullanım: python ai_motor/diyalog_duzelt.py FILM.json "eski=>yeni" ["eski2=>yeni2" ...]"""
import json, os, re, shutil, sys

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURASI); sys.path.insert(0, os.path.dirname(BURASI))
import zenginlestir as z  # noqa: E402

yol = sys.argv[1]
kurallar = [a.split("=>", 1) for a in sys.argv[2:]]
F = json.load(open(yol)); sesler = (F.get("zengin") or {}).get("sesler", {})
ad_kimlik = {}
for b in F["bolumler"]:
    for s in b.get("satirlar", []):
        yeni = s["metin"]
        for eski, y in kurallar:
            yeni = re.sub(rf"\b{re.escape(eski)}\b", y, yeni)
        if yeni == s["metin"]:
            continue
        # karakterin sesi: zenginleştirmenin atadığı (kimlik → ses); ad eşleşmesiyle bulunur
        v = next((sesler[k] for k in sesler if k.split("_")[0] in s.get("karakter", "").lower().replace("ı", "i")), None) \
            or next(iter(sesler.values()), "Orus")
        if os.path.exists(s["ses"]) and not os.path.exists(s["ses"] + ".eski.wav"):
            shutil.copy(s["ses"], s["ses"] + ".eski.wav")
        ok = z.ses_uret(yeni, v, s["ses"])
        print("TAMAM" if ok else "HATA", s.get("karakter"), f"[{v}]", "->", yeni, flush=True)
        if ok:
            s["metin"] = yeni
json.dump(F, open(yol, "w"), ensure_ascii=False, indent=1)
print("DIYALOG_DUZELT_BITTI", flush=True)
