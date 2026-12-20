"""Faz-70 — Cinematic Voice Director: cümle başına belirlenimci seslendirme yönetmenliği, gerçek motor uyumlu
prozodi ve segment sürekliliği.

Senaryo üretiminden sonra (sinematik Shorts + uzun) her cümleye 'ses' alanı atanır:
  rol (hook | bilgi | gerilim | kirilma | final), duygu (ciddi | merakli | gerilimli | guclu | huzunlu),
  hiz (temel anlatıcıya göre %, -6…+4), perde (temel anlatıcıya göre Hz, -2…+1), vurgu_kelimeler (1–2),
  duraklama_once_ms / duraklama_sonra_ms (120–450).
Kurallar:
- 'bilgi' cümlelerinde hız/perde değişmez (0%, 0Hz): mekanik ton dalgalanması yok; ayar yalnız hook/gerilim/kirilma/final.
- Edge-TTS'e YALNIZ edge_tts.Communicate(rate=, pitch=) aktarılır; metne SSML gömülmez. 'duygu' ve 'vurgu_kelimeler'
  Edge-TTS'te parametre olarak desteklenmez: yönetmenlik notudur, rapora 'uygulanmadı' diye yazılır. Duraklamalar
  zaman çizelgesinde gerçek sessizlik olarak uygulanır.
- Segmentler tek tek normalize edilmez: kurguda gerçek sessizliklerle tek parça anlatım izi kurulur (FFmpeg concat), ana
  ses normalizasyonu (loudnorm) bir kez yapılır; segment yerleşimi çizelgeyle örnek düzeyinde aynıdır.
Ücretli servis yok, ek API çağrısı yok (kurallar kod içinde)."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

ROLLER = ("hook", "bilgi", "gerilim", "kirilma", "final")
DUYGULAR = ("ciddi", "merakli", "gerilimli", "guclu", "huzunlu")
HIZ_ARALIGI = (-6, 4)          # %
PERDE_ARALIGI = (-2, 1)        # Hz
DURAKLAMA_ARALIGI = (120, 450)  # ms
# rol → (hız %, perde Hz, duraklama önce ms, duraklama sonra ms)
PROZODI = {"hook": (2, 1, 120, 380), "bilgi": (0, 0, 140, 200), "gerilim": (3, 0, 160, 300),
           "kirilma": (-6, -2, 380, 450), "final": (-4, -1, 420, 300)}
KAYIP = ("öldü", "kaybetti", "kaybedildi", "yenildi", "yıkıldı", "düştü", "esir", "katledil", "can verdi",
         "son buldu", "çöktü", "trajedi", "felaket", "hezimet", "yok oldu", "kayıp")
GERILIM = ("hücum", "saldır", "kuşat", "çarpış", "ilerled", "bekled", "gerildi", "son anda", "birden", "tehlike", "savaş")
DUYGU = {"hook": "merakli", "bilgi": "ciddi", "gerilim": "gerilimli", "final": "guclu"}
EDGE_PARAMETRELERI = ("rate", "pitch")   # gerçekte aktarılanlar


def _kucuk(m: str) -> str:
    return (m or "").lower()


def rol_sec(sen: dict, i: int) -> str:
    from motor.uretim import sahne_bolucu
    c = sen["cumleler"][i]
    if c["id"] == sen.get("kanca") or c.get("amac") == "kanca" or i == 0:
        return "hook"
    if c["id"] == sen.get("final") or c.get("amac") == "final" or i == len(sen["cumleler"]) - 1:
        return "final"
    m = _kucuk(c.get("metin"))
    if c.get("amac") == "donum" or any(k in m for k in KAYIP):
        return "kirilma"
    if sahne_bolucu.agirlik(sen, i) == "agir":
        return "kirilma" if sen.get("format") == "uzun" else "gerilim"
    if c.get("amac") == "gerilim" or any(k in m for k in GERILIM):
        return "gerilim"
    return "bilgi"


def vurgu_sec(metin: str, en_cok: int = 2) -> list[str]:
    """Özel ad (cümle içi büyük harf), sayı/yıl; yoksa en uzun içerik sözcüğü."""
    w = re.findall(r"[\wÇĞİÖŞÜçğıöşü'’]+", metin or "")
    ozel = [x for j, x in enumerate(w) if j > 0 and x[:1].isupper()]
    sayi = [x for x in w if x[:1].isdigit()]
    out = list(dict.fromkeys(ozel + sayi))[:en_cok]
    if not out:
        icerik = sorted((x for x in w if len(x) > 4), key=lambda x: (-len(x), w.index(x)))
        out = icerik[:1]
    return out


def _sinirla(v, a, b):
    return max(a, min(b, v))


def yonet(sen: dict) -> dict:
    """Senaryo kopyası; her cümleye 'ses' yönetmenlik alanı (belirlenimci)."""
    o = json.loads(json.dumps(sen))
    for i, c in enumerate(o.get("cumleler") or []):
        rol = rol_sec(o, i)
        hiz, perde, once, sonra = PROZODI[rol]
        duygu = DUYGU.get(rol) or ("huzunlu" if any(k in _kucuk(c.get("metin")) for k in KAYIP) else "guclu")
        c["ses"] = {"rol": rol, "duygu": duygu,
                    "hiz": f"{_sinirla(hiz, *HIZ_ARALIGI):+d}%", "perde": f"{_sinirla(perde, *PERDE_ARALIGI):+d}Hz",
                    "vurgu_kelimeler": vurgu_sec(c.get("metin", "")),
                    "duraklama_once_ms": int(_sinirla(once, *DURAKLAMA_ARALIGI)),
                    "duraklama_sonra_ms": int(_sinirla(sonra, *DURAKLAMA_ARALIGI))}
    return o


def yonetmen_var(sen: dict) -> bool:
    return any(isinstance(c.get("ses"), dict) for c in sen.get("cumleler") or [])


def _sayi(s: str, birim: str) -> int:
    m = re.fullmatch(r"\s*([+-]?\d+)\s*" + re.escape(birim) + r"\s*", str(s or "0" + birim))
    if not m:
        raise ValueError(f"geçersiz {birim} değeri: {s!r}")
    return int(m.group(1))


def edge_prozodisi(temel: dict, ses: dict | None) -> dict:
    """Temel anlatıcı Edge ayarı + yönetmen farkı → edge_tts.Communicate(rate=, pitch=) değerleri.
    'bilgi' (ya da yönetmen yok) → temel aynen."""
    r0, p0 = _sayi(temel.get("rate", "+0%"), "%"), _sayi(temel.get("pitch", "+0Hz"), "Hz")
    if not ses or ses.get("rol") == "bilgi":
        return {"rate": f"{r0:+d}%", "pitch": f"{p0:+d}Hz"}
    dr = _sinirla(_sayi(ses.get("hiz", "+0%"), "%"), *HIZ_ARALIGI)
    dp = _sinirla(_sayi(ses.get("perde", "+0Hz"), "Hz"), *PERDE_ARALIGI)
    return {"rate": f"{r0 + dr:+d}%", "pitch": f"{p0 + dp:+d}Hz"}


def uygulama_raporu(motor: str, ses: dict | None, prozodi: dict | None) -> dict:
    """Dürüst rapor: yalnız gerçekten motora aktarılan parametreler 'uygulanan'."""
    if not ses:
        return {}
    notlar = {"duygu": "uygulanmadı (Edge-TTS duygu/stil parametresi desteklemez; hız/perde/duraklamayla ifade edilir)",
              "vurgu_kelimeler": "uygulanmadı (Edge-TTS kelime vurgusu parametresi yok; SSML gömülmez)",
              "duraklama": "zaman çizelgesinde gerçek sessizlik olarak uygulandı"}
    if motor == "edge":
        return {"uygulanan": dict(prozodi or {}), **notlar}
    return {"uygulanan": {}, "hiz_perde": f"uygulanmadı ({motor} motoruna aktarılmaz)", **notlar}


def duraklama_aralari(sen: dict, aralar: list[float], bolum_sinirlari: bool = False) -> list[float]:
    """Varsayılan cümle arası duraklamaların yerine yönetmen nefesleri: ara_i = sonra_i + önce_(i+1) (sn).
    Son cümle (kapanış) ve uzun belgeselde bölüm geçişi varsayılandan kısa olamaz."""
    cs = sen["cumleler"]
    out = list(aralar)
    for i in range(len(cs) - 1):
        a, b = cs[i].get("ses"), cs[i + 1].get("ses")
        if not (isinstance(a, dict) and isinstance(b, dict)):
            continue
        y = (a["duraklama_sonra_ms"] + b["duraklama_once_ms"]) / 1000
        gecis = bolum_sinirlari and cs[i + 1].get("bolum") != cs[i].get("bolum")
        out[i] = round(max(y, aralar[i]) if gecis else y, 3)
    return out


# ------------------------------------------------------------------ segment sürekliliği (kurgu)

def _ffmpeg_wav(girdi: str, cikti: Path, sr: int) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", girdi, "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le",
                    str(cikti)], check=True)


def anlatim_izi(cizelge: list[dict], wavlar: dict[str, str], toplam_sn: float, sr: int, dizin: Path,
                normalize: dict | None = None) -> tuple[np.ndarray, dict]:
    """Segmentler (normalize EDİLMEDEN) çizelgedeki ses başlangıçlarına gerçek sessizliklerle FFmpeg concat ile tek parça
    birleştirilir; 'normalize' verilirse tek seferde iki geçişli loudnorm. Sessizlik süreleri örnek sayısı birikimiyle
    hesaplanır (kayma yok). Dönüş: (iz, rapor)."""
    dizin = Path(dizin)
    with tempfile.TemporaryDirectory(dir=dizin) as t:
        t = Path(t)
        liste, konum, yerlesim = [], 0, []
        for i, z in enumerate(cizelge):
            seg = t / f"s{i}.wav"
            _ffmpeg_wav(wavlar[z["cumle"]], seg, sr)
            bas = int(round(float(z["ses_bas_sn"]) * sr))
            bosluk = bas - konum
            if bosluk < 0:
                raise ValueError(f"{z['cumle']}: segment bir öncekinin üstüne biniyor ({bosluk / sr:.3f} sn)")
            if bosluk:
                sil = t / f"b{i}.wav"
                sf.write(sil, np.zeros(bosluk, np.float32), sr, subtype="PCM_16")
                liste.append(sil)
            n = sf.info(str(seg)).frames
            liste.append(seg)
            yerlesim.append({"cumle": z["cumle"], "bas_ornek": bas, "ornek": n, "sessizlik_once_sn": round(bosluk / sr, 3)})
            konum = bas + n
        son = int(round(toplam_sn * sr))
        if son > konum:
            sil = t / "son.wav"
            sf.write(sil, np.zeros(son - konum, np.float32), sr, subtype="PCM_16")
            liste.append(sil)
        lst = t / "l.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in liste))
        tek = t / "anlatim.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                        str(tek)], check=True)
        rapor = {"segment": len(cizelge), "birlestirme": "ffmpeg concat + gerçek sessizlik", "yerlesim": yerlesim}
        if normalize:
            from motor.uretim.uzun_kurgu import loudnorm
            nrm = t / "anlatim_norm.wav"
            rapor["loudnorm"] = loudnorm(tek, nrm, normalize)
            tek = nrm
        x, _ = sf.read(str(tek), dtype="float32", always_2d=True)
    iz = x.mean(axis=1)
    if len(iz) < son:
        iz = np.pad(iz, (0, son - len(iz)))
    return iz[:son], rapor


# ------------------------------------------------------------------ sahneye göre akıllı miks

SFX_DUZEYI_DB = {"aksiyon": -18.0, "sakin": -26.0}
DRAMATIK = {"kisma": 0.12, "rampa_sn": 0.3, "once_sn": 0.25, "sonra_sn": 0.9}


def sahne_tipi(c: dict) -> str:
    """'aksiyon' (savaş/hücum SFX'li ya da gerilim) | 'sakin' (bilgi/harita) | 'kirilma' (dramatik sessizlik)."""
    from motor.studyo import sfx
    rol = (c.get("ses") or {}).get("rol")
    if rol == "kirilma":
        return "kirilma"
    if rol == "gerilim" or set(sfx.turler(c.get("metin", ""))) & {"suvari", "kilic", "top"}:
        return "aksiyon"
    return "sakin"


def dramatik_sessizlik(alt: np.ndarray, plan: dict, sen: dict, sr: int) -> list[dict]:
    """Kırılma cümlelerinde müzik + ortam + SFX kısa süre neredeyse susturulur (yumuşak rampa); anlatım etkilenmez."""
    cz = {z["cumle"]: z for z in plan["ses"]["cizelge"]}
    out = []
    zarf = np.ones(len(alt), np.float32)
    r = int(DRAMATIK["rampa_sn"] * sr)
    for c in sen["cumleler"]:
        z = cz.get(c["id"])
        if not z or sahne_tipi(c) != "kirilma":
            continue
        a = max(0, int((float(z["ses_bas_sn"]) - DRAMATIK["once_sn"]) * sr))
        b = min(len(alt), int((float(z["ses_bas_sn"]) + min(float(z["ses_sure_sn"]), DRAMATIK["sonra_sn"] + 0.6)) * sr))
        if b <= a:
            continue
        seg = np.full(b - a, DRAMATIK["kisma"], np.float32)
        k = min(r, (b - a) // 2)
        if k:
            seg[:k] = np.linspace(1, DRAMATIK["kisma"], k)
            seg[-k:] = np.linspace(DRAMATIK["kisma"], 1, k)
        zarf[a:b] = np.minimum(zarf[a:b], seg)
        out.append({"cumle": c["id"], "bas_sn": round(a / sr, 2), "son_sn": round(b / sr, 2), "kisma": DRAMATIK["kisma"]})
    alt *= zarf
    return out
