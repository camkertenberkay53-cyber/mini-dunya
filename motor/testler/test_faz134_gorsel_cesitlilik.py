"""Faz-134: görsel çeşitlilik ve kalite — bayrak dolgusu yakın planda soluklaşır, video başına harita teması döner,
aynı kadraj art arda üç sahne olmaz, bitmiş görüntüde tekrar ölçülür."""
import json
import subprocess

import numpy as np
from shapely.geometry import box

from motor.anlatim import cizim as z
from motor.anlatim import gorsel_denetim as gd
from motor.anlatim import uretim as u
from motor.anlatim import yaolsaydi as yo


class Iz:
    def __init__(self, olcek):
        self.o = olcek

    def p(self, x, y):
        return x * self.o, -y * self.o


def test_bayrak_dolgusu_yakin_planda_soluklasir():
    d = yo.Dunya.__new__(yo.Dunya)
    d.w, d.h = 1920, 1080
    ulke = box(0, 0, 10, 5)
    assert d._yakin_soluklugu(Iz(100), ulke) == 1.0          # ülke ekrana sığıyor (1000 px)
    assert d._yakin_soluklugu(Iz(1000), ulke) == 0.15        # ülkenin içine girilmiş (10000 px)


def test_temalar_doner_ve_farkli():
    try:
        renkler = {ad: z.TEMALAR[ad]["kara"] for ad in z.TEMA_SIRASI}
        assert len(set(renkler.values())) == len(z.TEMA_SIRASI)
        assert z.tema_uygula("gece") == "gece" and z.RENK["kara"] == z.TEMALAR["gece"]["kara"]
        assert z.tema_uygula("yok") == "parsomen" and z.RENK["kara"] == z.TEMALAR["parsomen"]["kara"]
    finally:
        z.tema_uygula("parsomen")


def test_video_sirasi(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"a": {"durum": "yuklendi"}, "b": {"durum": "hata"}, "c": {"durum": "yuklendi"}}))
    assert u.video_sirasi(p) == 2
    assert u.video_sirasi(tmp_path / "yok.json") == 0


def test_ayni_kadraj_uc_sahne_art_arda_hata():
    k = {"kamera": {"merkez": [-84.0, 39.8], "genislik_km": 900}}
    sahneler = [dict(k), dict(k), dict(k), {"kamera": {"merkez": [-75.7, 36.0], "genislik_km": 300}}]
    h = u.kadraj_tekrari(sahneler)
    assert len(h) == 1 and "sahne 3" in h[0]
    assert u.kadraj_tekrari([dict(k), {"kamera": {"merkez": [-84, 39.8], "genislik_km": 4000}}, dict(k)]) == []
    assert any("belge" in x for x in u.kadraj_tekrari([{"belge": {"x": 1}}, {"belge": {"y": 2}}]))
    assert "GÖRSEL ÇEŞİTLİLİK" in u.GORSEL_CESITLILIK


def test_tekrar_olcumu(tmp_path):
    parca, dongu = tmp_path / "p.mp4", tmp_path / "d.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x90:d=2", "-pix_fmt", "yuv420p",
                    str(parca)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "11", "-i", str(parca), "-c", "copy", str(dongu)],
                   check=True)
    assert gd.olc(dongu, "shorts")["tekrar_orani"] > gd.TEKRAR_EN_COK["shorts"]   # aynı 2 sn 12 kez
    oz = gd.ozet(np.random.default_rng(1).integers(0, 255, (20, 8, 9), dtype=np.uint8))
    assert gd.tekrar_orani(oz, 1.5, 6) < 0.1


def test_kalite_kapisi_tekrar():
    sen = {"sahneler": [{"tur": "harita"}]}
    h = u.kalite_kapisi({"format": "uzun", "gorsel_tekrar": {"tekrar_orani": 0.5}, "ses_motoru": ["gemini"]}, sen)
    assert any("görüntü tekrarı" in x for x in h)
    h = u.kalite_kapisi({"format": "uzun", "gorsel_tekrar": {"tekrar_orani": 0.1}, "ses_motoru": ["gemini"]}, sen)
    assert not any("görüntü tekrarı" in x for x in h)
