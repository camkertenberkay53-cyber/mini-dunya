"""Faz-123: veriyle büyüme — tema puanları, en iyi temadan 2. Shorts, geri besleme, kanca ayrımı, benzerlik denetimi."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from motor.anlatim import dunya_istem as di
from motor.anlatim import uretim as ur
from motor.studyo import analitik_geri_besleme as ag
from motor.studyo import kuyruk_yoneticisi as kq

KOK = Path(__file__).resolve().parents[2]


def test_tema_puanlari():
    v = [{"tema": "ilginc", "mod": "shorts", "izlenme": 1000, "ort_izlenme_yuzde": 100},
         {"tema": "ilginc", "mod": "shorts", "izlenme": 800, "ort_izlenme_yuzde": None},
         {"tema": "savaslar", "mod": "shorts", "izlenme": 600, "ort_izlenme_yuzde": 40},
         {"tema": "osmanli", "mod": "uzun", "izlenme": 99, "ort_izlenme_yuzde": 10}]
    p = ag.tema_puanlari(v)
    assert p == {"ilginc": {"adet": 2, "ort_izlenme": 900.0, "ort_izlenme_yuzde": 100.0}}   # tek videolu tema yok
    h = kq.havuz_oku(KOK / "konu_havuzu.yaml")
    k = ag.kayitlari_hazirla({"s-2026-12-01-hezarfen-ahmed-celebi": {"video_id": "x"}}, h)
    assert k[0]["tema"] == "ilginc" and k[0]["kimlik"].startswith("s-")


def test_ikinci_shorts_en_iyi_temadan(tmp_path):
    oz = tmp_path / "oz.json"
    oz.write_text(json.dumps({"temalar": {"ilginc": {"ort_izlenme": 900}, "savaslar": {"ort_izlenme": 300},
                                          "yok_tema": {"ort_izlenme": 5000}}}))
    h = kq.havuz_oku(KOK / "konu_havuzu.yaml")
    h["_tema_puan"] = kq.performans_oku(oz)
    gunler = {kq.en_iyi_tema(h, date(2026, 12, d)) for d in (14, 15)}
    assert gunler == {"ilginc", "savaslar"}   # en iyi iki tema dönüşümlü; havuzda olmayan tema yok sayılır
    t = kq.takvim_oku(KOK / "yayin_takvimi.yaml")
    gs = kq.otomatik_gorevler(t, {}, h, datetime(2026, 12, 14, 6, tzinfo=timezone.utc))
    g15 = [g for g in gs if g["yayin_tarihi_saati"] == "2026-12-15T15:00:00+03:00"]
    assert g15 and g15[0]["kategori"] in ("ilginc", "savaslar")
    assert kq.performans_oku(tmp_path / "yok.json") == {}


def test_geri_besleme_istemde(tmp_path, monkeypatch):
    oz = tmp_path / "oz.json"
    oz.write_text(json.dumps({"durum": "tamam", "en_iyi_kancalar": ["Tahta kanatlarla Boğaz geçilir mi?"],
                              "ort_izlenme_yuzde": 19.7}))
    monkeypatch.setenv("KANAL_PERFORMANS_OZETI", str(oz))
    assert "Tahta kanatlarla" in ur.geri_besleme_ek("shorts")
    assert ur.geri_besleme_ek("uzun", {"no": "3"}) == ""


def test_shorts_soru_uzun_sahne():
    sh = ur.kanca_havuzu("shorts")
    assert all(k != "sahne" for k, _ in sh) and sum(1 for k, _ in sh if k == "soru") == 2
    assert any(k == "sahne" for k, _ in ur.kanca_havuzu("uzun"))
    assert ur.cesitlilik("Mohaç", "shorts")["kanca"] != "sahne"


def test_benzerlik(tmp_path):
    d = tmp_path / "durum.json"
    d.write_text(json.dumps({"s-2026-12-01-a": {"kanca": "Bir insan tahta kanatlarla koca İstanbul Boğazı'nı uçarak geçebilir mi?"},
                             "s-2026-12-02-b": {"kanca": "Mısır hazinesi nasıl elden çıktı?"}}))
    sen = {"sahneler": [{"anlatim": [{"metin": "Bir insan tahta kanatlarla İstanbul Boğazı'nı uçarak geçebilir mi?"}]}]}
    o, e = ur.benzerlik(sen, d)
    assert o >= ur.BENZERLIK_ESIGI and "tahta" in e
    sen2 = {"sahneler": [{"anlatim": [{"metin": "1402 yazında Ankara Ovası'nda iki dev ordu karşı karşıya geldi."}]}]}
    assert ur.benzerlik(sen2, d)[0] < ur.BENZERLIK_ESIGI
    assert ur.benzerlik(sen2, tmp_path / "yok.json") == (0.0, "")


def test_bilgi_topu_dongu_kurali():
    x = di.istem("Oymyakon", {"kartlar": [{"id": "C1", "guven": "kesin", "iddia": "x"}]}, "shorts")
    assert "YORUMDA" in x and "abone çağrısı YOK" in x and "TÜRKİYE BAĞI" in x   # Faz-127: kapanış = yorum sorusu


def test_bozuk_json_bir_kez_daha_sorulur():
    """Faz-124: 'Expecting , delimiter' gibi bozuk JSON'da video düşmez; adım '_tekrar' ile yeniden sorulur."""
    class G:
        def __init__(self):
            self.adimlar = []

        def tamamla(self, istem, adim, baglam):
            self.adimlar.append(adim)
            return '{"a": 1 "b": 2}' if len(self.adimlar) == 1 else '{"a": 1, "b": 2}'

    g = G()
    assert ur._gemini_json(g, "x", "anlatim_onarim") == {"a": 1, "b": 2}
    assert g.adimlar == ["anlatim_onarim", "anlatim_onarim_tekrar"]
