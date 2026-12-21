"""Bilgi ekranı motoru (GPU gerektirmez): belgesel tarzı, az ama çok kaliteli grafikler.
Şablonlar:
  baslik          – savaş adı + tarih + yer (açılış/bölüm başlığı)
  alt_yazi        – komutan/yer alt yazısı (video üstüne bindirilir, saydam)
  ordu            – iki ordunun karşılaştırması: komutan, asker sayısı (aralık, sayarak belirir), birlik oranları
Görsel kimlik: koyu sinematik zemin (arka plan karesi bulanık + karartılmış, yavaş yakınlaşma), altın çizgi,
Cinzel başlık + EB Garamond metin (OFL lisanslı, ai_motor/yazitipi), ince giriş/çıkış animasyonları.
Kullanım: python bilgi_ekrani.py SPEC.json CIKTI.mp4   (alt_yazi için ARKA video verilirse üstüne bindirir)
"""
import json, math, os, subprocess, sys
import cairo
import numpy as np
from PIL import Image, ImageFilter

W, H, FPS = 1920, 1080, 30
ALTIN = (0.86, 0.71, 0.42)
KREM = (0.95, 0.91, 0.82)
KOYU = (0.05, 0.045, 0.04)
BASLIK_FONT, METIN_FONT = "Cinzel", "EB Garamond"
YT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yazitipi")


def yazitiplerini_kur():
    """Colab/Kaggle'da yazı tiplerini fontconfig'e tanıt (bir kez)."""
    hedef = os.path.expanduser("~/.fonts")
    os.makedirs(hedef, exist_ok=True)
    yeni = False
    for f in os.listdir(YT):
        if f.endswith(".ttf") and not os.path.exists(os.path.join(hedef, f)):
            import shutil
            shutil.copy(os.path.join(YT, f), hedef); yeni = True
    if yeni:
        subprocess.run("fc-cache -f", shell=True, capture_output=True)


def yumusak(t):          # 0..1 → yumuşak geçiş
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def ara(t, bas, sure):   # zaman penceresinde 0..1
    return yumusak((t - bas) / max(sure, 1e-6))


def zemin_yukle(yol, bulanik=6, karart=0.55):
    """Arka plan karesini (yapay zekâ üretimi kare/klip karesi) sinematik zemine çevirir."""
    if yol and os.path.exists(yol):
        if yol.lower().endswith((".mp4", ".mov", ".webm")):
            r = subprocess.run(f"ffmpeg -v error -ss 1 -i '{yol}' -frames:v 1 -f image2pipe -vcodec png -", shell=True, capture_output=True)
            import io
            im = Image.open(io.BytesIO(r.stdout)).convert("RGB")
        else:
            im = Image.open(yol).convert("RGB")
        im = im.resize((int(W * 1.12), int(H * 1.12)), Image.LANCZOS)
        if bulanik:
            im = im.filter(ImageFilter.GaussianBlur(bulanik))
        a = np.asarray(im).astype(np.float32) * (1 - karart)
    else:
        a = np.zeros((int(H * 1.12), int(W * 1.12), 3), np.float32) + np.array([18, 15, 12], np.float32)
    # vinyet
    hh, ww = a.shape[:2]
    yy, xx = np.mgrid[0:hh, 0:ww]
    v = 1 - 0.55 * (((xx - ww / 2) / (ww / 2)) ** 2 + ((yy - hh / 2) / (hh / 2)) ** 2) ** 1.2
    a = np.clip(a * np.clip(v, 0.25, 1)[..., None], 0, 255).astype(np.uint8)
    bgra = np.dstack([a[..., 2], a[..., 1], a[..., 0], np.full(a.shape[:2], 255, np.uint8)]).copy()
    return cairo.ImageSurface.create_for_data(memoryview(bgra), cairo.FORMAT_ARGB32, ww, hh), bgra


def metin(cr, s, x, y, boyut, font=METIN_FONT, renk=KREM, alfa=1.0, hiza="sol", kalin=False, aralik=0.0):
    cr.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if kalin else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(boyut)
    if aralik:                                    # harf aralığı (başlıklarda asil görünüm)
        genis = sum(cr.text_extents(c).x_advance for c in s) + aralik * (len(s) - 1)
    else:
        genis = cr.text_extents(s).x_advance
    x0 = x - genis / 2 if hiza == "orta" else (x - genis if hiza == "sag" else x)
    # hafif gölge
    for dx, dy, a in ((2, 3, 0.55 * alfa),):
        cr.set_source_rgba(0, 0, 0, a); cr.move_to(x0 + dx, y + dy); _yaz(cr, s, aralik)
    cr.set_source_rgba(*renk, alfa); cr.move_to(x0, y); _yaz(cr, s, aralik)
    return genis


def _yaz(cr, s, aralik):
    if not aralik:
        cr.show_text(s); return
    for c in s:
        cr.show_text(c); cr.rel_move_to(aralik, 0)


def cizgi(cr, x1, y, x2, alfa=1.0, kalin=2.0, ilerleme=1.0, merkezden=True):
    if ilerleme <= 0:
        return
    cr.set_source_rgba(*ALTIN, alfa); cr.set_line_width(kalin)
    if merkezden:
        m = (x1 + x2) / 2; d = (x2 - x1) / 2 * ilerleme
        cr.move_to(m - d, y); cr.line_to(m + d, y)
    else:
        cr.move_to(x1, y); cr.line_to(x1 + (x2 - x1) * ilerleme, y)
    cr.stroke()
    # uçlarda küçük elmas süs
    if ilerleme > 0.95 and merkezden:
        for xx in (x1 - 10, x2 + 10):
            cr.move_to(xx, y - 5); cr.line_to(xx + 5, y); cr.line_to(xx, y + 5); cr.line_to(xx - 5, y); cr.close_path(); cr.fill()


def buyuk(s):
    """Türkçe büyük harf (i→İ, ı→I); Python'un upper() i'yi I yapar."""
    return s.replace("i", "İ").replace("ı", "I").upper()


def sayi_bicim(n):
    return f"{int(round(n)):,}".replace(",", ".")


# ------------------------------------------------------------------ şablonlar
def kare_baslik(cr, t, S, sure):
    cikis = 1 - ara(t, sure - 0.8, 0.8)
    a1, a2, a3 = ara(t, 0.3, 1.2), ara(t, 0.9, 1.0), ara(t, 1.4, 1.0)
    cizgi(cr, W / 2 - 360, H / 2 - 95, W / 2 + 360, alfa=cikis, ilerleme=ara(t, 0.1, 1.2))
    metin(cr, buyuk(S.get("ust", "")), W / 2, H / 2 - 120, 30, METIN_FONT, ALTIN, a2 * cikis, "orta", aralik=6)
    metin(cr, buyuk(S["baslik"]), W / 2, H / 2 + 10 + 20 * (1 - a1), 104, BASLIK_FONT, KREM, a1 * cikis, "orta", True, aralik=4)
    cizgi(cr, W / 2 - 360, H / 2 + 55, W / 2 + 360, alfa=cikis, ilerleme=ara(t, 0.6, 1.2))
    metin(cr, S.get("alt", ""), W / 2, H / 2 + 115, 40, METIN_FONT, KREM, a3 * cikis * 0.92, "orta")


def kare_alt_yazi(cr, t, S, sure):
    cikis = 1 - ara(t, sure - 0.7, 0.7)
    x, y = 120, H - 170
    a = ara(t, 0.2, 0.9) * cikis
    # yarı saydam şerit
    g = cairo.LinearGradient(x - 40, 0, x + 900, 0)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.55 * a); g.add_color_stop_rgba(1, 0, 0, 0, 0)
    cr.set_source(g); cr.rectangle(x - 40, y - 70, 940, 120); cr.fill()
    cr.set_source_rgba(*ALTIN, a); cr.rectangle(x - 22, y - 58, 4, 96 * ara(t, 0.1, 0.6)); cr.fill()
    metin(cr, buyuk(S["ad"]), x + 30 * (1 - a), y - 8, 52, BASLIK_FONT, KREM, a, kalin=True, aralik=2)
    metin(cr, S.get("unvan", ""), x + 30 * (1 - a), y + 34, 30, METIN_FONT, ALTIN, ara(t, 0.6, 0.9) * cikis)


def kare_ordu(cr, t, S, sure):
    cikis = 1 - ara(t, sure - 0.8, 0.8)
    metin(cr, buyuk(S.get("baslik", "İKİ ORDU")), W / 2, 150, 58, BASLIK_FONT, KREM, ara(t, 0.1, 0.9) * cikis, "orta", True, aralik=5)
    cizgi(cr, W / 2 - 520, 185, W / 2 + 520, alfa=cikis, ilerleme=ara(t, 0.2, 1.0))
    # orta ayırıcı (dikey)
    cr.set_source_rgba(*ALTIN, 0.6 * cikis); cr.set_line_width(1.5)
    yy = ara(t, 0.4, 1.0)
    cr.move_to(W / 2, 250); cr.line_to(W / 2, 250 + 700 * yy); cr.stroke()
    for i, taraf in enumerate(S["taraflar"]):
        cx = W / 2 + (-1 if i == 0 else 1) * 440
        gec = 0.5 + i * 0.25
        a = ara(t, gec, 0.9) * cikis
        renk = tuple(taraf.get("renk", KREM))
        metin(cr, buyuk(taraf["ad"]), cx, 290, 50, BASLIK_FONT, renk, a, "orta", True, aralik=3)
        metin(cr, taraf.get("komutan", ""), cx, 345, 34, METIN_FONT, KREM, a * 0.9, "orta")
        # asker sayısı: aralık olarak sayarak belirir
        sayac = ara(t, gec + 0.4, 2.2)
        lo, hi = taraf["asker"]
        s_ = sayi_bicim(lo * sayac) + (" – " + sayi_bicim(hi * sayac) if hi != lo else "")
        metin(cr, s_, cx, 455, 72, BASLIK_FONT, ALTIN, a, "orta", True)
        metin(cr, taraf.get("asker_not", "asker (tahmini)"), cx, 500, 26, METIN_FONT, KREM, a * 0.75, "orta")
        # birlik oranları: çubuklar
        y0 = 580
        for j, (ad, oran) in enumerate(taraf.get("birlikler", [])):
            b = ara(t, gec + 0.9 + j * 0.15, 1.2)
            y = y0 + j * 78
            metin(cr, ad, cx - 300, y, 30, METIN_FONT, KREM, a * 0.95)
            metin(cr, f"%{int(round(oran * 100 * b))}", cx + 300, y, 30, METIN_FONT, ALTIN, a, "sag")
            cr.set_source_rgba(1, 1, 1, 0.12 * a); cr.rectangle(cx - 300, y + 14, 600, 10); cr.fill()
            cr.set_source_rgba(*renk, 0.9 * a); cr.rectangle(cx - 300, y + 14, 600 * oran * b, 10); cr.fill()
        for k, satir in enumerate(taraf.get("notlar", [])):
            metin(cr, "• " + satir, cx - 300, y0 + len(taraf.get("birlikler", [])) * 78 + 20 + k * 40, 27, METIN_FONT, KREM,
                  ara(t, gec + 1.8 + k * 0.2, 0.8) * cikis * 0.85)
    if S.get("kaynak"):
        metin(cr, S["kaynak"], W / 2, H - 50, 22, METIN_FONT, KREM, ara(t, 1.5, 1.0) * cikis * 0.6, "orta")


SABLON = {"baslik": kare_baslik, "alt_yazi": kare_alt_yazi, "ordu": kare_ordu}


def uret(S, cikti):
    yazitiplerini_kur()
    sure = float(S.get("sure", 7)); n = int(sure * FPS)
    saydam = S["sablon"] == "alt_yazi"
    zem = None if saydam else zemin_yukle(S.get("zemin"), S.get("bulanik", 6), S.get("karart", 0.55))
    yuz = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    arka = S.get("arka")                         # alt yazı: üstüne bindirilecek video
    if saydam and arka:
        k = (f"ffmpeg -v error -y -i '{arka}' -f rawvideo -pix_fmt bgra -s {W}x{H} -r {FPS} -i - "
             f"-filter_complex '[0:v]scale={W}:{H},fps={FPS},format=yuv420p[a];[1:v]format=rgba[b];[a][b]overlay=shortest=1' "
             f"-c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p -an '{cikti}'")
    else:
        k = (f"ffmpeg -v error -y -f rawvideo -pix_fmt bgra -s {W}x{H} -r {FPS} -i - "
             f"-c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p '{cikti}'")
    p = subprocess.Popen(k, shell=True, stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        cr = cairo.Context(yuz)
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        if zem:
            s_, _ = zem
            olc = 1.0 + 0.04 * (t / sure)          # yavaş yakınlaşma (Ken Burns)
            cr.save(); cr.translate(W / 2, H / 2); cr.scale(olc, olc)
            cr.translate(-s_.get_width() / 2, -s_.get_height() / 2)
            cr.set_source_surface(s_, 0, 0); cr.paint(); cr.restore()
            gir = ara(t, 0, 0.6) * (1 - ara(t, sure - 0.6, 0.6))   # siyahtan açılış/kapanış
            cr.set_source_rgba(0, 0, 0, 1 - gir); cr.paint()
        SABLON[S["sablon"]](cr, t, S, sure)
        yuz.flush()
        p.stdin.write(bytes(yuz.get_data()))
    p.stdin.close(); p.wait()
    return p.returncode == 0


if __name__ == "__main__":
    S = json.load(open(sys.argv[1]))
    ok = uret(S, sys.argv[2])
    print("BILGI_TAMAM" if ok else "BILGI_HATA", sys.argv[2])
