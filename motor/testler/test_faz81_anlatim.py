"""Faz-81 — anlatım biçimi: senaryo kapısı, zamanlama, altyazı, sahne çizimi, iş akışı bağlantıları (ağsız)."""
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.anlatim import uretim as u  # noqa: E402

ARA = {"kartlar": [{"id": "C1", "guven": "dogrulanmis", "iddia": "1516 Mercidabık"},
                   {"id": "C2", "guven": "tartismali", "iddia": "toplar belirleyici"}]}


def _sen(n_kelime=110, ilk="kanca"):
    """Düzenli örnek (Faz-88 düzeni): yarısı sinematik sahne, yarısı harita."""
    metin = " ".join(["kelime"] * (n_kelime // 6))
    turler = [ilk, "harita", "gorsel", "harita", "harita"]   # Faz-90: ~%60 harita, ~%40 sahne
    return {"sahneler": [{"tur": t, "anlatim": [{"metin": metin, "kartlar": [], "anlam": "tanim"}],
                          **({"rotalar": [{"yol": ["İstanbul", "Bursa"]}]} if t == "harita" else {})} for t in turler]}


def test_senaryo_kapisi_gecerli():
    assert u.senaryo_denetle(_sen(), ARA, "shorts") == []


def test_kurgu_duzeni_yarisi_resim_yarisi_harita():
    s = _sen()
    for x in s["sahneler"][1:]:
        x["tur"] = "harita"          # resim yalnız kanca → resim payı düşük
    h = u.senaryo_denetle(s, ARA, "shorts")
    assert any("kurgu düzeni: gorsel" in x for x in h)
    s = _sen()
    s["sahneler"][1]["tur"] = s["sahneler"][3]["tur"] = "kart"   # infografik fazla
    assert any("kurgu düzeni: infografik" in x for x in u.senaryo_denetle(s, ARA, "shorts"))


def test_sayili_cumle_kart_istemeli_ve_bilinmeyen_kart_yakalanir():
    s = _sen()
    s["sahneler"][0]["anlatim"] = [{"metin": "1516'da ordu yürüdü", "kartlar": []},
                                   {"metin": "bir şey", "kartlar": ["C9"]}]
    h = u.senaryo_denetle(s, ARA, "shorts")
    assert any("kaynak kartı" in x for x in h) and any("bilinmeyen kart" in x for x in h)


def test_gecersiz_tur_ve_tekrar_eden_tur():
    s = {"sahneler": [{"tur": "harita", "anlatim": [{"metin": "a b c", "kartlar": []}]}] * 4
         + [{"tur": "video", "anlatim": [{"metin": "a", "kartlar": []}]}]}
    h = u.senaryo_denetle(s, ARA, "shorts", bolum_mu=True)
    assert any("üst üste" in x for x in h) and any("geçersiz" in x for x in h)


def test_kaynaksiz_cumleler_atilir_uydurma_yayinlanmaz():
    s = {"sahneler": [{"tur": "harita", "anlatim": [{"metin": "1516'da", "kartlar": []}]},
                      {"tur": "kart", "anlatim": [{"metin": "1516 Mercidabık", "kartlar": ["C1"]},
                                                  {"metin": "x", "kartlar": ["C7"]}]}]}
    out = u._kaynaksizlari_at(s, ARA)
    assert len(out["sahneler"]) == 1 and [c["metin"] for c in out["sahneler"][0]["anlatim"]] == ["1516 Mercidabık"]


def test_onarim_turu_gemini_ikinci_yanitini_kullanir():
    kotu = {"sahneler": [{"tur": "harita", "anlatim": [{"metin": "1516", "kartlar": []}]}]}
    iyi = _sen()

    class G:
        n = 0

        def tamamla(self, istem, adim, baglam):
            G.n += 1
            return json.dumps(kotu if G.n == 1 else iyi)
    s = u.senaryo_uret(G(), "konu", ARA, "shorts")
    assert G.n == 2 and s == iyi


def test_zamanlama_sahne_sureleri_toplami_ve_sira():
    cs = [{"id": "S1", "sahne": 0}, {"id": "S2", "sahne": 0}, {"id": "S3", "sahne": 1}]
    sureler = {"S1": {"sure_sn": 2.0}, "S2": {"sure_sn": 1.0}, "S3": {"sure_sn": 3.0}}
    cs, ss = u.zamanla(cs, sureler, 2)
    assert cs[0]["bas"] < cs[1]["bas"] < cs[2]["bas"]
    assert ss[0] == pytest.approx(cs[2]["bas"]) and ss[1] > 3.0
    assert sum(ss) == pytest.approx(cs[2]["bas"] + 3.0 + u.CUMLE_ARASI + 0.8)


def test_altyazi_ass_ve_srt(tmp_path):
    cs = [{"metin": "Bir yıldan kısa sürede bir imparatorluk nasıl silinir?", "bas": 0.3, "sure": 3.0}]
    u.altyazi(cs, 1080, 1920, tmp_path / "a.ass", tmp_path / "a.srt")
    ass = (tmp_path / "a.ass").read_text()
    assert "Style: A,Poppins" in ass and ass.count("Dialogue:") == 3 and "imparatorluk" in ass   # Faz-84 stili
    assert "00:00:00,300 --> 00:00:03,300" in (tmp_path / "a.srt").read_text()


def test_tum_sahne_turleri_cizilir():
    cairo = pytest.importorskip("cairo")
    from motor.anlatim import sahneler as sh
    specler = [{"tur": "kart", "kart_basligi": "Vergi", "ogeler": [{"ikon": "altin", "etiket": "Altın"}]},
               {"tur": "zaman", "olaylar": [{"yil": 1516, "etiket": "Mercidabık", "ikon": "savas"}]},
               {"tur": "karsilastirma", "ogeler": [{"etiket": "A", "deger": 2}, {"etiket": "B", "deger": 1}]},
               {"tur": "alinti", "metin": "Söz", "kaynak": "Kaynak"}]
    for sp in specler:
        s = sh.sahne(sp, 270, 480, 3.0)
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 270, 480)
        for t in (0.0, 1.5, 2.9):
            s.ciz(cairo.Context(srf), t)


def test_sifir_olcekli_yuzey_hata_vermez():
    cairo = pytest.importorskip("cairo")
    from motor.anlatim import cizim as z
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 50, 50)
    z.yuzey_ciz(cairo.Context(srf), z.rozet("savas", 30), 25, 25, 1.0, 0.0)


def test_sehir_konumu_ve_bilinmeyen_yer():
    from motor.anlatim import cografya as cg
    assert cg.sehir_konumu("Malatya") == (38.31, 38.35)
    assert cg.sehir_konumu("Uydurmaköy", konum=[30.0, 40.0]) == (30.0, 40.0)


def test_is_akislari_bagli():
    oy = (KOK / ".github/workflows/otonom_yayin.yml").read_text()
    assert "anlatim_uret.yml" in oy and 'gorsel_motoru }}" = "anlatim"' in oy
    au = (KOK / ".github/workflows/anlatim_uret.yml").read_text()
    assert "python3 -u -m motor.anlatim.uretim uret" in au and "motor.studyo.yayin_isi" in au
    assert "secrets.YOUTUBE_CLIENT_ID || secrets.YT_CLIENT_ID" in au
    import yaml
    t = yaml.safe_load((KOK / "yayin_takvimi.yaml").read_text())
    assert t["otomatik"]["gorsel_motoru"] == "anlatim"
    req = (KOK / "requirements-anlatim.txt").read_text().split()
    assert {"pycairo", "shapely", "cairosvg"} <= set(req)
    assert "pycairo" not in (KOK / "requirements.txt").read_text().split()   # diğer iş akışları cairo derlemez
    assert "requirements-anlatim.txt" in au


def test_atif_aciklamaya_eklenir():
    src = (KOK / "motor/studyo/youtube_yukle.py").read_text()
    assert 'senaryo.get("atif")' in src
    assert "GPL-3.0" in __import__("motor.anlatim.cografya", fromlist=["ATIF"]).ATIF


def test_kanca_ilk_sahne_zorunlu_ve_tek():
    s = _sen(ilk="gorsel")
    h = u.senaryo_denetle(s, ARA, "shorts")
    assert any("ilk sahnesi 'kanca'" in x for x in h)
    s["sahneler"][0]["tur"] = "kanca"
    s["sahneler"][2]["tur"] = "kanca"
    h = u.senaryo_denetle(s, ARA, "shorts")
    assert any("yalnız ilk sahne" in x for x in h)


def test_gorsel_onceligi_kanca_sonra_madalyon_ve_sinir(tmp_path):
    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (120, 80, 40)).save(buf, "PNG")

    class U:
        istekler = []

        def uret(self, istem, oran):
            U.istekler.append(oran)
            return {"veri": buf.getvalue()}
    sen = {"_dikey": True, "sahneler": [
        {"tur": "kanca", "gorsel_istemi": "a", "anlatim": []},
        {"tur": "gorsel", "gorsel_istemi": "c", "anlatim": [{"metin": "x"}]},
        {"tur": "harita", "madalyonlar": [{"yer": "Kahire", "gorsel_istemi": "b"}], "anlatim": []}]}
    notlar = u.gorselleri_uret(sen, "konu", tmp_path, 2, uretici=U())
    assert U.istekler == ["9:16", "1:1"]                       # kanca → madalyon; sınır 2
    assert sen["sahneler"][0]["dosya"] and sen["sahneler"][2]["madalyonlar"][0]["dosya"]
    assert sen["sahneler"][1]["tur"] == "kart"                 # resmi yok, önceki harita yok → kart
    assert any("sınır" in n for n in notlar)


def test_kanca_ve_madalyonlu_harita_cizilir(tmp_path):
    cairo = pytest.importorskip("cairo")
    from PIL import Image
    from motor.anlatim import sahneler as sh
    r = tmp_path / "r.png"
    Image.new("RGB", (300, 500), (150, 90, 40)).save(r)
    for sp in ({"tur": "kanca", "dosya": str(r), "vurgu_metni": "1 yılda yok oldu"},
               {"tur": "kanca", "vurgu_metni": "resimsiz"}):
        k = sh.sahne(sp, 270, 480, 2.0)
        for t in (0.0, 0.1, 0.5, 1.9):
            k.ciz(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 270, 480)), t)
    hs = sh.Harita.__new__(sh.Harita)
    hs.u, hs.w, hs.h, hs.dikey = 0.25, 270, 480, True
    cx, cy = hs._madalyon_yeri(135, 300, 75, [])
    assert 0 < cx < 270 and 330 * 0.25 < cy < 480 * 0.67


def test_yaziyla_yil_yakalanir_ve_kaynaksizsa_atilir():
    s = {"sahneler": [{"tur": "kanca", "anlatim": [{"metin": "Bin beş yüz on altı yılında sefer başladı", "kartlar": []}]}]}
    assert any("yazıyla" in x for x in u.senaryo_denetle(s, ARA, "shorts", bolum_mu=True))
    assert u._kaynaksizlari_at(s, ARA)["sahneler"] == []


def test_uzunda_kanca_disi_resimler_ekonomik_modelle(tmp_path):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (32, 32)).save(buf, "PNG")
    kim = []

    class U:
        def __init__(self, ad):
            self.ad = ad

        def uret(self, istem, oran):
            kim.append(self.ad)
            return {"veri": buf.getvalue()}
    sen = {"_dikey": False, "sahneler": [{"tur": "kanca", "gorsel_istemi": "a", "anlatim": []},
                                         {"tur": "gorsel", "gorsel_istemi": "b", "anlatim": [{"metin": "x"}]}]}
    u.gorselleri_uret(sen, "k", tmp_path, 5, uretici=U("ana"), ekonomik=True, uretici_ekonomik=U("eko"))
    assert kim == ["ana", "eko"]
