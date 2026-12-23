"""RET KAPISI: başlangıç karesinde kritik dönem hatası (yanlış kıyafet, silah, bayrak, modern nesne, yanlış yapı) varsa
PUANA BAKMADAN reddeder. Beklenen görünüm savaş kütüphanesinden (ordu, dönem, silah kartları) gelir.
Gemini'ye ulaşılamazsa sonuç 'insan'dır: sessizce geçirilmez. Kareler silinmez, CIKTI/_ret klasörüne taşınır.
Kullanım: python ret_kapisi.py IS.json CIKTI SAVAS [EN_COK_TUR=2]   → is.json'da reddedilen sahnelerin istemi ve tohumu
güncellenir; çağıran on_kare.py'yi yeniden çalıştırır. Çıkış: 0 temiz, 3 yeniden üretilecek kare var."""
import base64, json, os, shutil, sys, urllib.request

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [BURASI, os.path.join(BURASI, "kutuphane")]
import kutuphane as kt, manifesto  # noqa: E402

TURLER = {"kiyafet": "soldiers' clothing, headgear or armour wrong for these armies (bare heads with modern haircuts, vests, T-shirts, short sleeves, trousers and shirts of the 18th-20th century, ancient Roman armour)",
          "silah": "weapons that did not exist or have the wrong form (modern rifles, flintlocks, pistols, wrong cannon type)",
          "bayrak": "wrong flags or symbols (crosses on the Muslim side, modern national flags, invented lettering)",
          "modern_nesne": "modern objects or settlements (cars, power lines, asphalt, modern houses, wristwatches, glasses)",
          "yapi": "architecture impossible for the place and year"}
ESIK = float(os.environ.get("RET_GUVEN", "7"))
SORU = """You are a military historian checking one frame of a documentary about {savas} ({yil}).
Armies that may appear:
{ordular}
Must NOT appear: {yasak}
Intended shot: "{istem}"
For each category decide if a CLEARLY VISIBLE error exists in the foreground or midground. Tiny blurred background figures are not errors.
{turler}
Return ONLY JSON: {{"hatalar":[{{"tur":"one of {anahtarlar}","guven":0-10,"aciklama":"short English","duzelt":"short English description of what should be shown instead"}}]}}
Empty list if the frame is acceptable."""


def soru(savas, istem):
    s = kt.SAVAS[savas]
    o = "\n".join(f"- {kt.ORDU[x]['ad']}: " + "; ".join(kt.ORDU[x]["birlikler"].values()) for x in s["ordular"])
    return SORU.format(savas=s["ad"], yil=s["yil"], ordular=o, istem=istem[:900], anahtarlar=", ".join(TURLER),
                       yasak="; ".join([kt.donem(s["yil"])["yok"]] + [kt.ORDU[x]["kacin"] for x in s["ordular"]]),
                       turler="\n".join(f"- {k}: {v}" for k, v in TURLER.items()))


def karar(cevap):
    """Model cevabı → ('gecti'|'ret'|'insan', hatalar). Tek bir emin kritik hata yeter; ortalama yok."""
    if not isinstance(cevap, dict) or not isinstance(cevap.get("hatalar"), list):
        return "insan", []
    h = []
    for x in cevap["hatalar"]:
        try:
            if x.get("tur") in TURLER: h.append(dict(x, guven=float(x.get("guven", 0))))
        except (TypeError, ValueError, AttributeError):
            return "insan", []
    if any(x["guven"] >= ESIK for x in h): return "ret", h
    return ("insan" if any(x["guven"] >= ESIK - 2 for x in h) else "gecti"), h


def sor(yol, metin):
    import kare_hakem as kh
    a = kh._anahtar()
    if not a: return None
    g = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(yol, "rb").read()).decode()}}, {"text": metin}]}],
         "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    for m in kh.MODELLER:
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", data=json.dumps(g).encode(),
                                       headers={"Content-Type": "application/json", "x-goog-api-key": a})
            return json.loads(json.loads(urllib.request.urlopen(r, timeout=90).read())["candidates"][0]["content"]["parts"][0]["text"])
        except Exception:
            continue
    return None


def main(is_json, cikti, savas, tur_ust=2, sor=sor):
    j = json.load(open(is_json, encoding="utf-8")); yil = kt.SAVAS[savas]["yil"]; say = dict(gecti=0, ret=0, insan=0)
    for i, c in enumerate(j["cekimler"]):
        y = os.path.join(cikti, f"{i:02d}_kare.jpg")
        if not c.get("kare_istem") or not os.path.exists(y): continue
        oz = manifesto.ozet(y); s = manifesto.oku(cikti)["sahneler"].get(c["ad"], {})
        if s.get("donem_ozet") == oz and s.get("donem"):            # aynı kare iki kez sorulmaz (kota)
            say[s["donem"] if s["donem"] in say else "insan"] += 1; continue
        for u in kt.uyumsuz(c["kare_istem"] + ". " + c.get("istem", ""), yil):
            print(f"  istemde çağ dışı öge: {c['ad']} {u[0]} ({u[1]}) → {u[3] or 'çıkarılmalı'}", flush=True)
        d, h = karar(sor(y, soru(savas, c["kare_istem"]))); n = int(s.get("donem_tur", 0))
        if d == "ret" and n >= tur_ust: d = "insan"                  # sonsuz döngü yok: insana bırakılır
        say[d] += 1
        print(f"  {c['ad']}: {d} " + "; ".join(f"{x['tur']}({x['guven']:.0f}) {x.get('aciklama', '')}" for x in h), flush=True)
        manifesto.kaydet(cikti, c["ad"], olay=f"dönem denetimi: {d}", donem=d, donem_ozet=oz, donem_hata=h, donem_tur=n + (d == "ret"))
        if d == "ret":
            os.makedirs(os.path.join(cikti, "_ret"), exist_ok=True)
            shutil.move(y, os.path.join(cikti, "_ret", f"{i:02d}_kare_{oz}.jpg"))
            ek = "; ".join(x["duzelt"] for x in h if x["guven"] >= ESIK and x.get("duzelt"))
            c["tohum"] = int(c.get("tohum", 7)) + 211
            if ek and ek not in c["kare_istem"]: c["kare_istem"] = f"{c['kare_istem'].rstrip('. ')}. Important: {ek}."
    json.dump(j, open(is_json + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(is_json + ".tmp", is_json)
    print("RET_KAPISI", json.dumps(say), flush=True)
    return 3 if say["ret"] else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4], *(int(x) for x in sys.argv[4:5])))
