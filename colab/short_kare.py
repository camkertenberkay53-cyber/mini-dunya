"""Flow'dan inen kareleri (ad sonundaki 8 hane) çekim adına çevirir, 1088x1920'ye getirir, kontrol sayfası ve kart paketi yapar. python3 colab/short_kare.py KLASOR"""
import glob, os, subprocess, sys
from PIL import Image, ImageOps
E = dict(D01="948d3305", D02="510771e0", D03="54a34c84", F01="e65b5796", D04="398f5828", D05="c1e9d065", D06="ac355190", D07="42daf23a", D08="5bf2cfb8", D09="9a89c932", D10="d485588c")
C = "/content/short_kare"; os.makedirs(C, exist_ok=True); S = Image.new("RGB", (6 * 300, 2 * 534))
for i, (a, h) in enumerate(E.items()):
    y = glob.glob(f"{sys.argv[1]}/*{h}*"); im = Image.open(y[0]).convert("RGB"); k = ImageOps.fit(im, (1088, 1920), Image.LANCZOS); k.save(f"{C}/{a}.jpg", quality=97); print(a, im.size, os.path.basename(y[0])[:40]); S.paste(k.resize((300, 530)), (i % 6 * 300, i // 6 * 534))
S.save(sys.argv[1] + "/../KARE_SAYFASI.jpg", quality=90); subprocess.run(f"cd {C} && tar -cf /content/short_kareler.tar *.jpg", shell=True, check=True); print("PAKET", len(E))
