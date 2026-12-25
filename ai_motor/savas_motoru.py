"""SAVAŞ MOTORU: tek koordinat planı → (1) hareketli harita (2) drone karesi için yerleşim taslağı (yapay zekâ üstünü boyar).
python savas_motoru.py harita PLAN.json CIKTI.mp4 | taslak PLAN.json ZEMIN.jpg FAZ CIKTI.jpg | denetle PLAN.json"""
import json, math, os, subprocess, sys
import cairocffi as cairo, cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ALTIN = (.93, .74, .30); KREM = (.96, .92, .83); R = {"osmanli": (.78, .12, .09), "timur": (.17, .40, .76)}
yum = lambda x: (lambda q: q * q * (3 - 2 * q))(min(1, max(0, x)))


def durum(b, t):
    """Birliğin t anındaki (x, y, en, derinlik); anahtarlar arasında yumuşak geçiş."""
    Y = b["yol"]
    if t <= Y[0][0]: return np.array(Y[0][1:], float)
    for a, c in zip(Y, Y[1:]):
        if t <= c[0]: u = yum((t - a[0]) / (c[0] - a[0])); return np.array(a[1:]) * (1 - u) + np.array(c[1:]) * u
    return np.array(Y[-1][1:], float)


def renk(b, t):
    if "degis" not in b: return R[b["taraf"]]
    u = yum((t - b["degis"]) / .25); return tuple(np.array(R["osmanli"]) * (1 - u) + np.array(R["timur"]) * u)


dere = lambda y: 22 * math.sin(y / 75) + 11 * math.sin(y / 31 + 1)


def denetle(P):
    """Süreklilik testi: hiçbir anda karşı taraflar iç içe girmesin, birlikler ışınlanmasın."""
    H = []
    for t in np.arange(0, 9.01, .1):
        for i, a in enumerate(P["birlikler"]):
            for b in P["birlikler"][i + 1:]:
                if "kazik" in (a["tip"], b["tip"]): continue
                p, q = durum(a, t), durum(b, t); dx = abs(p[0] - q[0]) - (p[2] + q[2]) / 2; dy = abs(p[1] - q[1]) - (p[3] + q[3]) / 2
                if dx < -2 and dy < -2: H.append((a["id"], b["id"], round(float(t), 1), round(float(min(-dx, -dy)))))
    O = {}
    for a, b, t, d in H: o = O.setdefault((a, b), [t, t, 0]); o[1] = t; o[2] = max(o[2], d)
    return O


# ---------- harita ----------
W, HH, FPS = 1920, 1080, 24; OL = 1.26; ekran = lambda x, y: (W * .5 + 95 + x * OL, 1010 - (y - 150) * OL * .82)


def zemin(P):
    g = np.random.default_rng(7); h, w = 270, 480; A = sum(cv2.resize(g.random((max(2, h // s), max(2, w // s))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) * s for s in (4, 9, 20, 45, 90)) / 168
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); tx, ty = [v / 4 for v in ekran(*P["tepe"][:2])]; r = P["tepe"][2] * OL / 4
    Y = A * .9 + 0.75 * np.exp(-(((xx - tx) / r) ** 2 + ((yy - ty) / (r * .8)) ** 2) * 2.2) + 1.6 * np.clip((30 - yy) / 30, 0, 1) * A + .7 * np.clip((yy - 235) / 35, 0, 1) * np.clip((200 - xx) / 200, 0, 1) * A * 2
    Y = cv2.GaussianBlur(cv2.resize(Y, (W, HH), interpolation=cv2.INTER_CUBIC), (0, 0), 5); gx, gy = cv2.Sobel(Y, 5, 1, 0), cv2.Sobel(Y, 5, 0, 1); isik = np.clip(1 + (gx + gy) * 5.5, .45, 1.55)
    d = cv2.resize(g.random((HH // 2, W // 2)).astype(np.float32), (W, HH)); taban = np.array([.36, .37, .22]) * (1 - Y[..., None] * .25) + np.array([.50, .42, .25]) * (Y[..., None] * .42)
    I = taban * isik[..., None] * (.93 + .14 * d[..., None]); yy, xx = np.mgrid[0:HH, 0:W]; v = 1 - .55 * np.clip(np.hypot((xx - W / 2) / W, (yy - HH / 2) / HH) * 1.35 - .25, 0, 1); I = np.clip(I * v[..., None], 0, 1)
    im = np.zeros((HH, W, 4), np.uint8); im[..., :3] = (I[..., ::-1] * 255).astype(np.uint8); im[..., 3] = 255; s = cairo.ImageSurface.create_for_data(bytearray(im.tobytes()), cairo.FORMAT_ARGB32, W, HH); c = cairo.Context(s)
    for g_, r_ in ((20, (.20, .22, .13, .7)), (11, (.33, .52, .58, 1)), (4, (.58, .76, .80, .7))):
        for i, y in enumerate(range(60, 1130, 8)): (c.move_to if i == 0 else c.line_to)(*ekran(dere(y), y))
        c.set_source_rgba(*r_); c.set_line_width(g_); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    return s


def yazi(c, s, x, y, b, r=KREM, a=1, f="EB Garamond", k=0, o=0):
    c.select_font_face(f, 0, k); c.set_font_size(b); e = c.text_extents(s)[4]; c.move_to(x - e * o, y); c.text_path(s); c.set_source_rgba(0, 0, 0, .75 * a); c.set_line_width(4); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve(); c.set_source_rgba(*r, a); c.fill(); return e


def birlik_ciz(c, b, t, sn, a=1):
    x, y, en, d = durum(b, t); X, Y = ekran(x, y); w, h = en * OL, d * OL * .82; r = renk(b, t)
    if b["tip"] == "kazik":
        a *= yum((7.4 - t) / .4); c.set_source_rgba(.85, .72, .5, a); c.set_line_width(3)
        for i in range(24): v = Y - h / 2 + h * i / 23; c.move_to(X - 5, v + 3); c.line_to(X + 7, v - 2); c.stroke()
        return
    p = durum(b, t - .02); hiz = min(1, math.hypot(*(durum(b, t)[:2] - p[:2])) / 3); dag = b["id"] == "sol" and max(0, min(1, (t - 6.4) / .6)) or 0
    n = {"fil": (1, 16)}.get(b["tip"], (max(2, round(w / 13)), max(3, round(h / 11)))); g = np.random.default_rng(sum(map(ord, b["id"]))); J = g.random((n[0] * n[1], 3)); boy = {"yaya": 3.1, "atli": 3.9, "agir": 4.4, "fil": 7.5}[b["tip"]]
    c.set_source_rgba(0, 0, 0, .22 * a * (1 - dag)); c.rectangle(X - w / 2 - 3, Y - h / 2 + 2, w + 10, h + 8); c.fill()
    for k, (i, j) in enumerate((i, j) for i in range(n[0]) for j in range(n[1])):
        q = 1.2 + 34 * dag; px = X - w / 2 + w * (i + .5) / n[0] + (J[k, 0] - .5) * 2 * q; py = Y - h / 2 + h * (j + .5) / n[1] + (J[k, 1] - .5) * 2 * q - hiz * abs(math.sin(sn * 9 + J[k, 2] * 6)) * 1.6
        if b["tip"] == "yaya": c.rectangle(px - boy, py - boy * .8, boy * 2, boy * 1.6)
        else: c.save(); c.translate(px, py); c.scale(1.35, .85); c.arc(0, 0, boy, 0, 7); c.restore()
        m = .78 + .4 * J[k, 2]; c.set_source_rgba(*[min(1, v * m) for v in r], a); c.fill_preserve(); c.set_source_rgba(.04, .03, .03, .65 * a); c.set_line_width(1); c.stroke()
    if b["ad"] and dag < .6: yazi(c, b["ad"], X, Y - h / 2 - 10, 19, KREM, a * (1 - dag), "Cinzel", 1, .5)


def ok(c, b, t0, u, t):
    N = [durum(b, t0 + (i / 30)) for i in range(31)]; Q = [ekran(*p[:2]) for p in N]; n = max(2, int(31 * yum(u))); Q = Q[:n]
    if math.hypot(Q[-1][0] - Q[0][0], Q[-1][1] - Q[0][1]) < 30: return
    a = math.atan2(Q[-1][1] - Q[-3 if n > 2 else 0][1], Q[-1][0] - Q[-3 if n > 2 else 0][0]); r = renk(b, t)
    for g, k in ((22, (0, 0, 0, .4)), (15, (*ALTIN, .95)), (9, (*r, 1))):
        c.move_to(*Q[0]); [c.line_to(*q) for q in Q[1:]]; c.set_line_width(g); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_source_rgba(*k); c.stroke(); B = 17 + g; x, y = Q[-1][0] + math.cos(a) * 14, Q[-1][1] + math.sin(a) * 14
        c.move_to(x + B * .9 * math.cos(a), y + B * .9 * math.sin(a)); c.line_to(x + B * math.cos(a + 2.35), y + B * math.sin(a + 2.35)); c.line_to(x + B * math.cos(a - 2.35), y + B * math.sin(a - 2.35)); c.close_path(); c.fill()


def karar(c, F, u, a):
    x, y, w, h = (W - 492 if F.get('sag') else 60), 330, 432, 338; r = R[F["taraf"]]; c.save(); c.rectangle(x - 6, y + h / 2 * (1 - yum(u)) - 6, w + 12, h * yum(u) + 12); c.clip(); c.rectangle(x, y, w, h); c.set_source_rgba(.045, .04, .035, .88 * a); c.fill_preserve(); c.set_source_rgba(*ALTIN, a); c.set_line_width(4); c.stroke(); c.rectangle(x + 2, y + 2, 12, h - 4); c.set_source_rgba(*r, a); c.fill()
    for i, (e, d) in enumerate(zip(F.get("basliklar", ("KOMUTAN", "BİRLİK", "HEDEF", "AMAÇ")), F["kutu"])):
        yy = y + 42 + i * 80; q = a * yum((u - .5 - i * .45) / .4); c.select_font_face("Cinzel", 0, 1); c.set_font_size(17); c.set_source_rgba(*ALTIN, q); c.move_to(x + 34, yy); c.show_text(e); c.select_font_face("EB Garamond", 0, 0); f = 31
        c.set_font_size(f)
        while c.text_extents(d)[4] > w - 56: f -= 1; c.set_font_size(f)
        c.set_source_rgba(*KREM, q); c.move_to(x + 34, yy + 34); c.show_text(d)
    c.restore()


def harita(P, cikti, anlar=None):
    import bilgi_kutusu as bk; bk.yazitipi(); Z = zemin(P); F = P["fazlar"]; f = None
    if anlar is None: f = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{HH}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p", cikti], stdin=subprocess.PIPE)
    bas = np.cumsum([0] + [x["sn"] for x in F]); say = range(int(bas[-1] * FPS)) if anlar is None else [int(a * FPS) for a in anlar]
    for k in say:
        sn = k / FPS; i = int(np.searchsorted(bas, sn, "right") - 1); G = F[i]; s = sn - bas[i]; o = F[i - 1]["t"] if i else 0; t = o + (G["t"] - o) * min(1, max(0, (s - 1.0) / (G["sn"] - 2.2)))
        S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, HH); c = cairo.Context(S); u = sn / bas[-1]; c.save(); z = 1.0 + .05 * yum(u); c.translate(W / 2, HH / 2); c.scale(z, z); c.translate(-W / 2, -HH / 2); c.set_source_surface(Z); c.paint(); a = yum(s / .5) * yum((G["sn"] - s) / .5); px, py, r = P["tepe"]; yazi(c, "ÇATALTEPE", *ekran(px, py + 103), 20, (.93, .87, .7), .95, "Cinzel", 0, .5)
        if G.get("bosluk"): x, y = ekran(*G["bosluk"]); q = a * (.5 + .25 * math.sin(sn * 5)); c.save(); c.translate(x, y); c.scale(1, .8); c.arc(0, 0, 105, 0, 7); c.restore(); c.set_source_rgba(1, .75, .2, .22 * q); c.fill_preserve(); c.set_source_rgba(1, .82, .35, q); c.set_line_width(4); c.set_dash([14, 9]); c.stroke(); c.set_dash([])
        for b in P["birlikler"]: birlik_ciz(c, b, t, sn, 1 if not (G.get("gorus") and b["id"] == "ihtiyat_t") else .45)
        if G.get("gorus"):                                                      # komutanın görüş alanı: temsili
            x, y = ekran(*durum(P["birlikler"][0], t)[:2]); c.push_group(); c.set_source_rgba(.01, .02, .04, .62 * a); c.paint(); c.set_operator(cairo.OPERATOR_DEST_OUT); m = cairo.RadialGradient(x, y, 60, x, y, 720 * yum(s / 1.6) + 70); m.add_color_stop_rgba(0, 0, 0, 0, 1); m.add_color_stop_rgba(.72, 0, 0, 0, 1); m.add_color_stop_rgba(1, 0, 0, 0, 0); c.set_source(m); c.move_to(x - 30, y); c.arc(x - 30, y, 900, -1.62, 1.62); c.close_path(); c.fill(); c.arc(x, y, 150, 0, 7); c.fill(); c.pop_group_to_source(); c.paint()
            c.arc(x, y, 9, 0, 7); c.set_source_rgba(*ALTIN, a); c.fill()
        for q in G.get("ok", []): ok(c, next(b for b in P["birlikler"] if b["id"] == q), o, (s - .6) / 1.6, t) if .6 < s < G["sn"] - .5 else None
        c.restore(); g = cairo.LinearGradient(0, 0, 0, 170); g.add_color_stop_rgba(0, 0, 0, 0, .8); g.add_color_stop_rgba(1, 0, 0, 0, 0); c.set_source(g); c.rectangle(0, 0, W, 170); c.fill(); yazi(c, G["ust"], W / 2, 78, 44, KREM, a, "Cinzel", 1, .5)
        c.set_source_rgba(*ALTIN, a); c.rectangle(W / 2 - 170 * yum(s / .8), 98, 340 * yum(s / .8), 4); c.fill(); karar(c, G, max(0, s - .5), a); yazi(c, "Temsili harita · ölçekli değildir", W - 40, HH - 28, 21, (.8, .77, .7), .8, o=1)
        if anlar is not None: S.write_to_png(f"{cikti}_{sn:04.1f}.png")
        else: f.stdin.write(bytes(S.get_data()))
    if f: f.stdin.close(); f.wait()


# ---------- drone karesi taslağı ----------
def kamera(kam, x, y, en=0, d=0):
    """Drone'u bir kanada götürür: kam = [bakılan x, bakılan y, ölçek]; bakılan yer kameradan 300 m öteye gelir."""
    m, n, o = kam; return (x - m) * o, (y - n) * o + 300, en * o, d * o


def taslak(P, zem, faz, cikti, ufuk=.215, odak=.72, yuk=100., tohum=3, kam=None, boy=1.):
    """Birlikleri koordinatlardan, drone kamerasıyla gerçek arazi fotoğrafının üstüne kabaca dizer (uzaktan yakına). Üstünü görüntü modeli boyar."""
    I = cv2.imread(zem); h, w = I.shape[:2]; f = odak * w; t = float(faz) if str(faz).replace(".", "").isdigit() else next(x["t"] for x in P["fazlar"] if x["id"] == faz); g = np.random.default_rng(tohum); L = []; TOZ = [tuple(q) for q in P.get('toz', [])]
    tepe_ = P["tepe"][:2]
    for b in P["birlikler"]:
        x, y, en, d = durum(b, t); tip = b["tip"]; r = renk(b, t)
        if kam: x, y, en, d = kamera(kam, x, y, en, d)
        ar = {"yaya": 3.4, "atli": 5, "agir": 5, "fil": 13, "kazik": 4}[tip] * boy; en, d = (en * 1.25, d * 1.12) if tip in ("yaya", "atli", "agir") else (en, d); yon = 1 if b["taraf"] == "osmanli" and renk(b, t) == R["osmanli"] else -1
        if tip == "kazik" and t > 7: continue
        q = durum(b, max(0, t - .15)); q = kamera(kam, *q) if kam else q; hiz = math.hypot(q[0] - x, q[1] - y)
        if hiz > 4 and tip != "kazik": TOZ.append((x - (x - q[0]) * 1.2, y, en, min(1, hiz / 25)))
        n0, n1 = max(1, int(en / ar)), max(1, int(d / ar)); dag = b.get("dag", 1 if b["id"] == "sol" and t >= 7 else 0)
        for i in range(n0):
            for j in range(n1): L.append((y - d / 2 + d * (j + .5) / n1 + g.normal(0, 1.3 + 22 * dag), x - en / 2 + en * (i + .5) / n0 - yon * (0 if b.get('duz') else 22) * (2 * (j + .5) / n1 - 1) ** 2 * (tip != "fil") + g.normal(0, 1.3 + 22 * dag), tip, r))
    S = 4; B = lambda v: int(round(v * 2 ** S))
    foto = lambda x, y: (lambda Y: (x * Y / y * .78, Y))(y if y < 500 else 500 + (y - 500) * 2.6)      # uzak araziyi fotoğraftaki derinliğe açar
    tx, ty = foto(*P["tepe"][:2]); L = [(*foto(x, max(y, 1))[::-1], tip, r) for y, x, tip, r in L]
    for y, x, tip, r in sorted(L, reverse=True, key=lambda q: q[0]):
        if y < 120: continue
        p = f / y; yer = 78 * math.exp(-((x - tx) / 150) ** 2 - ((y - ty) / 260) ** 2) if t > 7.4 and not kam else 0; u = w / 2 + x * p; v = ufuk * h + (yuk - yer) * p; p = max(p, 1.25)
        if not -30 < u < w + 30 or v > h + 40: continue
        bw, bh = {"yaya": (.9, 1.8), "atli": (2.3, 2.5), "agir": (2.4, 2.6), "fil": (5.2, 4.6), "kazik": (.35, 1.4)}[tip]; bw, bh = max(1., bw * p * boy), max(1.4, bh * p * boy); k = (np.array(r[::-1]) * 125 + 12) * g.uniform(.7, 1.25)
        if tip == "fil": k = np.array([72, 74, 78]) * g.uniform(.85, 1.1)
        if tip == "agir": k = np.array([150, 146, 140]) * g.uniform(.6, 1.2)
        if tip == "kazik": k = np.array([60, 95, 130])
        cv2.ellipse(I, (B(u + bw * .7), B(v)), (B(bw * .9), B(bh * .16)), 0, 0, 360, (28, 40, 38), -1, cv2.LINE_AA, S)
        if tip in ("atli", "agir"): cv2.ellipse(I, (B(u), B(v - bh * .28)), (B(bw * .5), B(bh * .24)), 0, 0, 360, tuple(map(float, np.array([26, 34, 46]) * g.uniform(.6, 1.7))), -1, cv2.LINE_AA, S); cv2.ellipse(I, (B(u), B(v - bh * .7)), (B(bw * .27), B(bh * .33)), 0, 0, 360, tuple(map(float, k)), -1, cv2.LINE_AA, S)
        else: cv2.ellipse(I, (B(u), B(v - bh * .5)), (B(bw * .5), B(bh * .5)), 0, 0, 360, tuple(map(float, k)), -1, cv2.LINE_AA, S)
        if tip == "fil":                                                       # baş, hortum ve dişler: gittiği yöne (sola) bakar
            cv2.ellipse(I, (B(u - bw * .55), B(v - bh * .62)), (B(bw * .2), B(bh * .26)), 0, 0, 360, tuple(map(float, k * .95)), -1, cv2.LINE_AA, S); cv2.line(I, (int(u - bw * .7), int(v - bh * .55)), (int(u - bw * .8), int(v - bh * .05)), tuple(map(float, k * .9)), max(1, int(bw * .09)), cv2.LINE_AA); cv2.line(I, (int(u - bw * .66), int(v - bh * .42)), (int(u - bw * .92), int(v - bh * .36)), (205, 225, 235), max(1, int(bw * .035)), cv2.LINE_AA)
        if tip == "fil": cv2.rectangle(I, (int(u - bw * .2), int(v - bh * 1.35)), (int(u + bw * .2), int(v - bh * .85)), (40, 60, 95), -1)
    D = np.zeros((h, w), np.float32)                                             # hareket eden birliğin ardında toz
    for x, y, en, a in TOZ:
        X, Y = foto(x, y); p = f / Y
        for _ in range(26): cv2.circle(D, (int(w / 2 + (X + g.normal(0, en * .5)) * p), int(ufuk * h + (yuk - abs(g.normal(0, 7))) * p)), max(2, int(g.uniform(4, 13) * p)), float(a * g.uniform(.25, .6)), -1)
    D = cv2.GaussianBlur(D, (0, 0), 17)[..., None].clip(0, .6); I = (I * (1 - D) + np.array([150, 185, 205]) * D).astype(np.uint8)
    cv2.imwrite(cikti, I, [1, 95])


def ekrana(P, x, y, ufuk=.215, odak=.72, yuk=100., en_boy=16 / 9, kam=None):
    """Plan koordinatı → drone karesindeki yer (0-1). taslak() ile aynı kamera."""
    if kam: x, y = kamera(kam, x, y)[:2]
    Y = y if y < 500 else 500 + (y - 500) * 2.6; return [.5 + x * Y / y * .78 / Y * odak, ufuk + yuk * odak / Y * en_boy]


def katman(P, faz, cikti, birlikler, oklar="", evre=0, ust="", an=None, kam=None):
    from functools import partial; ekrana = partial(globals()["ekrana"], kam=json.loads(kam) if isinstance(kam, str) and kam else kam or None)
    """Bilgi katmanı tanımı plandan çıkar: etiket ve oklar birliğin gerçekten çizildiği yere düşer."""
    t = float(faz); B = {b["id"]: b for b in P["birlikler"]}; D = {"serit": {"evreler": ["Hazırlık", "İlk Temas", "Ana Çarpışma", "Kırılma", "Kuşatma", "Sonuç"], "simdi": int(evre)}, "etiketler": [], "alanlar": [], "oklar": [], "kutular": []}
    for i, k in enumerate(x for x in birlikler.split(",") if x):
        b = B[k]; x, y, en, d = durum(b, t); tr = "osmanli" if renk(b, t)[0] > renk(b, t)[2] else "timur"; en *= 1.25
        D["etiketler"].append({"ad": b["ad"], "alt": b.get("komutan", ""), "taraf": tr, "yer": ekrana(P, x, y), "ac": .5 + .3 * i, "kapa": 99, "yuk": .045 + .035 * (i % 2)})
        D["alanlar"].append({"kose": [ekrana(P, x + sx * en / 2, y + sy * d / 2) for sx, sy in ((-1, -1), (-1, 1), (1, 1), (1, -1))], "taraf": tr, "ac": .4 + .3 * i, "kapa": 99, "dolgu": .06, "yumusak": True})
    E = sorted(D["etiketler"], key=lambda e: e["yer"][0]); en_ = lambda e: max(len(e["ad"]) * 15.5, len(e["alt"]) * 11.5) / 1920 + .03; koy = []
    for e in E:                                                                 # etiketler birbirini örtmesin: çakışan yukarı çıkar
        for yuk in np.arange(.045, .40, .012):
            y1 = e["yer"][1] - yuk; k = (e["yer"][0] - en_(e) / 2, y1 - .078, e["yer"][0] + en_(e) / 2, y1)
            if all(k[2] < o[0] or o[2] < k[0] or k[3] < o[1] or o[3] < k[1] for o in koy) and not any(o is not e and k[0] < o["yer"][0] < k[2] and k[1] < o["yer"][1] < k[3] + .02 for o in E): break
        e["yuk"] = float(yuk); koy.append(k)
    for k in (x for x in oklar.split(",") if x):
        b = B[k]; p, q = durum(b, t - .85), durum(b, t + .15); yon = np.sign(q[0] - p[0]) or 1; X = q[0] + yon * q[2] * .75; D["oklar"].append({"yol": [ekrana(P, p[0] + (X - p[0]) * f, p[1] + (q[1] - p[1]) * f) for f in (0, .5, 1)], "taraf": "osmanli" if renk(b, t)[0] > renk(b, t)[2] else "timur", "ac": 1.4, "kapa": 99, "en": .014, "saydam": .72})
    if an: D["anlar"] = [{"baslik": an.split("|")[0], "satir": an.split("|")[1:], "ac": 1.8, "kapa": 99}]
    json.dump(D, open(cikti, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    P = json.load(open(sys.argv[2]))
    if sys.argv[1] == "harita": harita(P, sys.argv[3], [float(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else None)
    elif sys.argv[1] == "katman": katman(P, *sys.argv[3:])
    elif sys.argv[1] == "taslak": taslak(P, *sys.argv[3:6])
    for k, v in denetle(P).items(): print("İÇ İÇE", *k, "t", v[0], "-", v[1], "en çok", v[2], "m")
