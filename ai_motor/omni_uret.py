"""Ücretli 'kahraman çekim' motoru: Google Gemini Omni (gemini-omni-1.1-flash; Aralık 2026'dan beri 1.2'ye yönlenir).
Başlangıç karesi + istemden 720p video ÜRETİR, sesi de (savaş efekti/ortam) istemle birlikte üretir.
Yalnız filmin en kritik çekimleri (açılış kancası, düello, doruk) için: motor.py bunu OMNI=1 iken 'kahraman' çekimlerde seçer.

Bütçe kapısı (para harcamadan önce): haftalık tavan OMNI_HAFTALIK_TL (varsayılan 500 TL); harcama Drive'daki
butce_omni.json'a yazılır. Tavan aşılacaksa ÇAĞRI YAPILMAZ, çıkış kodu 3 (motor ücretsiz Wan'a düşer).
Fiyat varsayımı: 720p ≈ 0,07 $/sn (Google, 3 Aralık 2026 sonrası); OMNI_USD_SN ile değiştirilebilir. Kur: DOLAR_TL.
Anahtar: GEMINI_API_KEY ortamı ya da /root/.gemini_anahtar (Colab Gizli Anahtarlar'dan). Ücretli faturalandırma
açık değilse Google hata döner → çıkış kodu 1 (motor Wan'a düşer).
Kullanım: python omni_uret.py GIRDI.jpg CIKTI.mp4 "ISTEM" "NEGATIF" SURE EN BOY"""
import base64, datetime, json, os, sys, time

GIRDI, CIKTI, ISTEM, NEG = sys.argv[1:5]
SURE = float(sys.argv[5]) if len(sys.argv) > 5 else 5
USD_SN = float(os.environ.get("OMNI_USD_SN", "0.07"))
KUR = float(os.environ.get("DOLAR_TL", "51.5"))
TAVAN = float(os.environ.get("OMNI_HAFTALIK_TL", "500"))
FILM_TAVAN = float(os.environ.get("OMNI_FILM_TL", str(TAVAN / 2)))   # haftada 2 film → film başına yarısı
DEFTER = os.environ.get("OMNI_DEFTER", "/content/drive/MyDrive/BILGI_TOPU/motor/butce_omni.json")
MODEL = os.environ.get("OMNI_MODEL", "gemini-omni-1.1-flash")


def hafta():
    y, w, _ = datetime.date.today().isocalendar(); return f"{y}-W{w:02d}"


def defter_oku():
    try:
        return json.load(open(DEFTER))
    except Exception:
        return {}


def main():
    tahmin_tl = SURE * USD_SN * KUR * 1.15            # %15 pay (giriş belirteçleri, yuvarlama)
    d = defter_oku(); h = hafta(); harcanan = d.get(h, {}).get("tl", 0.0)
    film = os.environ.get("FILM_AD", "")
    film_harc = d.get(h, {}).get("filmler", {}).get(film, 0.0)
    if film and film_harc + tahmin_tl > FILM_TAVAN:
        print(f"OMNI_BUTCE_YOK: '{film}' için {film_harc:.0f} TL harcandı, film tavanı {FILM_TAVAN:.0f} TL", flush=True)
        sys.exit(3)
    if harcanan + tahmin_tl > TAVAN:
        print(f"OMNI_BUTCE_YOK: bu hafta {harcanan:.0f} TL harcandı, çekim ~{tahmin_tl:.0f} TL, tavan {TAVAN:.0f} TL", flush=True)
        sys.exit(3)
    anahtar = os.environ.get("GEMINI_API_KEY") or (open("/root/.gemini_anahtar").read().strip() if os.path.exists("/root/.gemini_anahtar") else "")
    if not anahtar:
        print("OMNI: anahtar yok", flush=True); sys.exit(1)
    from google import genai
    client = genai.Client(api_key=anahtar)
    istem = (f"<FIRST_FRAME> Continue this exact image as photorealistic live-action historical film footage, about {int(SURE)} seconds. "
             f"{ISTEM} Realistic battle sound design: ambient wind, horses, armor, distant shouts, no music, no narration. "
             f"Avoid: {NEG}")
    girdi = [{"type": "image", "data": base64.b64encode(open(GIRDI, "rb").read()).decode(), "mime_type": "image/jpeg"},
             {"type": "text", "text": istem}]
    t = time.time()
    it = client.interactions.create(model=MODEL, input=girdi,
                                    response_format={"type": "video", "aspect_ratio": "16:9", "resolution": "720p", "delivery": "uri"},
                                    generation_config={"video_config": {"task": "image_to_video"}})
    vo = it.output_video
    if getattr(vo, "data", None):
        open(CIKTI, "wb").write(base64.b64decode(vo.data))
    else:
        ad = vo.uri.rstrip("/").split("/")[-1].split(":")[0]
        for _ in range(120):
            f = client.files.get(name=f"files/{ad}")
            if f.state.name == "ACTIVE":
                break
            if f.state.name == "FAILED":
                print("OMNI: dosya FAILED", flush=True); sys.exit(1)
            time.sleep(5)
        client.files.download(file=vo.uri, destination=CIKTI)
    if not os.path.exists(CIKTI) or os.path.getsize(CIKTI) < 10000:
        sys.exit(1)
    import subprocess
    gercek = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", CIKTI],
                                  capture_output=True, text=True).stdout.strip() or SURE)
    tl = gercek * USD_SN * KUR
    d = defter_oku(); k = d.setdefault(h, {"tl": 0.0, "cekim": 0}); k["tl"] = round(k["tl"] + tl, 2); k["cekim"] += 1
    if film:
        k.setdefault("filmler", {})[film] = round(k.get("filmler", {}).get(film, 0.0) + tl, 2)
    os.makedirs(os.path.dirname(DEFTER), exist_ok=True); json.dump(d, open(DEFTER, "w"), indent=1)
    print(f"OMNI_TAMAM {gercek:.1f} sn, ~{tl:.1f} TL (hafta toplam {k['tl']:.0f}/{TAVAN:.0f} TL), {time.time() - t:.0f} sn", flush=True)


if __name__ == "__main__":
    main()
