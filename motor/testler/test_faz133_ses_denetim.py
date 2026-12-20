"""Faz-133: seslendirme parçaları dinlenerek (yerel Whisper) metinle karşılaştırılır."""
import numpy as np

from motor.anlatim import seslendir as s


def test_olcum():
    m = "1453 yılında Fatih Sultan Mehmet, 53 gün süren kuşatmanın ardından İstanbul'u fethetti."
    assert s.asr_olc(m, "Bin dört yüz elli üç yılında Fatih Sultan Mehmet elli üç gün süren kuşatmanın ardından "
                        "İstanbul'u fethetti")[0] > 0.95
    k, f, e = s.asr_olc(m, "Ciddi, belgesel tarzında, yavaş ve vurgulu bir tonla oku. " + m)
    assert k > 0.9 and e > s.ASR_EKLENTI_EN_COK          # üslup talimatı sesli okunmuş → yakalanır
    uzun = m * 4
    assert s.asr_olc(uzun, "Ciddi belgesel tonunda oku. " + uzun)[2] > s.ASR_EKLENTI_EN_COK   # uzun metinde de
    assert s.asr_olc(uzun, uzun.replace("Fatih", "Fatik"))[2] <= s.ASR_EKLENTI_EN_COK         # küçük duyma hatası geçer
    assert s.asr_olc(m, "Bugün hava çok güzel, parka gidelim.")[0] < s.ASR_KAPSAM_EN_AZ
    assert s.asr_olc(m, m[:40])[0] < s.ASR_KAPSAM_EN_AZ   # yarım okuma
    assert s.sayi_yazi(1071) == "bin yetmiş bir" and s.sayi_yazi(53) == "elli üç"


def test_bozuk_parca_yeniden_uretilir(tmp_path, monkeypatch):
    import soundfile as sf
    sr = 24000
    cagri = []

    def istek(metin, ses, uslup, wav):
        cagri.append(1)
        t = np.arange(int(sr * len(metin) / 14)) / sr   # ~14 kr/sn (normal hız aralığı)
        sf.write(str(wav), (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), sr)
        return "m"

    duyulan = iter(["Ciddi belgesel tonunda oku. Bir iki üç dört beş altı yedi sekiz dokuz on.",
                    "Bir iki üç dört beş altı yedi sekiz dokuz on."])
    monkeypatch.setenv("ASR_DENETIM", "zorla")
    monkeypatch.setattr(s, "yaziya_cevir", lambda x, sr_: next(duyulan))
    monkeypatch.setattr(s, "temizle", lambda x, sr_: x)
    cs = [{"id": "c1", "metin": "Bir iki üç dört beş altı yedi sekiz dokuz on."}]
    out = s.seslendir(cs, tmp_path, istek=istek, cfg={"voices": {"anlatici": {"gemini": {"voice": "Charon"}}}}, uyku=lambda *_: None)
    assert len(cagri) == 2 and "c1" in out


def test_denetim_yoksa_atlanir(monkeypatch):
    monkeypatch.setattr(s, "_tanici", lambda: None)
    assert s.asr_denetle(np.zeros(1000, np.float32), 16000, "metin") is None


def test_iki_bolumlu_konu_tekrar_secilmez():
    from motor.studyo import kuyruk_yoneticisi as kq
    assert kq._cekirdek("p1-akincilar") == "akincilar" == kq._cekirdek("p2-akincilar") == kq._cekirdek("akincilar")


def test_uslup_talimati_okunacak_metne_konmaz(monkeypatch):
    import base64
    import json
    from motor.uretim import seslendirme as sl
    gonderilen = []

    def http(url, govde, bas, zaman_asimi=0):
        gonderilen.append(govde)
        raise RuntimeError("geç")
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("GEMINI_TTS_MODELLERI", "gemini-2.5-flash-preview-tts")
    monkeypatch.setattr(sl, "_http", http)
    try:
        sl._gemini_istek("Malazgirt 1071.", "Charon", "Belgesel anlatıcısı gibi oku.", __import__("pathlib").Path("/tmp/x.wav"))
    except Exception:
        pass
    assert len(gonderilen) == 2
    for g in gonderilen:
        assert g["contents"][0]["parts"][0]["text"] == "Malazgirt 1071."
    assert "Belgesel" in json.dumps(gonderilen[0]["systemInstruction"], ensure_ascii=False)
    assert "systemInstruction" not in gonderilen[1]
