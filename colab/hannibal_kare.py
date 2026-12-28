"""Flow proje ZIP'inden bugünkü Hannibal karelerini çıkarır, numaralı temas sayfaları yapar. python3 colab/hannibal_kare.py ZIP [CIKTI]"""
import sys, zipfile, os, io, json
from PIL import Image, ImageDraw
Z = zipfile.ZipFile(sys.argv[1]); C = sys.argv[2] if len(sys.argv) > 2 else "/content/hk"; os.makedirs(C + "/ham", exist_ok=True)
L = [i for i in Z.infolist() if i.filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
print(len(Z.infolist()), "öğe,", len(L), "resim"); print([(i.filename, i.date_time[1:5]) for i in L[:4] + L[-4:]])
son = int(os.environ.get("SON", 125)); L = L[:son] if os.environ.get("BAS", "1") == "1" else L[-son:]; A = {}
for n, i in enumerate(L):
    im = Image.open(io.BytesIO(Z.read(i))).convert("RGB"); A[n] = [i.filename, im.size]; im.save(f"{C}/ham/{n:03d}.jpg", quality=97)
json.dump(A, open(C + "/liste.json", "w"), ensure_ascii=False, indent=0)
for s in range(0, len(L), 42):
    T = Image.new("RGB", (6 * 320, 7 * 200)); d = ImageDraw.Draw(T)
    for j, n in enumerate(range(s, min(s + 42, len(L)))):
        im = Image.open(f"{C}/ham/{n:03d}.jpg"); im.thumbnail((316, 178)); x, y = j % 6 * 320, j // 6 * 200; T.paste(im, (x, y)); d.text((x + 4, y + 180), f"{n} {os.path.basename(A[n][0])[:42]}", fill="yellow")
    T.save(f"{C}/t{s // 42}.jpg", quality=88)
