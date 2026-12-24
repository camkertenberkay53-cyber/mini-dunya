"""BİLGİ KUTUSU: ince altın çerçeve, sancak rengi, birlik · komutan · görev; çizgisi 3B sahnedeki GERÇEK birliğe bağlı kalır.
Birliğin ekrandaki yeri tahmin edilmez: plandaki konum ve kamera ile her kare hesaplanır.
Kullanım: python bilgi_kutusu.py PLAN.json GIRDI.mp4 CIKTI.mp4
Plan: "kutular":[{"birlik":0,"ad":"...","komutan":"...","gorev":"...","taraf":"osmanli|timur","ac":0.6,"kapa":4.6,"x":0.2,"y":0.09,"nokta":[sağ_m,ileri_m]}]"""
import json, math, os, subprocess, sys
import cairocffi as cairo, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
YT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yazitipi"); ALTIN = (.86, .71, .42); KREM = (.95, .91, .82); TARAF = {"osmanli": (.62, .07, .06), "timur": (.10, .22, .50)}


def yazitipi():
    h = os.path.expanduser("~/.fonts"); os.makedirs(h, exist_ok=True)
    for f in os.listdir(YT):
        if f.endswith(".ttf") and not os.path.exists(os.path.join(h, f)): subprocess.run(["cp", os.path.join(YT, f), h])
    subprocess.run(["fc-cache", "-f"], capture_output=True)


yum = lambda x: (lambda q: q * q * (3 - 2 * q))(min(1, max(0, x)))


def iz_yer(k, t):
    f = min(max(0, t * k["iz_fps"]), len(k["iz"]) - 1.001); i = int(f); return np.array(k["iz"][i]) * (1 - f + i) + np.array(k["iz"][i + 1]) * (f - i)


def izdusum(P, k, t, W, H):
    """Birliğin seçilen noktası → ekran (x, y). iz.json varsa gösterilen askerin gerçek yolu izlenir."""
    b = P["birlikler"][k["birlik"]]; a = math.radians(b["yon"]); sx, sy = k.get("nokta", [0, 0]); d = b.get("hiz", 0) * t; X = b["merkez"][0] + sx * math.cos(a) - (sy + d) * math.sin(a); Y = b["merkez"][1] + sx * math.sin(a) + (sy + d) * math.cos(a)
    K = P["kamera"]; u = t / P["sure"]; i = lambda q: np.array(q[0], float) * (1 - u) + np.array(q[-1], float) * u; c, h = i(K["yer"]), i(K["bakis"]); f = h - c; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); y = np.cross(r, f); w = np.array([X, Y, 2.0 if b["tur"] == "atli" else 1.5]) if not k.get("iz") else iz_yer(k, t); w = w - c; de = float(w @ f)
    F = W * K.get("mercek", 35) / 36; return W / 2 + F * float(w @ r) / de, H / 2 - F * float(w @ y) / de


def ciz(cr, P, t, W, H):
    s = H / 1080
    for k in P.get("kutular", []):
        a = yum((t - k["ac"]) / .55) * yum((k["kapa"] - t) / .45)
        if a <= .004: continue
        px, py = izdusum(P, k, t, W, H); R = TARAF[k["taraf"]]; sat = [("Komutan", k.get("komutan")), ("Birlik", k.get("birim")), ("Görev", k.get("gorev"))]; sat = [q for q in sat if q[1]]
        cr.select_font_face("Cinzel", 0, 1); cr.set_font_size(27 * s); gb = cr.text_extents(k["ad"])[4]; cr.select_font_face("EB Garamond", 0, 0); cr.set_font_size(25 * s); g = max([gb] + [cr.text_extents(f"{e}: {d}")[4] for e, d in sat]); bw = 64 * s; gw, gh = g + bw + 62 * s, (62 + 33 * len(sat)) * s
        x = min(max(k["x"] * W - gw / 2, 40 * s), W - gw - 40 * s); y = k["y"] * H - 10 * s * (1 - a); cx = min(max(px, x + 30 * s), x + gw - 30 * s); u = yum((t - k["ac"] - .15) / .6)
        lg = cairo.LinearGradient(cx, y + gh, px, py); lg.add_color_stop_rgba(0, *ALTIN, .95 * a); lg.add_color_stop_rgba(1, *ALTIN, .95 * a); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_source_rgba(0, 0, 0, .45 * a); cr.set_line_width(8.5 * s); cr.move_to(cx, y + gh); cr.line_to(cx + (px - cx) * u, y + gh + (py - y - gh) * u); cr.stroke(); cr.set_source(lg); cr.set_line_width(5.2 * s); cr.move_to(cx, y + gh); cr.line_to(cx + (px - cx) * u, y + gh + (py - y - gh) * u); cr.stroke(); cr.set_line_cap(cairo.LINE_CAP_BUTT)
        if u > .95:
            n = 1 + .35 * ((t * .8) % 1); cr.arc(px, py, 9 * s, 0, 7); cr.set_source_rgba(*KREM, a); cr.fill(); cr.arc(px, py, 17 * s * n, 0, 7); cr.set_source_rgba(*ALTIN, a * (1 - ((t * .8) % 1))); cr.set_line_width(3.4 * s); cr.stroke()
        ac = yum((t - k["ac"]) / .45); cr.save(); cr.rectangle(x + gw / 2 * (1 - ac) - 4, y - 4, gw * ac + 8, gh + 8); cr.clip()      # ortadan iki yana açılır
        bg = cairo.LinearGradient(0, y, 0, y + gh); bg.add_color_stop_rgba(0, .055, .045, .035, .84 * a); bg.add_color_stop_rgba(1, .03, .025, .02, .74 * a); cr.set_source(bg); cr.rectangle(x, y, gw, gh); cr.fill(); cr.set_source_rgba(*ALTIN, .9 * a); cr.set_line_width(3 * s); cr.rectangle(x, y, gw, gh); cr.stroke(); cr.set_source_rgba(*ALTIN, .30 * a); cr.set_line_width(1 * s); cr.rectangle(x + 5 * s, y + 5 * s, gw - 10 * s, gh - 10 * s); cr.stroke()
        bx, by, bh = x + 18 * s, y + 18 * s, 44 * s; cr.move_to(bx, by)                                                        # dalgalanan küçük sancak
        N = 14
        for i in range(N + 1): cr.line_to(bx + (bw - 14 * s) * i / N, by + 3 * s * math.sin(i * .5 - t * 5) * i / N)
        for i in range(N, -1, -1): cr.line_to(bx + (bw - 14 * s) * i / N, by + bh * .72 + 3 * s * math.sin(i * .5 - t * 5) * i / N)
        cr.close_path(); cr.set_source_rgba(*R, a); cr.fill(); cr.set_source_rgba(*ALTIN, .9 * a); cr.set_line_width(2.4 * s); cr.move_to(bx - 1, by - 4 * s); cr.line_to(bx - 1, by + bh + 4 * s); cr.stroke()
        tx = x + bw + 22 * s; cr.select_font_face("Cinzel", 0, 1); cr.set_font_size(27 * s); cr.set_source_rgba(*KREM, a); cr.move_to(tx, y + 42 * s); cr.show_text(k["ad"]); cr.select_font_face("EB Garamond", 0, 0); cr.set_font_size(25 * s)
        for i, (e, d) in enumerate(sat):
            q = a * yum((t - k["ac"] - .35 - .18 * i) / .4); yy = y + (77 + 33 * i) * s; cr.set_source_rgba(*ALTIN, q); cr.move_to(tx, yy); cr.show_text(e + ": "); w = cr.text_extents(e + ": ")[4]; cr.set_source_rgba(*KREM, q); cr.move_to(tx + w, yy); cr.show_text(d)
        cr.restore()


def main(plan, gir, cik):
    yazitipi(); P = json.load(open(plan)); yol = os.path.join(os.path.dirname(os.path.abspath(gir)), "iz.json")
    if os.path.exists(yol): Z = json.load(open(yol)); [k.update(iz=z, iz_fps=Z["fps"]) for k, z in zip(P.get("kutular", []), Z["iz"])]
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,avg_frame_rate", "-of", "csv=p=0", gir], capture_output=True, text=True).stdout.strip().split(","); W, H = int(q[0]), int(q[1]); a, b = q[2].split("/"); fps = int(a) / int(b); n = 0
    g = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", gir, "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE); c = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", q[2], "-i", "-", "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", cik], stdin=subprocess.PIPE)
    while True:
        h = g.stdout.read(W * H * 4)
        if len(h) < W * H * 4: break
        buf = bytearray(h); su = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H, memoryview(buf), W * 4); ciz(cairo.Context(su), P, n / fps, W, H); su.flush(); c.stdin.write(bytes(buf)); n += 1
    c.stdin.close(); c.wait(); print("KUTU_TAMAM", n)


if __name__ == "__main__": main(*sys.argv[1:4])
