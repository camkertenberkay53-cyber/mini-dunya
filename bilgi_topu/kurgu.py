"""Güneş 30 gün doğmadı: anlatımsız ilk kurgu (sessiz sınav için). Klipler + sayaç + sıcaklık etiketi + kliplerin kendi ortam sesi.
Kullanım: python3 bilgi_topu/kurgu.py KLIP_KLASORU CIKTI.mp4 [YEDEK_KLASOR]   Eksik klip atlanır ve yazılır."""
import glob, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
KL, CIK = sys.argv[1:3]; G = "/tmp/kurgu"; os.makedirs(G, exist_ok=True); W, H, FPS = 1920, 1080, 24
# (kimlik, süre, seçenek)  t: ters oynat · b: başlangıç sn
B = [
 ("gun0", "", [("101", 4), ("102", 3.5), ("103", 4), ("104", 3.5), ("sonme", 8), ("105", 3.5), ("107", 4, "t"), ("106", 4), ("istiklal", 5), ("108", 4), ("109", 4)]),
 ("1. SAAT", "", [("201", 4.5), ("202", 5), ("uzay", 5), ("203", 4), ("204", 4), ("205", 4, "t"), ("206", 4.5), ("208", 3.5), ("210", 4), ("209", 4), ("211", 4), ("207", 4), ("212", 4)]),
 ("1. GÜN", "İSTANBUL  4 / 5 °C", [("304", 4), ("301", 4), ("302", 4), ("303", 4.5), ("305", 4), ("306", 4), ("309", 4), ("307", 4), ("308", 4.5)]),
 ("7. GÜN", "İSTANBUL  −6 / −1 °C", [("401", 4), ("kar", 4.5), ("411", 4), ("402", 4), ("403", 4), ("410", 4), ("412", 4), ("413", 4)]),
 ("7. GÜN", "İÇ ANADOLU  −13 / −9 °C", [("tren", 5), ("404", 4), ("406", 4), ("405", 4), ("409", 4), ("407", 4), ("sera", 4.5), ("408", 4)]),
 ("14. GÜN", "İSTANBUL  −16 / −7 °C", [("buz", 7), ("502", 4), ("501", 4), ("halic", 5), ("503", 4), ("504", 4.5), ("505", 4), ("510", 4), ("511", 4), ("512", 4)]),
 ("14. GÜN", "SAHRA  −9 / −1 °C", [("sahra", 5), ("507", 4), ("506", 4), ("508", 4)]),
 ("14. GÜN", "", [("509", 4)]),
 ("21. GÜN", "AMAZON  −12 / 0 °C", [("amazon", 5), ("609", 4), ("608", 4), ("610", 4)]),
 ("21. GÜN", "ELEKTRİK KESİNTİSİ", [("601", 4.5), ("602", 4.5), ("603", 4), ("604", 4), ("611", 4), ("605", 4), ("metro", 5), ("606", 4), ("607", 4), ("612", 4), ("pencere", 5)]),
 ("30. GÜN", "İSTANBUL  −34 / −16 °C", [("701", 4.5), ("702", 4.5), ("703", 4), ("704", 4), ("709", 4), ("710", 4), ("705", 5), ("706", 4), ("707", 4), ("708", 5)]),
 ("31. GÜN", "", [("801", 5), ("802", 4.5), ("803", 5), ("804", 4), ("805", 4), ("gun31", 5), ("806", 4.5), ("807", 4), ("808", 5)]),
]
ETK = {"ELEKTRİK KESİNTİSİ": "varsayım"}


def font(a, p):
    for d in ("/usr/share/fonts/opentype/inter", "/usr/share/fonts", "/content/font", "/usr/share/fonts/truetype"):
        l = glob.glob(f"{d}/**/{a}*", recursive=True)
        if l: return ImageFont.truetype(sorted(l)[0], p)
    return ImageFont.truetype("DejaVuSans-Bold.ttf", p)


def yazi(g, s, yol):
    a = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if g != "gun0":
        d = ImageDraw.Draw(a); f1, f2, f3 = font("Inter-Bold", 76), font("Inter-SemiBold", 40), font("Inter-Medium", 28); x, y = 96, 822
        golge = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(golge)
        for i in range(300): gd.line((0, H - 300 + i, W, H - 300 + i), fill=(0, 0, 0, int(135 * i / 300)))
        a = Image.alpha_composite(a, golge); d = ImageDraw.Draw(a)
        d.rectangle((x, y + 12, x + 6, y + 138), fill=(255, 190, 60, 255)); d.text((x + 28, y), g, font=f1, fill="white")
        if s: d.text((x + 30, y + 94), s, font=f2, fill=(255, 214, 130, 255)); u = d.textlength(s, font=f2); d.text((x + 30 + u + 22, y + 104), ETK.get(s, "hesap"), font=f3, fill=(215, 215, 215, 255))
    a.save(yol)


def bul(k):
    for d in [KL, *sys.argv[3:]]:
        for a in (f"BT_GUNES_{k}_1.mp4", f"{k}_1.mp4", f"BT_GUNES_{k}.mp4"):
            if os.path.exists(f"{d}/{a}"): return f"{d}/{a}"


def parca(p):
    i, k, s, sec, png, ilk = p; c = f"{G}/{i:03d}.mp4"; f = bul(k)
    if not f: print("EKSIK", k, flush=True); return None
    v = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={FPS}" + (",reverse" if "t" in sec else "")
    ses = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip()
    gir = ["-i", f, "-loop", "1", "-t", str(s), "-i", png] + ([] if ses else ["-f", "lavfi", "-t", str(s), "-i", "anullsrc=r=48000:cl=stereo"])
    sol = "fade=in:st=0:d=0.5:alpha=1," if ilk else ""
    fl = f"[0:v]{v},trim=duration={s},setpts=PTS-STARTPTS[a];[1:v]{sol}format=rgba[y];[a][y]overlay=shortest=1,format=yuv420p[v];[{'0' if ses else '2'}:a]" + ("areverse," if "t" in sec and ses else "") + f"atrim=duration={s},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-24:TP=-3,afade=in:d=0.12,afade=out:st={s - .2}:d=0.2,apad=whole_dur={s}[s]"
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *gir, "-filter_complex", fl, "-map", "[v]", "-map", "[s]", "-t", str(s), "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", c], capture_output=True, text=True)
    if r.returncode: print("HATA", k, r.stderr[-300:], flush=True); return None
    return c


if __name__ == "__main__":
    P, i = [], 0
    for n, (g, s, l) in enumerate(B):
        png = f"{G}/y{n}.png"; yazi(g, s, png)
        for m, x in enumerate(l): P.append((i, x[0], x[1], x[2] if len(x) > 2 else "", png, m == 0)); i += 1
    with ThreadPoolExecutor(int(os.environ.get("PARALEL", 4))) as h: C = [c for c in h.map(parca, P) if c]
    open(f"{G}/l.txt", "w").write("".join(f"file '{c}'\n" for c in C))
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{G}/l.txt", "-c", "copy", "-movflags", "+faststart", CIK], check=True)
    print("KURGU TAMAM", len(C), "/", len(P), "plan", subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", CIK], capture_output=True, text=True).stdout.strip(), "sn")
