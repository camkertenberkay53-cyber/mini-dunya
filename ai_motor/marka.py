"""Harp Sineması marka imzası: her videoya köşede yarı saydam HS mührü, uzun filmin sonuna logo kartı.

- Film (16:9): sol üst köşede mühür (sağ alt YouTube filigranına ayrıldı) + sonda SON_KART_SN sn logo kartı
  (YouTube bitiş ekranı öğeleri en az 5 sn ister). Açılışa logo konmaz: ilk saniyeler izleyiciyi tutmak içindir.
- Shorts (9:16): sol üstte mühür; Shorts döngüsünü bozmamak için kart yok; hikâye Shorts'unda colab/short_bitir.py dikey kartı ekler (shorts_kes.py bu modülün overlay'ini kullanır).
MARKA=0 ile kapatılır. Hata olursa markasız film olduğu gibi kalır (kurgu asla bu adım yüzünden düşmez).
Kullanım (elle): python ai_motor/marka.py FILM.mp4  → FILM.mp4 markalı olur, markasız kopya FILM_markasiz.mp4"""
import json, os, shutil, subprocess, sys

BURASI = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(BURASI, "marka", "hs_logo.png")
KART = os.path.join(BURASI, "marka", "son_kart_16x9.png")
SON_KART_SN = float(os.environ.get("SON_KART_SN", "6"))
SAYDAM = float(os.environ.get("MARKA_SAYDAM", "0.62"))


def acik():
    return os.environ.get("MARKA", "1") != "0" and os.path.exists(LOGO)


def logo_suzgec(girdi_etiket, logo_etiket, cikti_etiket, H, dikey=False):
    """filter_complex parçası: logo_etiket'teki PNG'yi ölçekleyip girdi_etiket'in sol üstüne bindirir."""
    boy = int(H * (0.058 if dikey else 0.085))       # 1080p: ~92 px, Shorts 1920: ~111 px
    x, y = (40, 64) if dikey else (int(H * 0.035), int(H * 0.035))
    return (f"[{logo_etiket}]scale={boy}:{boy}:flags=lanczos,format=rgba,colorchannelmixer=aa={SAYDAM}[_lg];"
            f"[{girdi_etiket}][_lg]overlay={x}:{y}:format=auto:shortest=1[{cikti_etiket}]")


def _probe(yol):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,sample_rate,channels",
                        "-of", "json", yol], capture_output=True, text=True, check=True)
    v = a = {}
    for s in json.loads(r.stdout)["streams"]:
        if s["codec_type"] == "video" and not v:
            v = s
        elif s["codec_type"] == "audio" and not a:
            a = s
    return v, a


def markala_film(film, fps=30):
    """film'i yerinde markalar; markasız kopyayı FILM_markasiz.mp4 olarak saklar (Shorts oradan kesilir)."""
    if not acik():
        return False
    taban = os.path.splitext(film)[0]
    markasiz = taban + "_markasiz.mp4"
    try:
        v, a = _probe(film)
        W, H = int(v["width"]), int(v["height"])
        sr, kanal = int(a.get("sample_rate", 48000)), int(a.get("channels", 2))
        kart_var = os.path.exists(KART) and W > H and SON_KART_SN > 0
        shutil.copyfile(film, markasiz)
        girdiler = ["-i", markasiz, "-loop", "1", "-i", LOGO]
        fc = logo_suzgec("0:v", "1:v", "fv", H)
        if kart_var:
            d = SON_KART_SN
            girdiler += ["-loop", "1", "-t", f"{d}", "-framerate", str(fps), "-i", KART,
                         "-f", "lavfi", "-t", f"{d}", "-i", f"anullsrc=r={sr}:cl={'stereo' if kanal == 2 else 'mono'}"]
            fc += (f";[fv]setsar=1,format=yuv420p[f0];"
                   f"[2:v]scale={W}:{H}:flags=lanczos,setsar=1,fps={fps},format=yuv420p,"
                   f"fade=t=in:st=0:d=0.8,fade=t=out:st={d - 1.0:.2f}:d=1.0[k0];"
                   f"[0:a]aresample={sr}[a0];[3:a]aresample={sr}[a1];"
                   f"[f0][a0][k0][a1]concat=n=2:v=1:a=1[vo][ao]")
            esle = ["-map", "[vo]", "-map", "[ao]", "-c:a", "aac", "-b:a", "256k"]
        else:
            fc += ";[fv]format=yuv420p[vo]"
            esle = ["-map", "[vo]", "-map", "0:a?", "-c:a", "copy"]
        gecici = taban + ".marka.tmp.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", *girdiler, "-filter_complex", fc, *esle,
                        "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(fps),
                        "-movflags", "+faststart", gecici], check=True)
        os.replace(gecici, film)
        print(f"MARKA_TAMAM {film} (logo sol üst{' + ' + str(SON_KART_SN) + ' sn son kart' if kart_var else ''})", flush=True)
        return True
    except Exception as e:   # marka isteğe bağlı: hata olursa markasız film kalır
        print("MARKA_ATLANDI", e, flush=True)
        if os.path.exists(markasiz) and not os.path.exists(film):
            os.replace(markasiz, film)
        return False


if __name__ == "__main__":
    markala_film(sys.argv[1])
