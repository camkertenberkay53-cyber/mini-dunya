"""Hazır parçalardan (/content/k2) filmin temas sayfaları: her parçanın başı, ortası, sonu; süre ve klip adıyla. python3 colab/film_temas.py CIKTI_KLASORU [sütun parça sayısı]"""
import glob, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
C = sys.argv[1]; os.makedirs(C, exist_ok=True); sys.path.insert(0, "/content/md2/ai_motor"); os.chdir("/content/md2"); import kurgu2 as K
P = [f"{K.G}/{i:03d}_{o['ad']}_{o['kare']}{'_' + o['kart'] if o.get('kart') else ''}.mp4" for i, o in enumerate(K.zamanla()[0])]; print("YOK", [os.path.basename(x) for x in P if not os.path.exists(x)]); P = [x for x in P if os.path.exists(x)]      # yalnız filme girecek parçalar
W, H, KOL, SAT = 400, 225, 2, 9
def al(y):
    n = int(os.path.basename(y)[:-4].split("_")[-1]) if os.path.basename(y)[:-4].split("_")[-1].isdigit() else 0
    n = n or int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", y], capture_output=True, text=True).stdout.strip(", \n"))
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", y, "-vf", f"select='eq(n,2)+eq(n,{n // 2})+eq(n,{n - 3})',scale={W}:{H}", "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout; k = W * H * 3
    return n, [Image.frombytes("RGB", (W, H), r[i * k:i * k + k]) for i in range(len(r) // k)]
with ThreadPoolExecutor(4) as x: R = list(x.map(al, P))
z = 0; S = KOL * SAT
for s in range(0, len(P), S):
    o = Image.new("RGB", (KOL * 3 * W, SAT * H)); d = ImageDraw.Draw(o)
    for j, (y, (n, k)) in enumerate(zip(P[s:s + S], R[s:s + S])):
        a, b = j // SAT * 3 * W, j % SAT * H
        for i, g in enumerate(k[:3]): o.paste(g, (a + i * W, b))
        d.rectangle((a, b, a + 250, b + 13), fill=0); d.text((a + 3, b + 1), f"{int(z // 60)}:{z % 60:04.1f}  {os.path.basename(y)[:-4]}", fill=(255, 255, 0)); z += n / 24
    o.save(f"{C}/FILM_{s // S + 1:02d}.jpg", quality=90)
print("PARÇA", len(P), "SÜRE", round(z / 60, 2), "SAYFA", (len(P) + S - 1) // S)
