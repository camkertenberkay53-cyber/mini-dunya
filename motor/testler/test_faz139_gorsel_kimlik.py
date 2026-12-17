"""Faz-139: görsel kimlik üreteci — palet, yazı tipi kiti, geçiş, kamera dili, doku; tekrar etmeyen birleşim."""
import colorsys

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import gorsel_kimlik as gk
from motor.anlatim import video


def test_birlesim_son_10_videoda_tekrar_etmez_ve_oncekinden_farkli():
    onceki = []
    for i in range(14):
        b = gk.sec("tarih", f"s-2026-12-{i:02d}-konu", onceki)
        assert gk._anahtar(b) not in {gk._anahtar(x) for x in onceki[-gk.SON:]}
        if onceki:
            p = onceki[-1]
            fark = sum(b[k] != p[k] for k in ("yazi", "gecis", "kamera", "doku"))
            assert fark + (gk._aile(b["palet"]) != gk._aile(p["palet"]) or b["palet"].startswith("uret")) >= 3
        onceki.append(b)
    assert gk.sec("dunya", "x")["yazi"] in gk.EKSENLER["dunya"]["yazi"]
    assert gk.sec("tarih", "ayni") == gk.sec("tarih", "ayni")   # aynı görev aynı kimlik


def test_uretilen_palet_okunur_ve_morsuz():
    for t in range(60):
        p = z.palet_uret(t)
        h, l_deniz, _ = colorsys.rgb_to_hls(*p["deniz_ust"])
        _, l_kara, _ = colorsys.rgb_to_hls(*p["kara"])
        assert 0.42 <= h <= 0.64                       # deniz mora kaymaz
        assert abs(l_kara - l_deniz) >= 0.08            # kara ile deniz ayrışır


def test_yazi_kitleri_turkce_ve_sifirlama():
    try:
        for ad in gk.EKSENLER["tarih"]["yazi"] + gk.EKSENLER["dunya"]["yazi"]:
            z.yazi_kiti_uygula(ad)
            for tur in ("baslik", "kalin", "orta", "duz", "italik", "serif", "donem"):
                s = z.yazi("ĞÜŞİÖÇ ğüşıöç", 40, tur)
                assert s.get_width() > 100
    finally:
        gk.sifirla()
    assert str(z.YAZI["kalin"]).endswith("Poppins-Bold.ttf") and not z.YAZI_AGIRLIK


def test_gecisler_ve_dokular_cizilir():
    w, h = 90, 160
    yeni = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(yeni); c.set_source_rgb(1, 0, 0); c.paint()
    eski = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(eski); c.set_source_rgb(0, 0, 1); c.paint()
    try:
        for g in video.GECISLER:
            video.ayarla({"gecis": g})
            for p, beklenen in ((0.02, "mavi"), (0.98, "kirmizi")):   # başta eski (mavi), sonda yeni (kırmızı)
                out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
                video._gecis(cairo.Context(out), yeni, eski, w, h, p, 3)
                a = np.frombuffer(out.get_data(), np.uint8).reshape(h, w, 4)
                baskin = "kirmizi" if a[:, :, 2].mean() > a[:, :, 0].mean() else "mavi"   # BGRA
                assert baskin == beklenen, (g, p)
        for d in video.DOKULAR:
            video.ayarla({"doku": d})
            out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
            video._doku_ciz(cairo.Context(out), video._dokular(w, h), w, h, 5, 30)
        for k in video.KAMERA_DILLERI:
            video.ayarla({"kamera": k})
            o, dx, dy = video._kamera_olcegi(2.0, 4.0)
            assert 1.0 <= o <= 1.04 and abs(dx) < 0.01 and abs(dy) < 0.01
    finally:
        video.ayarla(None)
    assert video.DIL["gecis"] == "capraz" and video.DIL["kamera"] == "sabit"


def test_varsayilan_temada_zemin_degismez():
    z.tema_uygula("parsomen")
    assert z.zemin_renkleri((0.1, 0.1, 0.1), (0.2, 0.2, 0.2)) == ((0.1, 0.1, 0.1), (0.2, 0.2, 0.2))
    try:
        z.tema_uygula("uret:42")
        u_, a_ = z.zemin_renkleri((0.1, 0.1, 0.1), (0.2, 0.2, 0.2))
        assert u_ != (0.1, 0.1, 0.1) and max(u_) < 0.35   # koyu kalır (açık yazı okunur)
    finally:
        z.tema_uygula("parsomen")
