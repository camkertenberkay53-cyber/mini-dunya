"""Faz-84b — tutarlı anlatım sesi (parçalı, tek model, anormal süre denetimi) ve Shorts 60 sn sınırı."""
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.anlatim import seslendir, uretim  # noqa: E402
from motor.orkestrasyon import maliyet  # noqa: E402

SR = 24000


def _konusma(sureler, ara=0.45, bas=0.6, son=0.8):
    """Cümleleri taklit eden ton patlamaları + aralarda sessizlik."""
    x = [np.zeros(int(bas * SR), np.float32)]
    for i, d in enumerate(sureler):
        t = np.arange(int(d * SR)) / SR
        x.append((0.3 * np.sin(2 * np.pi * (140 + 10 * i) * t)).astype(np.float32))
        x.append(np.zeros(int(ara * SR), np.float32))
    x.append(np.zeros(int(son * SR), np.float32))
    return np.concatenate(x)


def test_temizle_bas_son_ve_uzun_sessizlik():
    x = _konusma([1.0, 1.0], ara=2.0, bas=1.0, son=1.5)
    y = seslendir.temizle(x, SR)
    assert len(y) / SR == pytest.approx(2.0 + 0.35 + 0.1, abs=0.2)


def test_bol_duraklamalardan():
    x = seslendir.temizle(_konusma([1.0, 2.0, 1.0]), SR)
    p = seslendir.bol(x, SR, [10, 20, 10])
    assert [round(len(a) / SR, 1) for a in p] == pytest.approx([1.2, 2.4, 1.2], abs=0.3)


def test_tek_model_ve_anormal_sure_yeniden_uretilir(tmp_path):
    maliyet.baslat([])
    cs = [{"id": f"S{i}", "metin": "a" * 150} for i in range(6)]     # 900 kr → 2 parça
    cagri = []

    def istek(metin, ses, uslup, wav):
        import os
        cagri.append(os.environ.get("GEMINI_TTS_MODELLERI"))
        n = len(metin) // 150
        sureler = [10.0] * n
        if len(cagri) == 1:
            sureler[0] = 40.0          # ilk deneme: anormal uzun (≈ 7 kr/sn)
        sf.write(str(wav), _konusma(sureler), SR)
        return "gemini-3.8-flash-tts"
    out = seslendir.seslendir(cs, tmp_path, istek=istek, cfg={"voices": {"anlatici": {"gemini": {"voice": "Charon"}}}})
    assert len(cagri) == 3 and cagri[2] == "gemini-3.8-flash-tts"   # yeniden deneme + ikinci parça sabit modelle
    assert set(out) == {f"S{i}" for i in range(6)}
    assert all(9 <= v["sure_sn"] <= 11.5 for v in out.values())


def test_hep_anormalse_hata():
    def istek(metin, ses, uslup, wav):
        sf.write(str(wav), _konusma([30.0]), SR)
        return "m"
    with pytest.raises(RuntimeError):
        seslendir.seslendir([{"id": "S1", "metin": "kısa cümle"}], Path("/tmp/_t84b"), istek=istek,
                            cfg={"voices": {"anlatici": {"gemini": {"voice": "Charon"}}}})


def test_hizlandir(tmp_path):
    w = tmp_path / "a.wav"
    sf.write(str(w), _konusma([5.0], bas=0, son=0, ara=0), SR)
    assert uretim.hizlandir(w, 1.1) == pytest.approx(5.0 / 1.1, abs=0.05)


def test_shorts_60_sn_kalite_kapisi():
    h = uretim.kalite_kapisi({"format": "shorts", "sure_sn": 72, "ses_motoru": ["gemini"]}, {"sahneler": []})
    assert any("60 sn" in x for x in h)
    assert uretim.kalite_kapisi({"format": "uzun", "sure_sn": 900, "ses_motoru": ["gemini"]}, {"sahneler": []}) == []


def test_faz87a_kota_hatasinda_bekler_sonra_siradaki_modele_gecer(tmp_path, monkeypatch):
    """429: önce beklenir (hak yemez); sürerse (günlük kota) TÜM parçalar sıradaki modelle baştan — tek ses."""
    import os
    import numpy as np
    import soundfile as sf
    from motor.anlatim import seslendir as ss
    monkeypatch.setenv("GEMINI_TTS_MODELLERI", "model-a,model-b")
    cagri, uykular = [], []

    def istek(metin, ses, uslup, wav):
        model = os.environ["GEMINI_TTS_MODELLERI"]
        cagri.append(model)
        if model == "model-a":
            raise RuntimeError("Gemini TTS başarısız: model-a/g: HTTPError: HTTP Error 429: Too Many Requests")
        sr = 24000
        sf.write(str(wav), (np.sin(np.arange(int(sr * len(metin) / 14)) * 0.05) * 0.3).astype("float32"), sr)
        return model
    cfg = {"voices": {"anlatici": {"gemini": {"voice": "Charon"}}}}
    r = ss.seslendir([{"id": "S1", "metin": "Göktürkler bozkırın en güçlü devletiydi."},
                      {"id": "S2", "metin": "Bumin Kağan 552 yılında devleti kurdu."}], tmp_path, istek=istek,
                     cfg=cfg, uyku=uykular.append)
    assert {v["model"] for v in r.values()} == {"model-b"} and all(v["motor"] == "gemini" for v in r.values())
    assert cagri.count("model-a") == 4 and [u for u in uykular if u >= 20] == [20, 40, 60]


def test_faz87c_tum_modellerin_kotasi_doluysa_hata(tmp_path, monkeypatch):
    import pytest
    from motor.anlatim import seslendir as ss
    monkeypatch.setenv("GEMINI_TTS_MODELLERI", "a,b")

    def istek(*_a):
        raise RuntimeError("HTTP Error 429: Too Many Requests")
    with pytest.raises(RuntimeError, match="kotası dolu"):
        ss.seslendir([{"id": "S1", "metin": "Kısa bir cümle."}], tmp_path, istek=istek,
                     cfg={"voices": {"anlatici": {"gemini": {"voice": "Charon"}}}}, uyku=lambda _s: None)


def test_faz87a_kalite_kapisi_edge_sesini_de_durdurur():
    from motor.anlatim import uretim as u
    sen = {"sahneler": [{"tur": "kanca", "dosya": "x.png"}]}
    assert any("Edge" in h or "edge" in h for h in u.kalite_kapisi({"ses_motoru": ["edge"]}, sen))
    assert u.kalite_kapisi({"ses_motoru": ["gemini"]}, sen) == []
