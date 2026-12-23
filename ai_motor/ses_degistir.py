"""SES DEĞİŞTİR: filmi baştan kurmadan ses katmanlarını yeniden karıştırır (görüntü kopyalanır, yeniden kodlanmaz).
Kullanım: python ses_degistir.py FILM.mp4 KURGU_DIZINI CIKTI.mp4 [muzik=-3] [efekt=+2] [anlatim=0] [muzik=kapali]   (dB)
Bir katmanı değiştirmek için KURGU_DIZINI/ses_katman/<ad>.flac dosyasını aynı uzunlukta yenisiyle değiştirmek yeter."""
import glob, os, subprocess, sys

import numpy as np
import soundfile as sf


def karistir(kd, ayar):
    top, sr = None, None
    for y in sorted(glob.glob(os.path.join(kd, "*.flac"))):
        ad = os.path.basename(y)[:-5]
        x, sr = sf.read(y, dtype="float32"); d = ayar.get(ad, "0")
        x = x * 0 if d == "kapali" else x * 4 * 10 ** (float(d) / 20)
        top = x if top is None else top[:min(len(top), len(x))] + x[:min(len(top), len(x))]
    if top is None: raise SystemExit("ses katmanı yok: " + kd)
    bilinmeyen = set(ayar) - {os.path.basename(y)[:-5] for y in glob.glob(os.path.join(kd, "*.flac"))}
    if bilinmeyen: raise SystemExit("böyle katman yok: " + ", ".join(sorted(bilinmeyen)))
    return top / max(1.0, float(np.abs(top).max())), sr


if __name__ == "__main__":
    film, dizin, cikti = sys.argv[1:4]
    x, sr = karistir(os.path.join(dizin, "ses_katman"), dict(a.split("=", 1) for a in sys.argv[4:]))
    ham = os.path.join(dizin, "yeni_karisim.wav"); sf.write(ham, x, sr); son = os.path.join(dizin, "yeni_lufs.wav")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import film_kurgu
    film_kurgu.loudnorm(ham, son)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", film, "-i", son, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                    "-shortest", "-movflags", "+faststart", cikti], check=True)
    print("SES_TAMAM", cikti)
