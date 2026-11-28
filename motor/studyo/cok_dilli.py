"""Faz-68 — çok dilli global kanal çoğaltma (en, es, ar): aynı görüntü, harita ve zamanlama; yeni dil anlatımı.

Akış, dil başına — PLAN aşamasında (Gemini anahtarı yalnız orada): hazirla()
1. Gemini senaryoyu cümle cümle çevirir (kimlikler korunur; sayı/ad/tarih değişmez; uzunluk özgün süreye sığmalı).
2. Hedef dilin doğal Edge sinirsel sesiyle (EDGE_SESLERI) her cümle seslendirilir → <iş>/dublaj_<dil>/.
KURGU aşamasında (anahtarsız): uret()
3. Zamanlama korunur: cümle, özgün cümlenin başladığı anda başlar; kendi yuvasına (özgün ses süresi + sonraki cümleye
   kadarki duraklama) sığmazsa en çok %30 hızlandırılır (atempo); yine sığmazsa o dil AÇIK HATA ile üretilmez.
4. Anlatımsız alt katman (kurgu 'alt_katman.flac': müzik/ambiyans/SFX) + yeni anlatım karıştırılır.
5. Shorts: altyazısız görüntüye (goruntu.mp4) çeviri altyazısı aynı alt bantta basılır. Uzun: altyazı gömülü değilse
   özgün video + yeni ses + çeviri .srt (gömülü Türkçe altyazılı uzun video dublajlanmaz — açık hata).
Sınır: harita etiketleri ve ekran yazıları görüntünün içinde Türkçe kalır (raporda not). DILLER boşsa hiçbir şey yapmaz."""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000
EDGE_SESLERI = {"en": {"voice": "en-US-AndrewNeural", "rate": "-4%", "pitch": "-4Hz"},
                "es": {"voice": "es-ES-AlvaroNeural", "rate": "-2%", "pitch": "-4Hz"},
                "ar": {"voice": "ar-SA-HamedNeural", "rate": "+0%", "pitch": "-2Hz"}}
DIL_ADI = {"en": "English", "es": "Spanish (Spain)", "ar": "Modern Standard Arabic"}
EN_COK_HIZLANMA = 1.30


class DublajHatasi(Exception):
    pass


def istenen_diller() -> list[str]:
    """DILLER ortam değişkeni (ör. 'tr,en,es') → tr dışındaki desteklenen diller."""
    d = [x.strip().lower() for x in (os.environ.get("DILLER") or "").split(",") if x.strip()]
    bilinmeyen = [x for x in d if x != "tr" and x not in EDGE_SESLERI]
    if bilinmeyen:
        raise DublajHatasi(f"desteklenmeyen dil: {bilinmeyen} (geçerli: tr, {', '.join(EDGE_SESLERI)})")
    return [x for x in dict.fromkeys(d) if x != "tr"]


def cevir(saglayici, senaryo: dict, dil: str) -> dict[str, str]:
    cs = [{"id": c["id"], "metin": c["metin"], "kelime": len(c["metin"].split())} for c in senaryo["cumleler"]]
    ham = saglayici.tamamla(
        f"Translate this Turkish history documentary narration into natural, spoken {DIL_ADI[dil]} for a voice-over. "
        "Keep every id; keep names, numbers and dates exactly; do not add facts; each line must be about as long as the "
        "original (similar word count) so it fits the same timing. Return ONLY JSON: {\"cumleler\": [{\"id\": \"S1\", "
        f"\"metin\": \"...\"}}]}}\n{json.dumps(cs, ensure_ascii=False)}", f"ceviri_{dil}", {})
    m = re.search(r"\{.*\}", str(ham), re.S)
    d = json.loads(m.group(0)) if m else {}
    out = {str(x.get("id")): str(x.get("metin") or "").strip() for x in d.get("cumleler") or [] if isinstance(x, dict)}
    eksik = [c["id"] for c in senaryo["cumleler"] if not out.get(c["id"])]
    if eksik:
        raise DublajHatasi(f"{dil}: çeviride eksik cümle {eksik}")
    return {c["id"]: out[c["id"]] for c in senaryo["cumleler"]}


def _edge(satirlar: dict[str, str], dil: str, dizin: Path) -> dict[str, str]:
    from kaos.audio import tts
    cfg = {"voices": {f"anlatici_{dil}": {"edge": EDGE_SESLERI[dil]}}}
    cikti = tts.edge_tts([((i, 0), f"anlatici_{dil}", m, "normal") for i, m in enumerate(satirlar.values())], cfg, str(dizin))
    return {cid: cikti[(i, 0)] for i, cid in enumerate(satirlar)}


def _oku(yol: str) -> np.ndarray:
    x, sr = sf.read(yol, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != SR:
        from scipy.signal import resample_poly
        g = math.gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x


def _hizlandir(x: np.ndarray, oran: float, dizin: Path) -> np.ndarray:
    a, b = dizin / "_hiz_girdi.wav", dizin / "_hiz_cikti.wav"
    sf.write(a, x, SR)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(a), "-filter:a", f"atempo={oran:.4f}", str(b)], check=True)
    return _oku(str(b))


def zamanla(cizelge: list[dict], sesler: dict[str, np.ndarray], toplam: float, dizin: Path) -> tuple[np.ndarray, list]:
    """Yeni anlatım izi + cümle başına (başlangıç, süre, hızlanma). Yuvaya sığmayan cümle → DublajHatasi."""
    n = int(math.ceil(toplam * SR))
    iz = np.zeros(n, np.float32)
    zaman = []
    for i, z in enumerate(cizelge):
        x = sesler[z["cumle"]]
        bas = float(z["ses_bas_sn"])
        sonraki = float(cizelge[i + 1]["ses_bas_sn"]) if i + 1 < len(cizelge) else toplam - 0.4
        yuva = max(0.3, sonraki - bas - 0.12)
        sure = len(x) / SR
        oran = 1.0
        if sure > yuva:
            oran = sure / yuva
            if oran > EN_COK_HIZLANMA:
                raise DublajHatasi(f"{z['cumle']}: çeviri sesi {sure:.2f} sn, yuva {yuva:.2f} sn "
                                   f"(×{oran:.2f} > ×{EN_COK_HIZLANMA}); dil üretilmedi")
            x = _hizlandir(x, oran, dizin)
        x = x / (np.abs(x).max() + 1e-6) * 0.89
        b = int(bas * SR)
        iz[b:b + len(x)] += x[: max(0, n - b)]
        zaman.append({"cumle": z["cumle"], "ses_bas_sn": bas, "ses_sure_sn": round(len(x) / SR, 3), "hiz": round(oran, 3)})
    return iz, zaman


def srt(ipuclari: list[tuple[float, float, str]], yol: Path) -> Path:
    def t(s):
        ms = int(round(s * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    yol.write_text("\n".join(f"{i}\n{t(a)} --> {t(b)}\n{m}\n" for i, (a, b, m) in enumerate(ipuclari, 1)), encoding="utf-8")
    return yol


def hazirla(is_: Path, diller: list[str], saglayici, seslendir=None) -> dict:
    """Plan aşaması: çeviri + seslendirme dosyaları (<iş>/dublaj_<dil>/metin.json + <cümle>.wav). Hata veren dil
    raporlanır, diğerleri sürer; üretimi durdurmaz."""
    is_ = Path(is_)
    seslendir = seslendir or _edge
    sen = json.loads((is_ / "senaryo.json").read_text())
    r = {}
    for dil in diller:
        d = is_ / f"dublaj_{dil}"
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        try:
            metin = cevir(saglayici, sen, dil)
            yollar = seslendir(metin, dil, d)
            dosyalar = {}
            for cid, y in yollar.items():
                hedef = d / f"{cid}.wav"
                if Path(y) != hedef:
                    sf.write(hedef, _oku(str(y)), SR)
                dosyalar[cid] = hedef.name
            (d / "metin.json").write_text(json.dumps({"metin": metin, "ses": dosyalar, "voice": EDGE_SESLERI[dil]["voice"]},
                                                     ensure_ascii=False, indent=1))
            r[dil] = {"durum": "hazir", "cumle": len(metin)}
        except (DublajHatasi, OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
            shutil.rmtree(d, ignore_errors=True)
            r[dil] = {"durum": "hata", "neden": f"{type(e).__name__}: {str(e)[:300]}"}
        except Exception as e:   # noqa: BLE001 — çeviri/TTS hatası (ağ, kota) dublajı düşürür, üretimi değil
            shutil.rmtree(d, ignore_errors=True)
            r[dil] = {"durum": "hata", "neden": f"{type(e).__name__}: {str(e)[:300]}"}
    return r


def uret(is_: Path, kurgu_dizini: Path, cikti: Path, diller: list[str], gomulu: bool = False) -> dict:
    """Her dil için <konu>_<dil>.mp4 (+ uzun: .srt). Dönüş: {dil: rapor}; hata veren dil diğerlerini durdurmaz."""
    is_, kd, cikti = Path(is_), Path(kurgu_dizini), Path(cikti)
    plan = json.loads((is_ / "cekim_plani.json").read_text())
    sen = json.loads((is_ / "senaryo.json").read_text())
    uzun = plan.get("format") == "uzun"
    konu = plan["konu"]
    sonuc = {}
    for dil in diller:
        r: dict = {"dil": dil, "durum": "hata", "not": "harita etiketleri ve ekran yazıları görüntüde Türkçe kalır"}
        sonuc[dil] = r
        d = kd / f"dublaj_{dil}"
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        try:
            alt_yol = kd / "alt_katman.flac"
            if not alt_yol.exists():
                raise DublajHatasi("alt_katman.flac yok (kurgu DILLER ile çalıştırılmalı)")
            if uzun and gomulu:
                raise DublajHatasi("gömülü Türkçe altyazılı uzun video dublajlanmaz")
            hz = is_ / f"dublaj_{dil}" / "metin.json"
            if not hz.exists():
                raise DublajHatasi("plan aşamasında çeviri/seslendirme hazırlanmamış (dublaj_<dil>/metin.json yok)")
            h = json.loads(hz.read_text())
            metin = h["metin"]
            sesler = {cid: _oku(str(hz.parent / ad)) for cid, ad in h["ses"].items()}
            toplam = float(plan["ses"]["toplam_sn"])
            iz, zaman = zamanla(plan["ses"]["cizelge"], sesler, toplam, d)
            alt = _oku(str(alt_yol))
            n = len(iz)
            mix = iz + np.pad(alt, (0, max(0, n - len(alt))))[:n]
            mix *= min(1.0, 0.95 / (float(np.abs(mix).max()) + 1e-9))
            ses = d / "karisim.wav"
            sf.write(ses, mix, SR)
            hedef = cikti / f"{konu}_{dil}.mp4"
            cikti.mkdir(parents=True, exist_ok=True)
            sen_d = json.loads(json.dumps(sen))
            for c in sen_d["cumleler"]:
                c["metin"] = metin[c["id"]]
            if uzun:
                from kaos.sinema import motor as sinema
                ip = [p for z in zaman for p in sinema.altyazi_parcala(metin[z["cumle"]], z["ses_bas_sn"], z["ses_sure_sn"])]
                r["srt"] = str(srt(ip, cikti / f"{konu}_{dil}.srt"))
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(kd / f"{konu}.mp4"), "-i", str(ses),
                                "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                                "-shortest", str(hedef)], check=True)
            else:
                from kaos import paths
                from motor.uretim import kurgu
                p2 = json.loads(json.dumps(plan))
                zs = {z["cumle"]: z for z in zaman}
                for z in p2["ses"]["cizelge"]:
                    z.update(ses_sure_sn=zs[z["cumle"]]["ses_sure_sn"])
                for c in p2["cekimler"]:
                    c.pop("metin_katmani", None)   # Türkçe ekran yazısı çeviri videosuna basılmaz
                ass = kurgu._altyazi(p2, sen_d, d)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(kd / "goruntu.mp4"), "-i", str(ses),
                                "-map", "0:v:0", "-map", "1:a:0", "-vf", f"ass={ass}:fontsdir={os.path.dirname(paths.FONT)}",
                                "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                                "-movflags", "+faststart", "-c:a", "aac", "-b:a", "160k", "-shortest", str(hedef)], check=True)
            (cikti / f"{konu}_{dil}_senaryo.json").write_text(json.dumps(sen_d, ensure_ascii=False, indent=1))
            r.update(durum="tamam", mp4=str(hedef), ses=h.get("voice"),
                     en_cok_hiz=max(z["hiz"] for z in zaman), cumle=len(zaman))
        except (DublajHatasi, subprocess.CalledProcessError, OSError, ValueError, KeyError) as e:
            r["neden"] = f"{type(e).__name__}: {str(e)[:300]}"
    return sonuc
