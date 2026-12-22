"""AI video hakemi: bir klibi izleyip sinematik kalitesini puanlar (0-100). Kullanım: python hakem.py KLIP.mp4 "ISTEM"
Birincil: Gemini videoyu izler (canlı çekim gerçekliği, oyun/CGI görünümü, zamansal bozulma — erime, titreme, yüz/el
kayması —, anatomi, hareketin doğallığı, dönem doğruluğu, istem uyumu).
Yedek (anahtar/kota yoksa): görüntü ölçümleri (netlik, pozlama, kareler arası akış). Hiçbiri çökmez; her durumda
son satır HAKEM {json} yazılır ("puan" alanı motorun çekim seçimi ve yeniden üretim kararı için kullanılır)."""
import base64, json, os, subprocess, sys, tempfile, urllib.request

MODELLER = [m for m in os.environ.get("HAKEM_MODELLER", "gemini-flash-latest,gemini-pro-latest,gemini-flash-lite-latest").split(",") if m]
SORU = """You are a strict quality judge for a cinematic historical war documentary. Every clip must look like real
live-action film footage, NOT a video game or CGI (a Total War / Mount & Blade look is a failure).
Watch this 5-second AI-generated clip. Intended shot: "{istem}"
Return ONLY JSON:
{{"gercekcilik":0-10,"oyun_gorunumu":0-10,"zamansal_tutarlilik":0-10,"anatomi":0-10,"hareket":0-10,
"donem":0-10,"istem_uyumu":0-10,"isik":0-10,"ciddi_bozulma":true/false,"sorunlar":["short english notes"]}}
gercekcilik = photographic live-action realism; oyun_gorunumu = how game/CGI-like it looks (10 = very game-like);
zamansal_tutarlilik = no melting, morphing, flicker, faces/hands/weapons/horses changing shape between frames;
anatomi = hands, faces, horse legs, weapons intact; hareket = natural, purposeful motion (not frozen, not chaotic);
donem = no modern objects, period-plausible armour and costume; isik = clear natural light, not hazy/yellow/washed out.
ciddi_bozulma = true only if a defect is obvious to a normal viewer (melting bodies, extra limbs, morphing faces,
objects popping in/out, severe flicker, physically impossible projectiles: arrows or spears joined into a chain,
ladder, rope or snake-like structure, arrows hanging or writhing in the air instead of flying separately)."""


def _anahtar():
    a = os.environ.get("GEMINI_API_KEY")
    if not a and os.path.exists("/root/.gemini_anahtar"):
        a = open("/root/.gemini_anahtar").read().strip()
    return a


def gemini_puan(klip, istem):
    a = _anahtar()
    if not a:
        return None
    tmp = tempfile.mkdtemp()
    kucuk = os.path.join(tmp, "k.mp4")            # 640 px, sessiz: hızlı yükleme, satır içi sınırın (20 MB) çok altında
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", klip, "-vf", "scale=640:-2", "-an", "-c:v", "libx264", "-crf", "26",
                    "-preset", "veryfast", kucuk])
    if not os.path.exists(kucuk):
        return None
    govde = {"contents": [{"parts": [{"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(open(kucuk, "rb").read()).decode()}},
                                     {"text": SORU.format(istem=istem[:900])}]}],
             "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    son = None
    for m in MODELLER:
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                       data=json.dumps(govde).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": a})
            j = json.loads(urllib.request.urlopen(r, timeout=120).read())
            p = json.loads(j["candidates"][0]["content"]["parts"][0]["text"])
            g = lambda k: max(0.0, min(10.0, float(p.get(k, 5))))
            puan = 10 * (0.20 * g("gercekcilik") + 0.12 * (10 - g("oyun_gorunumu")) + 0.20 * g("zamansal_tutarlilik")
                         + 0.13 * g("anatomi") + 0.10 * g("hareket") + 0.08 * g("donem") + 0.10 * g("istem_uyumu") + 0.07 * g("isik"))
            if p.get("ciddi_bozulma") is True:
                puan = min(puan, 45)                  # gözle görülür bozulma: puan ne olursa olsun yeniden üretim eşiğinin altına
            p["puan"] = round(puan, 1); p["kaynak"] = m
            return p
        except Exception as e:                        # model yok / kota → sıradaki model
            son = e
    print("gemini hakem kullanılamadı:", type(son).__name__, str(son)[:160], file=sys.stderr, flush=True)
    return None


def olcum_puan(klip):
    """Anahtarsız yedek: netlik, pozlama, kareler arası akış (bozulma/donukluk). Yalnız numpy + PIL."""
    import numpy as np
    from PIL import Image
    tmp = tempfile.mkdtemp()
    subprocess.run(f"ffmpeg -v error -y -i '{klip}' -vf fps=2,scale=448:-2 {tmp}/k_%03d.jpg", shell=True)
    yollar = sorted(os.path.join(tmp, f) for f in os.listdir(tmp))[:12]
    if not yollar:
        return {"puan": 0.0, "kaynak": "olcum", "hata": "kare okunamadı"}
    gri = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in yollar]
    lap = lambda g: float(np.var(g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]))
    netlik = float(np.clip(np.median([lap(g) for g in gri]) / 600.0, 0, 1))
    ort = float(np.mean([g.mean() for g in gri])) / 255.0
    patlak = float(np.mean([((g > 250) | (g < 5)).mean() for g in gri]))
    pozlama = float(np.clip(1 - abs(ort - 0.45) / 0.35, 0, 1) * (1 - min(1.0, patlak * 4)))
    farklar = [float(np.abs(gri[i + 1] - gri[i]).mean()) / 255.0 for i in range(len(gri) - 1)] or [0.0]
    f = float(np.mean(farklar)); akis = float(np.clip(1 - abs(f - 0.05) / 0.08, 0, 1))   # ~%5 değişim: doğal hareket
    puan = 100 * (0.4 * netlik + 0.3 * pozlama + 0.3 * akis)
    return {"puan": round(puan, 1), "netlik": round(netlik, 3), "pozlama": round(pozlama, 3), "akis": round(akis, 3), "kaynak": "olcum"}


if __name__ == "__main__":
    klip, istem = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
    try:
        sonuc = gemini_puan(klip, istem) if os.environ.get("VIDEO_HAKEM", "gemini") == "gemini" else None
    except Exception as e:
        print("hakem hatası:", e, file=sys.stderr); sonuc = None
    if sonuc is None:
        try:
            sonuc = olcum_puan(klip)
        except Exception as e:
            sonuc = {"puan": 0.0, "kaynak": "yok", "hata": str(e)[:200]}
    print("HAKEM " + json.dumps(sonuc, ensure_ascii=False))
