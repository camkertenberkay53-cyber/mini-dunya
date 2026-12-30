"""ORTAK MOTOR · Saydam bilgi ekranı: kutu ve karartma yok, klip her an görünür. İnce çizgi, sayan sayı, kısa kaynaklı veri.
python3 saydam_bilgi.py EKRAN.json CIKTI_KLASORU      → her ekran için saydam .mov (kurguda overlay ile klibin üstüne konur)
EKRAN: [{"id","tur":"sayi|yol|kiyas","yer":"sol|sag","sure":5.5,"baslik","deger":8.3,"yazi":"8 dk 20 sn","alt","kaynak", "nokta":[["Merkür",3.2],...], "cubuk":[["ad",deger,"yazı"],...]}]
Kurallar: ekranda en çok 3 satır; yüzün ve anlatılan olayın üstüne gelmez; planın bitmesine 1 sn kala çekilir; tahmin olan veri "tahmin" diye yazılır."""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
B = os.path.dirname(os.path.abspath(__file__)); W, H, FPS, S = 1920, 1080, 24, 2
SARI, AK = (255, 196, 84), (244, 246, 250)
F = lambda a, p: ImageFont.truetype(f"{B}/font/{a}.otf", int(p * S))
yum = lambda x: (lambda q: q * q * (3 - 2 * q))(min(1., max(0., x)))
cik = lambda x: 1 - (1 - min(1., max(0., x))) ** 3


def yaz(d, x, y, s, f, r, a, hiza="la"):
    if a > .01: d.text((x * S, y * S), s, font=f, fill=(*r, int(255 * a)), anchor=hiza)


def cizgi(d, x0, y0, x1, y1, q, r=SARI, a=1., en=2):
    if q > 0 and a > .01: d.line([(x0 * S, y0 * S), ((x0 + (x1 - x0) * q) * S, (y0 + (y1 - y0) * q) * S)], fill=(*r, int(255 * a)), width=int(en * S))


def kare(e, t):
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    T = e["sure"]; q = yum(t / .5) * yum((T - t) / .6); sag = e.get("yer") == "sag"; x = 1130 if sag else 130; y = e.get("y", 640); en = 660
    cizgi(d, x, y - 26, x + en, y - 26, cik(t / .8), a=q * .95); cizgi(d, x, y - 26, x, y - 12, cik(t / .5), a=q); cizgi(d, x + en, y - 26, x + en, y - 12, cik((t - .5) / .4), a=q)
    yaz(d, x, y, e["baslik"], F("Inter-SemiBold" if os.path.exists(B + "/font/Inter-SemiBold.otf") else "Inter-Bold", 32), AK, q * yum((t - .15) / .5))
    if e["tur"] == "sayi":
        s = e["yazi"] if t > 1.5 or "deger" not in e else (f"{e['deger'] * cik((t - .3) / 1.2):.{e.get('ondalik', 0)}f}".replace(".", ",") + e.get("birim", ""))
        yaz(d, x, y + 44, s, F("Inter-Bold", 100), SARI, q * yum((t - .3) / .4)); alt = y + 170
    elif e["tur"] == "yol":      # güneşten uzaklaşan ışık: nokta nokta varış
        son = max(v for _, v in e["nokta"]); p = min(1., max(0., (t - .4) / (T - 2.4))); xx = lambda v: x + en * v / son; yy = y + 112
        cizgi(d, x, yy, x + en, yy, 1, AK, q * .35, 1.5); cizgi(d, x, yy, x + en, yy, p, SARI, q, 3); r = 7
        d.ellipse([(xx(son * p) - r) * S, (yy - r) * S, (xx(son * p) + r) * S, (yy + r) * S], fill=(255, 236, 190, int(255 * q)))
        for ad, v in e["nokta"]:
            g = q * yum((p * son - v) / (son * .04) + 1); c = 5; d.ellipse([(xx(v) - c) * S, (yy - c) * S, (xx(v) + c) * S, (yy + c) * S], fill=(*SARI, int(255 * g)))
            h = "ra" if v == son else "ma"; yaz(d, xx(v), yy - 54, ad, F("Inter-Bold", 30), AK, g, h); yaz(d, xx(v), yy + 16, f"{v:.0f} dk" if v == int(v) else f"{v:.1f}".replace(".", ",") + " dk", F("Inter-Bold", 30), SARI, g, h)
        alt = y + 190
    else:      # kiyas: aynı ölçekte çubuklar
        m = max(v for _, v, _ in e["cubuk"])
        for i, (ad, v, s) in enumerate(e["cubuk"]):
            yb = y + 66 + i * 82; a = q * yum((t - .4 - i * .5) / .4); yaz(d, x, yb - 8, ad, F("Inter-Bold", 30), AK, a); yaz(d, x + en, yb - 8, s, F("Inter-Bold", 33), SARI, a, "ra")
            cizgi(d, x, yb + 38, x + en, yb + 38, 1, AK, a * .25, 4); cizgi(d, x, yb + 38, x + max(3, en * v / m), yb + 38, cik((t - .5 - i * .5) / 1.), SARI, a, 5)
        alt = y + 66 + len(e["cubuk"]) * 82 + 4
    if e.get("alt"): yaz(d, x, alt, e["alt"], F("Inter-Bold", 30), AK, q * yum((t - .9) / .5))
    if e.get("kaynak"): yaz(d, x, alt + (44 if e.get("alt") else 0), e["kaynak"], F("Inter-Bold", 21), AK, q * .62 * yum((t - 1.2) / .5))
    im = im.resize((W, H), Image.LANCZOS); g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); a = im.getchannel("A").filter(ImageFilter.GaussianBlur(5)).point(lambda v: min(150, int(v * 1.5))); g.putalpha(a)      # yalnız yazının kendi yumuşak gölgesi
    return Image.alpha_composite(g, im)


def yap(e, C):
    o = f"{C}/{e['id']}.mov"; p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", o], stdin=subprocess.PIPE)
    for i in range(int(e["sure"] * FPS)): p.stdin.write(kare(e, i / FPS).tobytes())
    p.stdin.close(); p.wait(); return o


if __name__ == "__main__":
    C = sys.argv[2]; os.makedirs(C, exist_ok=True)
    for e in json.load(open(sys.argv[1])): print("EKRAN", yap(e, C), flush=True)
