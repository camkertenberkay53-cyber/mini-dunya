"""Film kontrolü: her plandan üç kare, plan adıyla, hücrede gösterilir (SAYFA=0..5)."""
import subprocess, os
from PIL import Image, ImageDraw
from IPython.display import display
F = "/content/f720.mp4"; H = [l.split(" ", 1) for l in open("/content/film_harita.txt").read().split("\n")]
z = [int(a.split(":")[0]) * 60 + float(a.split(":")[1]) for a, _ in H] + [float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", F], capture_output=True, text=True).stdout)]; W, B = 256, 144
def sayfa(s, n=16):
    im = Image.new("RGB", (W * 6 + 10, (B + 2) * n // 2)); d = ImageDraw.Draw(im)
    for i, k in enumerate(range(s * n, min(len(H), s * n + n))):
        x0, y0 = (i % 2) * (W * 3 + 10), i // 2 * (B + 2); u = z[k + 1] - z[k]
        for j, o in enumerate((.12, .5, .88)):
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{z[k] + u * o:.2f}", "-i", F, "-frames:v", "1", "-vf", f"scale={W}:{B}", "/tmp/k.png"]); im.paste(Image.open("/tmp/k.png"), (x0 + j * W, y0))
        d.text((x0 + 4, y0 + 2), f"{H[k][0]} {H[k][1]}", fill="yellow", stroke_width=2, stroke_fill="black")
    display(im)

def ses():      # 0,6 sn'den uzun sessizlikler, ses düzeyi, donuk ve siyah yerler
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", F, "-vf", "scale=320:-2,freezedetect=n=0.0006:d=1.5,blackdetect=d=0.4:pix_th=0.04", "-af", "silencedetect=n=-45dB:d=0.6,ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
    for l in r.split("\n"):
        if any(k in l for k in ("silence_end", "freeze_start", "freeze_end", "black_start", " I: ", "LRA:", "Peak:")): print(l.split("] ")[-1].strip())
