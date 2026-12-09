"""Faz-84 — tutarlı anlatım sesi: senaryo cümle cümle değil, BÜYÜK PARÇALAR hâlinde ve TEK MODELLE seslendirilir.

Sorun (gerçek Shorts denemesi): cümle başına ayrı Gemini TTS isteği → her cümlede farklı perde/ton (103–154 Hz), bir
istekte ~20 sn anlamsız ses/sessizlik (video 76 sn'ye uzadı).

Çözüm:
  1. Cümleler sırayla en çok PARCA_KR karakterlik parçalara toplanır (her parça tek istek; doğal akış, aynı ses).
  2. İlk başarılı model sabitlenir; sonraki parçalar yalnız o modelle (videoda iki farklı ses olmaz).
  3. Parça sesi: baş/son sessizlik kırpılır, uzun iç sessizlikler (> 0,7 sn) kısaltılır.
  4. Hız denetimi: saniyede 9–21 karakter dışındaysa (sessizlik/uydurma ses) parça yeniden üretilir (2 kez).
  5. Parça, cümle sınırlarına sessizlik noktalarından bölünür (beklenen karakter oranına en yakın duraklama).
Dönüş seslendirme.olc ile aynı biçimdedir: {cümle_id: {"sure_sn", "motor", "wav"}}.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import soundfile as sf

PARCA_KR = 520
# Faz-87a: Gemini TTS dakikalık istek sınırı (429) — uzun videoda ~40 parça art arda gidince aşıldı ve video
# Edge sesine düştü. İstekler arasında en az ARALIK_SN; 429'da artan bekleme (deneme hakkı yemez).
ARALIK_SN = float(os.environ.get("TTS_ARALIK_SN", "7"))
BEKLEME_429 = (20, 40, 60)   # model başına; sürerse günlük kota dolmuştur → sıradaki modele geçilir


class KotaBitti(RuntimeError):
    """Bir TTS modelinin kotası beklemeye rağmen açılmadı (büyük olasılıkla günlük sınır)."""
_son_istek = [0.0]


def _kota_hatasi(e: Exception) -> bool:
    m = str(e)
    return "429" in m or "Too Many Requests" in m or "RESOURCE_EXHAUSTED" in m or "503" in m


def _bekle_sirasi(uyku=None):
    import time
    uyku = uyku or time.sleep
    gecen = time.monotonic() - _son_istek[0]
    if gecen < ARALIK_SN:
        uyku(ARALIK_SN - gecen)
    _son_istek[0] = time.monotonic()


HIZ_ARALIGI = (9.0, 21.0)          # karakter / saniye (Türkçe anlatım ~13-15)
ESIK_DB = -38.0
PENCERE = 0.02


# Faz-120: iki sesli diyalog — 'konusan' (ülke ISO) taşıyan cümleleri o ülkenin countryball'ı kendi sesiyle söyler.
# Ülkeler ilk konuşma sırasına göre bu seslerden birini alır (anlatıcının sesi hariç); tek model, ek ücret yok.
TOP_SESLERI = ("Puck", "Fenrir", "Leda", "Orus", "Zephyr", "Kore")
TOP_USLUBU = ("Bir çizgi film karakteri gibi konuş: kendi ülkesini canlandıran sevimli, enerjik, esprili bir "
              "countryball. Doğal, canlı ve duygulu; abartısız Türkçe telaffuz. Metni AYNEN oku:")


def konusmaci_sesleri(cs: list[dict], anlatici: str) -> dict:
    """{ISO: ses} — ilk konuşma sırasına göre, anlatıcının sesiyle çakışmadan."""
    havuz = [v for v in TOP_SESLERI if v.lower() != str(anlatici).lower()]
    out = {}
    for c in cs:
        k = c.get("konusan")
        if k and k not in out:
            out[k] = havuz[len(out) % len(havuz)]
    return out


def _parcalar(cs: list[dict]) -> list[list[dict]]:
    out, cur = [], []
    for c in cs:
        if cur and (sum(len(x["metin"]) for x in cur) + len(c["metin"]) > PARCA_KR
                    or cur[-1].get("konusan") != c.get("konusan")):   # Faz-120: konuşmacı değişince yeni parça
            out.append(cur)
            cur = []
        cur.append(c)
    return out + ([cur] if cur else [])


def _enerji(x: np.ndarray, sr: int) -> np.ndarray:
    n = int(sr * PENCERE)
    m = len(x) // n
    e = np.sqrt((x[: m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(e)


def _sessizlikler(x: np.ndarray, sr: int, en_az: float = 0.12) -> list[tuple[float, float]]:
    """(başlangıç, bitiş) sn — en az en_az sn süren sessiz bölgeler."""
    sessiz = _enerji(x, sr) < ESIK_DB
    out, bas = [], None
    for i, s in enumerate(np.append(sessiz, False)):
        if s and bas is None:
            bas = i
        elif not s and bas is not None:
            if (i - bas) * PENCERE >= en_az:
                out.append((bas * PENCERE, i * PENCERE))
            bas = None
    return out


def temizle(x: np.ndarray, sr: int, en_uzun: float = 0.7, yeni: float = 0.35) -> np.ndarray:
    """Baş/son sessizliği kırp, en_uzun'dan uzun iç sessizlikleri 'yeni' sn'ye indir."""
    ss = _sessizlikler(x, sr, 0.05)
    toplam = len(x) / sr
    parcalar, imlec = [], 0.0
    for a, b in ss:
        if a <= 0.001:                       # baştaki sessizlik
            imlec = max(imlec, b - 0.05)
            continue
        if b >= toplam - PENCERE * 1.5:      # sondaki sessizlik
            parcalar.append((imlec, min(toplam, a + 0.08)))
            imlec = None
            break
        if b - a > en_uzun:
            parcalar.append((imlec, a + yeni / 2))
            imlec = b - yeni / 2
    if imlec is not None:
        parcalar.append((imlec, toplam))
    return np.concatenate([x[int(a * sr): int(b * sr)] for a, b in parcalar if b > a]) if parcalar else x


def bol(x: np.ndarray, sr: int, uzunluklar: list[int]) -> list[np.ndarray]:
    """Parça sesini cümlelere böler: her sınır, beklenen karakter oranına en yakın sessizliğin ortası."""
    if len(uzunluklar) == 1:
        return [x]
    toplam = len(x) / sr
    adaylar = [(a + b) / 2 for a, b in _sessizlikler(x, sr, 0.12)]
    kum = np.cumsum(uzunluklar)[:-1] / sum(uzunluklar) * toplam
    sinirlar, onceki = [], 0.0
    for k, beklenen in enumerate(kum):
        uygun = [a for a in adaylar if a > onceki + 0.3 and a < toplam - 0.3 * (len(kum) - k)]
        s = min(uygun, key=lambda a: abs(a - beklenen)) if uygun else beklenen
        if abs(s - beklenen) > 0.35 * toplam / len(uzunluklar) + 0.8:   # yakın duraklama yoksa orana göre
            s = beklenen
        sinirlar.append(max(s, onceki + 0.2))
        onceki = sinirlar[-1]
    noktalar = [0.0] + sinirlar + [toplam]
    return [x[int(a * sr): int(b * sr)] for a, b in zip(noktalar, noktalar[1:])]


def seslendir(cs: list[dict], is_: Path, istek=None, cfg: dict | None = None, uyku=None) -> dict:
    """cs: [{'id','metin'}]. Gemini ile parça parça, tek model. Başarısız olursa RuntimeError (çağıran yedeğe düşer)."""
    from motor.orkestrasyon import butce, maliyet
    from motor.uretim import seslendirme as sl
    import yaml
    cfg = cfg or yaml.safe_load((Path(__file__).resolve().parents[2] / "config.yaml").read_text())
    ses, uslup = sl._gemini_ses("anlatici", cfg)
    gercek = istek is None   # sıra aralığı yalnız gerçek API'de (testler beklemesin)
    istek = istek or sl._gemini_istek
    klasor = Path(is_) / "ses"
    klasor.mkdir(parents=True, exist_ok=True)
    # Faz-87c: her model sırayla SABİT denenir; bir modelin kotası dolarsa TÜM parçalar sıradaki modelle baştan
    # seslendirilir (videoda tek ses kalır). Göktürk: gemini-3.8-flash-tts günlük kotası dolmuş, 429'da kalmıştı.
    modeller = [m.strip() for m in (os.environ.get("GEMINI_TTS_MODELLERI") or "").split(",") if m.strip()] \
        or list(sl.GEMINI_TTS_MODELLERI)
    hatalar = []
    for m in modeller:
        try:
            return _tek_model(cs, klasor, m, ses, uslup, istek, gercek, uyku)
        except KotaBitti as e:
            hatalar.append(f"{m}: {e}")
    raise RuntimeError("tüm TTS modellerinin kotası dolu — " + " | ".join(hatalar)[:300])


def _tek_model(cs, klasor, sabit, ses, uslup, istek, gercek, uyku) -> dict:
    from motor.orkestrasyon import butce, maliyet
    out = {}
    top_sesi = konusmaci_sesleri(cs, ses)
    anlatici_ses, anlatici_uslup = ses, uslup
    for pi, parca in enumerate(_parcalar(cs)):
        kim = parca[0].get("konusan")
        ses, uslup = (top_sesi[kim], TOP_USLUBU) if kim else (anlatici_ses, anlatici_uslup)
        metin = " ".join(c["metin"].strip() for c in parca)
        ham = klasor / f"parca_{pi:03d}.wav"
        son_hata = None
        kota_beklemesi = 0
        deneme = 0
        while deneme < 3:
            deneme += 1
            tahmin_usd = len(metin) * maliyet.ses_fiyati("gemini")
            tl = butce.cagri_oncesi("ses", "gemini", tahmin_usd)
            eski = os.environ.get("GEMINI_TTS_MODELLERI")
            try:
                if sabit:
                    os.environ["GEMINI_TTS_MODELLERI"] = sabit
                if gercek or uyku:
                    _bekle_sirasi(uyku)
                model = istek(metin, ses, uslup, ham)
            except Exception as e:   # noqa: BLE001
                maliyet.aktif().basarisiz("ses", "ses", "gemini", tahmin_usd, type(e).__name__, tl)
                son_hata = f"{type(e).__name__}: {str(e)[:160]}"
                if _kota_hatasi(e):
                    if kota_beklemesi >= len(BEKLEME_429):
                        raise KotaBitti(f"parça {pi + 1}: {son_hata}") from None
                    (uyku or __import__("time").sleep)(BEKLEME_429[kota_beklemesi])   # kota: bekle, hak yeme
                    kota_beklemesi += 1
                    deneme -= 1
                continue
            finally:
                if sabit:
                    if eski is None:
                        os.environ.pop("GEMINI_TTS_MODELLERI", None)
                    else:
                        os.environ["GEMINI_TTS_MODELLERI"] = eski
            maliyet.aktif().ses("ses", "gemini", len(metin), tl)
            x, sr = sf.read(str(ham), dtype="float32")
            if x.ndim > 1:
                x = x.mean(axis=1)
            x = temizle(x, sr)
            hiz = len(metin) / max(0.1, len(x) / sr)
            if not HIZ_ARALIGI[0] <= hiz <= HIZ_ARALIGI[1]:
                son_hata = f"anormal süre ({len(x) / sr:.1f} sn, {hiz:.1f} kr/sn)"
                continue
            sabit = model or sabit
            break
        else:
            raise RuntimeError(f"parça {pi + 1} seslendirilemedi: {son_hata}")
        for c, y in zip(parca, bol(x, sr, [len(c["metin"]) for c in parca])):
            yol = klasor / f"{c['id']}.wav"
            sf.write(str(yol), y, sr)
            out[c["id"]] = {"sure_sn": round(len(y) / sr, 3), "motor": "gemini", "wav": str(yol), "model": sabit,
                            "ses": ses}
    return out
