"""Faz-67 — sinematik dönem görselleri: Gemini yerel görsel üretimi ("Nano Banana") + stil kilidi + kalite kapısı.

API (doğrulama, 2026-11-28; ai.google.dev/gemini-api/docs/generate-content/image-generation ve depodaki çalışan
kaos/veo.py · kaos/marka.py · kaos/boya.py ile aynı yapı):
  POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent   (başlık: x-goog-api-key)
  generationConfig: {responseModalities: ["IMAGE"], imageConfig: {aspectRatio, imageSize}}
  yanıt: candidates[0].content.parts[*].inlineData.data (base64; mimeType image/png). 'thought: true' parçalar atlanır.
Modeller (resmî belge): gemini-3.1-flash-image (Nano Banana 2) ve gemini-3.1-flash-lite-image (Nano Banana 2 Lite,
yalnız 1K). Imagen modelleri kullanımdan kalktı (Google: 2026 yazında kapatıldı) — kullanılmaz. Belgedeki REST örneği
oran/boyutu 'responseFormat.image' altında da gösteriyor; iki alan adı arasındaki tutarsızlık nedeniyle dönen görselin
oranı HER ZAMAN ölçülür ve gerekirse merkezden kayıpsız (büyütmesiz) kırpılır. Model adı uydurulmaz:
AI_GORSEL_MODELLERI ortam değişkeniyle yalnız sıra/alt küme değiştirilir; 404 veren model o çalıştırmada atlanır.

Güvenilirlik: sınırlı tekrar (429 / 5xx / zaman aşımı / ağ; Retry-After'a uyulur, üst sınırlı), eşzamanlılık
semaforu (429 önleme), istem özetiyle disk önbelleği (başarılı sahne yeniden üretilmez), sahne başına kayıt
(durum, kaynak ai|cache|commons, model, deneme, retry, süre, hata). Sahte başarı yoktur: görsel yoksa 'basarisiz'.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import cv2
import numpy as np

SURUM = "ai-gorsel-1"
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELLER = ("gemini-3.1-flash-image", "gemini-3.1-flash-lite-image")
BOYUT = {"gemini-3.1-flash-image": "2K", "gemini-3.1-flash-lite-image": "1K"}   # Lite yalnız 1K destekler
ORAN = {"shorts": "9:16", "uzun": "16:9"}
EN_AZ_KISA_KENAR = 720          # 1K 9:16 ≈ 768 px kısa kenar; altı reddedilir
EN_AZ_DOLGU = 400               # Faz-74: tam ekran doldurma (yatay/şeritli görsel → 9:16 kırp+ölçekle) için en az kısa kenar
SERIT_ESIGI = 0.22              # satır/sütun ayrıntısı merkez medyanının bu oranının altındaysa şerit (bulanık/düz bant)
SERIT_EN_AZ = 0.03              # şerit en az kenarın %3'ü; iki karşı kenarda birden (simetrik letterbox/pillarbox)
LISANS = "AI-URETIM"
TEKRARLI = ("kota", "sunucu", "zaman_asimi", "ag")      # aynı modelde sınırlı tekrar
MODEL_DEGISTIR = ("model_yok", "istek_gecersiz", "yetki", "icerik_yok", "engellendi")


class GorselHatasi(Exception):
    def __init__(self, sinif: str, mesaj: str, http: int | None = None, bekle: float | None = None):
        super().__init__(f"{sinif}: {mesaj}")
        self.sinif, self.http, self.bekle = sinif, http, bekle


def modeller() -> tuple[str, ...]:
    e = os.environ.get("AI_GORSEL_MODELLERI", "").strip()
    secim = tuple(m.strip() for m in e.split(",") if m.strip()) or MODELLER
    bilinmeyen = [m for m in secim if m not in MODELLER]
    if bilinmeyen:   # uydurma model adı yok: yalnız belgede doğrulanmış modeller
        raise GorselHatasi("yapilandirma", f"doğrulanmamış görsel modeli: {bilinmeyen} (geçerli: {', '.join(MODELLER)})")
    return secim


def govde(istem: str, oran: str, model: str, referanslar: list | None = None) -> dict:
    """Faz-84: referanslar (PNG/JPEG bayt) verilirse istemden önce görsel parçası olarak eklenir (karakter tutarlılığı)."""
    parcalar = [{"inlineData": {"mimeType": "image/jpeg" if r[:2] == b"\xff\xd8" else "image/png",
                                "data": base64.b64encode(r).decode()}} for r in referanslar or []]
    return {"contents": [{"role": "user", "parts": parcalar + [{"text": istem}]}],
            "generationConfig": {"responseModalities": ["IMAGE"],
                                 "imageConfig": {"aspectRatio": oran, "imageSize": BOYUT.get(model, "1K")}}}


def _gonder(url: str, veri: dict, anahtar: str, zaman_asimi: float) -> dict:
    """Gerçek HTTP. Hata sınıflandırması GorselHatasi ile (anahtar mesaja/loga girmez)."""
    req = urllib.request.Request(url, data=json.dumps(veri).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": anahtar})
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        ra = e.headers.get("Retry-After") if e.headers else None
        bekle = float(ra) if ra and re.fullmatch(r"\d+(\.\d+)?", ra) else None
        sinif = {429: "kota", 404: "model_yok", 400: "istek_gecersiz", 401: "yetki", 403: "yetki"}.get(
            e.code, "sunucu" if e.code >= 500 else "istek_gecersiz")
        raise GorselHatasi(sinif, f"HTTP {e.code}", e.code, bekle) from None
    except TimeoutError:
        raise GorselHatasi("zaman_asimi", f"{zaman_asimi} sn") from None
    except urllib.error.URLError as e:
        raise GorselHatasi("zaman_asimi" if "timed out" in str(e.reason) else "ag", str(e.reason)[:120]) from None


def gorsel_ayikla(yanit: dict) -> bytes:
    adaylar = yanit.get("candidates") or []
    if not adaylar:
        neden = (yanit.get("promptFeedback") or {}).get("blockReason")
        raise GorselHatasi("engellendi" if neden else "icerik_yok", neden or "aday yok")
    for p in (adaylar[0].get("content") or {}).get("parts") or []:
        d = p.get("inlineData") or p.get("inline_data") or {}
        if d.get("data") and not p.get("thought"):
            return base64.b64decode(d["data"])
    neden = adaylar[0].get("finishReason")
    raise GorselHatasi("engellendi" if neden in ("SAFETY", "PROHIBITED_CONTENT", "IMAGE_SAFETY") else "icerik_yok",
                       f"görsel parçası yok ({neden})")


class Uretici:
    """Sınırlı tekrarlı, eşzamanlılığı sınırlı görsel istemcisi. gonder/uyku testte taklit edilir."""

    def __init__(self, anahtar: str, gonder=None, modeller_: tuple | None = None, deneme: int = 3,
                 beklemeler: tuple = (4.0, 12.0, 30.0), en_cok_bekleme: float = 60.0, eszamanli: int = 2,
                 zaman_asimi: float = 180.0, uyku=time.sleep):
        if not anahtar:
            raise GorselHatasi("anahtar", "GEMINI_API_KEY yok; görsel üretilmedi (sahte başarı yok)")
        self.anahtar, self.gonder = anahtar, gonder or _gonder
        self.modeller = tuple(modeller_ or modeller())
        self.deneme, self.beklemeler, self.en_cok_bekleme = max(1, deneme), beklemeler, en_cok_bekleme
        self.zaman_asimi, self.uyku = zaman_asimi, uyku
        self._sema = threading.Semaphore(max(1, eszamanli))
        self._kilit = threading.Lock()
        self.cagri = 0
        self.retry = 0
        self.yok_modeller: set[str] = set()

    def _say(self, alan: str) -> None:
        with self._kilit:
            setattr(self, alan, getattr(self, alan) + 1)

    def uret(self, istem: str, oran: str, referanslar: list | None = None) -> dict:
        """{'veri': bytes, 'model', 'deneme', 'retry', 'hatalar'} ya da GorselHatasi('tukendi')."""
        hatalar, retry = [], 0
        for model in self.modeller:
            if model in self.yok_modeller:
                continue
            for d in range(self.deneme):
                from motor.orkestrasyon import butce, maliyet
                tahmin_usd = maliyet.gorsel_fiyati(model) or max(maliyet.GORSEL_FIYAT.values())
                tahmin_tl = butce.cagri_oncesi("gorsel", "gorsel", tahmin_usd)   # Faz-71: aşılacaksa gönderilmez
                try:
                    try:
                        with self._sema:
                            self._say("cagri")
                            y = self.gonder(API.format(model=model), govde(istem, oran, model, referanslar), self.anahtar,
                                            self.zaman_asimi)
                        veri = gorsel_ayikla(y)
                    except Exception as e:   # başarısız deneme/tekrar: tahminle harcamaya
                        maliyet.aktif().basarisiz("gorsel", "gorsel", model, tahmin_usd,
                                                  getattr(e, "sinif", type(e).__name__), tahmin_tl)
                        raise
                    maliyet.aktif().gorsel("gorsel", model, "ai", tahmin_tl)   # dönen (faturalanan) her görsel
                    return {"veri": veri, "model": model, "deneme": len(hatalar) + 1, "retry": retry,
                            "hatalar": hatalar}
                except GorselHatasi as e:
                    hatalar.append({"model": model, "sinif": e.sinif, "http": e.http})
                    if e.sinif == "model_yok":
                        self.yok_modeller.add(model)
                    if e.sinif not in TEKRARLI or d == self.deneme - 1:
                        break
                    bekle = min(self.en_cok_bekleme, e.bekle if e.bekle is not None
                                else self.beklemeler[min(d, len(self.beklemeler) - 1)])
                    retry += 1
                    self._say("retry")
                    self.uyku(bekle)
        raise GorselHatasi("tukendi", "; ".join(f"{h['model']}:{h['sinif']}" for h in hatalar) or "model yok")


# ------------------------------------------------------------------ kalite kapısı

def _oran_sayi(oran: str) -> float:
    a, b = oran.split(":")
    return float(a) / float(b)


HEDEF_BOYUT = {"9:16": (1080, 1920), "16:9": (1920, 1080)}   # yönelim düzeltmesinde yeniden ölçekleme hedefi
OKUMA = cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION      # EXIF yönü de uygulanmaz: görsel ASLA döndürülmez


def yonelim_uyumsuz(w: int, h: int, oran: str) -> bool:
    """Dikey hedefte yatay görsel ya da yatay hedefte dikey görsel."""
    hedef = _oran_sayi(oran)
    return (hedef < 1 and w > h) or (hedef > 1 and h > w)


def merkez_kirp(img: np.ndarray, oran: str) -> tuple[np.ndarray, list[int] | None]:
    """Hedef en-boy oranına merkezden kırpma (döndürme yok). Dönüş: (görsel, [x0, y0, w, h] ya da None)."""
    h, w = img.shape[:2]
    hedef = _oran_sayi(oran)
    if abs(w / h - hedef) / hedef <= 0.01:
        return img, None
    if w / h > hedef:
        nw = int(round(h * hedef))
        x0 = (w - nw) // 2
        return img[:, x0:x0 + nw], [x0, 0, nw, h]
    nh = int(round(w / hedef))
    y0 = (h - nh) // 2
    return img[y0:y0 + nh, :], [0, y0, w, nh]


def yonelim_duzelt(img: np.ndarray, oran: str) -> tuple[np.ndarray, dict | None]:
    """Yönelim uyumsuzsa: 90° döndürme YOK — merkezden kırp + hedef boyuta yeniden ölçekle. Uyumluysa (img, None)."""
    h, w = img.shape[:2]
    if not yonelim_uyumsuz(w, h, oran):
        return img, None
    k, kirpma = merkez_kirp(img, oran)
    tw, th = HEDEF_BOYUT.get(oran) or (k.shape[1], k.shape[0])
    o = cv2.resize(k, (tw, th), interpolation=cv2.INTER_AREA if k.shape[1] >= tw else cv2.INTER_CUBIC)
    return o, {"ozgun": [w, h], "hedef_oran": oran, "kirpma": kirpma, "kirpilan": [k.shape[1], k.shape[0]],
               "olceklenen": [tw, th], "duzeltme": "merkez_kirpma+olcekleme", "donduruldu": False}


def _bant(detay: np.ndarray, esik: float) -> int:
    n = 0
    for v in detay:
        if v >= esik:
            break
        n += 1
    return n


def serit_bul(img: np.ndarray) -> dict | None:
    """Görselin İÇİNE gömülü bulanık/düz şeritleri (letterbox üst-alt ya da pillarbox sol-sağ) bulur. Yalnız iki karşı
    kenarda birden ve benzer kalınlıkta (simetrik) ise şerit sayılır — yalnız üstte duran sade gökyüzü şerit değildir.
    Dönüş: {'ust','alt','sol','sag'} piksel ya da None."""
    import cv2 as _cv2
    g = _cv2.cvtColor(img, _cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    lap = np.abs(_cv2.Laplacian(g.astype(np.float32), _cv2.CV_32F, ksize=3))
    h, w = g.shape
    out = {"ust": 0, "alt": 0, "sol": 0, "sag": 0}
    for eksen, (a, b) in ((1, ("ust", "alt")), (0, ("sol", "sag"))):
        d = lap.mean(axis=eksen)
        n = len(d)
        ref = float(np.percentile(d, 90))   # içerik dar bir bant olsa da (aşırı letterbox) ayrıntı referansı
        if ref <= 1e-3:
            continue
        esik = ref * SERIT_ESIGI
        x, y = _bant(d, esik), _bant(d[::-1], esik)
        en_az = SERIT_EN_AZ * n
        keskin = (x < n and float(d[x:x + 8].mean()) >= 0.5 * ref) and (y < n and float(d[n - y - 8:n - y].mean()) >= 0.5 * ref)
        # şerit sınırı keskin olmalı (gömülü bant); doğal gökyüzü/zemin geçişi kademelidir → şerit sayılmaz
        if x >= en_az and y >= en_az and min(x, y) / max(x, y) >= 0.6 and x + y < n * 0.9 and keskin:
            out[a], out[b] = x, y
    return out if any(out.values()) else None


def doluluk(img: np.ndarray, oran: str = "9:16") -> float:
    """Kadraj doluluk oranı (0–1): gömülü şerit dışındaki alan × hedef orana uyum. Tam ekran 9:16 = 1.0."""
    h, w = img.shape[:2]
    s = serit_bul(img) or {"ust": 0, "alt": 0, "sol": 0, "sag": 0}
    alan = (h - s["ust"] - s["alt"]) * (w - s["sol"] - s["sag"]) / (h * w)
    hedef = _oran_sayi(oran)
    uyum = min(w / h, hedef) / max(w / h, hedef)
    return round(alan * uyum, 4)


def tam_ekran(img: np.ndarray, oran: str, en_az: int = EN_AZ_DOLGU) -> tuple[np.ndarray, dict | None]:
    """Faz-74 tam ekran kadraj: gömülü şerit varsa içerik bölgesine kırpılır; içerik hedef orandan farklıysa merkezden
    kırpılıp hedef boyuta (9:16 → 1080×1920) ölçeklenir. Döndürme ve bulanık dolgu YOK. Gerek yoksa (img, None).
    Kırpılan kısa kenar en_az altındaysa GorselHatasi('kalite')."""
    h, w = img.shape[:2]
    s = serit_bul(img)
    if s is None:
        return img, None
    icerik = img[s["ust"]: h - s["alt"], s["sol"]: w - s["sag"]]
    k, kirpma = merkez_kirp(icerik, oran)
    if min(k.shape[:2]) < en_az:
        raise GorselHatasi("kalite", f"gömülü şerit kırpılınca içerik {k.shape[1]}x{k.shape[0]}; kısa kenar < {en_az}")
    tw, th = HEDEF_BOYUT.get(oran) or (k.shape[1], k.shape[0])
    import cv2 as _cv2
    o = _cv2.resize(k, (tw, th), interpolation=_cv2.INTER_AREA if k.shape[1] >= tw else _cv2.INTER_CUBIC)
    return o, {"serit": s, "icerik": [icerik.shape[1], icerik.shape[0]], "kirpilan": [k.shape[1], k.shape[0]],
               "olceklenen": [tw, th], "duzeltme": "serit_kirpma+tam_ekran", "bulanik_dolgu": False}


def kalite(veri: bytes, oran: str, en_az: int = EN_AZ_KISA_KENAR) -> tuple[bytes, dict]:
    """Çözülebilir mi, hedef orana merkezden kırpma, kısa kenar, boş/tek renk değil. Aynı yönelimde büyütme yok;
    yönelim uyumsuzsa (dikey videoya yatay görsel ya da tersi) asla döndürülmez: merkezden kırpılıp hedef boyuta
    ölçeklenir (kırpılan kısa kenar yine en_az kuralına tabidir). Dönüş: (PNG baytları, ölçüm). Geçmezse
    GorselHatasi('kalite')."""
    from motor.varlik import goruntu_yonu
    veri, exif = goruntu_yonu.bayt_normalize(veri)   # Faz-75b: EXIF yönü açıkça dik konuma (kadraj için döndürme değil)
    img = cv2.imdecode(np.frombuffer(veri, np.uint8), OKUMA)
    if img is None:
        raise GorselHatasi("kalite", "görsel çözülemedi")
    h, w = img.shape[:2]
    img, serit = tam_ekran(img, oran)   # Faz-74: modelin gömdüğü bulanık üst/alt (ya da sol/sağ) şerit → tam ekran
    if serit:
        std = float(img.std())
        if std < 12.0:
            raise GorselHatasi("kalite", f"görsel boş ya da tek renk (std {std:.1f})")
        ok, png = cv2.imencode(".png", img)
        return png.tobytes(), {"ozgun": [w, h], "cozunurluk": [img.shape[1], img.shape[0]], "kirpma": None,
                               "std": round(std, 1), "tam_ekran": serit, **({"exif": exif} if exif.get("duzeltildi") else {})}
    if yonelim_uyumsuz(w, h, oran):
        k, _ = merkez_kirp(img, oran)
        if min(k.shape[:2]) < min(en_az, EN_AZ_DOLGU):   # Faz-74: tam ekran doldurma için 400 px yeter
            raise GorselHatasi("kalite", f"yönelim uyumsuz ({w}x{h}, hedef {oran}); merkezden kırpınca kısa kenar "
                                         f"{min(k.shape[:2])} < {en_az}")
        img, yon = yonelim_duzelt(img, oran)
        std = float(img.std())
        if std < 12.0:
            raise GorselHatasi("kalite", f"görsel boş ya da tek renk (std {std:.1f})")
        ok, png = cv2.imencode(".png", img)
        return png.tobytes(), {"ozgun": [w, h], "cozunurluk": [img.shape[1], img.shape[0]], "kirpma": yon["kirpma"],
                               "std": round(std, 1), "yonelim": yon, **({"exif": exif} if exif.get("duzeltildi") else {})}
    hedef = _oran_sayi(oran)
    kirpma = None
    if abs(w / h - hedef) / hedef > 0.01:
        if w / h > hedef:
            nw = int(round(h * hedef))
            x0 = (w - nw) // 2
            img, kirpma = img[:, x0:x0 + nw], [x0, 0, nw, h]
        else:
            nh = int(round(w / hedef))
            y0 = (h - nh) // 2
            img, kirpma = img[y0:y0 + nh, :], [0, y0, w, nh]
    h2, w2 = img.shape[:2]
    if min(h2, w2) < en_az:
        raise GorselHatasi("kalite", f"çözünürlük {w2}x{h2}; kısa kenar en az {en_az}")
    std = float(img.std())
    if std < 12.0:
        raise GorselHatasi("kalite", f"görsel boş ya da tek renk (std {std:.1f})")
    ok, png = cv2.imencode(".png", img)
    return png.tobytes(), {"ozgun": [w, h], "cozunurluk": [w2, h2], "kirpma": kirpma, "std": round(std, 1),
                           **({"exif": exif} if exif.get("duzeltildi") else {})}


def fark_ozeti(png: bytes) -> str:
    """Algısal fark özeti (dHash, 64 bit): aynı/çok benzer görselin iki sahnede kullanılmasını yakalamak için."""
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    k = cv2.resize(img, (9, 8), interpolation=cv2.INTER_AREA)
    return "".join("1" if x else "0" for x in (k[:, 1:] > k[:, :-1]).flatten())


# ------------------------------------------------------------------ stil kilidi ve sahne istemi

def _yuzyil(yil: int) -> str:
    y = (abs(yil) - 1) // 100 + 1
    son = {1: "st", 2: "nd", 3: "rd"}.get(y % 10 if y % 100 not in (11, 12, 13) else 0, "th")
    return f"{y}{son} century" + (" BCE" if yil < 0 else "")


def stil_kilidi(baslik: str, yil: int | None, yer: str, taraflar: list[str], olay_turu: str = "kara") -> dict:
    """Video başına TEK sabit görsel stil, palet ve ışık (deterministik). Bütün sahne istemlerine aynen girer."""
    if olay_turu == "deniz":
        palet = "deep teal, slate grey, storm-blue and pale gold highlights"
    elif yil is not None and yil < 500:
        palet = "sun-bleached sand, terracotta, bronze and muted ochre"
    else:
        palet = "earthy ochre, raw umber, muted crimson and steel grey"
    donem = (f"{_yuzyil(yil)} ({yil if yil > 0 else f'{-yil} BCE'})" if yil is not None else "the period of the event")
    t = ", ".join(taraflar) if taraflar else "the historical participants"
    stil = {
        "stil": "museum-quality historical oil painting in the manner of 19th-century academic history painting; "
                "painterly realism, consistent visible brushwork and canvas texture across every scene",
        "palet": palet,
        "isik": "low golden-hour side light, atmospheric haze and dust, natural dramatic contrast, no neon or fantasy glow",
        "donem": f"{baslik}, {yer}, {donem}. Depict only {t} as they were in {donem}: period-accurate costume, armor, "
                 "weapons, banners and architecture of that exact era and region; no anachronistic armor, firearms, "
                 "castles, ships or buildings from other centuries",
        "yasaklar": "no text, no letters, no captions, no numbers, no watermark, no signature, no logo, no frame or border, "
                    "no modern objects, no cartoon, anime, comic or fantasy style, no gore",
    }
    stil["metin"] = (f"STYLE LOCK (identical for every scene of this documentary): {stil['stil']}. Palette: {stil['palet']}. "
                     f"Lighting: {stil['isik']}. Historical accuracy: {stil['donem']}.")
    stil["ozet"] = hashlib.sha256(json.dumps(stil, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    return stil


OLCEK = {"genis": "wide establishing shot, landscape and armies small in frame",
         "orta": "medium shot, groups of figures fill the middle of the frame",
         "yakin": "close shot of one or two figures (head and shoulders to waist)"}


def sahne_istemi(stil: dict, sahne: dict, oran: str) -> str:
    yon = "vertical" if _oran_sayi(oran) < 1 else "horizontal"
    return (f"{stil['metin']}\nSCENE: {str(sahne.get('istem_en') or '').strip()}\n"
            f"FRAMING: {OLCEK.get(sahne.get('olcek'), OLCEK['orta'])}; composed natively for a {oran} {yon} frame, "
            "main subject inside the central safe area, nothing important at the edges.\n"
            f"FORBIDDEN: {stil['yasaklar']}.")


def istem_ozeti(istem: str, oran: str) -> str:
    return hashlib.sha256(json.dumps([SURUM, istem, oran], ensure_ascii=False).encode()).hexdigest()[:24]


# ------------------------------------------------------------------ sahne üretimi (cache → AI → ilgili Commons → hata)

def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def kayit_yaz(hedef: Path, gid: str, png: bytes, olcum: dict, sahne: dict, stil: dict, istem: str, oran: str,
              model: str, konu_bilgi: dict) -> dict:
    yol = hedef / f"{gid}.png"
    yol.write_bytes(png)
    k = {"gorsel_id": gid, "kaynak_url": f"ai://{model}/{istem_ozeti(istem, oran)}",
         "kaynak_kurum": "Gemini API (yapay zekâ üretimi)", "eser_adi": sahne.get("aciklama") or gid,
         "tarih": str(konu_bilgi.get("yil") or "bilinmiyor"), "bolge": konu_bilgi.get("yer") or "bilinmiyor",
         "donem": konu_bilgi.get("donem") or "bilinmiyor", "kultur": "temsilî (AI)", "taraf_faction": "temsilî",
         "gorsel_turu": "ai_donem_sahnesi", "uygun_sahne_turleri": [sahne.get("sahne") or "baglam"],
         "cozunurluk": olcum["cozunurluk"], "ozne_bilgisi": {"kutu": [0.1, 0.1, 0.9, 0.9], "tur": "cok_figurlu",
                                                             "kutu_kaynagi": "otomatik"},
         "onerilen_seviye": "kenburns", "derinlik_uygunlugu": "orta", "lisans_turu": LISANS,
         "lisans_kisa_adi": "AI tarafından üretildi (Gemini API; SynthID filigranlı)",
         "kamu_mali_gerekcesi": "Kaynak eser değil: bu belgesel için yapay zekâ ile üretilmiş temsilî sahne",
         "lisans_dogrulandi": True, "onay": {"kaynak_edinimi": "ai_uretim", "insan_onayi": False, "tarih": str(date.today())},
         "yerel_yol": str(yol), "sha256": _sha(yol),
         "uretim": {"surum": SURUM, "model": model, "istem": istem, "istem_ozeti": istem_ozeti(istem, oran), "oran": oran,
                    "stil_ozeti": stil["ozet"], "olcek": sahne.get("olcek"), "kalite": olcum, "fark_ozeti": fark_ozeti(png)}}
    (hedef / f"{gid}.json").write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n")
    return k


def onbellek_yonelimi(j: Path, k: dict, oran: str) -> dict:
    """Önbellekten okunan görselin boyutları hedef yönelimle uyumsuzsa: döndürmeden merkezden kırpıp ölçekle, dosyayı
    ve kaydı (sha256, çözünürlük, fark özeti) güncelle. Uyumluysa kayıt aynen döner."""
    p = Path(k["yerel_yol"])
    from motor.varlik import goruntu_yonu
    veri, exif = goruntu_yonu.bayt_normalize(p.read_bytes())   # Faz-75b: EXIF yönü dik konuma
    img = cv2.imdecode(np.frombuffer(veri, np.uint8), OKUMA)
    if img is None:
        raise ValueError("önbellek görseli okunamadı")
    if exif.get("duzeltildi"):   # dik hâli dosyaya yazılır (etiket kalkar); sonra yönelim/tam ekran kuralları
        ok, png0 = cv2.imencode(".png", img)
        p.write_bytes(png0.tobytes())
        k = dict(k, sha256=_sha(p), cozunurluk=[img.shape[1], img.shape[0]])
    img2, yon = yonelim_duzelt(img, oran)
    if yon is None:
        img2, yon = tam_ekran(img, oran)   # Faz-74: önbellekteki gömülü şeritli görsel de tam ekrana
    if yon is None:
        if exif.get("duzeltildi"):
            j.write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n")
        return k
    ok, png = cv2.imencode(".png", img2)
    p.write_bytes(png.tobytes())
    k = dict(k, sha256=_sha(p), cozunurluk=[img2.shape[1], img2.shape[0]])
    u = dict(k.get("uretim") or {})
    u["fark_ozeti"] = fark_ozeti(png.tobytes())
    u["kalite"] = dict(u.get("kalite") or {}, cozunurluk=k["cozunurluk"], yonelim=yon)
    k["uretim"] = u
    j.write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n")
    return k


def onbellekten(hedef: Path, gid: str, istem: str, oran: str) -> dict | None:
    j = hedef / f"{gid}.json"
    if not j.exists():
        return None
    try:
        k = json.loads(j.read_text())
        p = Path(k["yerel_yol"])
        if (k.get("uretim") or {}).get("istem_ozeti") == istem_ozeti(istem, oran) and p.is_file() and _sha(p) == k["sha256"]:
            return onbellek_yonelimi(j, k, oran)
    except (KeyError, ValueError, OSError, GorselHatasi):   # Faz-74: tam ekrana getirilemeyen şeritli önbellek → yeniden
        return None
    return None


def sahne_uret(sahne: dict, stil: dict, oran: str, uretici: Uretici | None, hedef: Path, konu_bilgi: dict,
               commons_yedek=None, saat=time.time) -> tuple[dict | None, dict]:
    """(görsel kaydı ya da None, sahne raporu). Sıra: önbellek → AI (+kalite) → İLGİLİ Commons → başarısız."""
    gid = sahne["gorsel_id"]
    istem = sahne_istemi(stil, sahne, oran)
    t0 = saat()
    r = {"gorsel_id": gid, "durum": "basarisiz", "kaynak": None, "model": None, "deneme": 0, "retry": 0,
         "sure_sn": 0.0, "hata": None, "istem_ozeti": istem_ozeti(istem, oran)}
    k = onbellekten(hedef, gid, istem, oran)
    if k:
        r.update(durum="tamam", kaynak="cache", model=k["uretim"]["model"])
        if (k["uretim"].get("kalite") or {}).get("yonelim"):
            r["yonelim"] = k["uretim"]["kalite"]["yonelim"]
        from motor.orkestrasyon import maliyet   # önbellekten: 0 USD
        maliyet.aktif().gorsel("gorsel", k["uretim"]["model"], "cache")
        return k, r
    if uretici is not None:
        try:
            u = uretici.uret(istem, oran)
            r.update(deneme=u["deneme"], retry=u["retry"], model=u["model"])
            png, olcum = kalite(u["veri"], oran)
            k = kayit_yaz(hedef, gid, png, olcum, sahne, stil, istem, oran, u["model"], konu_bilgi)
            r.update(durum="tamam", kaynak="ai", sure_sn=round(saat() - t0, 2))
            if olcum.get("yonelim"):
                r["yonelim"] = olcum["yonelim"]
            return k, r
        except GorselHatasi as e:
            r["hata"] = str(e)
    else:
        r["hata"] = "AI üretici yok"
    if commons_yedek is not None:
        k = commons_yedek(sahne)
        if k:
            r.update(durum="tamam", kaynak="commons", sure_sn=round(saat() - t0, 2))
            return k, r
        r["hata"] = (r["hata"] or "") + "; ilgili ve lisanslı Commons görseli bulunamadı"
    r["sure_sn"] = round(saat() - t0, 2)
    return None, r


def toplu_uret(sahneler: list[dict], stil: dict, oran: str, uretici: Uretici | None, hedef: Path, konu_bilgi: dict,
               commons_yedek=None, eszamanli: int = 2) -> tuple[list[dict], list[dict]]:
    """Sahneleri kontrollü eşzamanlılıkla üretir; sıra korunur. Aynı/çok benzer görsel (dHash ≤ 4) ikinci kez kabul
    edilmez. Dönüş: (başarılı kayıtlar, sahne raporları)."""
    hedef.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=max(1, eszamanli)) as ex:
        sonuclar = list(ex.map(lambda s: sahne_uret(s, stil, oran, uretici, hedef, konu_bilgi, commons_yedek), sahneler))
    kabul, raporlar, ozetler = [], [], []
    for k, r in sonuclar:
        fo = ((k or {}).get("uretim") or {}).get("fark_ozeti")
        if k and fo and any(sum(a != b for a, b in zip(fo, x)) <= 4 for x in ozetler):
            r.update(durum="basarisiz", hata="başka bir sahnenin görseliyle neredeyse aynı (dHash)")
            k = None
        if k:
            kabul.append(k)
            if fo:
                ozetler.append(fo)
        raporlar.append(r)
    return kabul, raporlar


def rapor_ozeti(raporlar: list[dict], uretici: Uretici | None) -> dict:
    say = {x: sum(1 for r in raporlar if r["kaynak"] == x and r["durum"] == "tamam") for x in ("ai", "cache", "commons")}
    return {"sahne": len(raporlar), "ai": say["ai"], "cache": say["cache"], "commons": say["commons"],
            "basarisiz": sum(1 for r in raporlar if r["durum"] != "tamam"),
            "tekrar_denenen": sum(1 for r in raporlar if r["retry"]),
            "api_cagri": getattr(uretici, "cagri", 0), "retry": getattr(uretici, "retry", 0),
            "modeller": sorted({r["model"] for r in raporlar if r["model"]}), "sahneler": raporlar}
