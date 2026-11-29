"""Faz-68 — kritik sahnelerde kısa AI video klibi (Veo image-to-video, Gemini API) ve kurguya yerleştirme.

Uç nokta (depodaki çalışan kaos/veo.py ile aynı yapı):
  GET  {BASE}/models                                  → 'veo' + predictLongRunning destekleyen modeller (adlar uydurulmaz)
  POST {BASE}/models/{model}:predictLongRunning        {instances: [{prompt, image: {bytesBase64Encoded, mimeType}}],
                                                         parameters: {aspectRatio, durationSeconds, resolution}}
  GET  {BASE}/{operasyon}  (done → response.generateVideoResponse.generatedSamples[0].video.uri; indirme anahtarla)
Kapsam: Shorts'ta yalnız açılış kancası cümlesi (S1, 2.5D ise), uzun belgeselde en çok 3 zirve savaş sahnesi.
Varsayılan KAPALI (ücretlidir): AI_KLIP=1 ile açılır (workflow girdisi). Model yoksa, kota/hata/zaman aşımında klip
üretilmez ve o çekim 2.5D sinematik kamera hareketiyle kalır — rapora 'yedek_2_5d' yazılır; üretim durmaz."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://generativelanguage.googleapis.com/v1beta"
EN_COK = {"shorts": 1, "uzun": 3}
SURE_SN = 4
ORAN = {"shorts": "9:16", "uzun": "16:9"}
ZIRVE_ROLLERI = ("savas", "kanca", "sonuc")


class KlipHatasi(Exception):
    pass


def acik() -> bool:
    return (os.environ.get("AI_KLIP") or "").strip().lower() in ("1", "true", "evet", "acik", "açık")


def _istek(yontem: str, url: str, govde: dict | None = None, ham: bool = False, zaman_asimi: float = 120):
    k = os.environ.get("GEMINI_API_KEY")
    if not k:
        raise KlipHatasi("GEMINI_API_KEY yok")
    req = urllib.request.Request(url, data=json.dumps(govde).encode() if govde is not None else None, method=yontem,
                                 headers={"x-goog-api-key": k, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            b = r.read()
    except urllib.error.HTTPError as e:
        raise KlipHatasi(f"HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise KlipHatasi(f"ağ: {str(e)[:120]}") from None
    return b if ham else json.loads(b.decode() or "{}")


def modeller(istek=None) -> list[str]:
    """Veo modelleri API'den (Lite → Fast → diğer). Liste alınamazsa boş (klip üretilmez)."""
    istek = istek or _istek
    ms, tok = [], ""
    try:
        for _ in range(5):
            d = istek("GET", f"{BASE}/models?pageSize=200" + (f"&pageToken={tok}" if tok else ""))
            ms += [m["name"].split("/")[-1] for m in d.get("models", [])
                   if "veo" in m.get("name", "") and "predictLongRunning" in (m.get("supportedGenerationMethods") or [])]
            tok = d.get("nextPageToken")
            if not tok:
                break
    except KlipHatasi:
        return []
    return sorted(set(ms), key=lambda m: (0 if "lite" in m else 1 if "fast" in m else 2, "3.1" not in m, m))[:3]


def klip_uret(gorsel: Path, istem: str, hedef: Path, oran: str, sure: int = SURE_SN, istek=None, uyku=time.sleep,
              zaman_asimi: float = 600, bekleme: float = 10) -> dict:
    istek = istek or _istek
    ms = modeller(istek)
    if not ms:
        raise KlipHatasi("Veo modeli yok (API listesinde predictLongRunning destekleyen 'veo' modeli bulunamadı)")
    veri = base64.b64encode(gorsel.read_bytes()).decode()
    mime = "image/png" if gorsel.suffix.lower() == ".png" else "image/jpeg"
    son = None
    for m in ms:
        from motor.orkestrasyon import butce, maliyet
        tahmin_usd = sure * maliyet.klip_fiyati()
        try:   # Faz-71: çağrı öncesi bütçe kilidi; engellenirse istek gönderilmez (cümle 2.5D'de kalır)
            tahmin_tl = butce.cagri_oncesi("klip", "ai_klip", tahmin_usd)
        except butce.ButceKilidiAsildi as e:
            raise KlipHatasi(f"bütçe kilidi: {e}") from None
        try:
            sonuc = _klip_dene(m, istem, veri, mime, oran, sure, hedef, istek, uyku, zaman_asimi, bekleme)
        except Exception as e:   # başarısız deneme: tahminle harcamaya
            maliyet.aktif().basarisiz("ai_klip", "klip", m, tahmin_usd, str(e)[:60], tahmin_tl)
            if isinstance(e, KlipHatasi) and getattr(e, "kabul_edilmedi", False):
                son = f"{m}: {e}"
                continue
            raise
        maliyet.aktif().klip("ai_klip", m, sure, tahmin_tl)
        return sonuc
    raise KlipHatasi(f"Veo isteği kabul edilmedi: {son}")


def _klip_dene(m, istem, veri, mime, oran, sure, hedef, istek, uyku, zaman_asimi, bekleme) -> dict:
    try:
        op = istek("POST", f"{BASE}/models/{m}:predictLongRunning",
                   {"instances": [{"prompt": istem, "image": {"bytesBase64Encoded": veri, "mimeType": mime}}],
                    "parameters": {"aspectRatio": oran, "durationSeconds": sure, "resolution": "720p"}})
    except KlipHatasi as e:
        e.kabul_edilmedi = True
        raise
    t0, gecen = time.time(), 0.0
    while gecen < zaman_asimi:
        uyku(bekleme)
        gecen = max(time.time() - t0, gecen + bekleme)
        st = istek("GET", f"{BASE}/{op.get('name')}")
        if not st.get("done"):
            continue
        if st.get("error"):
            raise KlipHatasi(f"{m}: işlem hatası {str(st['error'])[:200]}")
        smp = ((st.get("response") or {}).get("generateVideoResponse") or {}).get("generatedSamples") or []
        if not smp:
            raise KlipHatasi(f"{m}: video dönmedi (güvenlik filtresi olabilir)")
        hedef.parent.mkdir(parents=True, exist_ok=True)
        hedef.write_bytes(istek("GET", smp[0]["video"]["uri"], ham=True))
        return {"model": m, "sure_sn": sure, "bekleme_sn": round(gecen, 1)}
    raise KlipHatasi(f"{m}: zaman aşımı ({zaman_asimi:.0f} sn)")


def hedef_cumleler(sen: dict, bicim: str) -> list[dict]:
    """Shorts: kanca cümlesi (2.5D ise). Uzun: savaş/zirve bölümlerindeki 2.5D cümleler (en çok 3, sırayla)."""
    cs = [c for c in sen.get("cumleler") or [] if (c.get("niyet") or {}).get("tur") == "gorsel25d"
          and isinstance(c["niyet"].get("gorsel25d"), dict)]
    if bicim == "shorts":
        return [c for c in cs if c["id"] == sen.get("kanca")][:1]
    roller = {b["id"]: set(b.get("roller") or []) for b in sen.get("bolumler") or []}
    sira = sorted(cs, key=lambda c: (not (roller.get(c.get("bolum"), set()) & {"savas"}),
                                    not (roller.get(c.get("bolum"), set()) & set(ZIRVE_ROLLERI))))
    return [c for c in sira if roller.get(c.get("bolum"), set()) & set(ZIRVE_ROLLERI)][:EN_COK["uzun"]]


def klip_istemi(stil: dict | None, aciklama: str) -> str:
    return ((stil or {}).get("metin", "") + " ANIMATE THIS EXACT PAINTING: " + aciklama +
            ". Subtle, slow cinematic camera push-in; figures, banners, smoke and dust move naturally and gently; keep the "
            "painted style, composition and period details unchanged; no camera shake, no cuts, no text, no new objects.")


def planla_klipleri(is_: Path, sen: dict, bicim: str, gorsel_yolu, stil: dict | None = None, istek=None,
                    uyku=time.sleep, log=print) -> dict:
    """Plan aşaması (anahtar burada): hedef cümlelerin görselinden klip üretir. Hiçbir hata üretimi durdurmaz."""
    rapor = {"acik": acik(), "bicim": bicim, "klipler": {}, "yedek": []}
    if not rapor["acik"]:
        rapor["neden"] = "AI_KLIP kapalı (varsayılan; ücretli)"
    else:
        for c in hedef_cumleler(sen, bicim):
            gid = c["niyet"]["gorsel25d"]["gorsel_id"]
            hedef = Path(is_) / "ai_klip" / f"{c['id']}.mp4"
            try:
                r = klip_uret(Path(gorsel_yolu(gid)), klip_istemi(stil, c["niyet"].get("aciklama") or c["metin"]),
                              hedef, ORAN[bicim], istek=istek, uyku=uyku)
                rapor["klipler"][c["id"]] = {"gorsel_id": gid, "dosya": hedef.name, **r}
                log(f"ai_klip ✓ {c['id']} ({r['model']})")
            except (KlipHatasi, OSError) as e:
                rapor["yedek"].append({"cumle": c["id"], "gorsel_id": gid, "neden": str(e)[:200], "sonuc": "yedek_2_5d"})
                log(f"ai_klip ✗ {c['id']}: {e} — 2.5D kamera hareketi kullanılacak")
    (Path(is_) / "ai_klip.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1))
    return rapor


def _probe(yol: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,pix_fmt,time_base:format=duration", "-of", "json", str(yol)],
                       capture_output=True, text=True, check=True)
    d = json.loads(p.stdout)
    s = d["streams"][0]
    return {"W": s["width"], "H": s["height"], "fps": s["r_frame_rate"], "pix": s.get("pix_fmt") or "yuv420p",
            "tb": int(str(s.get("time_base", "1/15360")).split("/")[1]), "sure": float(d["format"]["duration"])}


def uyarla(klip: Path, referans: Path, hedef: Path) -> Path:
    """Klibi çekim dosyasının çözünürlüğü, kare hızı, piksel biçimi ve zaman tabanına; süresine (kısa ise son kare
    tutulur) uyarlar — concat '-c copy' ile birleşebilsin. Ses atılır (anlatım kurgu karışımından gelir)."""
    r = _probe(referans)
    gecici = hedef.with_suffix(".yapim.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(klip), "-an", "-vf",
                    f"scale={r['W']}:{r['H']}:force_original_aspect_ratio=increase,crop={r['W']}:{r['H']},fps={r['fps']},"
                    f"tpad=stop_mode=clone:stop_duration={r['sure']:.3f}", "-t", f"{r['sure']:.3f}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", r["pix"],
                    "-video_track_timescale", str(r["tb"]), str(gecici)], check=True)
    gecici.replace(hedef)
    return hedef


def yerlestir(klasor: Path, plan: dict, klipler: list[str], cikti: Path) -> tuple[list[str], list[dict]]:
    """Kurgu aşaması: ai_klip.json'daki her cümlenin İLK 2.5D çekimini uyarlanmış klipla değiştirir. Klip yoksa ya da
    uyarlama başarısızsa çekim aynen kalır (2.5D). Dönüş: (yeni klip listesi, rapor)."""
    j = Path(klasor) / "ai_klip.json"
    if not j.exists():
        return klipler, []
    kayit = json.loads(j.read_text()).get("klipler") or {}
    yeni, rapor, kullanilan = list(klipler), [], set()
    for i, c in enumerate(plan["cekimler"]):
        cid = (c.get("cumleler") or [None])[0]
        k = kayit.get(cid)
        if not k or cid in kullanilan or c.get("tur") != "gorsel25d" or \
                (c.get("gorsel25d") or {}).get("gorsel_id") != k.get("gorsel_id"):
            continue
        kaynak = Path(klasor) / "ai_klip" / k["dosya"]
        try:
            if not kaynak.exists():
                raise FileNotFoundError(kaynak.name)
            yeni[i] = str(uyarla(kaynak, Path(klipler[i]), Path(cikti) / f"ai_klip_{c['id']}.mp4"))
            kullanilan.add(cid)
            rapor.append({"cekim": c["id"], "cumle": cid, "model": k.get("model"), "durum": "ai_klip"})
        except (OSError, subprocess.CalledProcessError, KeyError, ValueError) as e:
            rapor.append({"cekim": c["id"], "cumle": cid, "durum": "yedek_2_5d", "neden": f"{type(e).__name__}: {e}"[:200]})
    return yeni, rapor
