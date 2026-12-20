"""Faz-84 — sinematik klipler (fal Hailuo / Gemini Omni), karakter tutarlılığı, hikâye düzeni, altyazı stili."""
import base64
import json
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.anlatim import klip, uretim  # noqa: E402
from motor.orkestrasyon import maliyet  # noqa: E402


def _test_klibi(yol: Path, sn=2):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=320x568:rate=24:duration={sn}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(yol)], check=True)


def test_saglayici_fal_oncelikli(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.delenv("FAL_KEY", raising=False)
    assert klip.saglayici() == ("gemini", "g")
    monkeypatch.setenv("FAL_KEY", "f")
    assert klip.saglayici() == ("fal", "f")
    monkeypatch.delenv("FAL_KEY")
    monkeypatch.delenv("GEMINI_API_KEY")
    assert klip.saglayici() is None


def test_fal_kuyruk_akisi(tmp_path):
    maliyet.baslat([])
    r = tmp_path / "r.png"
    r.write_bytes(b"\x89PNG....")
    cagri = []

    def istek(yontem, url, anahtar, govde=None):
        cagri.append((yontem, url))
        if yontem == "POST":
            assert govde["resolution"] == "512P" and govde["image_url"].startswith("data:image/png;base64,")
            return {"status_url": "https://q/s", "response_url": "https://q/r"}
        if url.endswith("/s"):
            return {"status": "COMPLETED"} if len(cagri) > 2 else {"status": "IN_PROGRESS"}
        return {"video": {"url": "https://v/x.mp4"}}
    y = klip.uret(r, "hareket", tmp_path / "k.mp4", "anahtar", istek=istek,
                  indir=lambda u, p: p.write_bytes(b"mp4"), uyku=lambda s: None, kalite="ekonomik")
    assert y["sure_sn"] == 6 and (tmp_path / "k.mp4").read_bytes() == b"mp4"
    assert maliyet.aktif().ozet()["toplam"]["usd"] == pytest.approx(0.017 * 6, abs=1e-3)


def test_gemini_omni_yaniti_cozulur(tmp_path):
    maliyet.baslat([])
    k = tmp_path / "kaynak.mp4"
    _test_klibi(k, 3)
    r = tmp_path / "r.jpg"
    r.write_bytes(b"\xff\xd8 jpg")

    def istek(govde):
        assert govde["model"] == "gemini-omni-1.1-flash" and govde["response_format"]["resolution"] == "720p"
        assert govde["input"][0]["mime_type"] == "image/jpeg"
        return {"steps": [{"type": "model_output", "content": [
            {"type": "video", "mime_type": "video/mp4", "data": base64.b64encode(k.read_bytes()).decode()}]}]}
    y = klip.uret(r, "x", tmp_path / "o.mp4", "g", istek=istek, saglayici_ad="gemini", kalite="iyi", oran="16:9")
    assert y["sure_sn"] == pytest.approx(3, abs=0.2)
    assert maliyet.aktif().ozet()["toplam"]["usd"] == pytest.approx(0.30, abs=0.03)


def test_klip_secimi_butce_ve_oncelik(tmp_path, monkeypatch):
    monkeypatch.delenv("KLIP_KALITE", raising=False)
    sahneler = [{"tur": "gorsel", "dosya": "a"}, {"tur": "gorsel", "dosya": "b", "hareket": True},
                {"tur": "kanca", "dosya": "k"}, {"tur": "gorsel", "dosya": "c"}, {"tur": "harita"}]
    sen = {"sahneler": sahneler}
    istenen = []

    def uret_fn(resim, istem, ham, anahtar, kalite, saglayici_ad, oran, **_):
        istenen.append((str(resim), kalite, oran))
        _test_klibi(ham, 1)
    monkeypatch.setattr(klip, "KLIP_SN", {"shorts": 12})
    notlar = klip.klipleri_uret(sen, "shorts", tmp_path, 180, 320, anahtar="f", uret_fn=uret_fn)
    assert notlar == []
    assert sorted(istenen) == sorted([("k", "ekonomik", "9:16"), ("b", "ekonomik", "9:16")])   # kanca + hareket
    assert sahneler[2]["klip"] and sahneler[2]["klip_sn"] == pytest.approx(1.5, abs=0.2)   # ağır çekim ×1,5
    assert "klip" not in sahneler[0]


def test_klip_hatasi_sahneyi_resim_birakir(tmp_path):
    sen = {"sahneler": [{"tur": "kanca", "dosya": "k"}]}

    def uret_fn(*a, **k):
        raise klip.KlipHatasi("HTTP 402: bakiye")
    notlar = klip.klipleri_uret(sen, "shorts", tmp_path, 180, 320, anahtar="f", uret_fn=uret_fn)
    assert "klip" not in sen["sahneler"][0] and "402" in notlar[0]


def test_klip_sahnesi_render(tmp_path):
    pytest.importorskip("cairo")
    from motor.anlatim import video
    k = tmp_path / "k.mp4"
    _test_klibi(k, 1)
    hazir = tmp_path / "h.mp4"
    klip.hazirla(k, hazir, 180, 320)
    r = video.render([{"spec": {"tur": "kanca", "klip": str(hazir), "vurgu_metni": "deneme", "dosya": None}, "sure": 2.0},
                      {"spec": {"tur": "alinti", "metin": "söz", "kaynak": "k"}, "sure": 1.0}],
                     tmp_path / "v.mp4", 180, 320, 30)
    assert r["kare"] >= 85 and (tmp_path / "v.mp4").stat().st_size > 1000


def test_karakter_referansi_sahneye_verilir(tmp_path):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (16, 16)).save(buf, "PNG")
    cagri = []

    class U:
        def uret(self, istem, oran, referanslar=None):
            cagri.append((istem[:40], bool(referanslar)))
            return {"veri": buf.getvalue()}
    sen = {"_dikey": True, "karakterler": [{"ad": "Turco", "tarif": "old janissary, grey beard"}],
           "sahneler": [{"tur": "kanca", "gorsel_istemi": "x", "karakter": "Turco", "anlatim": []},
                        {"tur": "gorsel", "gorsel_istemi": "y", "anlatim": [{"metin": "a"}]}]}
    uretim.gorselleri_uret(sen, "k", tmp_path, 5, uretici=U())
    assert cagri[0][0].startswith("Character reference portrait") and not cagri[0][1]
    assert cagri[1][1] is True and cagri[2][1] is False


def test_hikaye_duzeni_shorts_cogu_sahne():
    s = {"sahneler": [{"tur": t, "anlatim": [{"metin": "k " * 10, "kartlar": []}]}
                      for t in ["kanca", "harita", "harita", "harita", "harita", "harita"]]}
    assert any("kurgu düzeni: gorsel" in x for x in uretim.duzen_denetle(s["sahneler"], "shorts"))   # %17 resim
    for i in (1, 2, 3):
        s["sahneler"][i]["tur"] = "gorsel"   # %67 sahne / %33 harita → harita az
    assert any("kurgu düzeni: harita" in x for x in uretim.duzen_denetle(s["sahneler"], "shorts"))
    s["sahneler"][2]["tur"] = s["sahneler"][3]["tur"] = "harita"   # Faz-90: %33 sahne / %67 harita → geçerli
    assert uretim.duzen_denetle(s["sahneler"], "shorts") == []


def test_altyazi_vurgu():
    assert uretim.vurgulu("İkinci Viyana kuşatması".split()) == "ikinci {\\c&H28D7FF&}viyana{\\c&HFFFFFF&} kuşatması"


def test_maliyet_klip_fiyatlari():
    f = maliyet.baslat([])
    f.klip("klip", "fal-ai/minimax/hailuo-02/standard/image-to-video:ekonomik", 6)
    f.klip("klip", "fal-ai/minimax/hailuo-02/standard/image-to-video:iyi", 6)
    f.klip("klip", "gemini-omni:ekonomik", 8)
    assert f.ozet()["toplam"]["usd"] == pytest.approx(6 * 0.017 + 6 * 0.045 + 8 * 0.034, abs=1e-3)
    json.dumps(f.ozet())


def test_kisa_rota_tek_isaret_ve_yakin_sehirler_tekrarlanmaz():
    cairo = pytest.importorskip("cairo")
    from motor.anlatim import sahneler as sh
    spec = {"tur": "harita", "yil": 1632, "kamera": {"merkez": [29.0, 41.0], "genislik_km": 8},
            "sehirler": [{"ad": "Galatax", "konum": [28.974, 41.025]}, {"ad": "Uskudarx", "konum": [29.015, 41.023]}],
            "rotalar": [{"yol": ["Galatax", "Uskudarx"], "ikon": "atli", "etiket": "3.358 metre"}]}
    h = sh.sahne(spec, 270, 480, 4.0)
    assert h.k_bas["genislik_km"] >= sh.ENKUCUK_KM
    h.ciz(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 270, 480)), 3.5)   # çökmez; tek işaret çizilir


def test_kanca_metni_ust_bolgede():
    from motor.anlatim import sahneler as sh
    k = sh.Sahne({"tur": "kanca"}, 1080, 1920, 3.0)
    assert k.kanca_y() < 1920 * 0.3


def test_klip_orani_sahne_surelerine_gore(tmp_path):
    sahneler = [{"tur": "kanca", "dosya": "k"}, {"tur": "gorsel", "dosya": "a", "hareket": True},
                {"tur": "harita"}, {"tur": "gorsel", "dosya": "b"}, {"tur": "gorsel", "dosya": "c"}]
    sureler = [6.0, 16.0, 10.0, 8.0, 8.0]
    istenen = []

    def uret_fn(resim, istem, ham, anahtar, sure=6, **_):
        istenen.append((str(resim), sure))
        _test_klibi(ham, 1)
    klip.klipleri_uret({"sahneler": sahneler}, "shorts", tmp_path, 180, 320, anahtar="f", uret_fn=uret_fn,
                       sahne_sureleri=sureler, hedef_sn=0.30 * sum(sureler))
    assert istenen == [("k", 6), ("a", 10)]   # 6 + 15 sn ekran ≥ %30 × 48 = 14,4 sn; uzun sahneye 10 sn klip
