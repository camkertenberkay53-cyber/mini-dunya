"""Bitmiş filmin üstüne bilgi kartları basar; ses ve süre aynı kalır.
FILM=drakula python3 colab/kart_ustu.py liste                              → kartların saniyeleri ve sahne kesimleri
FILM=drakula python3 colab/kart_ustu.py kareler FILM.mp4 KLASOR             → her kartın sonuna yakın bir kare
FILM=drakula python3 colab/kart_ustu.py bas FILM.mp4 CIKTI.mp4 [ISCI]        → filmi parça parça yan yana basar, birleştirir"""
import concurrent.futures as cf, json, os, subprocess, sys
import numpy as np, cv2
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R + "/ai_motor"); os.chdir(R)
import kurgu2 as K, bilgi_kart as B
W, H, FPS = 1920, 1080, 24


def plan():
    L, top, _, _ = K.zamanla(); b = {o["ad"]: o for o in L if o["tur"] == "klip"}; out = []
    for x in json.load(open(f"{K.DUZ}/{K.AD}_ek_kartlar.json")):
        a = b[x["sahne"]]["bas"] + .2; s = b[x["son"]]; out.append(dict(x, a=round(a * FPS), n=round((s["bas"] + s["sn"] - .08) * FPS) - round(a * FPS)))
    return out, round(top * FPS)


def dilim(i, a, b, film, P, c):
    if os.path.exists(c): return c
    o = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{max(0, a - .5) / FPS:.5f}", "-i", film, "-frames:v", str(b - a), "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    y = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", os.environ.get("CRF", "15"), "-preset", os.environ.get("HIZ", "medium"), "-pix_fmt", "yuv420p", "-video_track_timescale", "24000", c + ".g.mp4"], stdin=subprocess.PIPE); f = a
    while True:
        h = o.stdout.read(W * H * 3)
        if len(h) < W * H * 3: break
        k = next((p for p in P if p["a"] <= f < p["a"] + p["n"]), None)
        y.stdin.write(B.ciz(np.frombuffer(h, np.uint8).reshape(H, W, 3), (f - k["a"]) / FPS, k["kart"], k["n"] / FPS).tobytes() if k else h); f += 1
    y.stdin.close(); y.wait(); o.wait(); assert f == b, (i, f, b); os.replace(c + ".g.mp4", c); print("dilim", i, flush=True); return c


def main():
    P, _ = plan(); B.yazitiplerini_kur()
    if sys.argv[1] == "liste": [print(f"{p['a'] / FPS:7.2f} {p['n'] / FPS:5.2f} sn  {p['sahne']}  {p['kart']['tur']}  {p['kart']['ad']}") for p in P]; return
    film = sys.argv[2]
    if sys.argv[1] == "kareler":
        os.makedirs(sys.argv[3], exist_ok=True)
        for i, p in enumerate(P):
            t = p["n"] / FPS - .55; h = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{p['a'] / FPS + t:.3f}", "-i", film, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
            cv2.imwrite(f"{sys.argv[3]}/{i:02d}.jpg", cv2.resize(B.ciz(np.frombuffer(h, np.uint8).reshape(H, W, 3), t, p["kart"], p["n"] / FPS)[:, :, ::-1], (640, 360), interpolation=cv2.INTER_AREA))
        return
    n = int(K.kos(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", film])); G = os.environ.get("GECICI", "/content/ku"); os.makedirs(G, exist_ok=True); d = 480; J = [(i, a, min(n, a + d)) for i, a in enumerate(range(0, n, d))]
    with cf.ProcessPoolExecutor(int(sys.argv[4]) if len(sys.argv) > 4 else os.cpu_count()) as X: F = list(X.map(dilim, *zip(*J), [film] * len(J), [P] * len(J), [f"{G}/{i:03d}.mp4" for i, _, _ in J]))
    open(G + "/l.txt", "w").write("".join(f"file '{f}'\n" for f in F)); K.kos(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", G + "/l.txt", "-i", film, "-map", "0:v", "-map", "1:a", "-c", "copy", "-movflags", "+faststart", sys.argv[3]]); print("KART_USTU_TAMAM", n, K.sure(sys.argv[3]))


if __name__ == "__main__": main()
