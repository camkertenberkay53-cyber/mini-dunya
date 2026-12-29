"""Bir klibi sık karelerle gösterir. globals: yok. Kullanım: exec sonrası incele(['k_buz','k_buz_b'], n=10, w=180)"""
import subprocess, os
from PIL import Image, ImageDraw
from IPython.display import display
YOL = "/content/kl/BT_GUNES_{}_1.mp4"; DR = "/content/drive/MyDrive/BILGI_TOPU/01_GUNES_30_GUN/klipler/BT_GUNES_{}_1.mp4"
def incele(l, n=8, w=230):
    h = w * 9 // 16; im = Image.new("RGB", (w * n, (h + 2) * len(l))); d = ImageDraw.Draw(im)
    for r, k in enumerate(l):
        f = YOL.format(k) if os.path.exists(YOL.format(k)) else DR.format(k)
        u = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.split("\n")[0] or 5)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f, "-vf", f"fps={n / u:.5f},scale={w}:{h},tile={n}x1", "-frames:v", "1", "/tmp/i.png"]); im.paste(Image.open("/tmp/i.png"), (0, r * (h + 2))); d.text((4, r * (h + 2) + 2), k, fill="yellow", stroke_width=2, stroke_fill="black")
    display(im)
