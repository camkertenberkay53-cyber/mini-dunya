"""Film kontrolü: her plandan üç kare, plan adıyla, hücrede gösterilir (SAYFA=0..5)."""
import subprocess, os
from PIL import Image, ImageDraw
from IPython.display import display
F = "/content/f720.mp4"; H = [l.split(" ", 1) for l in open("/content/film_harita.txt").read().split("\n")]
z = [int(a.split(":")[0]) * 60 + float(a.split(":")[1]) for a, _ in H] + [716.9]; W, B = 256, 144
def sayfa(s, n=16):
    im = Image.new("RGB", (W * 6 + 10, (B + 2) * n // 2)); d = ImageDraw.Draw(im)
    for i, k in enumerate(range(s * n, min(len(H), s * n + n))):
        x0, y0 = (i % 2) * (W * 3 + 10), i // 2 * (B + 2); u = z[k + 1] - z[k]
        for j, o in enumerate((.12, .5, .88)):
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{z[k] + u * o:.2f}", "-i", F, "-frames:v", "1", "-vf", f"scale={W}:{B}", "/tmp/k.png"]); im.paste(Image.open("/tmp/k.png"), (x0 + j * W, y0))
        d.text((x0 + 4, y0 + 2), f"{H[k][0]} {H[k][1]}", fill="yellow", stroke_width=2, stroke_fill="black")
    display(im)
