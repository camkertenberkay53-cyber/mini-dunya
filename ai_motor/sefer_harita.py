"""SİNEMATİK SEFER VE SAVAŞ HARİTASI: gerçek uydu + gerçek yükseklik (arazi_ordu'nun C çizicisi) üstünde
araziye yatan sınırlar, ilerleyen yürüyüş yolları, birlik blokları (yüzlerce asker noktası), ince etiketler.
Çizgi film figürü YOK. İki ölçek: "sefer" (yer = [enlem, boylam]) · "alan" (yer = [doğu_km, kuzey_km]).
python sefer_harita.py SPEC.json AD CIKTI.mp4 SURE [--kare u1,u2]   ·   ARAZI_SAHTE=1: ağsız deneme arazisi"""
import json, math, os, subprocess, sys
import numpy as np
BUR = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BUR)
import cairo                                   # pycairo gerekir (cairocffi yetmez)
import arazi_3b as A, arazi_ordu as O
from bilgi_ekrani import metin, buyuk, yazitiplerini_kur, BASLIK_FONT, METIN_FONT, KREM, ALTIN
W, H, N = O.W, O.H, O.N; FPS = 24; O.FPS = FPS
RENK = {0: (.78, .13, .09), 1: (.17, .38, .66), 2: (.80, .60, .22), -1: (.96, .89, .72)}
yum = lambda x: (lambda q: q * q * (3 - 2 * q))(min(1., max(0., x)))
cik = lambda x: 1 - (1 - min(1., max(0., x))) ** 3


def egri(P, n=260, kapali=False):
    """Catmull-Rom → eşit aralıklı n nokta."""
    P = np.array(P, float); k = len(P)
    if k == 2: q = np.linspace(P[0], P[1], n)
    else:
        q = []
        for a in np.linspace(0, k if kapali else k - 1, n * 3):
            i = int(a) if kapali else min(int(a), k - 2); w = a - i; g = (lambda j: P[j % k]) if kapali else (lambda j: P[min(max(j, 0), k - 1)])
            p0, p1, p2, p3 = g(i - 1), g(i), g(i + 1), g(i + 2); q.append(.5 * (2 * p1 + (p2 - p0) * w + (2 * p0 - 5 * p1 + 4 * p2 - p3) * w * w + (3 * p1 - p0 - 3 * p2 + p3) * w ** 3))
        q = np.array(q)
    u = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; t = np.linspace(0, u[-1], n); return np.stack([np.interp(t, u, q[:, 0]), np.interp(t, u, q[:, 1])], 1)


def atlas(t, dem, m_px, gr=.45):
    """ATLAS ZEMİNİ (geniş haritalar, 27 Aralık: kullanıcı "çok daha kaliteli harita" istedi): uydu dokusu + yükseklik renkleri + iki ölçekli kabartma gölgesi + derinliğe göre koyulaşan deniz + aydınlık kıyı.
    t: uydu RGB uint8 · dem: metre (deniz eksi) · dönüş: RGB uint8"""
    import cv2
    duz = cv2.morphologyEx((np.abs(dem) < .6).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)); _, et, ist, _ = cv2.connectedComponentsWithStats(duz, connectivity=4); buyuk = np.flatnonzero(ist[:, 4] > 25000); buyuk = buyuk[buyuk > 0]
    if len(buyuk):                                               # yükseklik verisinde derinliği olmayan (tam 0) deniz kara gibi boyanıyordu (Adriyatik, 28 Aralık)
        m = cv2.dilate(np.isin(et, buyuk).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0; dem = np.where(m & (dem < 1.5), -150, dem).astype(np.float32); y = cv2.GaussianBlur(dem, (0, 0), 25); dem = np.where((dem < -1) & (cv2.GaussianBlur(m.astype(np.float32), (0, 0), 40) > .02), np.minimum(y, -5), dem)
    n = dem.shape[0]; kara = np.maximum(dem, 0); golge = np.zeros_like(dem, np.float32)
    for km, guc, pay in ((.9, 9., .45), (4.5, 26., .55)):                                          # ince sırtlar + büyük dağ kütleleri
        h = cv2.GaussianBlur(kara, (0, 0), max(.8, km * 1000 / m_px)); gy, gx = np.gradient(h); k = guc / m_px; gx *= k; gy *= k
        golge += pay * np.clip((gx * .60 + gy * .60 + .62) / np.sqrt(1 + gx * gx + gy * gy) / .62, 0, 1.9); del h, gx, gy      # ışık kuzeybatıdan (atlas geleneği)
    golge = np.clip(.30 + .70 * golge, .30, 1.55)
    den = cv2.GaussianBlur((dem < -1).astype(np.float32), (0, 0), 1.3); kiyi = cv2.GaussianBlur((dem < -1).astype(np.float32), (0, 0), max(3., 14000 / m_px)); der = np.clip(-dem / 2100, 0, 1) ** .55
    yuk = np.clip(kara, 0, 2600); gri = cv2.cvtColor(t, cv2.COLOR_RGB2GRAY).astype(np.float32); cik_ = np.empty_like(t)
    for c, (d, al) in enumerate(zip(((84, 38, 13), (118, 66, 30), (126, 84, 46)), ((96, 126, 150, 176, 214), (104, 118, 128, 156, 204), (70, 78, 92, 122, 186)))):
        tint = np.interp(yuk, (0, 250, 700, 1400, 2600), al).astype(np.float32); u = t[..., c].astype(np.float32); u = (1 - gr) * u + gr * gri
        k = (.58 * tint + .70 * u * (tint / 118.)) * golge                                           # kara
        m = d[1] + (d[2] - d[1]) * der + (d[0] - d[1]) * np.clip(1 - kiyi, 0, 1) * 1.25               # deniz: kıyıda açık, açıkta koyu
        cik_[..., c] = np.clip(k * (1 - den) + m * den, 0, 255)
    return cik_


NEHIR = dict(tuna=[[44.82, 20.45], [44.66, 20.93], [44.66, 21.63], [44.55, 22.0], [44.72, 22.40], [44.62, 22.67], [44.27, 22.60], [43.99, 22.93], [43.83, 23.24], [43.79, 23.73], [43.74, 23.96], [43.77, 24.50], [43.71, 24.90], [43.62, 25.35], [43.85, 25.95], [44.05, 26.61], [44.12, 27.26], [44.34, 28.03], [44.69, 27.95], [45.27, 27.97], [45.43, 28.05], [45.18, 28.80], [45.16, 29.66]],
             tuna_ince=[[43.78, 24.20], [43.76, 24.35], [43.735, 24.50], [43.72, 24.65], [43.70, 24.78], [43.71, 24.90], [43.69, 25.00], [43.66, 25.12], [43.64, 25.25], [43.62, 25.35], [43.635, 25.47], [43.65, 25.55], [43.69, 25.67], [43.75, 25.80], [43.81, 25.90], [43.87, 25.965], [43.93, 26.08], [43.975, 26.20], [44.005, 26.35], [44.03, 26.48], [44.055, 26.62], [44.09, 26.78], [44.12, 26.95], [44.12, 27.26]])


class Harita(O.Sahne):
    def __init__(s, S, sure):
        s.kon = S["konum"]; ham = dict(S, birlikler=[], etiketler=[], oklar=[]); ham.setdefault("alt", "")
        if S.get("olcek") != "sefer": ham["olcek"] = "alan"
        super().__init__(ham, sure); s.S = S; s.cali = []; r = np.random.default_rng(4)
        import cv2                                              # renk: soluk, sıcak, hafif koyu — üst katman okunur kalsın
        t = np.fromfile(s.d + "/tex", np.uint8).reshape(N, N, 3).astype(np.float32); g = t.mean(2, keepdims=True); k = .62 if s.genis else (.95 if S.get("zemin") == "bozkir" else .55)
        if S.get("stil") == "atlas":
            onb = f"/tmp/arazi_onbellek/{s.kon['lat']:.3f}_{s.kon['lon']:.3f}_{s.kon['yari_km']}_{N}.npz"; q = np.load(onb) if os.path.exists(onb) else None
            t = atlas(q["u"] if q is not None else t.astype(np.uint8), (q["d"] if q is not None else s.hpx * s.m_px / s.ab).astype(np.float32), s.m_px, .45 if s.kon["yari_km"] > 500 else .72); t = np.ascontiguousarray(t); S = dict(S, isik=S.get("isik", 1.)); g = 0; k = 1
        t = (g + (t - g) * k) * np.array([1.03, .985, .90]) * S.get("isik", .84 if s.genis else .92); np.clip(t, 0, 255).astype(np.uint8).tofile(s.d + "/tex")
        s.atlas = s.S.get("stil") == "atlas"; s.nehir = [dict(e, _p=egri([s.yer(p) for p in NEHIR[e["ad"]]], 600)) for e in s.S.get("nehirler", [])]
        s.alan = [dict(a, _p=s.dogal(egri([s.yer(p) for p in a["kose"]], 900, True)) if s.atlas else egri([s.yer(p) for p in a["kose"]], 320, True)) for a in S.get("alanlar", [])]
        s.yol = [dict(a, _p=egri([s.yer(p) for p in a["yol"]], 420)) for a in S.get("yollar", [])]
        for b in S.get("birlikler", []):
            nx, ny = max(4, int(b["en"] / b.get("ara", 11))), max(2, int(b["derin"] / b.get("ara", 11))); X, Y = np.meshgrid(np.linspace(-.5, .5, nx), np.linspace(-.5, .5, ny))
            q = np.stack([X.ravel() * b["en"], Y.ravel() * b["derin"]], 1); b["_q"] = q + r.normal(0, b.get("ara", 11) * .24, q.shape); b["_t"] = r.uniform(.55, 1.25, len(q))
        g = cv2.resize(r.random((9, 16)).astype(np.float32), (960, 540), interpolation=cv2.INTER_CUBIC) + .5 * cv2.resize(r.random((22, 40)).astype(np.float32), (960, 540), interpolation=cv2.INTER_CUBIC)
        g = np.clip((g - .82) / .42, 0, 1); g = np.concatenate([g, g[:, ::-1]], 1); s._bulut = np.ascontiguousarray((g * 255).astype(np.uint8)); s.bulut = cairo.ImageSurface.create_for_data(memoryview(s._bulut), cairo.FORMAT_A8, 1920, 540, 1920)
        for y in s.yol: n = y.get("asker", 260); y["_s"] = np.stack([r.uniform(0, 1, n) ** .8, r.normal(0, .33, n), r.uniform(.6, 1.25, n)], 1)
        s.pen = None; P = S.get("pencere")
        if P:                                                   # köşede filmden canlı görüntü
            yol = P["klip"] if os.path.exists(P["klip"]) else os.path.join(os.environ.get("KLIP_DIR", "/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle"), "drone_" + P["klip"] + ".mp4")
            if not os.path.exists(yol): yol = yol.replace("drone_", "")
            q = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(P.get("bas", 0)), "-i", yol, "-vf", f"scale=528:297:flags=lanczos,fps={FPS}", "-pix_fmt", "bgra", "-f", "rawvideo", "-"], capture_output=True).stdout
            if len(q) < 528 * 297 * 4: print("PENCERE_YOK", yol, flush=True)
            else: s.pen = np.frombuffer(q[:len(q) // (528 * 297 * 4) * 528 * 297 * 4], np.uint8).reshape(-1, 297, 528, 4).copy()

    def yer(s, p):
        if s.genis: return np.array(s.piksel(p[0], p[1]))
        return np.array(s.piksel(s.kon["lat"] + p[1] / 110.57, s.kon["lon"] + p[0] / (111.32 * math.cos(math.radians(s.kon["lat"])))))

    def figur(s, u, kam): return []

    def dogal(s, P):
        """Sınırı cetvelle çizilmiş gibi durmaktan çıkarır: yere bağlı küçük kıvrımlar (komşu ülkelerde aynı kayma → sınırlar çakışır); nehir boyunca kıvrım yok."""
        k = s.m_px / 1000; q = P * k; b = min(1., s.kon["yari_km"] / 700); d = np.zeros_like(P)
        for g, dalga in ((8., 130.), (4., 57.), (1.8, 23.)): w = 2 * math.pi / (dalga * b); d += g * b * np.stack([np.sin(q[:, 1] * w + 1.3) * np.cos(q[:, 0] * w * .73 + .4), np.cos(q[:, 0] * w + 2.1) * np.sin(q[:, 1] * w * .81 + 1.7)], 1)
        R = np.concatenate([egri([s.yer(p) for p in v], 300) for v in NEHIR.values()]) * k; u = np.sqrt(((q[:, None] - R[None]) ** 2).sum(2).min(1)); return P + d / k * np.clip(u / 45, 0, 1)[:, None]

    def nehir_ciz(s, cr, e, t, kam):
        f = yum((t - e.get("ac", .2)) / e.get("sur", 2.5))
        if f <= .01: return
        P = e["_p"][:max(3, int(f * len(e["_p"])))]; Q = [q for q in s.pr(P, kam, 1) if q]; par = yum((t - e.get("vurgu", 99)) / 1.)
        for en, c, a in ((13 + 16 * par, (.35, .66, .90), .16 + .20 * par), (6.5 + 3 * par, (.10, .22, .34), .70), (3.6 + 1.8 * par, (.62, .84, .96), .95)): cr.new_path(); cr.move_to(*Q[0]); [cr.line_to(*q) for q in Q[1:]]; cr.set_source_rgba(*c, a); cr.set_line_width(en); cr.stroke()

    def pr(s, P, kam, lift=0.): return [s.iz(x, y, kam, lift) for x, y in P]

    def cokgen(s, cr, Q):
        Q = [q for q in Q if q]
        if len(Q) < 3: return False
        cr.move_to(*Q[0]); [cr.line_to(*q) for q in Q[1:]]; cr.close_path(); return True

    def ustu(s, cr, u, kam):
        t = u * s.sure; gir = yum(t / .5); S = s.S; z = lambda e, ad, v: e.get(ad, v)
        cr.set_line_join(1); cr.set_line_cap(1)
        if s.bulut: cr.save(); cr.scale(2, 2); cr.set_source_rgba(.02, .02, .02, .14 if getattr(s, "atlas", False) else .30); cr.mask_surface(s.bulut, -40 - 16 * t, 0); cr.restore()   # süzülen bulut gölgesi
        for e in S.get("yazilar", []):                          # deniz / ülke adı: geniş aralıklı, silik
            f = yum((t - z(e, "ac", .1)) / 1.) * z(e, "al", .55); q = s.iz(*s.yer(e["yer"]), kam)
            if q: metin(cr, e["ad"], q[0], q[1], z(e, "punto", 34), METIN_FONT, KREM, f, "orta", aralik=z(e, "aralik", 9))
        for a in s.alan:                                       # ülke / bölge: araziye yatan boya + parlayan sınır
            f = yum((t - z(a, "ac", .2)) / z(a, "sur", 1.2)) * (1 - yum((t - z(a, "kapa", 99)) / .6)); R = RENK[a["taraf"]]
            if f <= 0 or not s.cokgen(cr, s.pr(a["_p"], kam)): continue
            if s.atlas:                                          # sınırdan içeri sönen ışık: arazi görünür kalır
                yol = cr.copy_path(); cr.save(); y = a.get("yay")
                if y:                                            # yayılma: boya bir noktadan dalga dalga genişler (iç içe binen parçalar yerine)
                    m = s.yer(y["yer"]); r = y["km"] * 1000 / s.m_px * max(.02, yum((t - z(a, "ac", .2)) / y["sur"])); cr.new_path(); s.cokgen(cr, s.pr([m + r * (1 + .07 * math.sin(3 * b + 1) + .05 * math.sin(7 * b)) * np.array([math.cos(b), math.sin(b)]) for b in np.linspace(0, 2 * math.pi, 120)], kam)); dalga = cr.copy_path(); cr.clip(); cr.append_path(yol); cr.clip(); cr.append_path(dalga); cr.set_source_rgba(*R, .30 * f); cr.set_line_width(40); cr.stroke_preserve(); cr.set_source_rgba(1, .62, .50, .55 * f); cr.set_line_width(5); cr.stroke(); cr.append_path(yol)
                cr.set_source_rgba(*R, a.get("dolgu", .16) * f); cr.fill_preserve(); cr.save(); cr.clip()
                for en, al in [(190 - 10 * i, .016 + .0024 * i) for i in range(18)]: cr.new_path(); cr.append_path(yol); cr.set_source_rgba(*R, al * f); cr.set_line_width(en); cr.stroke()
                cr.restore(); cr.new_path()
                if not a.get("sinir", 1): cr.restore(); continue
                cr.append_path(yol); cr.set_source_rgba(.03, .02, .01, .55 * f); cr.set_line_width(6.5); cr.stroke_preserve(); cr.set_source_rgba(*(min(1, c * .62 + .44) for c in R), .97 * f); cr.set_line_width(3.); cr.stroke(); cr.restore(); continue
            cr.set_source_rgba(*R, a.get("dolgu", .17) * f); cr.fill_preserve(); cr.set_source_rgba(*R, .22 * f); cr.set_line_width(12 if isinstance(s, Plaka) else 26); cr.stroke_preserve(); cr.set_source_rgba(*R, .34 * f); cr.set_line_width(9); cr.stroke_preserve()
            cr.set_source_rgba(*(min(1, c * .6 + .42) for c in R), .92 * f); cr.set_line_width(2.6); cr.stroke()
        for e in s.nehir: s.nehir_ciz(cr, e, t, kam)
        for b in S.get("birlikler", []): s.birlik(cr, b, t, kam)
        for y in s.yol: s.yuru(cr, y, t, kam)
        for e in S.get("yerler", []):                           # şehir noktası
            f = cik((t - z(e, "ac", .3)) / .5); q = s.iz(*s.yer(e["yer"]), kam)
            if f <= 0 or not q: continue
            cr.new_path(); r = 7.5 * f; hal = max(0, 1 - (t - z(e, "ac", .3)) / 1.3); cr.set_source_rgba(1, .9, .65, .55 * hal); cr.set_line_width(2.5); cr.arc(*q, 8 + 46 * (1 - hal), 0, 7); cr.stroke()
            cr.new_path(); cr.arc(*q, r + 3.5, 0, 7); cr.set_source_rgba(.04, .03, .02, .8 * f); cr.fill(); cr.arc(*q, r, 0, 7); cr.set_source_rgba(1, .95, .82, f); cr.fill()
            by = z(e, "punto", 31); dx, dy = z(e, "ofs", [18, 10]); hz = z(e, "hiza", "sol")
            for ox, oy, al in ((2, 3, .75), (-1.5, 1.5, .55), (0, 0, 1)): metin(cr, e["ad"], q[0] + dx + ox, q[1] + dy + oy, by, METIN_FONT, KREM if al == 1 else (.03, .02, .01), al * f, hz, True)
        for e in S.get("etiketler", []): s.levha(cr, e, t, kam)
        s.pencere(cr, t); s.kunye(cr, t, gir); s.olay(cr, t)

    def pencere(s, cr, t):
        P = s.S.get("pencere")
        if s.pen is None: return
        z = P.get("ac", 1.5); f = cik((t - z) / .7) * (1 - yum((t - P.get("kapa", 99)) / .5))
        if f <= .01: return
        w, h = 528, 297; x = W - w - 70 if P.get("kose", "sag") == "sag" else 70; x = P.get("x", x); y = P.get("y", 70) - 30 * (1 - f); n = min(int((t - z) * FPS), 10 ** 6); m = len(s.pen); i = n if n < m else m - 1
        k = s.pen[max(0, i)].copy(); im = cairo.ImageSurface.create_for_data(memoryview(k), cairo.FORMAT_ARGB32, w, h)
        cr.new_path(); cr.set_source_rgba(0, 0, 0, .45 * f); cr.rectangle(x - 4, y + 4, w + 14, h + 14); cr.fill()
        cr.save(); cr.rectangle(x, y, w, h); cr.clip(); cr.set_source_surface(im, x, y); cr.paint_with_alpha(f); lg = cairo.LinearGradient(0, y + h - 90, 0, y + h); lg.add_color_stop_rgba(0, 0, 0, 0, 0); lg.add_color_stop_rgba(1, 0, 0, 0, .75 * f); cr.set_source(lg); cr.paint(); cr.restore()
        cr.rectangle(x, y, w, h); cr.set_source_rgba(*ALTIN, .85 * f); cr.set_line_width(2.2); cr.stroke(); metin(cr, P.get("ad", ""), x + 20, y + h - 20, 29, METIN_FONT, KREM, f, "sol", True)

    def olay(s, cr, t):
        """Sırayla değişen kısa bilgi satırı (alt ortada-sağda): seyirci her 2-3 saniyede yeni bir şey okur."""
        L = s.S.get("olaylar", [])
        for i, (z, y) in enumerate(L):
            son = L[i + 1][0] if i + 1 < len(L) else 99; f = yum((t - z) / .4) * (1 - yum((t - son + .3) / .3))
            if f > .01:
                x = W - 74; cr.new_path(); cr.set_source_rgba(*ALTIN, f); cr.rectangle(x + 14, H - 142, 4, 52 * cik((t - z) / .5)); cr.fill()
                for ox, a, r in ((2, .7, (0, 0, 0)), (0, 1, KREM)): metin(cr, y, x + ox, H - 104 + ox + 8 * (1 - f), 40, METIN_FONT, r, f * a, "sag", True)

    def kol(s, cr, y, t, kam, f):
        """Yol boyunca yürüyen asker kolu: küçük noktalar, ok ucunun arkasında akar."""
        P = y["_p"]; R = RENK[y["taraf"]]; so = 1 - .75 * yum((t - y.get("sol", 99)) / .8); uz = y.get("kol", .34); n = len(P) - 1; A = max(f - uz, 0); g = y.get("en", 11) * (2.2 if s.genis else 3.6)
        for a, b, w in y["_s"]:
            v = A + (f - A) * ((a + t * .055 * w) % 1) * .93; i = min(int(v * n), n - 1); d = P[i + 1] - P[i]; d = d / (np.hypot(*d) + 1e-6); c = P[i] + (P[i + 1] - P[i]) * (v * n - i); q = s.iz(c[0], c[1], kam, 1); q2 = s.iz(c[0] - d[1] * 4, c[1] + d[0] * 4, kam, 1)
            if not q or not q2: continue
            m = math.hypot(q2[0] - q[0], q2[1] - q[1]) + 1e-6; k = b * g / m; x, yy = q[0] + (q2[0] - q[0]) * k, q[1] + (q2[1] - q[1]) * k + math.sin(t * 9 + w * 50) * .7; al = so * min(1, (v - A) / (f - A + 1e-6) * 5)
            cr.set_source_rgba(0, 0, 0, .5 * al); cr.rectangle(x, yy, 4, 2.6); cr.fill(); cr.set_source_rgba(*(min(1, c_ * w + .14) for c_ in R), al); cr.rectangle(x - 1.4, yy - 4.4, 2.9, 5.2); cr.fill(); cr.set_source_rgba(.94, .90, .80, .85 * al); cr.rectangle(x - 1, yy - 6, 2.1, 1.9); cr.fill()

    def yuru(s, cr, y, t, kam):
        """Yürüyüş yolu / hamle: gölge + parıltı + dolu çizgi, ucunda ok; ince kesikli rota önceden görünmez."""
        f = yum((t - y.get("ac", .4)) / y.get("sur", 3)); P = y["_p"]; R = RENK[y["taraf"]]; so = 1 - .55 * yum((t - y.get("sol", 99)) / .8)
        if f <= .004: return
        m = max(3, int(f * len(P))); Q = [q for q in s.pr(P[:m], kam, 2) if q]
        if len(Q) < 3: return
        k = y.get("en", 11); bas = k * 3.1; Q = np.array(Q); u = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]; L = u[-1]; g = max(L - bas * .8, L * .35); al = lambda v: np.array([np.interp(v, u, Q[:, 0]), np.interp(v, u, Q[:, 1])])
        uc = al(L); ge = al(max(0, L - bas * 1.5)); yn = uc - ge; yn = yn / (np.hypot(*yn) + 1e-6); ds = np.array([-yn[1], yn[0]]); gv = [al(v) for v in np.linspace(0, g, 160)]

        def govde(en0, en1):                                   # kuyruğu incelen şerit
            sol, sag = [], []
            for i, p in enumerate(gv):
                a, b = gv[max(0, i - 1)], gv[min(len(gv) - 1, i + 1)]; d = b - a; d = d / (np.hypot(*d) + 1e-6); n = np.array([-d[1], d[0]]); w = (en0 + (en1 - en0) * i / (len(gv) - 1)) / 2; sol.append(p + n * w); sag.append(p - n * w)
            tab = gv[-1]; ka = en1 / k; ok = [tab + ds * bas * .62 * ka, uc + yn * bas * .12 * ka, tab - ds * bas * .62 * ka]; c = sol + ok + sag[::-1]; cr.move_to(*c[0]); [cr.line_to(*q) for q in c[1:]]; cr.close_path()
        cr.save(); cr.translate(0, 7); govde(k * .5, k * 1.3); cr.set_source_rgba(0, 0, 0, .38 * so); cr.fill(); cr.restore()
        govde(k * .9, k * 2.3); cr.set_source_rgba(*R, .22 * so); cr.fill(); govde(k * .32, k); lg = cairo.LinearGradient(*gv[0], *uc); lg.add_color_stop_rgba(0, *R, .35 * so); lg.add_color_stop_rgba(.35, *R, .92 * so); lg.add_color_stop_rgba(1, *(min(1, c * 1.18 + .05) for c in R), so); cr.set_source(lg); cr.fill_preserve()
        cr.set_source_rgba(1, .94, .80, .80 * so); cr.set_line_width(1.8); cr.stroke()
        if y.get("asker", 260): s.kol(cr, y, t, kam, f)

    def birlik(s, cr, b, t, kam):
        Y = np.array(b["yol"], float); c = np.array([np.interp(t, Y[:, 0], Y[:, 1]), np.interp(t, Y[:, 0], Y[:, 2])]); yon = math.radians(np.interp(t, Y[:, 0], Y[:, 3]) if Y.shape[1] > 3 else b.get("yon", 0)); f = yum((t - b.get("ac", .2)) / .6) * (1 - yum((t - b.get("kapa", 99)) / 1.2))
        if f <= 0: return
        d = yum((t - b.get("doner", 99)) / .7); R = tuple(p * (1 - d) + q * d for p, q in zip(RENK[b["taraf"]], RENK[1 - b["taraf"]] if b["taraf"] in (0, 1) else RENK[1])); da = 1 + 1.7 * yum((t - b.get("dagil", 99)) / 2.2)
        yan, on = np.array([math.cos(yon), -math.sin(yon)]), np.array([math.sin(yon), math.cos(yon)]); dn = lambda q: s.yer(c + (q[0] * yan + q[1] * on) / 1000)
        e, r = b["en"] / 2 + 12, b["derin"] / 2 + 12; ku = [(-e, -r), (e, -r), (e, r), (-e, r)]; ke = [np.array(ku[i]) + (np.array(ku[(i + 1) % 4]) - ku[i]) * j / 14 for i in range(4) for j in range(14)]
        if da < 1.04 and s.cokgen(cr, s.pr([dn(q) for q in ke], kam, .3)):
            cr.set_source_rgba(0, 0, 0, .30 * f); cr.fill_preserve(); cr.set_source_rgba(*R, .34 * f); cr.fill_preserve(); cr.set_source_rgba(*R, .25 * f); cr.set_line_width(9); cr.stroke_preserve(); cr.set_source_rgba(*(min(1, v * .55 + .45) for v in R), .9 * f); cr.set_line_width(1.8); cr.stroke()
        tit = np.sin(t * 5 + b["_t"] * 40) * 1.6 if len(Y) > 1 else 0
        for i, (q, w) in enumerate(zip(b["_q"] * da, b["_t"])):
            p = s.iz(*dn(q + (0, tit[i] if len(Y) > 1 else 0)), kam, .4)
            if not p: continue
            cr.set_source_rgba(0, 0, 0, .5 * f); cr.rectangle(p[0] - .4, p[1] - .4, 3.2, 2.6); cr.fill(); cr.set_source_rgba(*(min(1, v * w + .16 * w) for v in R), f / da ** .6); cr.rectangle(p[0] - 1.2, p[1] - 3.4, 2.4, 4.4); cr.fill(); cr.set_source_rgba(.93, .89, .80, .8 * f / da ** .6); cr.rectangle(p[0] - .9, p[1] - 4.6, 1.8, 1.6); cr.fill()

    def levha(s, cr, e, t, kam):
        """İnce bilgi levhası: renk çubuğu, ad (Cinzel), alt satır; ince çizgiyle yerine bağlı."""
        f = cik((t - e.get("ac", .5)) / .55) * (1 - yum((t - e.get("kapa", 99)) / .4))
        if f <= .01: return
        if "birlik" in e: Y = np.array(s.S["birlikler"][e["birlik"]]["yol"], float); y = (np.interp(t, Y[:, 0], Y[:, 1]), np.interp(t, Y[:, 0], Y[:, 2]))
        else: y = e["yer"]
        q = s.iz(*s.yer(y), kam, 1)
        if not q: return
        R = RENK[e.get("taraf", -1)]; b1, b2 = e.get("punto", 29), e.get("punto", 29) * .86; cr.select_font_face(BASLIK_FONT, 0, 1); cr.set_font_size(b1); g = cr.text_extents(e["ad"])[4]; al = e.get("alt", []); al = [al] if isinstance(al, str) else al
        cr.select_font_face(METIN_FONT, 0, 0); cr.set_font_size(b2); g = max([g] + [cr.text_extents(a)[4] for a in al]); gw, gh = g + 52, b1 * 1.62 + len(al) * b2 * 1.2; dx, dy = e.get("ofs", [0, -120]); x = min(max(q[0] + dx - gw / 2, 46), W - gw - 46); yy = min(max(q[1] + dy - gh, 40), H - 190 - gh)
        ax, ay = min(max(q[0], x + 20), x + gw - 20), (yy + gh if yy + gh < q[1] else yy); ks = lambda v: (ax + (q[0] - ax) * v, ay + (q[1] - ay) * v)
        for en, c, a in ((6, (0, 0, 0), .4), (2.2, ALTIN, .95)): cr.set_line_width(en); cr.set_source_rgba(*c, a * f); cr.move_to(ax, ay); cr.line_to(*ks(f)); cr.stroke()
        cr.new_path(); cr.arc(*ks(f), 5, 0, 7); cr.set_source_rgba(*ALTIN, f); cr.fill(); yy += 14 * (1 - f)
        cr.rectangle(x, yy, gw, gh); lg = cairo.LinearGradient(x, yy, x, yy + gh); lg.add_color_stop_rgba(0, .075, .062, .052, .90 * f); lg.add_color_stop_rgba(1, .035, .030, .027, .90 * f); cr.set_source(lg); cr.fill_preserve(); cr.set_source_rgba(*ALTIN, .55 * f); cr.set_line_width(1.4); cr.stroke()
        cr.rectangle(x, yy, 7, gh); cr.set_source_rgba(*R, f); cr.fill(); metin(cr, e["ad"], x + 28, yy + b1 * 1.18, b1, BASLIK_FONT, KREM, f, "sol", True)
        for i, a in enumerate(al): metin(cr, a, x + 28, yy + b1 * 1.18 + (i + 1) * b2 * 1.2, b2, METIN_FONT, (.88, .80, .62), f)

    def kunye(s, cr, t, gir):
        lg = cairo.LinearGradient(0, H - 230, 0, H); lg.add_color_stop_rgba(0, 0, 0, 0, 0); lg.add_color_stop_rgba(1, 0, 0, 0, .72 * gir); cr.set_source(lg); cr.rectangle(0, H - 230, W, 230); cr.fill(); f = cik((t - .15) / .7)
        cr.set_source_rgba(*ALTIN, gir); cr.rectangle(90, H - 60 - 82 * f, 4, 82 * f); cr.fill(); metin(cr, buyuk(s.S["baslik"]), 114, H - 100, 40, BASLIK_FONT, KREM, f, kalin=True, aralik=2, en_cok=1250); metin(cr, s.S.get("alt", ""), 114, H - 62, 27, METIN_FONT, ALTIN, f)
        for j, z in enumerate([s.S["not"]] if isinstance(s, Plaka) else ["Uydu: Sentinel-2 cloudless, EOX (Copernicus 2016), CC BY 4.0 · Yükseklik: SRTM / AWS", s.S.get("not", "Temsilî · konumlar ve sınırlar yaklaşık")]): metin(cr, z, W - 40, H - 26 - 20 * j, 15, METIN_FONT, KREM, gir * .55, "sag")


class Plaka(Harita):
    """Savaş düzeni gerçek görüntü üstünde: motorun canlandırdığı kuş bakışı çekim (kamera sabit) + ince sınır, ok, levha.
    Yerler görüntü oranıyla verilir: [0-1 sağa, 0-1 aşağı]. "klip": ["g1_0","g1u_0"] art arda oynar; sona kadar yetmezse durur (hata)."""
    def __init__(s, S, sure):
        s.S, s.sure, s.genis, s.pen, s.bulut = dict(S), sure, False, None, None; s.atlas = False; s.nehir = []; s.S.setdefault("not", "Temsilî canlandırma · birlik yerleri yaklaşık"); r = np.random.default_rng(4)
        s.alan = [dict(a, _p=egri([s.yer(p) for p in a["kose"]], 200, True)) for a in S.get("alanlar", [])]; s.yol = [dict(a, asker=0, _p=egri([s.yer(p) for p in a["yol"]], 420)) for a in S.get("yollar", [])]

    def yer(s, p): return np.array([p[0] * W, p[1] * H], float)

    def iz(s, x, y, kam, lift=0.):
        z, mx, my = kam; return (x - mx) * z + mx, (y - my) * z + my

    def ciz(s, cikti, kareler=None):
        import cv2
        yazitiplerini_kur(); n = int(round(s.sure * FPS)); kok = os.environ.get("KLIP_DIR", "/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle"); ist = {int(u * (n - 1)): u for u in kareler} if kareler else None
        def kaynak():
            for k in s.S["klip"]:
                y = next((z for z in (k, f"{kok}/drone_{k}.mp4", f"{kok}/{k}_2.mp4", f"{kok}/{k}_1.mp4") if os.path.exists(z)), k); p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", y, "-vf", f"scale={W}:{H}:flags=lanczos,fps={FPS}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
                while len(h := p.stdout.read(W * H * 3)) == W * H * 3: yield np.frombuffer(h, np.uint8).reshape(H, W, 3)
        ff = None if kareler else subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", cikti + ".tmp.mp4"], stdin=subprocess.PIPE)
        mx, my = s.yer(s.S.get("merkez", [.5, .5])); z0, z1 = s.S.get("yakin", [1., 1.07]); i = 0
        for q in kaynak():
            if i >= n: break
            if ist is None or i in ist:
                u = i / (n - 1); z = z0 + (z1 - z0) * u; q = cv2.warpAffine(q, np.float32([[z, 0, mx - z * mx], [0, z, my - z * my]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
                b = cv2.cvtColor(cv2.convertScaleAbs(q, alpha=s.S.get("isik", .90)), cv2.COLOR_BGR2BGRA); y = cairo.ImageSurface.create_for_data(memoryview(b), cairo.FORMAT_ARGB32, W, H); s.ustu(cairo.Context(y), u, (z, mx, my)); y.flush()
                if ist: cv2.imwrite(f"{cikti}_{ist[i]:.2f}.jpg", b[..., :3], [1, 92])
                else: ff.stdin.write(b.tobytes())
            i += 1
        if ff:
            ff.stdin.close()
            if ff.wait() or i < n: print("PLAKA_KISA", i, n); return False
            os.replace(cikti + ".tmp.mp4", cikti)
        return True


if __name__ == "__main__":
    S = json.load(open(sys.argv[1]))[sys.argv[2]]; k = [float(x) for x in sys.argv[6].split(",")] if "--kare" in sys.argv else None
    ok = (Plaka if "klip" in S else Harita)(S, float(sys.argv[4])).ciz(sys.argv[3], k); print("HARITA_TAMAM" if ok else "HARITA_HATA", flush=True); sys.exit(0 if ok else 1)
