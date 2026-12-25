"""BELGESEL KATMANI: gerçek drone görüntüsünün üstüne araziye yapışık savaş anlatımı.
Kamera hareketi görüntüden ölçülür (öznitelik izleme + homografi); ok, birlik alanı ve bilgi kutusu yere sabit kalır.
Kullanım: python belge_katman.py TANIM.json GIRDI.mp4 CIKTI.mp4
Tanım: {"sure":5,"ust":"...","oklar":[{"yol":[[x,y]..],"taraf":"timur","ac":1,"kapa":4.8,"en":.03}],
 "alanlar":[{"kose":[[x,y]..],"taraf":"osmanli","ac":.5,"kapa":4}], "kutular":[bilgi_kutusu biçimi + "yer":[x,y]]}  x,y: İLK karenin oranı."""
import json, math, os, subprocess, sys
import cairocffi as cairo, cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bilgi_kutusu as bk
RENK = {"osmanli": (.80, .13, .09), "timur": (.16, .40, .78)}; yum = bk.yum


def kamera_izle(yol):
    """Her kare için ilk kareden o kareye 3x3 dönüşüm. Hareketli askerleri RANSAC eler, zemin kalır."""
    c = cv2.VideoCapture(yol); ok, k = c.read(); O = 640 / k.shape[1]; gri = lambda a: cv2.cvtColor(cv2.resize(a, None, fx=O, fy=O, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    once = gri(k); H = [np.eye(3)]; h, w = once.shape; mas = np.zeros_like(once); mas[int(h * .22):] = 255     # gök dışarıda
    while True:
        ok, k = c.read()
        if not ok: break
        g = gri(k); p = cv2.goodFeaturesToTrack(once, 900, .006, 7, mask=mas); D = np.eye(3)
        if p is not None and len(p) > 20:
            q, s, _ = cv2.calcOpticalFlowPyrLK(once, g, p, None, winSize=(21, 21), maxLevel=3); s = s.ravel() == 1
            if s.sum() > 20:
                M, _ = cv2.findHomography(p[s], q[s], cv2.RANSAC, 1.0)
                if M is not None and abs(np.linalg.det(M / M[2, 2]) - 1) < .15: D = M / M[2, 2]
        H.append(D @ H[-1]); once = g
    A = np.stack([a / a[2, 2] for a in H]); n = len(A); W_ = 5          # titreme alınır
    A = np.stack([A[max(0, i - W_ // 2):i + W_ // 2 + 1].mean(0) if 0 < i < n - 1 else A[i] for i in range(n)]); return A, w, h


def birlik_izle(yol, k):
    """Kutunun çizgisi HAREKETLİ birliği izler: birliğin bulunduğu bölgenin ortanca hareketi (askerler zeminden ayrı ölçülür)."""
    c = cv2.VideoCapture(yol); ok, f = c.read(); O = 960 / f.shape[1]; gri = lambda a: cv2.cvtColor(cv2.resize(a, None, fx=O, fy=O, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY); g0 = gri(f); h, w = g0.shape; q = np.array(k["yer"], float) * [w, h]; r = k.get("bolge", [.05, .05]); Y = [q.copy()]
    while True:
        ok, f = c.read()
        if not ok: break
        g = gri(f); m = np.zeros_like(g0); x0, x1, y0, y1 = int(max(0, q[0] - r[0] * w)), int(min(w, q[0] + r[0] * w)), int(max(0, q[1] - r[1] * h)), int(min(h, q[1] + r[1] * h)); m[y0:y1, x0:x1] = 255; p = cv2.goodFeaturesToTrack(g0, 60, .05, 4, mask=m) if x1 > x0 + 3 and y1 > y0 + 3 else None
        if p is not None:
            n, st, _ = cv2.calcOpticalFlowPyrLK(g0, g, p, None, winSize=(15, 15), maxLevel=3); st = st.ravel() == 1
            if st.sum() >= 4: q = q + np.median((n - p).reshape(-1, 2)[st], axis=0)
        Y.append(q.copy()); g0 = g
    Y = np.array(Y) / [w, h]; z = np.pad(Y, ((6, 6), (0, 0)), "edge"); return np.stack([z[i:i + 13].mean(0) for i in range(len(Y))])


def onde(H, p, w, h):
    """Nokta kameranın önünde ve kadraja yakın mı? (drone üstünden geçtiği yer ters dönmesin)"""
    p = np.atleast_2d(np.asarray(p, float)) * [w, h]; q = np.c_[p, np.ones(len(p))] @ H.T; y = q[:, 1] / np.where(q[:, 2] > .05, q[:, 2], .05) / h; return (q[:, 2] > .18) & (y < 1.35)


def yere(H, p, w, h):
    p = np.atleast_2d(np.asarray(p, float)) * [w, h]; q = np.c_[p, np.ones(len(p))] @ H.T; return q[:, :2] / q[:, 2:3] / [w, h]


def egri(P, n=48):
    """Noktalardan geçen yumuşak eğri (Catmull-Rom)."""
    P = np.array(P, float)
    if len(P) == 2: P = np.array([P[0], P.mean(0), P[1]])
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); C = []
    for i in range(1, len(Q) - 2):
        for t in np.linspace(0, 1, n // (len(P) - 1), endpoint=False): a, b, c, d = Q[i - 1:i + 3]; C.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(C + [P[-1]])


def yol_ciz(cr, P): cr.move_to(*P[0]); [cr.line_to(*q) for q in P[1:]]; cr.close_path()


def ok_ciz(cr, o, H, w, h, t, W, Hh):
    a = yum((t - o["ac"]) / .3) * yum((o["kapa"] - t) / .4) * o.get("saydam", 1); u = yum((t - o["ac"]) / o.get("sur", 1.6))
    if a <= .01 or u < .02: return
    C = egri(o["yol"]); asp = W / Hh; L = np.r_[0, np.cumsum(np.hypot(np.diff(C[:, 0]) * asp, np.diff(C[:, 1]) * 2.2))]; son = L[-1] * u; s = np.linspace(0, son, 60); K = np.c_[np.interp(s, L, C[:, 0]), np.interp(s, L, C[:, 1])]; g_ = onde(H, K, w, h)
    if not g_[-1]: return
    if not g_.all(): b0 = s[np.where(~g_)[0].max() + 1]; s = np.linspace(b0, son, 60); K = np.c_[np.interp(s, L, C[:, 0]), np.interp(s, L, C[:, 1])]
    en = o.get("en", .026); bas = en * 3.0; T = np.gradient(K, axis=0) * [asp, 2.2]; T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; N = np.c_[-T[:, 1] / asp, T[:, 0] / 2.2]; der = .45 + 1.1 * K[:, 1:2]           # uzakta ince, yakında geniş; yere yatık
    ig = max(3, 60 - int(60 * min(.6, bas / max(son, 1e-6)))); dl = (.35 + .65 * np.linspace(0, 1, 60) ** .7)[:, None]; g = en * der * dl; sol, sag = K[:ig] + N[:ig] * g[:ig], K[:ig] - N[:ig] * g[:ig]; b = K[ig - 1]; gb = en * 2.3 * der[ig - 1]
    P = np.vstack([sol, b + N[ig - 1] * gb, K[-1], b - N[ig - 1] * gb, sag[::-1]]); P = yere(H, P, w, h) * [W, Hh]; R = RENK[o["taraf"]]; k_ = Hh / 1080
    cr.save(); cr.translate(0, 7 * k_); yol_ciz(cr, P); cr.set_source_rgba(0, 0, 0, .34 * a); cr.fill(); cr.restore()
    k0, k1 = yere(H, K[[0, -1]], w, h) * [W, Hh]; lg = cairo.LinearGradient(*k0, *k1); lg.add_color_stop_rgba(0, *R, 0); lg.add_color_stop_rgba(.25, *R, .55 * a); lg.add_color_stop_rgba(1, *R, .90 * a); yol_ciz(cr, P); cr.set_source(lg); cr.fill_preserve(); lg = cairo.LinearGradient(*k0, *k1); lg.add_color_stop_rgba(0, 1, .95, .85, 0); lg.add_color_stop_rgba(.3, 1, .95, .85, .6 * a); lg.add_color_stop_rgba(1, 1, .95, .85, .95 * a); cr.set_source(lg); cr.set_line_width(2.0 * k_); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.stroke()
    for m in range(6):                                      # okun içinde ilerleyen ışık dalgaları
        f = (m / 6 + t * .28) % 1; i = int(f * (ig - 4))
        if i < 6: continue
        V = yere(H, [K[i] + N[i] * g[i] * .72 - (K[i + 2] - K[i]), K[i], K[i] - N[i] * g[i] * .72 - (K[i + 2] - K[i])], w, h) * [W, Hh]; cr.move_to(*V[0]); cr.line_to(*V[1]); cr.line_to(*V[2]); cr.set_source_rgba(1, .96, .88, .55 * a * math.sin(math.pi * f)); cr.set_line_width(3 * k_); cr.stroke()


def alan_ciz(cr, o, H, w, h, t, W, Hh):
    a = yum((t - o["ac"]) / .5) * yum((o["kapa"] - t) / .5)
    if a <= .01: return
    P = np.array(o["kose"], float); Q = []
    for i in range(len(P)): Q += [P[i] * (1 - s) + P[(i + 1) % len(P)] * s for s in np.linspace(0, 1, 16, endpoint=False)]
    Q = yere(H, Q, w, h) * [W, Hh]; R = RENK[o["taraf"]]; k_ = Hh / 1080
    if o.get('yumusak'):                                    # sınır çizgisi yok: birliğin üstünde hafif renk, kenarı eriyen
        for g_, q in ((26, .02), (16, .025), (7, .03)): yol_ciz(cr, Q); cr.set_source_rgba(*R, q * a); cr.set_line_width(g_ * k_); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.stroke()
        yol_ciz(cr, Q); cr.set_source_rgba(*R, o.get('dolgu', .15) * a); cr.fill(); return
    yol_ciz(cr, Q); cr.set_source_rgba(*R, o.get('dolgu', .07) * a); cr.fill_preserve(); cr.set_source_rgba(0, 0, 0, .4 * a); cr.set_line_width(5 * k_); cr.stroke(); u = yum((t - o["ac"]) / 1.1); n = max(2, int(len(Q) * u)); cr.move_to(*Q[0]); [cr.line_to(*q) for q in Q[1:n]]
    if u >= .99: cr.close_path()
    cr.set_source_rgba(*(np.array(R) * .55 + .45), .95 * a); cr.set_line_width(2.6 * k_); cr.set_dash([16 * k_, 9 * k_], -t * 22 * k_); cr.stroke(); cr.set_dash([])


def ust_ciz(cr, s, t, W, Hh, sure):
    a = yum((t - .2) / .6) * yum((sure - .2 - t) / .4); k = Hh / 1080; cr.select_font_face("Cinzel", 0, 1); cr.set_font_size(24 * k); g = cr.text_extents(s)[4]; x, y = 62 * k, Hh - 62 * k; cr.rectangle(x - 18 * k, y - 34 * k, g + 36 * k, 50 * k); cr.set_source_rgba(.04, .035, .03, .62 * a); cr.fill(); cr.rectangle(x - 18 * k, y - 34 * k, 3 * k, 50 * k); cr.set_source_rgba(*bk.ALTIN, a); cr.fill(); cr.move_to(x, y); cr.set_source_rgba(*bk.KREM, a); cr.show_text(s)


def etiket_ciz(cr, o, H, w, h, t, W, Hh):
    """Küçük birlik etiketi: ad + komutan; ince çizgi birliğe iner. Gerçek görüntüyü kapatmayacak kadar sade."""
    a = yum((t - o["ac"]) / .5) * yum((o["kapa"] - t) / .4)
    if a <= .01 or not onde(H, o["yer"], w, h)[0]: return
    k = Hh / 1080; px, py = yere(H, o["yer"], w, h)[0] * [W, Hh]; cr.select_font_face("Cinzel", 0, 1); cr.set_font_size(21 * k); g1 = cr.text_extents(o["ad"])[4]; cr.select_font_face("EB Garamond", 0, 0); cr.set_font_size(24 * k); g2 = cr.text_extents(o.get("alt", ""))[4]; gw = max(g1, g2) + 40 * k; gh = (72 if o.get("alt") else 42) * k
    x = min(max(px + o.get("dx", 0) * W - gw / 2, 24 * k), W - gw - 24 * k); y = max(py - o.get("yuk", .10) * Hh - gh, 120 * k) - 6 * k * (1 - a); cx = min(max(px, x + 14 * k), x + gw - 14 * k); R = bk.TARAF[o["taraf"]]
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for r, l in (((0, 0, 0, .45 * a), 5.5), ((*bk.ALTIN, .95 * a), 2.6)): cr.move_to(cx, y + gh); cr.line_to(cx + (px - cx) * yum((t - o["ac"]) / .7), y + gh + (py - y - gh) * yum((t - o["ac"]) / .7)); cr.set_source_rgba(*r); cr.set_line_width(l * k); cr.stroke()
    cr.new_path(); cr.arc(px, py, 6.5 * k, 0, 7); cr.set_source_rgba(*bk.KREM, a); cr.fill_preserve(); cr.set_source_rgba(0, 0, 0, .6 * a); cr.set_line_width(2 * k); cr.stroke()
    lg = cairo.LinearGradient(x, y, x, y + gh); lg.add_color_stop_rgba(0, *(np.array(R) * .42), .86 * a); lg.add_color_stop_rgba(1, .03, .03, .035, .82 * a); cr.rectangle(x, y, gw, gh); cr.set_source(lg); cr.fill_preserve(); cr.set_source_rgba(*bk.ALTIN, .9 * a); cr.set_line_width(2.4 * k); cr.stroke()
    cr.select_font_face("Cinzel", 0, 1); cr.set_font_size(21 * k); cr.move_to(x + gw / 2 - g1 / 2, y + 29 * k); cr.set_source_rgba(*bk.KREM, a); cr.show_text(o["ad"])
    if o.get("alt"): cr.select_font_face("EB Garamond", 0, 0); cr.set_font_size(24 * k); cr.move_to(x + gw / 2 - g2 / 2, y + 58 * k); cr.set_source_rgba(.88, .80, .62, a); cr.show_text(o["alt"])


def serit_ciz(cr, o, t, W, Hh, sure):
    """Üstte ince zaman şeridi: savaşın hangi evresindeyiz."""
    a = yum((t - .1) / .6) * yum((sure - .1 - t) / .4); k = Hh / 1080; E = o["evreler"]; n = len(E); g = 1040 * k; x0 = W / 2 - g / 2; y = 50 * k; lg = cairo.LinearGradient(0, 0, 0, 135 * k); lg.add_color_stop_rgba(0, 0, 0, 0, .62 * a); lg.add_color_stop_rgba(1, 0, 0, 0, 0); cr.set_source(lg); cr.rectangle(0, 0, W, 135 * k); cr.fill()
    cr.move_to(x0, y); cr.line_to(x0 + g, y); cr.set_source_rgba(*bk.KREM, .45 * a); cr.set_line_width(2 * k); cr.stroke(); cr.move_to(x0, y); cr.line_to(x0 + g * o["simdi"] / (n - 1), y); cr.set_source_rgba(*bk.ALTIN, a); cr.set_line_width(4 * k); cr.stroke()
    for i, e in enumerate(E):
        x = x0 + g * i / (n - 1); s = i == o["simdi"]; cr.new_path(); cr.arc(x, y, (10 if s else 6) * k, 0, 7); cr.set_source_rgba(*(bk.ALTIN if i <= o["simdi"] else (.7, .68, .62)), a); cr.fill(); cr.select_font_face("Cinzel", 0, 1 if s else 0); cr.set_font_size((23 if s else 19) * k); cr.move_to(x - cr.text_extents(e)[4] / 2, y + 40 * k); cr.set_source_rgba(*(bk.ALTIN if s else bk.KREM), (1 if s else .75) * a); cr.show_text(e)


def an_ciz(cr, o, t, W, Hh):
    """Savaşın dönüm noktası: alt ortada başlık ve en çok iki satır açıklama."""
    a = yum((t - o["ac"]) / .6) * yum((o["kapa"] - t) / .5); k = Hh / 1080
    if a <= .01: return
    cr.select_font_face("EB Garamond", 0, 0); cr.set_font_size(31 * k); gw = max([cr.text_extents(s)[4] for s in o["satir"]] + [420 * k]) + 90 * k; gh = (78 + 42 * len(o["satir"])) * k; x, y = W / 2 - gw / 2, Hh - gh - 58 * k; cr.save(); u = yum((t - o["ac"]) / .7); cr.rectangle(W / 2 - gw / 2 * u - 3, y - 4, gw * u + 6, gh + 8); cr.clip()
    lg = cairo.LinearGradient(x, 0, x + gw, 0); [lg.add_color_stop_rgba(p, .03, .028, .025, q * a) for p, q in ((0, 0), (.12, .8), (.88, .8), (1, 0))]; cr.rectangle(x, y, gw, gh); cr.set_source(lg); cr.fill(); lg = cairo.LinearGradient(x, 0, x + gw, 0); [lg.add_color_stop_rgba(p, *bk.ALTIN, q * a) for p, q in ((0, 0), (.2, 1), (.8, 1), (1, 0))]
    for yy in (y, y + gh): cr.move_to(x, yy); cr.line_to(x + gw, yy); cr.set_source(lg); cr.set_line_width(3 * k); cr.stroke()
    cr.select_font_face("Cinzel", 0, 1); cr.set_font_size(33 * k); cr.move_to(W / 2 - cr.text_extents(o["baslik"])[4] / 2, y + 48 * k); cr.set_source_rgba(*bk.ALTIN, a); cr.show_text(o["baslik"]); cr.select_font_face("EB Garamond", 0, 0); cr.set_font_size(31 * k)
    for i, s in enumerate(o["satir"]): q = a * yum((t - o["ac"] - .5 - .35 * i) / .5); cr.move_to(W / 2 - cr.text_extents(s)[4] / 2, y + (90 + 42 * i) * k); cr.set_source_rgba(*bk.KREM, q); cr.show_text(s)
    cr.restore()


def main(tan, gir, cik):
    bk.yazitipi(); D = json.load(open(tan)); D = D.get(os.path.basename(gir).split(".")[0].split("_")[0], D) if "oklar" not in D and "kutular" not in D else D; Hm, w, h = kamera_izle(gir)
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,avg_frame_rate", "-of", "csv=p=0", gir], capture_output=True, text=True).stdout.strip().split(","); W, Hh = int(q[0]), int(q[1]); a, b = q[2].split("/"); fps = int(a) / int(b); sure = len(Hm) / fps
    for o in D.get("oklar", []) + D.get("alanlar", []) + D.get("kutular", []) + D.get("etiketler", []) + D.get("anlar", []): o["kapa"] = min(o["kapa"], sure - .05)
    for k in D.get("kutular", []):
        if k.get("takip"): k["_iz"] = birlik_izle(gir, k)
    st = {"n": 0}; bk.izdusum = lambda P, k, t, W_, H_: tuple(k["_iz"][min(st["n"], len(k["_iz"]) - 1)] * [W_, H_]) if k.get("takip") else tuple(yere(Hm[min(st["n"], len(Hm) - 1)], k["yer"], w, h)[0] * [W_, H_])     # kutunun çizgisi araziye bağlı
    g = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", gir, "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE); c = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{Hh}", "-r", q[2], "-i", "-", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", cik], stdin=subprocess.PIPE)
    while True:
        ham = g.stdout.read(W * Hh * 4)
        if len(ham) < W * Hh * 4: break
        buf = bytearray(ham); su = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, Hh, memoryview(buf), W * 4); cr = cairo.Context(su); n = st["n"]; t = n / fps; H = Hm[min(n, len(Hm) - 1)]
        for o in D.get("alanlar", []): alan_ciz(cr, o, H, w, h, t, W, Hh)
        for o in D.get("oklar", []): ok_ciz(cr, o, H, w, h, t, W, Hh)
        for o in D.get('etiketler', []): etiket_ciz(cr, o, H, w, h, t, W, Hh)
        bk.ciz(cr, D, t, W, Hh)
        if D.get('serit'): serit_ciz(cr, D['serit'], t, W, Hh, sure)
        for o in D.get('anlar', []): an_ciz(cr, o, t, W, Hh)
        if D.get("ust"): ust_ciz(cr, D["ust"], t, W, Hh, sure)
        su.flush(); c.stdin.write(bytes(buf)); st["n"] += 1
    c.stdin.close(); c.wait(); print("KATMAN_TAMAM", st["n"], "kare")


if __name__ == "__main__": main(*sys.argv[1:4])
