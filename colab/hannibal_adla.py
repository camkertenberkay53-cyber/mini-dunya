"""Son 92 kareyi çekim sırasına göre adlandırır + adlı temas sayfası. python3 colab/hannibal_adla.py /content/h.zip /content/hkare"""
import io, json, os, sys, zipfile
from PIL import Image, ImageDraw
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); P = "ai_motor/kutuphane/duzenler/"
C = [x["id"] for x in json.load(open(P + "hannibal_cekim.json"))["cekim"]]
YOK = "hannibal_doner hannibal_aksam hannibal_yasli hannibal_son paullus paullus_yarali varro varro_isaret varro_kacis skipio_genc mago_yol komuta_cadir alp_patika kocbasi".split()
SON = "hannibal_yuz hannibal_kar hannibal_hasta hannibal_merkez hannibal_sirt".split()
S = [c for c in C if c not in YOK + SON] + SON; O = sys.argv[2]; os.makedirs(O, exist_ok=True)
Z = zipfile.ZipFile(sys.argv[1]); L = [i for i in Z.infolist() if i.filename.lower().endswith((".jpg", ".png"))][-len(S):]
print(len(S), "kare"); B = {}
for k, i in zip(S, L):
    im = Image.open(io.BytesIO(Z.read(i))).convert("RGB"); B[im.size] = B.get(im.size, 0) + 1; im.save(f"{O}/{k}.jpg", quality=97)
print("boylar", B); W, H = 435, 245
for s in range(0, len(S), 24):
    T = Image.new("RGB", (6 * W, 4 * (H + 16))); d = ImageDraw.Draw(T)
    for j, k in enumerate(S[s:s + 24]):
        im = Image.open(f"{O}/{k}.jpg").resize((W - 4, H - 2)); x, y = j % 6 * W, j // 6 * (H + 16); T.paste(im, (x, y)); d.text((x + 6, y + H), k, fill="yellow", font_size=14)
    T.save(f"{O}/../hk_{s // 24}.jpg", quality=88)
