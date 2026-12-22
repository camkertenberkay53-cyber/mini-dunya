"""Uzun belgeselden dikey Shorts (9:16) çıkarır: haftada 2 film → günde 1 Shorts.
Film kurgusunun rapor.json'undaki bölüm zamanlarını kullanır; bölümleri bütün hâlinde (cümle ortasında kesmeden) gruplar.
Her Shorts: 20–58 sn, savaş/hareket klipleriyle başlar (ilk saniyede kanca), ortadan dikey kırpma 1080x1920,
büyük okunaklı altyazı (filmin SRT'sinden), ilk 3 sn üstte başlık, giriş/çıkış geçişi, aynı ses karışımı.
Kullanım: python ai_motor/shorts_kes.py FILM.mp4 KURGU_DIZINI CIKTI_KLASORU [ADET] ["BAŞLIK"]"""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import marka

FILM, KDIZ, CIK = sys.argv[1:4]
ADET = int(sys.argv[4]) if len(sys.argv) > 4 else 4
BASLIK = sys.argv[5] if len(sys.argv) > 5 else ""
EN_AZ, EN_COK = 20.0, 58.0
KAYNAK = FILM


def srt_oku(yol):
    out = []
    if not os.path.exists(yol):
        return out
    for blok in open(yol, encoding="utf-8").read().strip().split("\n\n"):
        s = blok.splitlines()
        if len(s) >= 3:
            a, b = [sum(float(x) * k for x, k in zip(re.split(r"[:,]", t.strip())[:3], (3600, 60, 1))) +
                    int(re.split(r"[:,]", t.strip())[3]) / 1000 for t in s[1].split("-->")]
            out.append((a, b, " ".join(s[2:])))
    return out


def gruplar(B, adet):
    """Bölümleri sırayla 20–58 sn'lik pencerelere böler; bilgi ekranıyla başlayan pencere klipten başlatılır."""
    g, cur = [], []
    for b in B:
        dur = b["son"] - b["bas"]
        if cur and (cur[-1]["son"] - cur[0]["bas"]) + dur > EN_COK:
            g.append(cur); cur = []
        if not cur and b["tip"] != "klip":
            continue                              # Shorts görüntüyle (savaş) açılır, bilgi ekranıyla değil
        cur.append(b)
    if cur:
        g.append(cur)
    g = [x for x in g if x[-1]["son"] - x[0]["bas"] >= EN_AZ]
    return g[:adet]


def ass_yaz(alt, bas, son, yol):
    def z(t):
        t = max(0.0, t); return f"{int(t // 3600)}:{int(t // 60 % 60):02d}:{t % 60:05.2f}"
    satir = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "",
             "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             "Style: Alt,EB Garamond,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,5,2,2,70,70,520,1",
             "Style: Ust,Cinzel,80,&H0070B8DC,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,2,0,1,4,2,8,60,60,230,1", "",
             "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    if BASLIK:
        satir.append(f"Dialogue: 0,{z(0)},{z(3.2)},Ust,,0,0,0,,{{\\fad(300,400)}}{BASLIK.replace("i", "İ").replace("ı", "I").upper()}")
    for a, b, t in alt:
        if b <= bas or a >= son:
            continue
        kel = t.split(); parca = [" ".join(kel[i:i + 4]) for i in range(0, len(kel), 4)]   # kısa, hızlı okunan parçalar
        d = (min(b, son) - max(a, bas)) / max(1, len(parca))
        for k, p in enumerate(parca):
            s0 = max(a, bas) - bas + k * d
            satir.append(f"Dialogue: 0,{z(s0)},{z(s0 + d)},Alt,,0,0,0,,{p}")
    open(yol, "w", encoding="utf-8").write("\n".join(satir) + "\n")


def main():
    R = json.load(open(os.path.join(KDIZ, "rapor.json")))
    alt = srt_oku(os.path.splitext(FILM)[0] + ".srt")
    global KAYNAK   # film markalandıysa Shorts markasız kopyadan kesilir (16:9 köşe mührü dikey kırpmada yarım kalmasın)
    m_ = os.path.splitext(FILM)[0] + "_markasiz.mp4"
    KAYNAK = m_ if os.path.exists(m_) else FILM
    os.makedirs(CIK, exist_ok=True)
    v_, _ = marka._probe(KAYNAK); yatay = int(v_["width"]) > int(v_["height"])
    ad = os.path.splitext(os.path.basename(FILM))[0]
    secim = [R["bolumler"]] if os.environ.get("TAM") == "1" else gruplar(R["bolumler"], ADET)   # TAM=1: dikey filmin tamamı tek Shorts
    for i, g in enumerate(secim):
        bas, son = g[0]["bas"], g[-1]["son"]; dur = son - bas
        ass = os.path.join(CIK, f"{ad}_short{i + 1:02d}.ass"); ass_yaz(alt, bas, son, ass)
        # yazılı kartlar (başlık, alıntı, ordu, harita, arazi) dikey kırpmada yandan kesilmesin: tam ekran sığdır + bulanık zemin
        kart = [(max(0.0, b["bas"] - bas), b["son"] - bas) for b in g if b["tip"] not in ("klip", "kare", "konusma")] if yatay else []
        if kart:
            zam = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in kart)
            on = (f"split=3[_a][_b][_c];[_a]scale=-2:1920:flags=lanczos,crop=1080:1920[_a1];"
                  f"[_b]scale=-2:480,crop=270:480,boxblur=12:2,scale=1080:1920,eq=brightness=-0.12[_b1];"
                  f"[_c]scale=1080:-2:flags=lanczos[_c1];[_b1][_c1]overlay=0:(H-h)/2[_k];"
                  f"[_a1][_k]overlay=0:0:enable='{zam}',")
        else:
            on = "scale=-2:1920:flags=lanczos,crop=1080:1920,"
        vf = (on + f"eq=contrast=1.04:saturation=1.06,"
              f"ass={ass}:fontsdir={os.path.expanduser('~/.fonts')},fade=t=in:st=0:d=0.25,fade=t=out:st={dur - 0.6:.2f}:d=0.6,format=yuv420p")
        hedef = os.path.join(CIK, f"{ad}_short{i + 1:02d}.mp4")
        if marka.acik():   # Harp Sineması mührü sol üstte (Shorts arayüzü sağ ve alt kenarı kaplar)
            gir, fc = ["-loop", "1", "-i", marka.LOGO], f"[0:v]{vf}[_v];" + marka.logo_suzgec("_v", "1:v", "vo", 1920, dikey=True)
            suz = ["-filter_complex", fc, "-map", "[vo]", "-map", "0:a?"]
        else:
            gir, suz = [], ["-vf", vf]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{bas:.3f}", "-t", f"{dur:.3f}", "-i", KAYNAK, *gir, *suz,
                        "-af", f"afade=t=in:d=0.2,afade=t=out:st={dur - 0.6:.2f}:d=0.6", "-c:v", "libx264", "-crf", "17",
                        "-preset", "medium", "-r", "30", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", hedef], check=True)
        os.remove(ass)
        print(f"SHORTS {hedef} {dur:.1f} sn ({len(g)} bölüm)", flush=True)


if __name__ == "__main__":
    main()
