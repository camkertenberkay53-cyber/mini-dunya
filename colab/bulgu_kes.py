"""denetim.txt'teki her bulgunun yerini kareden kesip büyük sayfalara dizer. python3 colab/bulgu_kes.py KLASOR"""
import re, sys
from PIL import Image, ImageDraw, ImageFont
C = sys.argv[1]; f = ImageFont.load_default(20); L = []
for s in open(C + "/denetim.txt"):
    m = re.match(r"(\d+) (\S+) (\S+) (\S+) S(\d) g(\S+) k(\S+) \((.*?)\) (.*)", s)
    if m:
        xy = re.findall(r"[\d.]+", m[8]); xy = [float(v) for v in xy[:2]] if len(xy) >= 2 else [.5, .5]; xy = [v / 1000 if v > 1 else v for v in xy]
        k = re.findall(r"\d", m[7]); L.append((m[1], m[4], m[5], int(k[0]) if k else 1, xy, m[9]))
for p in range(0, len(L), 12):
    S = Image.new("RGB", (1920, 1080)); d = ImageDraw.Draw(S)
    for q, (i, ad, no, k, (x, y), n) in enumerate(L[p:p + 12]):
        im = Image.open(f"/content/fd/{i}_{min(3, max(1, k)) - 1}.jpg"); W, H = im.size; w, h = 480, 330; X = int(min(max(0, x * W - w / 2), W - w)); Y = int(min(max(0, y * H - h / 2), H - h))
        a, b = q % 4 * 480, q // 4 * 360; S.paste(im.crop((X, Y, X + w, Y + h)), (a, b + 28)); d.text((a + 4, b + 2), f"{i} {ad} S{no} {n}"[:52], fill="yellow", font=f)
    S.save(f"{C}/B{p // 12}.jpg", quality=93)
print("BULGU", len(L), "sayfa", -(-len(L) // 12))
