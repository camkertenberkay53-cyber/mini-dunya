"""Faz-129: masraf kaçakları — Shorts'ta Pro yok, doğrulama liste yanıtı, bakiye/kota sonrası üretim beklemesi,
başarısız koşunun parası kayda geçer."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from motor.anlatim import uretim as u
from motor.studyo import kuyruk_yoneticisi as kq
from motor.studyo import yayin_isi as yi

KOK = Path(__file__).resolve().parents[2]


def test_pro_model_kapali():   # Faz-131: Pro hiçbir videoda yok
    s = (KOK / ".github/workflows/anlatim_uret.yml").read_text()
    satir = next(l for l in s.splitlines() if l.strip().startswith("GEMINI_PRO_ADIMLAR:"))
    assert satir.split(":", 1)[1].strip() in ("''", '""')
    tts = next(l for l in s.splitlines() if l.strip().startswith("GEMINI_TTS_MODELLERI:"))
    assert "pro" not in tts.replace("vars.", "")


def test_uzun_en_cok_iki_deneme():
    assert kq.EN_COK_DENEME_UZUN == 2 < kq.EN_COK_DENEME


class G:
    def __init__(self, y):
        self.y = y


def test_dogrula_liste_yaniti(monkeypatch):
    sen = {"sahneler": [{"anlatim": [{"metin": "Bir."}, {"metin": "İki."}]}]}
    monkeypatch.setattr(u, "_gemini_json", lambda g, istem, etiket, vars_: [{"no": 2, "neden": "x", "duzeltme": None}])
    notlar = u.dogrula(G(None), sen, {"kartlar": [{"id": "k1", "guven": "yuksek", "iddia": "Bir."}]})
    assert sen["sahneler"][0]["anlatim"] == [{"metin": "Bir."}]
    assert any("çıkarıldı" in n for n in notlar)
    monkeypatch.setattr(u, "_gemini_json", lambda *a: ["bozuk", 3])
    assert u.dogrula(G(None), {"sahneler": [{"anlatim": [{"metin": "A."}]}]}, {"kartlar": []}) == []


def test_gemini_bekle():
    simdi = datetime(2026, 12, 9, 16, tzinfo=timezone.utc)
    z = lambda s: (simdi - timedelta(hours=s)).isoformat()
    bakiye = {"x": {"durum": "hata", "neden": "kurgu: failure; rapor var: Gemini ön ödemeli bakiyesi bitti (HTTP 402)",
                    "guncelleme": z(1)}}
    assert kq.gemini_bekle([{}, bakiye], simdi)
    bakiye["x"]["guncelleme"] = z(7)
    assert kq.gemini_bekle([bakiye], simdi) is None
    kota = {"y": {"durum": "hata", "neden": "Gemini kotası bu koşuda daha önce aşıldı (HTTP 429)", "guncelleme": z(0.5)}}
    assert kq.gemini_bekle([kota], simdi)
    kota["y"]["guncelleme"] = z(2)
    assert kq.gemini_bekle([kota], simdi) is None
    assert kq.gemini_bekle([{"z": {"durum": "hata", "neden": "AttributeError", "guncelleme": z(0)}}], simdi) is None


def test_basarisiz_kosu_maliyeti_kayda_gecer(tmp_path):
    durum = tmp_path / "durum.json"
    durum.write_text("{}")
    cikti = tmp_path / "cikti"
    cikti.mkdir()
    (cikti / "otonom_kurgu_s-x-abc.json").write_text(json.dumps(
        {"gecti": False, "hata": "Gemini ön ödemeli bakiyesi bitti (HTTP 402)", "maliyet": {"tl": 11.5}}))
    for _ in range(2):
        r = yi.isle("s-x", "", "failure", cikti, tmp_path / "is", None, durum_yolu=durum)
    assert r["durum"] == "hata"
    k = json.loads(durum.read_text())["s-x"]
    assert k["bosa_tl"] == 23.0 and "402" in k["neden"] and k["deneme"] == 2
