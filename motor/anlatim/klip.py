"""Faz-84 — sinematik video klipleri: dönem resmini (kanca / 'gorsel' sahnesi) kısa gerçek harekete çevirir.

Sağlayıcılar (Faz-84): FAL_KEY varsa fal.ai kuyruğunda MiniMax Hailuo 02 (en ucuz; 512P ~0,017 $/sn, 768P ~0,045 $/sn),
yoksa mevcut GEMINI_API_KEY ile Gemini Omni 1.1 Flash (Interactions API; 360p ~0,034 $/sn, 720p ~0,10 $/sn).
Kalite: varsayılan hepsi 'ekonomik' (512P / 360p); depo değişkeni KLIP_KALITE=iyi hepsini, =kanca yalnız kancayı iyi yapar.
Anahtar yoksa ya da çağrı başarısız olursa sahne hareketli resim (Ken Burns) olarak kalır ve rapora yazılır —
uydurma klip yok, yayın aksamaz.

Maliyeti düşürmek için klip ekranda AGIR_CEKIM kat yavaş oynatılır (ffmpeg minterpolate; sinematik ağır çekim).
Bütçe: biçim başına üretilecek toplam klip saniyesi (KLIP_SN) — Shorts ~18 sn (3 klip), uzun ~138 sn (ekranda ~3,5 dk).
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

KUYRUK = "https://queue.fal.run"
MODEL = os.environ.get("KLIP_MODELI", "fal-ai/minimax/hailuo-02/standard/image-to-video")
CIKTI_SN = 6                         # Hailuo 02: 6 ya da 10 sn (Gemini Omni süresini model belirler; ölçülür)
OMNI_MODEL = "gemini-omni-1.1-flash"
OMNI_SN = 10                         # Faz-84 gerçek koşu: Omni görselden ~10 sn klip üretti
OMNI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
# liste fiyatı tahminleri (USD/sn); gerçek fatura sağlayıcı panelinde
FIYAT = {("fal", "iyi"): 0.045, ("fal", "ekonomik"): 0.017, ("gemini", "iyi"): 0.10, ("gemini", "ekonomik"): 0.034}
COZUNURLUK = {("fal", "iyi"): "768P", ("fal", "ekonomik"): "512P", ("gemini", "iyi"): "720p", ("gemini", "ekonomik"): "360p"}
SN_FIYAT_USD = FIYAT[("fal", "iyi")]
AGIR_CEKIM = 1.5
KLIP_SN = {"shorts": 18, "uzun": 138}   # sahne süreleri bilinmiyorsa üretilen sn (ağır çekimle ekranda ~1,5 katı)
KLIP_ORANI = 0.35                        # Faz-86b (kullanıcı kararı): ekran süresinin %35'i gerçek video
EN_COK_KLIP_SN = {"shorts": 30, "uzun": 260}   # güvenlik tavanı (üretilen sn)
HAREKET_STILI = ("slow cinematic camera movement, natural subtle motion of people, cloth and smoke, "
                 "historically accurate, no text, no morphing, no sudden cuts")


class KlipHatasi(Exception):
    pass


def _istek(yontem: str, url: str, anahtar: str, govde: dict | None = None, zaman_asimi: float = 60) -> dict:
    req = urllib.request.Request(url, data=json.dumps(govde).encode() if govde is not None else None, method=yontem,
                                 headers={"Authorization": f"Key {anahtar}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise KlipHatasi(f"HTTP {e.code}: {e.read()[:200].decode('utf-8', 'replace')}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise KlipHatasi(f"ağ: {str(e)[:120]}") from None


def _indir(url: str, yol: Path) -> None:
    with urllib.request.urlopen(url, timeout=180) as r:
        yol.write_bytes(r.read())


def saglayici() -> tuple[str, str] | None:
    """(sağlayıcı, anahtar): FAL_KEY öncelikli (ucuz), yoksa Gemini."""
    if os.environ.get("FAL_KEY"):
        return "fal", os.environ["FAL_KEY"]
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini", os.environ["GEMINI_API_KEY"]
    return None


def uret(resim: Path, istem: str, cikti: Path, anahtar: str, istek=None, indir=None, uyku=time.sleep,
         en_cok_bekleme: float = 900, kalite: str = "iyi", saglayici_ad: str = "fal", oran: str = "9:16",
         sure: int = CIKTI_SN) -> dict:
    """Resimden klip. Dönüş: {'yol', 'sure_sn', 'model', 'usd'}. Başarısızlıkta KlipHatasi."""
    if saglayici_ad == "gemini":
        return _omni_uret(resim, istem, cikti, anahtar, istek, kalite, oran)
    istek, indir = istek or _istek, indir or _indir
    from motor.orkestrasyon import butce, maliyet
    tahmin = FIYAT[("fal", kalite)] * sure
    tl = butce.cagri_oncesi("klip", "klip", tahmin)
    tur = "image/jpeg" if resim.read_bytes()[:2] == b"\xff\xd8" else "image/png"
    veri = f"data:{tur};base64," + base64.b64encode(resim.read_bytes()).decode()
    govde = {"prompt": f"{istem}. {HAREKET_STILI}", "image_url": veri, "duration": str(sure),
             "resolution": COZUNURLUK[("fal", kalite)], "prompt_optimizer": True}
    try:
        g = istek("POST", f"{KUYRUK}/{MODEL}", anahtar, govde)
        durum_url, sonuc_url = g.get("status_url"), g.get("response_url")
        if not (durum_url and sonuc_url):
            raise KlipHatasi(f"kuyruk yanıtı beklenmedik: {str(g)[:200]}")
        t0 = time.time()
        while True:
            d = istek("GET", durum_url, anahtar)
            if d.get("status") == "COMPLETED":
                break
            if d.get("status") not in ("IN_QUEUE", "IN_PROGRESS"):
                raise KlipHatasi(f"durum: {str(d)[:200]}")
            if time.time() - t0 > en_cok_bekleme:
                raise KlipHatasi(f"{en_cok_bekleme:.0f} sn içinde bitmedi")
            uyku(5)
        y = istek("GET", sonuc_url, anahtar)
        url = (y.get("video") or {}).get("url")
        if not url:
            raise KlipHatasi(f"video adresi yok: {str(y)[:200]}")
        indir(url, cikti)
    except KlipHatasi as e:
        maliyet.aktif().basarisiz("klip", "klip", MODEL, tahmin, str(e)[:40], tl)
        raise
    maliyet.aktif().klip("klip", f"{MODEL}:{kalite}", sure, tl)
    return {"yol": str(cikti), "sure_sn": sure, "model": MODEL, "usd": round(tahmin, 3)}


def _omni_istek(govde: dict, anahtar: str, zaman_asimi: float = 600) -> dict:
    req = urllib.request.Request(OMNI_URL, data=json.dumps(govde).encode(), method="POST",
                                 headers={"x-goog-api-key": anahtar, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise KlipHatasi(f"HTTP {e.code}: {e.read()[:200].decode('utf-8', 'replace')}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise KlipHatasi(f"ağ: {str(e)[:120]}") from None


def _omni_uret(resim: Path, istem: str, cikti: Path, anahtar: str, istek=None, kalite: str = "iyi",
               oran: str = "9:16") -> dict:
    """Gemini Omni 1.1 Flash, Interactions API (görsel → video). Ses üretilir ama kurguda atılır."""
    istek = istek or (lambda g: _omni_istek(g, anahtar))
    from motor.orkestrasyon import butce, maliyet
    fiyat = FIYAT[("gemini", kalite)]
    tahmin = fiyat * OMNI_SN
    tl = butce.cagri_oncesi("klip", "klip", tahmin)
    b = resim.read_bytes()
    govde = {"model": OMNI_MODEL,
             "input": [{"type": "image", "data": base64.b64encode(b).decode(),
                        "mime_type": "image/jpeg" if b[:2] == b"\xff\xd8" else "image/png"},
                       {"type": "text", "text": f"{istem}. {HAREKET_STILI}. No dialogue, no narration."}],
             "generation_config": {"video_config": {"task": "image_to_video"}},
             "response_format": {"type": "video", "resolution": COZUNURLUK[("gemini", kalite)], "aspect_ratio": oran}}
    try:
        y = istek(govde)
        video = None
        for adim in y.get("steps") or []:
            for c in adim.get("content") or []:
                if c.get("type") == "video":
                    video = c
        if not video:
            raise KlipHatasi(f"yanıtta video yok: {json.dumps(y)[:200]}")
        if video.get("data"):
            cikti.write_bytes(base64.b64decode(video["data"]))
        elif video.get("uri"):
            req = urllib.request.Request(video["uri"], headers={"x-goog-api-key": anahtar})
            with urllib.request.urlopen(req, timeout=300) as r:
                cikti.write_bytes(r.read())
        else:
            raise KlipHatasi("video içeriği boş")
    except KlipHatasi as e:
        maliyet.aktif().basarisiz("klip", "klip", OMNI_MODEL, tahmin, str(e)[:40], tl)
        raise
    sure = _sure(cikti)
    maliyet.aktif().klip("klip", f"gemini-omni:{kalite}", sure, tl)
    return {"yol": str(cikti), "sure_sn": sure, "model": OMNI_MODEL, "usd": round(fiyat * sure, 3)}


def _sure(yol: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(yol)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise KlipHatasi("klip dosyası okunamadı") from None


def hazirla(ham: Path, cikti: Path, w: int, h: int, fps: int = 30, agir: float = AGIR_CEKIM) -> float:
    """Klibi kapla-kırp (w×h), ağır çekim (hareket ara karelemesi) ve sabit fps'e çevirir; sessiz. Dönüş: süre (sn)."""
    # ara kareleme kaynak çözünürlükte (hızlı), sonra hedef boyuta ölçek/kırpma
    vf = (f"setpts={agir}*PTS,minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,"
          f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},"
          f"eq=saturation=0.95,format=yuv420p")
    gecici = cikti.with_suffix(".tmp.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ham), "-an", "-vf", vf, "-c:v", "libx264", "-preset",
                    "veryfast", "-crf", "17", str(gecici)], check=True)
    gecici.rename(cikti)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(cikti)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def klipleri_uret(sen: dict, bicim: str, is_: Path, w: int, h: int, anahtar: str | None = None, uret_fn=None,
                  eszamanli: int = 4, sahne_sureleri: list | None = None, hedef_sn: float | None = None) -> list[str]:
    """Öncelik: kanca → 'hareket' işaretli resim sahneleri → kalan resim sahneleri. Sahne süreleri verilmişse ekranda
    hedef_sn (toplamın KLIP_ORANI'ı) dolana kadar seçilir; uzun sahneye 10 sn, kısaya 6 sn klip (fal). Klipler paralel
    üretilir, sonra sırayla hazırlanır. Başarısız sahne hareketli resim olarak kalır (notlar)."""
    from concurrent.futures import ThreadPoolExecutor
    sg = ("fal", anahtar) if anahtar else saglayici()
    if not sg:
        return ["video klip yok: FAL_KEY / GEMINI_API_KEY tanımlı değil (sahneler hareketli resim olarak kaldı)"]
    sg_ad, anahtar = sg
    uret_fn = uret_fn or uret
    secim = os.environ.get("KLIP_KALITE", "").strip().lower()
    oran = "9:16" if h > w else "16:9"
    sure_of = {id(s): d for s, d in zip(sen["sahneler"], sahne_sureleri or [])}
    adaylar = [s for s in sen["sahneler"] if s.get("tur") in ("kanca", "gorsel") and s.get("dosya")]
    adaylar.sort(key=lambda s: (0 if s["tur"] == "kanca" else 1 if s.get("hareket") else 2))
    secilen, ekran, uretilen = [], 0.0, 0
    for s in adaylar:
        if sg_ad == "fal":
            uz = 10 if sure_of.get(id(s), 0) >= 10 * AGIR_CEKIM * 0.8 else CIKTI_SN
        else:
            uz = OMNI_SN
        if hedef_sn is not None:
            if ekran >= hedef_sn or uretilen + uz > EN_COK_KLIP_SN.get(bicim, 60):
                break
        elif uretilen + uz > KLIP_SN.get(bicim, 0):
            break
        secilen.append((s, uz))
        ekran += min(uz * AGIR_CEKIM, sure_of.get(id(s), uz * AGIR_CEKIM))
        uretilen += uz
    notlar = []

    def tek(i_s):
        i, (s, uz) = i_s
        ham = is_ / f"klip_ham_{i:03d}.mp4"
        if not ham.exists():
            ek = {"sure": uz} if sg_ad == "fal" else {}
            uret_fn(Path(s["dosya"]), s.get("hareket_istemi") or s.get("gorsel_istemi") or "cinematic historical scene",
                    ham, anahtar, kalite="iyi" if (secim == "iyi" or (secim == "kanca" and s["tur"] == "kanca")) else "ekonomik",
                    saglayici_ad=sg_ad, oran=oran, **ek)
        return ham

    with ThreadPoolExecutor(max_workers=eszamanli) as ex:
        sonuc = list(ex.map(lambda x: _guvenli(tek, x), enumerate(secilen)))
    for i, ((s, _), (ham, hata)) in enumerate(zip(secilen, sonuc)):
        if hata:
            notlar.append(f"klip üretilemedi ({s['tur']}): {hata[:160]}")
            continue
        try:
            hazir = is_ / f"klip_{i:03d}.mp4"
            s["klip_sn"] = hazirla(ham, hazir, w, h)
            s["klip"] = str(hazir)
        except (subprocess.CalledProcessError, OSError, ValueError) as e:
            notlar.append(f"klip hazırlanamadı ({s['tur']}): {str(e)[:160]}")
    return notlar


def _guvenli(fn, x):
    try:
        return fn(x), None
    except (KlipHatasi, OSError) as e:
        return None, str(e)
