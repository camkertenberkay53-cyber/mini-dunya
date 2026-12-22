"""SİNEMATİK TAKTİK HARİTA (belgesel kalitesi): gerçekçi kuşbakışı arazi üzerine ordu hareketleri.
Zemin: yönetmenin ürettirdiği yapay zekâ arazi karesi (Z-Image, fotoğraf gerçekliğinde kuşbakışı vadi; tepeler, dere,
köyler). Yoksa harita verisindeki tepe/dere bilgisinden kodla gölgeli kabartma (hillshade) arazi çizilir.
Üst katman (cairo, 1920x1080, 30 fps):
  - Birlikler: taraf renginde metal çerçeveli plaka + sancak direği, tür simgesi (piyade/süvari/top/karargâh),
    Cinzel etiket; önceki safhadaki yerinden yumuşak geçişle kayar; 'dagildi' birlik solar, üstü çizilir.
  - Oklar: kanal veri kuralıyla (doğrulanmamış taktik yay uydurulmaz) ışıltılı, uçtan uca çizilerek ilerleyen eğri oklar;
    geri çekilme/kaçış kesikli.
  - Kamera: safhanın odak noktasına yavaş yaklaşma + hafif kayma; sürüklenen bulut gölgeleri; kenar karartma, film greni.
  - Başlık plakası (safha adı + alt başlık), lejant, ölçek çubuğu, 'temsilî konumlar' notu.
Kullanım: harita_sinema.render(veri, ["E1","E2"], sure_sn, cikti_mp4, zemin_jpg=None)"""
import math, os, subprocess, sys

import cairo
import numpy as np

W, H, FPS = 1920, 1080, 30
ALTIN = (0.86, 0.71, 0.42); KREM = (0.96, 0.92, 0.84)
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)


def yumusak(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def kabartma(veri, w=2400, h=1600):
    """Harita verisinden gerçekçiye yakın gölgeli kabartma arazi (yapay zekâ zemini yoksa)."""
    ax, ay = veri.get("alan_km", [10, 10])
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    kx, ky = xx / w * ax, (1 - yy / h) * ay
    z = np.zeros((h, w), np.float32)
    rng = np.random.default_rng(7)
    for t in (veri.get("arazi") or {}).get("tepeler", []):
        (cx, cy), r, hgt = t["merkez"], t.get("yaricap_km", 1.5), t.get("yukseklik", 1.0)
        z += hgt * np.exp(-(((kx - cx) ** 2 + (ky - cy) ** 2) / (2 * (r * 0.6) ** 2)))
    for o in range(5):                                   # doğal pürüz (fBm)
        f = 2 ** o; n = rng.standard_normal((int(8 * f) + 2, int(12 * f) + 2)).astype(np.float32)
        from PIL import Image
        z += np.asarray(Image.fromarray(n).resize((w, h), Image.BICUBIC)) * (0.05 / f)
    gx, gy = np.gradient(z * 900 / w * ax)
    nrm = np.sqrt(1 + gx ** 2 + gy ** 2)
    isik = np.clip(0.62 + (-gx * 0.75 + gy * 0.65) / nrm * 0.75, 0.25, 1.35)          # kuzeybatı ışığı
    zn = (z - z.min()) / (np.ptp(z) + 1e-6)
    ova = np.array([0.50, 0.56, 0.34]); yamac = np.array([0.62, 0.55, 0.38]); doruk = np.array([0.70, 0.66, 0.60])
    renk = np.where(zn[..., None] < 0.45, ova + (yamac - ova) * (zn[..., None] / 0.45),
                    yamac + (doruk - yamac) * ((zn[..., None] - 0.45) / 0.55))
    from PIL import Image, ImageDraw, ImageFilter
    orman = np.asarray(Image.fromarray(rng.random((90, 135)).astype(np.float32)).resize((w, h), Image.BICUBIC))
    orm = ((orman > 0.62) & (zn > 0.25) & (zn < 0.7)).astype(np.float32)
    orm = np.asarray(Image.fromarray((orm * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32) / 255
    doku = rng.random((h, w)).astype(np.float32)
    renk = renk * (1 - orm[..., None] * 0.55) + np.array([0.16, 0.27, 0.14]) * orm[..., None] * 0.55 * (0.7 + 0.6 * doku[..., None])
    img = np.clip(renk * isik[..., None] * (0.93 + 0.1 * doku[..., None]), 0, 1)
    pil = Image.fromarray((img * 255).astype(np.uint8)); dr = ImageDraw.Draw(pil)
    for d in (veri.get("arazi") or {}).get("dereler", []):
        pts = [(p[0] / ax * w, (1 - p[1] / ay) * h) for p in d["noktalar"]]
        dr.line(pts, fill=(96, 120, 92), width=int(d.get("genislik", 5) * 7), joint="curve")      # yeşil kıyı
        dr.line(pts, fill=(58, 98, 122), width=int(d.get("genislik", 5) * 3.4), joint="curve")    # su
    img = np.asarray(pil).astype(np.float32) / 255
    return (img * 255).astype(np.uint8)


def zemin_yukle(yol, veri):
    from PIL import Image
    if yol and os.path.exists(yol):
        im = Image.open(yol).convert("RGB")
    else:
        im = Image.fromarray(kabartma(veri))
    im = im.resize((2400, round(2400 * im.height / im.width)), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    a = a * 0.78 + np.mean(a, axis=2, keepdims=True) * 0.22       # biraz soluk: simgeler öne çıksın
    a = np.clip(a * 0.95, 0, 255).astype(np.uint8)
    rgba = np.dstack([a[..., 2], a[..., 1], a[..., 0], np.full(a.shape[:2], 255, np.uint8)]).copy()
    return cairo.ImageSurface.create_for_data(memoryview(rgba), cairo.FORMAT_ARGB32, a.shape[1], a.shape[0], a.shape[1] * 4), rgba


def font(cr, ad, boy, kalin=False):
    cr.select_font_face(ad, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if kalin else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(boy)


def yazi(cr, s, x, y, boy, ad="EB Garamond", renk=KREM, alfa=1.0, kalin=False, ortala=True, kontur=4):
    font(cr, ad, boy, kalin); e = cr.text_extents(s)
    x0 = x - e.x_advance / 2 if ortala else x
    cr.move_to(x0, y); cr.text_path(s)
    cr.set_line_width(kontur); cr.set_source_rgba(0.02, 0.02, 0.02, 0.85 * alfa); cr.stroke_preserve()
    cr.set_source_rgba(*renk, alfa); cr.fill()
    return e


def birlik(cr, x, y, renk, tur, ad, alfa, olcek=1.0, dagildi=False, yon=0):
    s = 34 * olcek; w_, h_ = 2.0 * s, 1.3 * s
    cr.save(); cr.translate(x, y)
    cr.set_source_rgba(0, 0, 0, 0.45 * alfa); cr.rectangle(-w_ / 2 + 5, -h_ / 2 + 7, w_, h_); cr.fill()      # gölge
    g = cairo.LinearGradient(0, -h_ / 2, 0, h_ / 2)
    g.add_color_stop_rgba(0, *(min(1, c * 1.35) for c in renk), alfa); g.add_color_stop_rgba(1, *(c * 0.7 for c in renk), alfa)
    cr.set_source(g); cr.rectangle(-w_ / 2, -h_ / 2, w_, h_); cr.fill_preserve()
    cr.set_line_width(3.2); cr.set_source_rgba(*ALTIN, alfa); cr.stroke()
    cr.set_line_width(2.6); cr.set_source_rgba(*KREM, alfa)
    if tur == "piyade":
        cr.move_to(-w_ / 2, -h_ / 2); cr.line_to(w_ / 2, h_ / 2); cr.move_to(w_ / 2, -h_ / 2); cr.line_to(-w_ / 2, h_ / 2); cr.stroke()
    elif tur == "suvari":
        cr.move_to(-w_ / 2, h_ / 2); cr.line_to(w_ / 2, -h_ / 2); cr.stroke()
    elif tur == "top":
        cr.arc(0, 0, h_ * 0.26, 0, 2 * math.pi); cr.fill()
    elif tur == "karargah":
        cr.move_to(-w_ / 2, 0); cr.line_to(w_ / 2, 0); cr.stroke()
        cr.move_to(-w_ / 2, -h_ / 2); cr.line_to(-w_ / 2, -h_ / 2 - s * 1.2); cr.stroke()            # sancak direği
        cr.set_source_rgba(*renk, alfa); cr.move_to(-w_ / 2, -h_ / 2 - s * 1.2); cr.line_to(-w_ / 2 + s * 0.9, -h_ / 2 - s * 0.95)
        cr.line_to(-w_ / 2, -h_ / 2 - s * 0.7); cr.close_path(); cr.fill()
    # yön göstergesi: plakanın cephe tarafında küçük altın üçgen (birliğin baktığı yön)
    a = math.radians(yon); d = h_ * 0.5 + 10; ux, uy = math.sin(a), -math.cos(a)
    bx, by = ux * d, uy * d; px, py = -uy, ux
    cr.set_source_rgba(*ALTIN, alfa)
    cr.move_to(bx + ux * 12, by + uy * 12); cr.line_to(bx + px * 9, by + py * 9); cr.line_to(bx - px * 9, by - py * 9); cr.close_path(); cr.fill()
    if dagildi:
        cr.set_source_rgba(0.9, 0.15, 0.1, alfa); cr.set_line_width(5)
        cr.move_to(-w_ * 0.7, -h_ * 0.7); cr.line_to(w_ * 0.7, h_ * 0.7); cr.stroke()
    cr.restore()
    yazi(cr, ad, x, y + h_ / 2 + 30 * olcek, 24 * olcek, "Cinzel", KREM, alfa, kalin=True)


def egri(pts, n=60):
    if len(pts) < 3:
        return [(pts[0][0] + (pts[-1][0] - pts[0][0]) * t / n, pts[0][1] + (pts[-1][1] - pts[0][1]) * t / n) for t in range(n + 1)]
    p = [pts[0]] + pts + [pts[-1]]; out = []
    for i in range(1, len(p) - 2):
        for k in range(n // (len(pts) - 1)):
            t = k / (n // (len(pts) - 1))
            out.append(tuple(0.5 * (2 * p[i][d] + (-p[i - 1][d] + p[i + 1][d]) * t + (2 * p[i - 1][d] - 5 * p[i][d] + 4 * p[i + 1][d] - p[i + 2][d]) * t * t
                                    + (-p[i - 1][d] + 3 * p[i][d] - 3 * p[i + 1][d] + p[i + 2][d]) * t ** 3) for d in (0, 1)))
    return out + [pts[-1]]


def ok(cr, yol, renk, u, tur):
    if u <= 0 or len(yol) < 2:
        return
    m = max(2, int(len(yol) * u)); p = yol[:m]
    kesik = tur in ("geri_cekilme", "kacis")
    for gen, alf in ((26, 0.18), (16, 0.35)):                   # ışıltı
        cr.set_line_width(gen); cr.set_source_rgba(*renk, alf); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(*p[0]); [cr.line_to(*q) for q in p[1:]]; cr.stroke()
    cr.set_dash([22, 14] if kesik else []); cr.set_line_width(9)
    g = cairo.LinearGradient(*p[0], *p[-1]); g.add_color_stop_rgba(0, *renk, 0.5); g.add_color_stop_rgba(1, *(min(1, c * 1.4) for c in renk), 1)
    cr.set_source(g); cr.move_to(*p[0]); [cr.line_to(*q) for q in p[1:]]; cr.stroke(); cr.set_dash([])
    (x1, y1), (x2, y2) = p[-2], p[-1]; a = math.atan2(y2 - y1, x2 - x1); L = 34
    cr.move_to(x2 + math.cos(a) * 10, y2 + math.sin(a) * 10)
    cr.line_to(x2 - L * math.cos(a - 0.5), y2 - L * math.sin(a - 0.5)); cr.line_to(x2 - L * math.cos(a + 0.5), y2 - L * math.sin(a + 0.5))
    cr.close_path(); cr.set_source_rgba(*(min(1, c * 1.4) for c in renk), 1); cr.fill_preserve()
    cr.set_line_width(2.5); cr.set_source_rgba(*ALTIN, 1); cr.stroke()


def render(veri, evreler, sure_sn, cikti, zemin_jpg=None, baslik=None):
    from motor.uretim import harita as hk
    ax, ay = veri.get("alan_km", [10, 10])
    zs, _buf = zemin_yukle(zemin_jpg, veri); ZW, ZH = zs.get_width(), zs.get_height()
    sk = min(ZW / ax, ZH / ay) * 0.9; ox, oy = (ZW - ax * sk) / 2, (ZH - ay * sk) / 2
    km = lambda p: (ox + p[0] * sk, oy + (ay - p[1]) * sk)
    zoom0 = min(W / (ax * sk), H / (ay * sk)) * 1.02
    taraf = {k: tuple(v.get("renk", [0.6, 0.6, 0.6])) for k, v in veri.get("taraflar", {}).items()}
    E = {e["id"]: e for e in veri["evreler"]}
    sira = [e for e in evreler if e in E]
    n = int(round(sure_sn * FPS)); pay = [1.0] if len(sira) == 1 else [0.45] + [0.55 / (len(sira) - 1)] * (len(sira) - 1)
    sinir = [round(n * sum(pay[:i])) for i in range(len(sira) + 1)]
    tum_ids = [e["id"] for e in veri["evreler"]]
    yuz = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    bulut = np.random.default_rng(3).random((6, 3))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-vf", "noise=c0s=4:c0f=t+u,format=yuv420p", "-c:v", "libx264", "-crf", "16", "-preset", "medium", cikti],
                         stdin=subprocess.PIPE)
    for f in range(n):
        k = max(i for i in range(len(sira)) if sinir[i] <= f); eid = sira[k]; ev = E[eid]
        u = (f - sinir[k]) / max(1, sinir[k + 1] - sinir[k])
        oi = tum_ids.index(eid); onceki = E[tum_ids[oi - 1]] if oi > 0 else None
        t = f / FPS
        # kamera: odak noktasına yavaş yaklaşma
        odak = km(ev.get("odak_km") or [ax / 2, ay / 2]); merkez0 = km([ax / 2, ay / 2])
        g = yumusak(f / max(1, n - 1))
        cx = merkez0[0] + (odak[0] - merkez0[0]) * 0.35 * g; cy = merkez0[1] + (odak[1] - merkez0[1]) * 0.35 * g
        zoom = zoom0 * (1 + 0.16 * g)
        cr = cairo.Context(yuz)
        cr.save(); cr.translate(W / 2, H / 2); cr.scale(zoom, zoom); cr.translate(-cx, -cy)
        cr.set_source_surface(zs, 0, 0); cr.paint()
        for b_ in bulut:                                      # sürüklenen bulut gölgeleri
            bx = (b_[0] * ZW + t * 22) % (ZW * 1.2) - ZW * 0.1; by = b_[1] * ZH; r = 260 + 220 * b_[2]
            rg = cairo.RadialGradient(bx, by, 0, bx, by, r); rg.add_color_stop_rgba(0, 0, 0, 0.02, 0.22); rg.add_color_stop_rgba(1, 0, 0, 0, 0)
            cr.set_source(rg); cr.arc(bx, by, r, 0, 2 * math.pi); cr.fill()
        # oklar (doğrulama kuralı kanalın harita motorundan)
        for o in hk.cizilecek_oklar(veri, ev):
            ok(cr, egri([km(q) for q in o["yol"]]), taraf.get(o["taraf"], (0.8, 0.8, 0.8)), yumusak((u - 0.15) / 0.7), o.get("tur", "saldiri"))
        # birlikler
        eski = {b["id"]: b for b in (onceki or {}).get("birlikler", [])}
        for b in ev["birlikler"]:
            q = km(b["konum"])
            if b["id"] in eski:
                q0 = km(eski[b["id"]]["konum"]); v = yumusak(u / 0.6)
                q = (q0[0] + (q[0] - q0[0]) * v, q0[1] + (q[1] - q0[1]) * v)
            alfa = 0.35 if b.get("dagildi") else 1.0
            birlik(cr, q[0], q[1], taraf.get(b["taraf"], (0.6, 0.6, 0.6)), b.get("tur", "piyade"), b.get("ad", ""), alfa,
                   b.get("buyukluk", 1.0) * 0.95 / zoom, b.get("dagildi", False), b.get("yon_derece", 0))
        kutu = []   # yerleşim sabit zoom0 ile: kamera yaklaşırken yazı zıplamasın; birlik simgesi+adı kutuları: yer adları bunların üstüne binmesin
        for b in ev.get("birlikler", []):
            q = km(b["konum"]); o_ = b.get("buyukluk", 1.0) * 0.95 / zoom0
            font(cr, "Cinzel", 24 * o_, True); g_ = max(68 * o_, cr.text_extents(b.get("ad", "")).x_advance) / 2
            kutu.append((q[0] - g_, q[1] - 65 * o_, q[0] + g_, q[1] + 60 * o_))

        def bos_y(ad, x, y, boy):
            """Yer adı bir birliğe değiyorsa boş olan en yakın yere (aşağı/yukarı) kayar; yer yoksa None (yazılmaz)."""
            font(cr, "EB Garamond", boy); g_ = cr.text_extents(ad).x_advance / 2 + 8 / zoom0
            for k in (0, 1, -1, 2, -2, 3, -3, 4, -4):
                yy = y + k * boy * 1.1
                if not any(x - g_ < c and x + g_ > a and yy - boy < d_ and yy + boy * 0.3 > b_ for a, b_, c, d_ in kutu):
                    kutu.append((x - g_, yy - boy, x + g_, yy + boy * 0.3)); return yy
            return None
        for y_ in (veri.get("arazi") or {}).get("yerler", []):
            x_, yy_ = km(y_["konum"]); yy_ = bos_y(y_["ad"], x_, yy_, 24 / zoom0)
            if yy_ is None:
                continue
            yazi(cr, y_["ad"], x_, yy_, 24 / zoom, "EB Garamond", (0.98, 0.95, 0.85), 0.9)
        for t_ in (veri.get("arazi") or {}).get("tepeler", []):
            if t_.get("ad"):
                x_, yy_ = km(t_["merkez"]); yy_ = bos_y(t_["ad"], x_, yy_ - 40 / zoom0, 28 / zoom0)
                if yy_ is None:
                    continue
                yazi(cr, t_["ad"], x_, yy_, 28 / zoom, "EB Garamond", (0.98, 0.95, 0.85), 0.85)
        cr.restore()
        # kenar karartma
        vg = cairo.RadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, W * 0.75); vg.add_color_stop_rgba(0, 0, 0, 0, 0); vg.add_color_stop_rgba(1, 0, 0, 0, 0.7)
        cr.set_source(vg); cr.paint()
        # başlık plakası
        a_ = yumusak(u / 0.15)
        # sol üst köşede marka mührü var (37–129 px) → plaka onun sağından başlar, genişliği yazıya göre
        font(cr, "Cinzel", 36, True); pg = cr.text_extents((ev.get("baslik") or baslik or "").replace("i", "İ").replace("ı", "I").upper()).x_advance
        font(cr, "EB Garamond", 28); pg = max(pg, cr.text_extents(ev.get("alt_baslik", "")).x_advance) + 64
        cr.set_source_rgba(0.03, 0.03, 0.03, 0.62 * a_); cr.rectangle(150, 60, pg, 118); cr.fill()
        cr.set_source_rgba(*ALTIN, a_); cr.rectangle(150, 60, 5, 118); cr.fill()
        yazi(cr, (ev.get("baslik") or baslik or "").replace("i", "İ").replace("ı", "I").upper(), 180, 112, 36, "Cinzel", KREM, a_, kalin=True, ortala=False)
        yazi(cr, ev.get("alt_baslik", ""), 180, 156, 28, "EB Garamond", ALTIN, a_, ortala=False, kontur=3)
        # lejant + not
        lx = 80
        for k_, v_ in veri.get("taraflar", {}).items():
            cr.set_source_rgba(*taraf[k_], 0.95); cr.rectangle(lx, H - 78, 30, 20); cr.fill()
            cr.set_source_rgba(*ALTIN, 1); cr.set_line_width(2); cr.rectangle(lx, H - 78, 30, 20); cr.stroke()
            e_ = yazi(cr, v_.get("ad", k_), lx + 42, H - 61, 26, "EB Garamond", KREM, 1, ortala=False, kontur=3); lx += 80 + e_.x_advance
        not_ = "Konumlar temsilîdir · " + (veri.get("kaynak", "").split(",")[0][:48])
        font(cr, "EB Garamond", 20); yazi(cr, not_, W - 80 - cr.text_extents(not_).x_advance, H - 60, 20, "EB Garamond", (0.85, 0.82, 0.75), 0.8, ortala=False)
        gir = yumusak(t / 0.5) * yumusak((sure_sn - t) / 0.5)
        if gir < 1:
            cr.set_source_rgba(0, 0, 0, 1 - gir); cr.paint()
        yuz.flush(); p.stdin.write(bytes(yuz.get_data()))
    p.stdin.close(); p.wait()
    return p.returncode == 0
