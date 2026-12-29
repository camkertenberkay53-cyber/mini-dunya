"""Güneş 30 gün doğmadı: anlatımsız ilk kurgu (sessiz sınav için). Klipler + sayaç + sıcaklık etiketi + kliplerin kendi ortam sesi.
Kullanım: python3 bilgi_topu/kurgu.py KLIP_KLASORU CIKTI.mp4 [YEDEK_KLASOR]   Eksik klip atlanır ve yazılır."""
import glob, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
KL, CIK = sys.argv[1:3]; G = "/tmp/kurgu"; os.makedirs(G, exist_ok=True); W, H, FPS = 1920, 1080, 24
# (kimlik, süre, seçenek, yazı)  t: ters oynat · "k_x+" zincir: k_x ile k_x_b birleşir (kesintisiz ~20 sn) · u_ yoksa kısa klibi kullanılır
B = [
 ("", "", [("101", 4.5), ("102", 4), ("103", 4.5), ("104", 4), ("sonme", 10), ("105", 4.5, "", "Güneş söndü."), ("106", 4.8), ("k_istiklal+", 19.5, "", "Aslında sekiz dakika önce sönmüştü. Son ışığı yeni bitti."), ("u_202", 8, "", "Şu parlak nokta Venüs. Kendi ışığı yok. Birazdan o da sönecek."), ("109", 4.8), ("u_204", 7), ("k_kopru+", 19.5)]),
 ("1. SAAT", "", [("201", 4.8), ("u_uzay", 8), ("k_market+", 19.5), ("205", 4.5, "t"), ("206", 4.8, "", "Hava hemen soğumadı. Toprak, beton ve deniz dünün sıcağını geri veriyor."), ("208", 4.5), ("k_iskele+", 19.5), ("212", 4.8)]),
 ("1. GÜN", "İSTANBUL  4 / 5 °C", [("304", 4.8), ("301", 4.5), ("302", 4.5), ("u_303", 7.8, "", "Havadaki oksijen çok uzun süre yeter. Tehlike nefes değil, soğuk."), ("305", 4.5), ("306", 4.8), ("u_309", 7.8), ("u_307", 4.8), ("u_308", 7.8)]),
 ("7. GÜN", "İSTANBUL  −6 / −1 °C", [("kar", 8), ("u_401", 7), ("u_411", 7.8), ("u_402", 7.8), ("u_403", 7.8), ("u_410", 7.8), ("k_cati+", 19.5), ("k_otoyol+", 19.5), ("k_kamyon+", 19.5)]),
 ("7. GÜN", "İÇ ANADOLU  −13 / −9 °C", [("u_tren", 7.8, "", "Kıyıdan uzakta fark daha büyük. Oraları ısıtacak deniz yok."), ("u_404", 7.8), ("u_406", 7.8), ("u_405", 7.8), ("u_408", 7.8, "", "Bazı bitkiler uykuya geçti. Haftalarca, belki aylarca dayanabilirler.")]),
 ("14. GÜN", "İSTANBUL  −16 / −7 °C", [("buz", 8, "", "Haliç sığ. Isısı çabuk bitti."), ("u_501", 7.8), ("u_503", 7.8), ("u_halic", 9.5), ("k_buz+", 19.5), ("u_504", 7.8, "", "Boğaz ise derin. Ve hiç durmuyor."), ("u_505", 7.8), ("u_510", 7.8)]),
 ("14. GÜN", "SAHRA  −9 / −1 °C", [("u_sahra", 9.5, "", "Sahra'da don var."), ("u_506", 7.8)]),
 ("21. GÜN", "AMAZON  −12 / 0 °C", [("u_amazon", 9.5, "", "Amazon'un ağaçları dona dayanıklı değil."), ("u_609", 7.8), ("u_608", 7.8)]),
 ("21. GÜN", "ELEKTRİK KESİNTİSİ", [("k_trafo+", 19.5), ("u_601", 9.5, "", "Işık, ısı, su. Hepsi aynı kabloya bağlı."), ("u_602", 7.8), ("u_604", 7.8), ("u_611", 7.8), ("k_metro+", 19.5), ("u_metro", 9.5), ("u_606", 7.8), ("u_612", 7.8), ("u_pencere", 7.8)]),
 ("30. GÜN", "İSTANBUL  −34 / −16 °C", [("u_701", 7.8), ("u_702", 7.8), ("u_703", 7.8), ("u_709", 7.8), ("u_705", 9.5, "", "Bir tek deniz direniyor. İçinde hâlâ eski Güneş'in ısısı var."), ("u_707", 7.8), ("u_708", 7.8)]),
 ("31. GÜN", "", [("u_801", 9.5), ("u_802", 7.8, "", "Işık geri geldi."), ("u_803", 7.8), ("u_804", 7.8), ("u_805", 7.8), ("u_gun31", 9.5), ("u_807", 7.8, "", "Sıcak gelmedi. Kar, ışığın çoğunu uzaya geri gönderiyor."), ("u_806", 7.8), ("u_808", 9.8)]),
]
ETK = {"ELEKTRİK KESİNTİSİ": "varsayım"}; BU = os.path.dirname(os.path.abspath(__file__))


def font(a, p): return ImageFont.truetype(f"{BU}/font/{a}.otf", p)


def yazi(g, s, buyuk, alt, yol):
    a = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(a); f1, f2, f3, f4, f5 = font("Inter-Bold", 76), font("Inter-SemiBold", 40), font("Inter-Medium", 28), font("Inter-SemiBold", 34), font("Inter-Medium", 46)
    if (g and buyuk) or alt:
        for i in range(320): d.line((0, H - 320 + i, W, H - 320 + i), fill=(0, 0, 0, int(150 * i / 320)))
    if g and buyuk:
        x, y = 96, 700 if alt else 822
        d.rectangle((x, y + 12, x + 6, y + (138 if s else 80)), fill=(255, 190, 60, 255)); d.text((x + 28, y), g, font=f1, fill="white", stroke_width=2, stroke_fill=(0, 0, 0, 120))
        if s: d.text((x + 30, y + 94), s, font=f2, fill=(255, 214, 130, 255), stroke_width=2, stroke_fill=(0, 0, 0, 120)); u = d.textlength(s, font=f2); d.text((x + 52 + u, y + 104), ETK.get(s, "hesap"), font=f3, fill=(215, 215, 215, 255), stroke_width=1, stroke_fill=(0, 0, 0, 120))
    elif g: d.rectangle((96, 72, 100, 108), fill=(255, 190, 60, 255)); d.text((114, 68), g, font=f4, fill=(255, 255, 255, 225), stroke_width=2, stroke_fill=(0, 0, 0, 130))
    if alt: d.text((W / 2, 965), alt, font=f5, fill="white", anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, 150))
    a.save(yol)


def birlestir(k):      # zincir: ikinci klibin ilk karesi birincinin son karesidir, atılır; ses 0,25 sn çapraz geçer
    a, b = tek(k), tek(k + "_b"); o = f"{G}/z_{k}.mp4"
    if not (a and b): return a or b
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", a, "-i", b, "-filter_complex", "[1:v]trim=start_frame=1,setpts=PTS-STARTPTS[b];[0:v][b]concat=n=2:v=1[v];[0:a][1:a]acrossfade=d=0.25[s]", "-map", "[v]", "-map", "[s]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-c:a", "aac", "-b:a", "256k", o], capture_output=True, text=True)
    if r.returncode: print("ZINCIR", k, r.stderr[-200:], flush=True); return a
    return o


def uz(f): return float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip().split("\n")[0] or 5)


def tek(k):
    for d in [KL, *sys.argv[3:]]:
        for a in (f"BT_GUNES_{k}_1.mp4", f"{k}_1.mp4", f"BT_GUNES_{k}.mp4"):
            if os.path.exists(f"{d}/{a}"): return f"{d}/{a}"



def bul(k):
    if k.endswith("+"): return birlestir(k[:-1])
    return tek(k) or (tek(k[2:]) if k.startswith("u_") else None)


def parca(p):
    i, k, s, sec, png, bas, bit = p; c = f"{G}/{i:03d}.mp4"; f = bul(k)
    if not f: print("EKSIK", k, flush=True); return None
    s = min(s, int(uz(f) * FPS - 1) / FPS)
    v = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={FPS}" + (",reverse" if "t" in sec else "")
    ses = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip()
    gir = ["-i", f, "-loop", "1", "-t", str(s), "-i", png] + ([] if ses else ["-f", "lavfi", "-t", str(s), "-i", "anullsrc=r=48000:cl=stereo"])
    if "f" in sec: v += f",trim=duration={s},setpts=PTS-STARTPTS,eq=brightness=-0.8:contrast=0.35:enable='between(t,{s - 2.3:.2f},{s - 2.15:.2f})+between(t,{s - 1.6:.2f},{s - 1.3:.2f})+gte(t,{s - .9:.2f})'"      # güneş titrer ve söner
    if bas: v += ",fade=in:st=0:d=0.6"
    son = f",fade=out:st={s - .7}:d=0.7" if bit else ""; sol = f"fade=in:st=0.4:d=0.5:alpha=1,"
    fl = f"[0:v]{v},trim=duration={s},setpts=PTS-STARTPTS[a];[1:v]{sol}format=rgba[y];[a][y]overlay=shortest=1{son},format=yuv420p[v];[{'0' if ses else '2'}:a]" + ("areverse," if "t" in sec and ses else "") + f"atrim=duration={s},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-24:TP=-3,afade=in:d=0.12,afade=out:st={s - .2}:d=0.2,apad=whole_dur={s}[s]"
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *gir, "-filter_complex", fl, "-map", "[v]", "-map", "[s]", "-t", str(s), "-r", str(FPS), "-c:v", "libx264", "-preset", os.environ.get("ONAYAR", "medium"), "-crf", "18", "-maxrate", "14M", "-bufsize", "28M", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", c], capture_output=True, text=True)
    if r.returncode: print("HATA", k, r.stderr[-300:], flush=True); return None
    return c


if __name__ == "__main__":
    P, i = [], 0
    for g, s, l in B:
        for m, x in enumerate(l):
            png = f"{G}/y{i}.png"; yazi(g, s, m == 0, x[3] if len(x) > 3 else "", png); P.append((i, x[0], x[1], x[2] if len(x) > 2 else "", png, m == 0, m == len(l) - 1)); i += 1
    with ThreadPoolExecutor(int(os.environ.get("PARALEL", 4))) as h: C = [c for c in h.map(parca, P) if c]
    son = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(son); d.text((W / 2, H / 2), "Sırada ne değişsin?", font=font("Inter-Bold", 84), fill="white", anchor="mm"); son.save(f"{G}/son.png")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-loop", "1", "-t", "4", "-i", f"{G}/son.png", "-f", "lavfi", "-t", "4", "-i", "anullsrc=r=48000:cl=stereo", "-vf", "format=yuv420p,fade=in:d=0.6,fade=out:st=3.2:d=0.8", "-r", str(FPS), "-c:v", "libx264", "-preset", os.environ.get("ONAYAR", "medium"), "-crf", "18", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", f"{G}/son.mp4"]); C.append(f"{G}/son.mp4")
    open(f"{G}/l.txt", "w").write("".join(f"file '{c}'\n" for c in C))
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{G}/l.txt", "-c", "copy", "-movflags", "+faststart", CIK], check=True)
    t = 0.0; harita = []
    ad = {f"{G}/{p[0]:03d}.mp4": p[1] for p in P}
    for c in C: harita.append(f"{int(t // 60)}:{t % 60:04.1f} {ad.get(c, 'son')}"); t += uz(c)
    open(CIK[:-4] + "_harita.txt", "w").write("\n".join(harita))
    print("KURGU TAMAM", len(C), "/", len(P), "plan", subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", CIK], capture_output=True, text=True).stdout.strip(), "sn")
