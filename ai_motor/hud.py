"""Kuş bakışı sahnelere belgesel tarzı bilgi katmanı: birliğin çevresinde dönen halka + ince çizgi + birlik/komutan etiketi (birlikle birlikte hareket eder).
Tanım: colab/hud.json → {klip: {"ust": "...", "etiketler": [{"ad","alt","taraf","yol":[[u,x,y]..],"kutu":[x,y],"u":[gir,cik],"halka":[rx,ry]}]}}
u: klip içindeki oran (0-1), x/y: karenin oranı. Kullanım: python hud.py KLIP_ADI GIRDI.mp4 CIKTI.mp4 KLIP_SURESI [spec.json]"""
import json, math, os, subprocess, sys
import cairo
import numpy as np
BURASI = os.path.dirname(os.path.abspath(__file__)); SPEC = os.path.join(os.path.dirname(BURASI), "colab", "hud.json")
W, H = 1920, 1080
BAS, ALT = "Bebas Neue", "Fira Sans Medium"
RENK = {0: (0.93, 0.27, 0.20), 1: (0.36, 0.68, 0.98), -1: (0.95, 0.80, 0.50)}
yum = lambda t: (lambda t: t * t * (3 - 2 * t))(min(max(t, 0.0), 1.0))


def tanim(ad):
    try: return json.load(open(SPEC)).get(ad)
    except OSError: return None


def yer(yol, u):
    if u <= yol[0][0]: return yol[0][1] * W, yol[0][2] * H
    for a, b in zip(yol, yol[1:]):
        if u <= b[0]:
            k = (u - a[0]) / (b[0] - a[0]); return (a[1] + (b[1] - a[1]) * k) * W, (a[2] + (b[2] - a[2]) * k) * H
    return yol[-1][1] * W, yol[-1][2] * H


def yazi(cr, s, x, y, by, font, renk, a, aralik=0.0, olc=False):
    cr.select_font_face(font, 0, 0); cr.set_font_size(by)
    g = sum(cr.text_extents(c).x_advance + aralik for c in s) - aralik if aralik else cr.text_extents(s).x_advance
    if olc: return g
    for dx, dy, r, al in ((1.5, 2, (0, 0, 0), 0.6 * a), (0, 0, renk, a)):
        cr.set_source_rgba(*r, al); X = x + dx
        for c in (s if aralik else [s]): cr.move_to(X, y + dy); cr.show_text(c); X += cr.text_extents(c).x_advance + aralik
    return g


def etiket(cr, e, u, t, sn):
    g, c = e.get("u", [0.05, 0.95]); s = (u - g) * sn; a = yum((c - u) * sn / 0.5)      # s: etiketin başlamasından bu yana geçen saniye
    if s <= 0 or a <= 0: return
    R = RENK[e.get("taraf", -1)]; x, y = yer(e["yol"], u); rx, ry = [v * W for v in e.get("halka", [0.05, 0.02])]
    k1, k2, k3 = yum(s / 0.5), yum((s - 0.25) / 0.45), yum((s - 0.55) / 0.45)
    # halka: ince elips, dönen iki kalın yay ve ölçek çentikleri (yere yatık durur)
    cr.save(); cr.translate(x, y); cr.scale(1, ry / rx); r = rx * (1.35 - 0.35 * k1)
    cr.new_path(); cr.arc(0, 0, r, 0, 2 * math.pi); cr.set_source_rgba(*R, 0.10 * a * k1); cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, 0.55 * a * k1); cr.set_line_width(2); cr.stroke()
    for o in (0, math.pi):
        cr.new_path(); cr.arc(0, 0, r * 1.10, o + t * 0.7, o + t * 0.7 + 1.0); cr.set_source_rgba(*R, 0.95 * a * k1); cr.set_line_width(6); cr.stroke()
    for n in range(24):
        q = n * math.pi / 12 - t * 0.25; cr.move_to(math.cos(q) * r * 1.17, math.sin(q) * r * 1.17); cr.line_to(math.cos(q) * r * 1.22, math.sin(q) * r * 1.22)
    cr.set_source_rgba(1, 1, 1, 0.45 * a * k1); cr.set_line_width(2); cr.stroke(); cr.restore()
    # etiket kutusu ve kılavuz çizgi: kutu birlikle yatayda yumuşakça kayar, ekranda kalır
    gen = max(yazi(cr, e["ad"], 0, 0, 44, BAS, R, 0, 1.5, True), yazi(cr, e.get("alt", ""), 0, 0, 24, ALT, R, 0, 0, True)) + 46
    yuk = 92 if e.get("alt") else 58; kx, ky = e["kutu"]; x0 = yer(e["yol"], g)[0]; bx = kx * W + (x - x0) * 0.35; bx = min(max(bx, gen / 2 + 40), W - gen / 2 - 40); by = ky * H
    ux, uy = x, y - ry * 1.02; ax = min(max(ux, bx - gen / 2 + 14), bx + gen / 2 - 14); ay = by + yuk
    cr.set_line_width(2.4); cr.set_source_rgba(1, 1, 1, 0.9 * a); cr.new_path(); cr.move_to(ux, uy)
    kir = (ax, min(ay + 46, uy)); L1 = math.hypot(kir[0] - ux, kir[1] - uy); L2 = abs(kir[1] - ay); L = (L1 + L2) * k2
    if L1 > 1: f = min(L / L1, 1); cr.line_to(ux + (kir[0] - ux) * f, uy + (kir[1] - uy) * f)
    if L > L1: cr.line_to(ax, kir[1] - (L - L1))
    cr.stroke(); cr.arc(ux, uy, 5, 0, 7); cr.set_source_rgba(*R, a * k1); cr.fill()
    if k3 <= 0: return
    cr.save(); cr.rectangle(bx - gen / 2 * k3, by - 6, gen * k3, yuk + 12); cr.clip()
    cr.set_source_rgba(0.03, 0.04, 0.06, 0.66 * a); cr.rectangle(bx - gen / 2, by, gen, yuk); cr.fill()
    cr.set_source_rgba(*R, a); cr.rectangle(bx - gen / 2, by, 7, yuk); cr.fill(); cr.set_source_rgba(1, 1, 1, 0.35 * a); cr.rectangle(bx - gen / 2 + 7, by, gen - 7, 1.5); cr.fill()
    yazi(cr, e["ad"], bx - gen / 2 + 24, by + 45, 44, BAS, (0.98, 0.97, 0.94), a, 1.5)
    if e.get("alt"): yazi(cr, e["alt"], bx - gen / 2 + 24, by + 77, 24, ALT, tuple(min(1, c * 0.55 + 0.45) for c in R), a)
    cr.restore()


def cerceve(cr, T, u, t, sn):
    a = yum(u * sn / 0.5) * yum((1 - u) * sn / 0.4) * 0.8
    cr.set_source_rgba(1, 1, 1, 0.5 * a); cr.set_line_width(2.5)
    for x, y, i, j in ((46, 46, 1, 1), (W - 46, 46, -1, 1), (46, H - 46, 1, -1), (W - 46, H - 46, -1, -1)):
        cr.move_to(x + 44 * i, y); cr.line_to(x, y); cr.line_to(x, y + 44 * j); cr.stroke()
    if T.get("ust"):
        cr.arc(80, H - 81, 6, 0, 7); cr.set_source_rgba(0.95, 0.25, 0.2, a * (0.55 + 0.45 * math.sin(t * 5))); cr.fill()
        yazi(cr, T["ust"], 98, H - 72, 28, BAS, (0.97, 0.95, 0.9), a, 2)


def ciz(T, kare, u, t, sn):
    """kare: HxWx4 BGRA (yerinde boyanır)."""
    s = cairo.ImageSurface.create_for_data(kare, cairo.FORMAT_RGB24, W, H, W * 4); cr = cairo.Context(s); cerceve(cr, T, u, t, sn)
    for e in T["etiketler"]: etiket(cr, e, u, t, sn)
    s.flush()


def uygula(ad, girdi, cikti, sn, fps=30):
    from bilgi_ekrani import yazitiplerini_kur
    yazitiplerini_kur(); T = tanim(ad)
    o = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", girdi, "-vf", f"scale={W}:{H},fps={fps}", "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE)
    y = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", cikti], stdin=subprocess.PIPE)
    n = 0
    while True:
        b = o.stdout.read(W * H * 4)
        if len(b) < W * H * 4: break
        k = np.frombuffer(b, np.uint8).reshape(H, W, 4).copy(); t = n / fps; ciz(T, k, min(t / sn, 1), t, sn); y.stdin.write(k.tobytes()); n += 1
    y.stdin.close(); y.wait(); o.wait()
    if y.returncode or not n: raise RuntimeError("hud çizilemedi")
    print("HUD_TAMAM", n, flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 5: SPEC = sys.argv[5]
    uygula(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[6]) if len(sys.argv) > 6 else 30)
