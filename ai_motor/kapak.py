"""Kapak görseli + başlık üretici (YouTube tıklanma oranı için).
1. Gemini filmin planından 5 başlık önerisi + 5 kısa kapak yazısı (2–4 kelime, merak uyandıran) yazar.
2. Zeminler: filmin hakemden en yüksek puanı almış kareleri (+ KAPAK_URET=1 ve LTX_PY varsa Z-Image ile 3 özel kapak karesi:
   dramatik yakın plan, karşı karşıya iki komutan, alevler içinde savaş).
3. Her zemine okunaklı büyük yazı (Cinzel, kalın kontur, alt gölge, kenar karartma) → 1280x720 adaylar.
4. Gemini görsel hakem 'küçük boyutta okunurluk, kontrast, duygu, merak' ile puanlar → en iyi 3 kapak + basliklar.json.
Kullanım: python ai_motor/kapak.py FILM_PLAN.json KLIP_KLASORU CIKTI_KLASORU"""
import base64, glob, json, os, re, subprocess, sys, urllib.request

import cairo

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURASI)
W, H = 1280, 720
MODEL = os.environ.get("YONETMEN_MODEL", "gemini-flash-latest")


def anahtar():
    a = os.environ.get("GEMINI_API_KEY")
    if not a and os.path.exists("/root/.gemini_anahtar"):
        a = open("/root/.gemini_anahtar").read().strip()
    return a


def gemini(parts, json_mu=True):
    a = anahtar()
    if not a:
        return None
    g = {"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.8}}
    if json_mu:
        g["generationConfig"]["responseMimeType"] = "application/json"
    try:
        r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                                   data=json.dumps(g).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": a})
        t = json.loads(urllib.request.urlopen(r, timeout=120).read())["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", t.strip())) if json_mu else t
    except Exception as e:
        print("gemini kullanılamadı:", type(e).__name__, flush=True)
        return None


def buyuk(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def yaz(zemin, metin, cikti, ust=""):
    import numpy as np
    from PIL import Image
    im = Image.open(zemin).convert("RGB")
    r = max(W / im.width, H / im.height); im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x0, y0 = (im.width - W) // 2, (im.height - H) // 2; im = im.crop((x0, y0, x0 + W, y0 + H))
    a = np.asarray(im).astype(np.float32)
    a = np.clip((a - 128) * 1.12 + 128 + 4, 0, 255)                   # kapakta daha canlı kontrast
    yy, xx = np.mgrid[0:H, 0:W]; vin = 1 - 0.45 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    a = (a * np.clip(vin, 0.45, 1)[..., None]).astype(np.uint8)
    rgba = np.dstack([a[..., 2], a[..., 1], a[..., 0], np.full((H, W), 255, np.uint8)]).copy()
    s = cairo.ImageSurface.create_for_data(memoryview(rgba), cairo.FORMAT_ARGB32, W, H, W * 4)
    cr = cairo.Context(s)
    g = cairo.LinearGradient(0, H * 0.45, 0, H); g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 0.75)
    cr.set_source(g); cr.paint()
    satirlar = buyuk(metin).split("\n") if "\n" in metin else _sar(buyuk(metin))
    boy = 118 if max(len(x) for x in satirlar) <= 12 else 92
    cr.select_font_face("Cinzel", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(boy)
    while boy > 40 and max(cr.text_extents(x).x_advance for x in satirlar) > W - 90:   # genişliğe sığdır
        boy -= 4; cr.set_font_size(boy)
    y = H - 60 - (len(satirlar) - 1) * boy * 1.05
    for k, sat in enumerate(satirlar):
        e = cr.text_extents(sat); x = (W - e.x_advance) / 2
        cr.move_to(x + 5, y + 6); cr.text_path(sat); cr.set_source_rgba(0, 0, 0, 0.7); cr.fill()      # gölge
        cr.move_to(x, y); cr.text_path(sat); cr.set_line_width(10); cr.set_source_rgb(0.05, 0.03, 0.02); cr.stroke_preserve()
        cr.set_source_rgb(1.0, 0.86, 0.45) if k == len(satirlar) - 1 else cr.set_source_rgb(1, 1, 1); cr.fill()
        y += boy * 1.05
    if ust:
        cr.select_font_face("EB Garamond", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(40)
        e = cr.text_extents(ust); cr.move_to((W - e.x_advance) / 2, 70); cr.text_path(ust)
        cr.set_line_width(6); cr.set_source_rgb(0, 0, 0); cr.stroke_preserve(); cr.set_source_rgb(0.95, 0.91, 0.82); cr.fill()
    s.flush()
    Image.fromarray(rgba[..., [2, 1, 0]]).save(cikti, quality=93)


def _sar(m):
    k = m.split()
    if len(k) <= 2 or len(m) <= 14:
        return [m]
    o = len(k) // 2
    return [" ".join(k[:o]), " ".join(k[o:])]


def puanla(jpg, baslik):
    p = gemini([{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(jpg, "rb").read()).decode()}},
                {"text": f'Rate this YouTube thumbnail for a Turkish history documentary titled "{baslik}". Judge as it '
                         'appears at small size on a phone: text readability, contrast, emotional impact, curiosity, '
                         'cinematic realism (not game-like). Return ONLY JSON {"puan":0-10,"not":"short"}'}])
    return float(p.get("puan", 0)) if p else 0.0


def main():
    P = json.load(open(sys.argv[1])); klasor, cik = sys.argv[2], sys.argv[3]; os.makedirs(cik, exist_ok=True)
    konu = P.get("aciklama") or P["ad"]
    oneriler = gemini([{"text": f'Turkish YouTube history channel, cinematic documentary about "{konu}". Write 5 click-worthy '
                                 'but honest Turkish video titles (max 70 chars, no clickbait lies, no ALL CAPS) and 5 thumbnail '
                                 'texts (2-4 Turkish words, intriguing, readable). Return ONLY JSON {"basliklar":[...],"kapak_yazilari":[...]}'}]) \
        or {"basliklar": [konu], "kapak_yazilari": [P.get("shorts_baslik") or P["ad"].replace("_", " ").title()]}
    # zeminler: hakem puanı en yüksek kareler
    adaylar = []
    for j_ in glob.glob(os.path.join(klasor, "*_kare.jpg")):
        h = j_ + ".hakem.json"
        pu = max((x.get("puan", 0) for x in json.load(open(h))), default=0) if os.path.exists(h) else 5
        adaylar.append((pu, j_))
    zeminler = [j_ for _, j_ in sorted(adaylar, reverse=True)[:4]]
    if os.environ.get("KAPAK_URET") == "1" and os.environ.get("LTX_PY"):
        for k, ist in enumerate(["Extreme dramatic close-up of a battle-hardened commander's face, fire and smoke behind, intense eyes",
                                 "Two rival commanders on horseback facing each other across a battlefield, banners, dramatic sky",
                                 "Epic battle in full chaos, cannons firing, cavalry charging, burning fortress on a hill"]):
            out = os.path.join(cik, f"_kapak_zemin{k}.jpg")
            subprocess.run([os.environ["LTX_PY"], os.path.join(BURASI, "kare_uret.py"), out, f"{ist}, {konu}, 15th century style accuracy",
                            "1280", "720", str(31 + k)])
            if os.path.exists(out):
                zeminler.insert(0, out)
    sonuc = []
    yazilar = oneriler.get("kapak_yazilari") or [konu]
    for i, z in enumerate(zeminler[:6]):
        for t in yazilar[:2]:
            c = os.path.join(cik, f"_aday_{len(sonuc):02d}.jpg"); yaz(z, t, c, ust=P.get("tarih_yer", ""))
            sonuc.append((puanla(c, oneriler["basliklar"][0]), c, t))
    sonuc.sort(reverse=True)
    for k, (pu, c, t) in enumerate(sonuc):
        if k < 3:
            os.replace(c, os.path.join(cik, f"kapak_{k + 1}.jpg"))
        else:
            os.remove(c)
    json.dump({"basliklar": oneriler.get("basliklar", []), "kapaklar": [{"dosya": f"kapak_{k + 1}.jpg", "puan": p, "yazi": t}
                                                                      for k, (p, _, t) in enumerate(sonuc[:3])]},
              open(os.path.join(cik, "basliklar.json"), "w"), ensure_ascii=False, indent=1)
    print("KAPAK_TAMAM", [round(p, 1) for p, _, _ in sonuc[:3]], flush=True)


if __name__ == "__main__":
    main()
