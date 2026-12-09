"""Faz-96 — 'Ya Olsaydı? / Dünyanın En…' kanalı: uydu haritası sahnesi, senaryo kapısı, gündem slotu (ağsız)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import cairo
import pytest
from PIL import Image

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.anlatim import dunya_istem  # noqa: E402
from motor.anlatim import yaolsaydi as yo  # noqa: E402
from motor.studyo import gundem  # noqa: E402
from motor.studyo import kuyruk_yoneticisi as kq  # noqa: E402


@pytest.fixture(autouse=True)
def agsiz(monkeypatch, tmp_path):
    from shapely.geometry import box
    doku = tmp_path / "doku.jpg"
    Image.new("RGB", (720, 360), (30, 80, 140)).save(doku)
    monkeypatch.setenv("UYDU_DOKU", str(doku))
    yo.doku_yolu.cache_clear()
    yo._doku.cache_clear()
    monkeypatch.setattr(yo, "ulke_verisi", lambda: {"TR": {"geo": box(26, 36, 45, 42), "ad": "Türkiye"},
                                                    "GB": {"geo": box(-6, 50, 2, 58), "ad": "Birleşik Krallık"},
                                                    "RU": {"geo": box(30, 45, 180, 75), "ad": "Rusya"}})

    def bayrak(iso, boy):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, boy, boy)
        c = cairo.Context(s)
        c.set_source_rgb(0.8, 0.1, 0.1)
        c.paint()
        return s
    monkeypatch.setattr(yo, "bayrak", bayrak)
    monkeypatch.setattr(yo, "bayrak_rengi", lambda iso: (0.8, 0.1, 0.1))


def test_dunya_sahnesi_butun_ogelerle_cizilir():
    spec = {"tur": "dunya", "etiket": "TAKAS | TÜRK – İNGİLİZ", "baslik": "Yer değiştirseler?",
            "ulkeler": [{"iso": "TR"}, {"iso": "GB"}], "tasi": {"iso": "GB", "hedef": [35, 39]},
            "toplar": [{"iso": "TR", "konum": [33, 39], "ifade": "kizgin", "sapka": "asker"}],
            "oklar": [{"yol": [[30, 40], [35, 41], [40, 40]], "ikon": "tank"}],
            "noktalar": [{"konum": [143.2, 63.46], "etiket": "Oymyakon", "deger": "-71,2 °C", "ikon": "kar"}],
            "rozetler": [{"ikon": "insan", "deger": "500", "konum": [40, 38]}],
            "sira": {"no": 3, "baslik": "Filipinler", "alt": "yıllık deprem", "deger": "1471"},
            "takvim": {"bas": 1, "son": 70, "etiket": "GÜN"}, "carpisma": [40, 40], "_cumle_anlari": [0.0, 1.5, 3.0]}
    s = yo.Dunya(spec, 270, 480, 5.0)
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 270, 480)
    for t in (0.0, 0.05, 1.0, 2.5, 4.9):
        s.ciz(cairo.Context(srf), t)


def test_otomatik_kadraj_ulke_ve_tasimayi_icine_alir():
    k = yo.Dunya._otomatik_kadraj({"ulkeler": [{"iso": "TR"}], "tasi": {"iso": "TR", "hedef": [140, 63]}}, 1080, 1920)
    assert 60 < k["merkez"][0] < 110 and k["genislik_km"] > 5000


def test_dunya_kapisi():
    iyi = [{"tur": "dunya", "baslik": "x", "etiket": "A | B", "ulkeler": [{"iso": "TR"}],
            "toplar": [{"iso": "TR", "konum": [33, 39]}], "anlatim": [{"metin": "a"}, {"metin": "b"}]}]
    assert [x for x in dunya_istem.denetle(iyi, "shorts") if "farklı animasyon tekniği" not in x] == []
    assert any("farklı animasyon tekniği" in x for x in dunya_istem.denetle(iyi, "shorts"))   # Faz-111
    kotu = [{"tur": "kart", "anlatim": [{"metin": "a"}]},
            {"tur": "dunya", "ulkeler": [{"iso": "XX"}], "anlatim": [{"metin": "a"}, {"metin": "b"}]}]
    h = " | ".join(dunya_istem.denetle(kotu, "shorts"))
    assert "geçersiz" in h and "ilk sahne 'dunya'" in h and "baslik" in h and "ISO" in h and "tek öğe" in h


def test_gundem_slotu_ve_uzun_gunleri():
    t = kq.takvim_oku(KOK / "kanallar/yo/yayin_takvimi.yaml")
    t["otomatik"]["acik"] = True
    h = kq.havuz_oku(KOK / "kanallar/yo/konu_havuzu.yaml")
    gs = kq.birlestir(t, {}, h, datetime(2026, 12, 8, 6, tzinfo=timezone.utc))
    gun = [g for g in gs if g["yayin_tarihi_saati"].startswith("2026-12-08")]
    kisa = [g for g in gun if g["mod"] == "shorts"]
    assert len(kisa) == 3 and kisa[0]["konu"] == "@gundem" and kisa[1]["konu"] != "@gundem"
    uzun = {g["yayin_tarihi_saati"][:10] for g in gs if g["mod"] != "shorts"}
    assert uzun and all(datetime.fromisoformat(d).isoweekday() in (2, 5) for d in uzun)   # Salı + Cuma belgesel


def test_gundem_rss_ve_konu_secimi(monkeypatch):
    rss = b"""<?xml version="1.0"?><rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
    <item><title>japonya</title><ht:approx_traffic>10K+</ht:approx_traffic>
    <ht:news_item><ht:news_item_title>Japonya'da deprem</ht:news_item_title></ht:news_item></item></channel></rss>"""

    def getir(url, zaman_asimi=20):
        if "trends" in url:
            return rss
        return b'{"items": [{"articles": [{"article": "Oymyakon", "views": 900}]}]}'
    assert gundem.trendler(getir)[0]["baslik"] == "japonya"
    from motor.anlatim import uretim
    istemler = []
    monkeypatch.setattr(uretim, "_gemini_json", lambda g, istem, adim, b: istemler.append(istem) or
                        {"konu": "Japonya aslında ne kadar uzun", "gundem": "japonya"})
    r = gundem.konu_sec(object(), ["Eski konu"], getir)
    assert r["konu"] == "Japonya aslında ne kadar uzun" and "Oymyakon" in istemler[0] and "Eski konu" in istemler[0]
    r = gundem.konu_sec(object(), ["Japonya aslında ne kadar uzun"], getir)   # tekrar → yok
    assert r["konu"] is None


def test_dogrulama_celisen_cumleyi_duzeltir_desteksizi_cikarir(monkeypatch):
    from motor.anlatim import uretim
    sen = {"sahneler": [{"tur": "dunya", "anlatim": [{"metin": "2023'te İspanya birinci oldu."}, {"metin": "Sence?"}]},
                        {"tur": "dunya", "anlatim": [{"metin": "Uydurma rekor."}]}]}
    monkeypatch.setattr(uretim, "_gemini_json", lambda g, istem, adim, b: {"sorunlu": [
        {"no": 1, "neden": "kartta Singapur", "duzeltme": "2023'te Singapur birinci oldu."},
        {"no": 3, "neden": "kartta yok", "duzeltme": None}]})
    notlar = uretim.dogrula(object(), sen, {"kartlar": [{"id": "C1", "guven": "dogrulanmis", "iddia": "Singapur 1."}]})
    assert sen["sahneler"][0]["anlatim"][0]["metin"].startswith("2023'te Singapur") and len(sen["sahneler"]) == 1
    assert len(notlar) == 3


def test_kamera_ogeleri_gostermiyorsa_otomatik_kadraj():
    spec = {"tur": "dunya", "kamera": {"merkez": [-100, 40], "genislik_km": 1500},
            "toplar": [{"iso": "TR", "konum": [33, 39]}], "ulkeler": [{"iso": "TR"}]}
    s = yo.Dunya(spec, 270, 480, 3.0)
    assert 25 < s.k_bas["merkez"][0] < 45


def test_soru_bicimli_konu_icin_arama_adaylari():
    from motor.orkestrasyon.kaynak_kesif import arama_adaylari
    a = arama_adaylari("Dünyanın en kalabalık şehri hangisi? Tokyo mu Jakarta mı?")
    assert a[0].endswith("mı?") and "Tokyo" in a and "Jakarta" in a
    assert arama_adaylari("Oymyakon") == ["Oymyakon"]
    assert "Neden" not in arama_adaylari("Hatay Neden 1939'da Türkiye'ye Katıldı?")


def test_madde_onerisi_ve_ipucu_once(monkeypatch):
    from motor.anlatim import uretim
    from motor.orkestrasyon.kaynak_kesif import WikipediaKesif
    monkeypatch.setattr(uretim, "_gemini_json", lambda g, i, a, b: {"maddeler": ["Mercator projeksiyonu", ""]})
    assert uretim.madde_onerisi(object(), "Haritalar Türkiye'yi küçük gösteriyor") == ["Mercator projeksiyonu"]
    assert uretim.madde_onerisi(None, "x") == []
    k = WikipediaKesif(istemci=object())
    k.ipuclari = ["Mercator projeksiyonu"]
    sorgu = []
    monkeypatch.setattr(k, "_api", lambda dil, **p: sorgu.append(p["srsearch"]) or {"query": {"search": [{"title": "T"}]}})
    assert k._ara("tr", "Haritalar Türkiye'yi küçük gösteriyor") == "T" and sorgu == ["Mercator projeksiyonu"]


def test_ust_simge_rakam_dogrulamayi_cokertmez():
    from motor.orkestrasyon import iddia_atom as a
    assert a._sayilar("Yol 48.000 km¹ uzunluğunda") == [(48000, 1)]
    a.sayi_baglamlari("Ordu 5.000¹ asker")
    a.pencere_degerlendir("Panamerikan 30.000 km¹ uzunluğundadır", a.atomlar({"iddia": "30.000 km", "id": "C1"}))


def test_cakisma_denetimi_ve_rozet_topun_ustune_binmez():
    import cairo
    yo.CAKISMA.clear()
    s = {"tur": "dunya", "etiket": "BOZULMA | KUTUPLAR", "kamera": {"merkez": [-40.0, 72.0], "genislik_km": 7000},
         "toplar": [{"iso": "GL", "konum": [-40.0, 72.0]}],
         "rozetler": [{"ikon": "rekor", "deger": "6 Kat Büyüme", "konum": [-33.0, 77.0]}], "_cumle_anlari": [0, 2.5]}
    sc = yo.Dunya(s, 270, 480, 6.0)
    sc.ciz(cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 270, 480)), 3.3)
    assert not yo.CAKISMA
    sc._dolu.append(sc._dolu[-1])   # yapay çakışma yakalanır
    sc._cakisma_denetle(3.3)
    assert yo.CAKISMA


def test_cok_cumleli_sahnede_ogeler_ilk_cumlede_gelir():
    s = {"tur": "dunya", "kamera": {"merkez": [143.2, 63.46], "genislik_km": 1000},
         "noktalar": [{"konum": [143.2, 63.46], "etiket": "Oymyakon"}], "toplar": [{"iso": "RU", "konum": [143, 63]}],
         "_cumle_anlari": [0.0, 6.0]}
    sc = yo.Dunya(s, 270, 480, 12.0)
    bas = sorted(x["bas"] for x in sc.toplar + sc.noktalar)
    assert bas[0] < 1.5 and bas[-1] >= 6.0   # Faz-107: ilk öğe hemen, sonrakiler sonraki cümlelere yayılır
    assert sc._iz(7.5).lon0 != sc._iz(5.9).lon0   # kamera yeni öğeye kayar


def test_svg_bayrak_indirmesi_resim_dogrulamasina_takilmaz(tmp_path, monkeypatch):
    import urllib.request
    class Y:
        headers = {}
        def __init__(self): self.v = [b'<svg xmlns="http://www.w3.org/2000/svg"></svg>', b""]
        def read(self, n): return self.v.pop(0)
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: Y())
    assert yo._indir("http://x/tr.svg", tmp_path / "tr.svg") is not None


def test_karma_dunya_ve_cizimli_harita_sahnesi_kabul():
    from motor.anlatim import dunya_istem as di
    sah = [{"tur": "dunya", "baslik": "Kanca", "etiket": "A | B", "kamera": {"merkez": [30, 40], "genislik_km": 3000},
            "toplar": [{"iso": "TR", "konum": [33, 39]}], "anlatim": [{"metin": "Kısa cümle."}]},
           {"tur": "harita", "yil": 1526, "savas": {"yer": "Mohaç", "taraflar": ["Osmanlı", "Macaristan"]},
            "anlatim": [{"metin": "İki ordu karşılaştı."}]}]
    h = di.denetle(sah, "shorts")
    assert not any("geçersiz" in x or "'dunya' değil" in x for x in h), h
    assert "ORDU BLOKLARI" in di.harita_ek() and '"harita": gerçek coğrafya' in di.harita_ek()
    assert any("madalyon" in x for x in di.denetle(sah[:1] + [dict(sah[1], madalyonlar=[{"yer": "Mohaç"}])], "shorts"))


def test_tarih_anlatiminda_cizimli_harita_zorunlu():
    from motor.anlatim import dunya_istem as di
    sah = [{"tur": "dunya", "baslik": "K", "etiket": "A | B", "toplar": [{"iso": "RU", "konum": [90, 60]}],
            "anlatim": [{"metin": "1700'de büyük savaş başladı."}]},
           {"tur": "dunya", "toplar": [{"iso": "RU", "konum": [60, 55]}], "anlatim": [{"metin": "1828'de sefer bitti."}]}]
    assert any("çizimli 'harita'" in x for x in di.denetle(sah, "shorts"))


def test_yukleme_siniri_24_saat_uretimi_durdurur():
    from datetime import datetime, timezone
    d = {"s": {"durum": "hata", "guncelleme": "2026-12-07T15:55:51+00:00",
               "neden": "yükleme: HTTP 400: The user has exceeded the number of videos they may upload."}}
    assert kq.yukleme_siniri_bekle(d, datetime(2026, 12, 7, 18, tzinfo=timezone.utc))
    assert not kq.yukleme_siniri_bekle(d, datetime(2026, 12, 8, 16, 30, tzinfo=timezone.utc))


def test_bayrak_dolgusu_ve_isgal_cizilir():
    import cairo
    s = {"tur": "dunya", "kamera": {"merkez": [35, 45], "genislik_km": 3000}, "ulkeler": [{"iso": "TR"}, {"iso": "RU"}],
         "isgal": {"saldiran": "TR", "hedef": "RU"}, "_cumle_anlari": [0, 1.5]}
    sc = yo.Dunya(s, 270, 480, 5.0)
    assert sc.ulkeler[0]["bayrak"] and sc.isgal["hedef"] == "RU"
    for t in (1.0, 3.0):
        sc.ciz(cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 270, 480)), t)


def test_ascii_disi_url_kodlanir():
    from motor.orkestrasyon.kaynak_kesif import ascii_url
    u = ascii_url("https://tr.wikipedia.org/wiki/Yunanistan_tarihçesi")
    u.encode("ascii")
    assert u.endswith("tarih%C3%A7esi") and ascii_url("https://x.com/a%C3%A7") == "https://x.com/a%C3%A7"


def test_bilgi_karti_buyuk_yazi_ordular_cizilir():
    import cairo
    s = {"tur": "dunya", "kamera": {"merkez": [35, 45], "genislik_km": 3000}, "ulkeler": [{"iso": "TR"}],
         "ordular": [{"iso": "TR", "konum": [33, 39], "hedef": [40, 45], "sayi": 8}],
         "bilgi_karti": {"ust": "A", "baslik": "B", "alt": "c", "deger": "1939", "ikon": "tank"},
         "buyuk_yazi": {"yazi": "NİSAN 1940", "ust": "X · Y"}, "_cumle_anlari": [0, 1.5]}
    sc = yo.Dunya(s, 270, 480, 5.0)
    for t in (0.8, 2.0, 4.0):
        sc.ciz(cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 270, 480)), t)
    assert sc.ordular and sc.ordular[0]["iso"] == "TR"


def test_bozuk_json_bir_kez_daha_istenir():
    from motor.anlatim import uretim
    class G:
        n = 0
        def tamamla(self, istem, adim, b):
            G.n += 1
            return '{"a": 1 "b": 2}' if G.n == 1 else '{"a": 1, "b": 2}'
    assert uretim._gemini_json(G(), "x", "y") == {"a": 1, "b": 2} and G.n == 2
