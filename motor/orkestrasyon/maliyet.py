"""Koşu başı maliyet fişi: Gemini metin çağrıları (gemini_cagri) ve AI görsel üretimi. Bu modül yalnız sayar ve
hesaplar; hiçbir API çağırmaz, modeli veya sahne sayısını değiştirmez.

- Metin: başarılı (HTTP 200) her yanıtın `usageMetadata` alanından promptTokenCount (girdi), candidatesTokenCount +
  thoughtsTokenCount (çıktı; düşünme tokenları çıktı fiyatıyla faturalanır). Yanıtta usageMetadata yoksa çağrı yine
  sayılır, ama `token_bilinmiyor` olarak işaretlenir; sıfır maliyet uydurulmaz.
- Görsel: modelden başarıyla dönen her görsel bir kez sayılır. Kalite kapısında elenen görsel de faturalandığı için
  sayılır. Önbellekten gelen görsel 0 USD olarak ayrıca sayılır.
- Fiyatlar TAHMİNİDİR (Google'ın ücretli katman liste fiyatları; kontrol tarihi FIYAT_TARIHI). Ücretsiz katmanda
  gerçek fatura 0 olabilir. Fiyatı bilinmeyen modelin USD değeri None olur ve `fiyat_bilinmiyor` listesine yazılır.
  `MALIYET_FIYATLARI` (JSON) ile fiyat, `USD_TRY` ile kur geçersiz kılınabilir.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import date

FIYAT_TARIHI = "2026-11-29"
FIYAT_KAYNAGI = "ai.google.dev/gemini-api/docs/pricing + cloud.google.com Vertex AI fiyat sayfası (liste fiyatı, tahmini)"
USD_TRY_VARSAYILAN = 50.0   # tahmini kur; USD_TRY ortam değişkeniyle değiştirilir

# Metin: USD / 1M token (girdi, çıktı). Gemini 3.6/3.7/3.8 Flash: 31 Aralık 2026'ya kadar tanıtım fiyatı.
_FLASH3 = {"girdi": 0.75, "cikti": 3.75, "sonra": {"tarih": "2027-01-01", "girdi": 1.50, "cikti": 7.50}}
METIN_FIYAT = {
    "gemini-3.8-flash": _FLASH3, "gemini-3.7-flash": _FLASH3, "gemini-3.6-flash": _FLASH3,
    "gemini-flash-latest": _FLASH3,   # takma ad: yanıttaki modelVersion biliniyorsa o kullanılır
    "gemini-2.5-flash": {"girdi": 0.30, "cikti": 2.50},
    # Faz-119: kalite bütçesi — Pro yalnız senaryo/onarım/doğrulamada (liste fiyatı tahmini; MALIYET_FIYATLARI ile düzelt)
    "gemini-pro-latest": {"girdi": 2.50, "cikti": 15.0}, "gemini-3.1-pro": {"girdi": 2.50, "cikti": 15.0},
}
# Görsel: USD / görsel (çözünürlük ai_gorsel.BOYUT ile sabit: flash 2K, lite 1K)
GORSEL_FIYAT = {"gemini-3.1-flash-image": 0.101, "gemini-3.1-flash-lite-image": 0.034}
# Ücretli ses: USD / karakter. Chirp 3 HD: $30 / 1M karakter (Google Cloud TTS fiyat sayfası). ElevenLabs abonelik
# kredisiyle çalışır; liste fiyatı yok → muhafazakâr tahmin $0.30 / 1K karakter (MALIYET_FIYATLARI ile düzeltin).
SES_FIYAT = {"chirp3hd": 30.0 / 1e6, "elevenlabs": 0.30 / 1e3,
             # Faz-80: Gemini TTS — çıktı ses jetonu ($18/1M, 2027 fiyatı; 25 jeton/sn) ≈ Türkçe ~14 harf/sn →
             # ~$32/1M karakter; muhafazakâr $35/1M karakter (MALIYET_FIYATLARI "ses" ile düzeltin)
             "gemini": 35.0 / 1e6}
# AI klip (Veo, image-to-video, 720p): USD / saniye — doğrulanmamış muhafazakâr tahmin (MALIYET_FIYATLARI "klip")
KLIP_FIYAT_SN = 0.40
# Faz-84: fal.ai üzerinden image-to-video (USD/sn; liste fiyatı tahmini — gerçek fatura sağlayıcı panelinde)
KLIP_MODEL_FIYAT_SN = {"hailuo-02/standard/image-to-video:ekonomik": 0.017, "hailuo-02/standard": 0.045,
                       "gemini-omni:ekonomik": 0.034, "gemini-omni": 0.10, "kling-video/v3": 0.084}


def _ek_fiyatlar() -> dict:
    try:
        return json.loads(os.environ.get("MALIYET_FIYATLARI") or "{}")
    except ValueError:
        return {}


def kur() -> float:
    try:
        return float(os.environ.get("USD_TRY") or USD_TRY_VARSAYILAN)
    except ValueError:
        return USD_TRY_VARSAYILAN


def metin_fiyati(model: str, gun: date | None = None) -> dict | None:
    f = _ek_fiyatlar().get("metin", {}).get(model) or METIN_FIYAT.get(model)
    if not f:
        # modelVersion "gemini-3.7-flash-001" gibi sürüm ekli gelebilir
        f = next((v for k, v in METIN_FIYAT.items() if model.startswith(k + "-")), None)
    if not f:
        return None
    s = f.get("sonra")
    if s and (gun or date.today()) >= date.fromisoformat(s["tarih"]):
        return {"girdi": s["girdi"], "cikti": s["cikti"]}
    return {"girdi": f["girdi"], "cikti": f["cikti"]}


def gorsel_fiyati(model: str) -> float | None:
    f = _ek_fiyatlar().get("gorsel", {}).get(model)
    return float(f) if f is not None else GORSEL_FIYAT.get(model)


def ses_fiyati(motor: str) -> float:
    f = _ek_fiyatlar().get("ses", {}).get(motor)
    return float(f) if f is not None else SES_FIYAT.get(motor, max(SES_FIYAT.values()))


def klip_fiyati() -> float:
    f = _ek_fiyatlar().get("klip")
    return float(f) if f is not None else KLIP_FIYAT_SN


def llm_cagri_tahmini(model: str, istem_karakter: int, cikti_token: int = 6000) -> float:
    """Çağrı öncesi kilit için tek LLM çağrısının USD tahmini (fiyatı bilinmeyen modelde en pahalı Flash fiyatı)."""
    f = metin_fiyati(model) or metin_fiyati("gemini-3.7-flash")
    return istem_karakter / 3.5 / 1e6 * f["girdi"] + cikti_token / 1e6 * f["cikti"]


_BAGLAM = threading.local()


class bicim_baglami:
    """Bu blokta (ve açtığı iş parçacıklarında değil, yalnız bu iş parçacığında) yapılan kayıtlar biçim etiketlidir."""
    _ortak: str | None = None   # iş parçacığı havuzları için süreç geneli yedek

    def __init__(self, bicim: str | None):
        self.bicim = bicim

    def __enter__(self):
        self._onceki = (getattr(_BAGLAM, "bicim", None), bicim_baglami._ortak)
        _BAGLAM.bicim = self.bicim
        bicim_baglami._ortak = self.bicim
        return self

    def __exit__(self, *a):
        _BAGLAM.bicim, bicim_baglami._ortak = self._onceki


def bicim_ayarla(bicim: str | None) -> None:
    """Bundan sonraki kayıtlar bu biçimle etiketlenir (None: ortak)."""
    _BAGLAM.bicim = bicim
    bicim_baglami._ortak = bicim


def _bicim() -> str | None:
    return getattr(_BAGLAM, "bicim", None) or bicim_baglami._ortak


class Fis:
    """İş parçacığı güvenli sayaç. Kayıtlar ham tutulur (planla → kurgu arasında JSON ile taşınır ve yeniden toplanır)."""

    def __init__(self, kayitlar: list[dict] | None = None):
        self._kilit = threading.RLock()
        self.kayitlar: list[dict] = list(kayitlar or [])
        self.dinleyici = None   # Faz-71: bütçe kilidi (her kayıttan sonra; kayıt içindeki 'tahmini_tl' serbest bırakılır)

    def _ekle(self, r: dict, tahmini_tl: float = 0.0) -> None:
        b = _bicim()
        if b:
            r["bicim"] = b
        if tahmini_tl:
            r["tahmini_tl"] = round(tahmini_tl, 6)
        with self._kilit:
            self.kayitlar.append(r)
            d = self.dinleyici
            if d is not None:
                d(self, r)

    def llm(self, asama: str, model: str, kullanim: dict | None, model_surumu: str | None = None,
            tahmini_tl: float = 0.0) -> None:
        k = kullanim if isinstance(kullanim, dict) else None
        girdi = int((k or {}).get("promptTokenCount") or 0)
        cikti = int((k or {}).get("candidatesTokenCount") or 0) + int((k or {}).get("thoughtsTokenCount") or 0)
        self._ekle({"tur": "llm", "asama": asama, "model": model, "model_surumu": model_surumu,
                    "girdi_token": girdi, "cikti_token": cikti, "token_bilinmiyor": k is None}, tahmini_tl)

    def gorsel(self, asama: str, model: str | None, kaynak: str, tahmini_tl: float = 0.0) -> None:
        self._ekle({"tur": "gorsel", "asama": asama, "model": model, "kaynak": kaynak}, tahmini_tl)

    def ses(self, asama: str, motor: str, karakter: int, tahmini_tl: float = 0.0) -> None:
        self._ekle({"tur": "ses", "asama": asama, "model": motor, "karakter": int(karakter)}, tahmini_tl)

    def klip(self, asama: str, model: str, sure_sn: float, tahmini_tl: float = 0.0) -> None:
        self._ekle({"tur": "klip", "asama": asama, "model": model, "sure_sn": float(sure_sn)}, tahmini_tl)

    def basarisiz(self, asama: str, tur: str, model: str | None, tahmini_usd: float, neden: str,
                  tahmini_tl: float = 0.0) -> None:
        """Başarısız deneme / tekrar: faturalanıp faturalanmadığı bilinemez → çağrı tahmini harcamaya eklenir
        (muhafazakâr, 'tahmini' etiketli)."""
        self._ekle({"tur": "basarisiz", "cagri_turu": tur, "asama": asama, "model": model,
                    "usd_tahmini": round(float(tahmini_usd), 6), "neden": str(neden)[:80]}, tahmini_tl)

    def ozet(self, gun: date | None = None) -> dict:
        with self._kilit:
            kayitlar = list(self.kayitlar)
        return ozetle(kayitlar, gun)


def kayit_usd(r: dict, gun: date | None = None) -> float | None:
    return _usd(r, gun)


def _usd(r: dict, gun: date | None) -> float | None:
    if r["tur"] == "basarisiz":
        return float(r.get("usd_tahmini") or 0.0)
    if r["tur"] == "ses":
        return r["karakter"] * ses_fiyati(r.get("model") or "")
    if r["tur"] == "klip":
        m = str(r.get("model") or "").lower()
        f = next((v for k, v in KLIP_MODEL_FIYAT_SN.items() if k in m), None)
        return r["sure_sn"] * (f if f is not None else klip_fiyati())
    if r["tur"] == "llm":
        f = metin_fiyati(r.get("model_surumu") or "", gun) or metin_fiyati(r["model"], gun)
        if f is None or r.get("token_bilinmiyor"):
            return None
        return r["girdi_token"] / 1e6 * f["girdi"] + r["cikti_token"] / 1e6 * f["cikti"]
    if r.get("kaynak") != "ai":
        return 0.0   # önbellek: yeni üretim yok
    return gorsel_fiyati(r.get("model") or "")


def ozetle(kayitlar: list[dict], gun: date | None = None) -> dict:
    tl_kur = kur()
    asamalar: dict[str, dict] = {}
    bilinmeyen: set[str] = set()
    toplam = {"llm_cagri": 0, "girdi_token": 0, "cikti_token": 0, "gorsel_ai": 0, "gorsel_cache": 0,
              "ses_karakter": 0, "klip_sn": 0.0, "basarisiz_deneme": 0, "basarisiz_usd": 0.0, "usd": 0.0}
    for r in kayitlar:
        a = asamalar.setdefault(r["asama"], {"llm_cagri": 0, "girdi_token": 0, "cikti_token": 0, "gorsel_ai": 0,
                                             "gorsel_cache": 0, "ses_karakter": 0, "klip_sn": 0.0,
                                             "basarisiz_deneme": 0, "usd": 0.0, "modeller": set()})
        usd = _usd(r, gun)
        if r["tur"] == "basarisiz":
            for d in (a, toplam):
                d["basarisiz_deneme"] += 1
            toplam["basarisiz_usd"] += usd
        elif r["tur"] == "ses":
            for d in (a, toplam):
                d["ses_karakter"] += r["karakter"]
        elif r["tur"] == "klip":
            for d in (a, toplam):
                d["klip_sn"] += r["sure_sn"]
        elif r["tur"] == "llm":
            for d in (a, toplam):
                d["llm_cagri"] += 1
                d["girdi_token"] += r["girdi_token"]
                d["cikti_token"] += r["cikti_token"]
        else:
            alan = "gorsel_ai" if r.get("kaynak") == "ai" else "gorsel_cache"
            a[alan] += 1
            toplam[alan] += 1
        if r.get("model"):
            a["modeller"].add(r.get("model_surumu") or r["model"])
        if usd is None:
            bilinmeyen.add(f"{r['asama']}:{r.get('model_surumu') or r.get('model')}"
                           + (" (token yok)" if r.get("token_bilinmiyor") else ""))
            continue
        a["usd"] += usd
        toplam["usd"] += usd
    for a in asamalar.values():
        a["modeller"] = sorted(a["modeller"])
        a["usd"] = round(a["usd"], 4)
        a["tl"] = round(a["usd"] * tl_kur, 2)
    toplam["usd"] = round(toplam["usd"], 4)
    toplam["basarisiz_usd"] = round(toplam["basarisiz_usd"], 4)
    toplam["tl"] = round(toplam["usd"] * tl_kur, 2)
    return {"asamalar": asamalar, "toplam": toplam, "usd_try": tl_kur, "fiyat_tarihi": FIYAT_TARIHI,
            "fiyat_kaynagi": FIYAT_KAYNAGI, "fiyat_bilinmiyor": sorted(bilinmeyen),
            "not": "Tahmini liste fiyatı (ücretli katman). Ücretsiz katmanda fatura 0 olabilir; önbellekten gelen görsel 0 TL; "
                   "başarısız deneme/tekrarlar çağrı tahminiyle (muhafazakâr) eklenir."}


def markdown(o: dict, baslik: str = "Maliyet fişi (tahmini)") -> str:
    t = o["toplam"]
    s = [f"### {baslik}", "",
         f"**Toplam: ${t['usd']:.4f} ≈ {t['tl']:.2f} TL** (kur {o['usd_try']}) · {t['llm_cagri']} Gemini çağrısı "
         f"({t['girdi_token']} girdi / {t['cikti_token']} çıktı token) · {t['gorsel_ai']} AI görsel, "
         f"{t['gorsel_cache']} önbellek görseli · {t['basarisiz_deneme']} başarısız deneme/tekrar "
         f"(${t['basarisiz_usd']:.4f})", "",
         "| aşama | çağrı | girdi tok. | çıktı tok. | AI görsel | önbellek | USD | TL |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for ad, a in sorted(o["asamalar"].items(), key=lambda x: -x[1]["usd"]):
        s.append(f"| {ad} | {a['llm_cagri']} | {a['girdi_token']} | {a['cikti_token']} | {a['gorsel_ai']} | "
                 f"{a['gorsel_cache']} | {a['usd']:.4f} | {a['tl']:.2f} |")
    if o["fiyat_bilinmiyor"]:
        s += ["", f"⚠️ Fiyatı/tokenı bilinmeyen (toplama katılmadı): {', '.join(o['fiyat_bilinmiyor'])}"]
    s += ["", f"_{o['not']} Fiyatlar: {o['fiyat_kaynagi']}, {o['fiyat_tarihi']}._", ""]
    return "\n".join(s)


_AKTIF = Fis()


def aktif() -> Fis:
    return _AKTIF


def baslat(kayitlar: list[dict] | None = None) -> Fis:
    """Yeni koşu: sayaç sıfırlanır (kurguda planın kayıtlarıyla başlatılır)."""
    global _AKTIF
    _AKTIF = Fis(kayitlar)
    return _AKTIF
