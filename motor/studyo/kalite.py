"""Faz-69 — ölçülebilir kalite karnesi (kalite_raporu.json), geçmiş karşılaştırma (kalite_gecmisi.json) ve kritik
hata kapısı. Shorts ve uzun belgesel için aynı; yeni API yok (ffmpeg/ffprobe + NumPy/Pillow, yerel).

Puanlar YALNIZ kodla ölçülen teknik metriklerdir; gerçek YouTube izleyici verisi değildir, izlenme/performans tahmini
yapılmaz. 'Tarihsel doğruluk' ya da 'duygu' gibi doğrulanamayan öznel puan üretilmez.

Kategoriler (0–100): görsel çeşitlilik ve benzerlik (dHash + pHash + renk histogramı, kamera açısı dağılımı); kurgu ve
tempo (çekim süresi çeşitliliği, kelime/saniye); harita uygunluğu ve okunabilirlik; ses ve senkron (uzun sessizlik,
ses/görüntü süre uyumu); altyazı güvenliği (alt bant, satır/karakter taşması).
Kritik kapı (üretimi başarısız yapar): ses yok, siyah/boş kare, yanlış çözünürlük, tasan altyazı, ses-görüntü süre
uyuşmazlığı, aynı görsel dosyasının ardışık tekrarı, uzun belgeselde thumbnail.png yok."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

SURUM = "kalite-1"
BENZER_ESIK = 0.90
AYNI_ACI_UYARI = 3            # 3+ ardışık aynı açı/ölçek → uyarı (2'ye izin)
AV_TOLERANS_SN = 0.5
SESSIZLIK_SN = 2.5
SIYAH_SN = {"shorts": 1.0, "uzun": 2.0}
KONUSMA_HIZI = (1.8, 3.4)     # Türkçe anlatım kelime/saniye (teknik aralık)
SURE_CV = (0.20, 0.75)        # çekim süresi değişim katsayısı (dinamik tempo aralığı)
SATIR_KARAKTER = 42
ETIKET_KARAKTER = 28
GECMIS_EN_COK = 30
NOT = ("Bu puanlar teknik üretim ölçümüdür (kodla ölçülen görüntü/ses/altyazı metrikleri); gerçek YouTube izleyici "
       "verisi DEĞİLDİR ve izlenme/performans tahmini içermez.")
HARITA_KELIMELERI = ("ordu", "kuşat", "kusat", "sefer", "ilerle", "çekil", "cekil", "cephe", "sınır", "sinir", "kanat",
                     "yürü", "yuru", "geçit", "gecit", "nehri geç", "fetih", "fethet", "savaş alanı", "muharebe", "donanma",
                     "siege", "march", "army", "front", "border", "flank", "advance", "retreat")


# ------------------------------------------------------------------ görüntü imzası

def _dct2(a: np.ndarray) -> np.ndarray:
    n = a.shape[0]
    k = np.arange(n)
    c = np.cos(np.pi * (2 * k[None, :] + 1) * k[:, None] / (2 * n))
    c[0] *= 1 / np.sqrt(2)
    return c @ a @ c.T


def imza(img: Image.Image) -> dict:
    """dHash (64 bit), pHash (64 bit, 32×32 DCT), HSV renk histogramı (8×4×4, normalize), parlaklık/std."""
    g = np.asarray(img.convert("L").resize((9, 8), Image.LANCZOS), np.float32)
    dh = (g[:, 1:] > g[:, :-1]).flatten()
    p = _dct2(np.asarray(img.convert("L").resize((32, 32), Image.LANCZOS), np.float32))[:8, :8].flatten()
    ph = p > np.median(p[1:])
    hsv = np.asarray(img.convert("RGB").resize((64, 64)).convert("HSV"), np.int32)
    h, _ = np.histogramdd(hsv.reshape(-1, 3), bins=(8, 4, 4), range=((0, 256), (0, 256), (0, 256)))
    h = h.flatten() / max(1.0, h.sum())
    gri = np.asarray(img.convert("L"), np.float32)
    return {"dhash": dh, "phash": ph, "hist": h, "parlaklik": float(gri.mean()), "std": float(gri.std())}


def benzerlik(a: dict, b: dict) -> float:
    """0–1: 0.6 × ortalama(1 − Hamming/64; dHash, pHash) + 0.4 × histogram kesişimi."""
    dh = 1 - np.count_nonzero(a["dhash"] != b["dhash"]) / 64
    ph = 1 - np.count_nonzero(a["phash"] != b["phash"]) / 64
    hi = float(np.minimum(a["hist"], b["hist"]).sum())
    return round(0.6 * (dh + ph) / 2 + 0.4 * hi, 4)


def dosya_imzasi(yol: Path) -> dict:
    with Image.open(yol) as im:
        return imza(im)


# ------------------------------------------------------------------ yönetmenlik (plan aşaması da kullanır)

def ardisik_tekrarlar(seri: list, esik: int = AYNI_ACI_UYARI) -> list[dict]:
    """Aynı değerin esik+ ardışık tekrarları: [{deger, bas, uzunluk}] (None değerler zinciri böler)."""
    out, i = [], 0
    while i < len(seri):
        j = i
        while j + 1 < len(seri) and seri[j + 1] is not None and seri[j + 1] == seri[i]:
            j += 1
        if seri[i] is not None and j - i + 1 >= esik:
            out.append({"deger": seri[i], "bas": i, "uzunluk": j - i + 1})
        i = j + 1
    return out


def harita_gerekli(konu: dict, ara: dict | None) -> bool:
    """Harita yalnız coğrafi konum/sınır/kuşatma/ordu hareketi anlatıya katkı sağlıyorsa: konunun harita evresi olmalı
    ve araştırma kartlarında hareket/cephe/kuşatma dili geçmeli (biyografi, antlaşma, iç siyaset → gereksiz)."""
    if not ((konu.get("harita") or {}).get("evreler")):
        return False
    metin = " ".join(c.get("iddia", "") for c in (ara or {}).get("kartlar", [])).lower()
    return sum(metin.count(k) for k in HARITA_KELIMELERI) >= 2


# ------------------------------------------------------------------ ölçüm yardımcıları

def _ffprobe(yol: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,width,height,duration:format=duration", "-of", "json", str(yol)],
                       capture_output=True, text=True)
    if p.returncode:
        return {}
    d = json.loads(p.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    return {"W": (v or {}).get("width"), "H": (v or {}).get("height"), "video_sn": float((v or {}).get("duration") or
            d.get("format", {}).get("duration") or 0), "ses_var": a is not None,
            "ses_sn": float((a or {}).get("duration") or 0) if a else 0.0,
            "sure_sn": float(d.get("format", {}).get("duration") or 0)}


def _tespit(yol: Path, filtre: str, desen: str) -> list[tuple[float, float]]:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(yol), *filtre.split("|"), "-f", "null", "-"],
                       capture_output=True, text=True)
    return [(float(a), float(b)) for a, b in re.findall(desen, p.stderr)]


def siyah_araliklar(yol: Path) -> list[tuple[float, float]]:
    return _tespit(yol, "-vf|blackdetect=d=0.4:pic_th=0.97:pix_th=0.08|-an",
                   r"black_start:([\d.]+) black_end:([\d.]+)")


def sessiz_araliklar(yol: Path, en_az: float = SESSIZLIK_SN) -> list[tuple[float, float]]:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(yol), "-vn", "-af",
                        f"silencedetect=noise=-50dB:d={en_az}", "-f", "null", "-"], capture_output=True, text=True)
    bas = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", p.stderr)]
    son = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", p.stderr)]
    return list(zip(bas, son + [None] * (len(bas) - len(son))))


def kareler(yol: Path, zamanlar: list[float], genislik: int = 160) -> list[Image.Image | None]:
    out = []
    with tempfile.TemporaryDirectory() as d:
        for i, t in enumerate(zamanlar):
            f = Path(d) / f"{i}.png"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{max(0.0, t):.3f}", "-i", str(yol), "-frames:v", "1",
                            "-vf", f"scale={genislik}:-2", str(f)], capture_output=True)
            out.append(Image.open(f).copy() if f.exists() else None)
    return out


def ass_olaylari(yol: Path) -> tuple[dict, list[dict]]:
    stil, olay, alanlar = {}, [], None
    for x in yol.read_text(encoding="utf-8").splitlines():
        if x.startswith("Format:") and alanlar is None and "Name" in x:
            alanlar = [a.strip() for a in x[7:].split(",")]
        elif x.startswith("Style:"):
            v = [a.strip() for a in x[6:].split(",")]
            stil[v[0]] = dict(zip(alanlar or [], v))
        elif x.startswith("Dialogue:"):
            v = x[9:].split(",", 9)
            olay.append({"stil": v[3].strip(), "metin": re.sub(r"\{[^}]*\}", "", v[9])})
    return stil, olay


def srt_olaylari(yol: Path) -> list[dict]:
    return [{"stil": "Ana", "metin": "\\N".join(b.splitlines()[2:])}
            for b in yol.read_text(encoding="utf-8").split("\n\n") if len(b.splitlines()) >= 3]


def _metin_genisligi(metin: str, boy: int) -> float:
    try:
        from PIL import ImageFont
        from kaos import paths
        return ImageFont.truetype(paths.FONT, boy).getlength(metin)
    except Exception:   # noqa: BLE001 — yazı tipi yoksa kaba tahmin
        return len(metin) * boy * 0.55


# ------------------------------------------------------------------ rapor

def _puan(x: float) -> int:
    return int(round(max(0.0, min(100.0, x))))


def _aralik_puani(v: float | None, a: float, b: float, tolerans: float) -> int:
    if v is None:
        return 0
    if a <= v <= b:
        return 100
    uzak = (a - v) if v < a else (v - b)
    return _puan(100 - 100 * uzak / tolerans)


def _cekim_zamanlari(plan: dict) -> list[tuple[dict, float, float]]:
    t, out = 0.0, []
    for c in plan["cekimler"]:
        s = float(c.get("sure_sn") or 0)
        out.append((c, t, s))
        t += s
    return out


def kalite_raporu(is_: Path, video: Path, kurgu_dizini: Path, cikti: Path | None = None, ara: dict | None = None,
                  thumbnail: Path | None = None) -> dict:
    is_, video, kd = Path(is_), Path(video), Path(kurgu_dizini)
    plan = json.loads((is_ / "cekim_plani.json").read_text())
    sen = json.loads((is_ / "senaryo.json").read_text())
    konu = json.loads((is_ / "konu.json").read_text()) if (is_ / "konu.json").exists() else {}
    gr = json.loads((is_ / "gorsel_raporu.json").read_text()) if (is_ / "gorsel_raporu.json").exists() else {}
    bicim = "uzun" if plan.get("format") == "uzun" else "shorts"
    kritik, uyari = [], []
    pr = _ffprobe(video) if video.is_file() else {}
    W, H = (plan.get("cozunurluk") or [None, None])
    if not pr:
        kritik.append("video dosyası yok ya da okunamıyor")

    # ---- 1) görsel çeşitlilik
    zam = _cekim_zamanlari(plan)
    for c, _, s in zam:
        if s < 0.3:
            kritik.append(f"{c['id']}: boş sahne (süre {s:.2f} sn)")
    imzalar = []
    if pr:
        imgs = kareler(video, [t + s / 2 for _, t, s in zam][:240])
        for (c, t, s), im in zip(zam, imgs):
            imzalar.append(imza(im) if im is not None else None)
            if im is None:
                kritik.append(f"{c['id']}: kare okunamadı")
            elif imzalar[-1]["std"] < 4.0 or imzalar[-1]["parlaklik"] < 6:
                kritik.append(f"{c['id']}: boş/siyah kare (parlaklık {imzalar[-1]['parlaklik']:.1f}, std {imzalar[-1]['std']:.1f})")
    benzer = []
    for i in range(1, len(imzalar)):
        if imzalar[i] is not None and imzalar[i - 1] is not None:
            b = benzerlik(imzalar[i - 1], imzalar[i])
            if b > BENZER_ESIK:
                benzer.append({"cekimler": [zam[i - 1][0]["id"], zam[i][0]["id"]], "benzerlik": b})
    gids = [(c.get("gorsel25d") or {}).get("gorsel_id") if c.get("tur") == "gorsel25d" else None for c in plan["cekimler"]]
    for i in range(1, len(gids)):
        if gids[i] and gids[i] == gids[i - 1]:
            kritik.append(f"{plan['cekimler'][i - 1]['id']}–{plan['cekimler'][i]['id']}: aynı görsel dosyası ardışık ({gids[i]})")
    tekrar = sorted({g for g in gids if g and gids.count(g) > 1})
    if tekrar:
        uyari.append(f"aynı görsel birden çok çekimde: {', '.join(tekrar)}")
    sp = {s["gorsel_id"]: s for s in gr.get("sahne_plani") or []}
    acilar = [(sp.get(g) or {}).get("kamera_acisi") or (sp.get(g) or {}).get("olcek") if g else
              (c.get("tur") if c.get("tur") != "gorsel25d" else None) for g, c in zip(gids, plan["cekimler"])]
    aci_tekrar = ardisik_tekrarlar(acilar)
    for x in aci_tekrar:
        uyari.append(f"{x['uzunluk']} ardışık çekim aynı açı/ölçek ({x['deger']}) — {plan['cekimler'][x['bas']]['id']}'den itibaren")
    for x in benzer:
        uyari.append(f"{'–'.join(x['cekimler'])}: ardışık görseller aşırı benzer (%{x['benzerlik'] * 100:.0f})")
    cift = max(1, len(imzalar) - 1)
    dagilim = {a: acilar.count(a) for a in sorted({a for a in acilar if a})}
    g_puan = _puan(100 * (1 - len(benzer) / cift) - 10 * len(aci_tekrar) - 15 * len(tekrar))

    # ---- 2) tempo
    sureler = [s for _, _, s in zam if s > 0]
    cv = float(np.std(sureler) / np.mean(sureler)) if len(sureler) > 1 else 0.0
    cz = (plan.get("ses") or {}).get("cizelge") or []
    metin = {c["id"]: c.get("metin", "") for c in sen.get("cumleler", [])}
    kel = sum(len(metin.get(z["cumle"], "").split()) for z in cz)
    konusma = sum(float(z.get("ses_sure_sn") or 0) for z in cz)
    wps = round(kel / konusma, 2) if konusma else None
    t_puan = _puan((_aralik_puani(cv, *SURE_CV, 0.3) + _aralik_puani(wps, *KONUSMA_HIZI, 1.0)) / 2)

    # ---- 3) harita
    hc = [c for c in plan["cekimler"] if c.get("tur") == "harita"]
    gerekli = harita_gerekli(konu, ara) if ara is not None else None
    h_puan = 100
    if hc and gerekli is False:
        uyari.append(f"{len(hc)} harita çekimi var ama anlatıda coğrafi/ordu hareketi dili yok (gereksiz harita)")
        h_puan -= 40
    niyet = {c["id"]: c.get("niyet") or {} for c in sen.get("cumleler", [])}
    olcekler = [niyet.get((c.get("cumleler") or [None])[0], {}).get("olcek") for c in hc]
    uzun_etiket = sorted({b.get("ad") for e in ((konu.get("harita") or {}).get("evreler") or []) for b in e.get("birlikler", [])
                          if len(b.get("ad", "")) > ETIKET_KARAKTER}) if hc else []
    if uzun_etiket:
        uyari.append(f"okunabilirlik: uzun harita etiketleri ({len(uzun_etiket)}): {', '.join(uzun_etiket[:3])}")
        h_puan -= min(30, 10 * len(uzun_etiket))
    if hc and not all(olcekler):
        h_puan -= 10

    # ---- 4) ses ve senkron
    sessiz = []
    if pr:
        if not pr["ses_var"]:
            kritik.append("ses izi yok")
        else:
            fark = abs(pr["ses_sn"] - pr["video_sn"])
            if fark > AV_TOLERANS_SN:
                kritik.append(f"ses/görüntü süre uyuşmazlığı: ses {pr['ses_sn']:.2f} sn, görüntü {pr['video_sn']:.2f} sn")
            sessiz = [x for x in sessiz_araliklar(video) if x[0] < pr["sure_sn"] - 2.5]
            for a, b in sessiz:
                uyari.append(f"uzun sessizlik: {a:.1f}–{(b if b is not None else pr['sure_sn']):.1f} sn")
        if (W, H) != (pr.get("W"), pr.get("H")):
            kritik.append(f"yanlış çözünürlük: {pr.get('W')}×{pr.get('H')} (plan {W}×{H})")
        for a, b in siyah_araliklar(video):
            if b - a >= SIYAH_SN[bicim] and b < pr["sure_sn"] - 3.0 and a > 0.3:
                kritik.append(f"siyah kare: {a:.1f}–{b:.1f} sn")
    s_puan = _puan(100 - 25 * len(sessiz) - (0 if not pr or not pr.get("ses_var") else
                                              60 * min(1.0, abs(pr["ses_sn"] - pr["video_sn"]) / 2)))

    # ---- 5) altyazı
    a_puan, tasan, uzun_satir, bant = 100, [], 0, None
    ass, srt = kd / "altyazi.ass", next(iter(kd.glob("*.srt")), None)
    if bicim == "shorts" and ass.exists():
        stil, olaylar = ass_olaylari(ass)
        ana = stil.get("Ana") or {}
        mv = int(ana.get("MarginV", 0) or 0)
        bant = round(mv / H, 3) if H else None
        if ana.get("Alignment") != "2" or bant is None or not (0.12 <= bant <= 0.15):
            uyari.append(f"altyazı alt güvenli bant dışında (MarginV/H={bant})")
            a_puan -= 30
        kullanilir = W - int(ana.get("MarginL", 0) or 0) - int(ana.get("MarginR", 0) or 0)
        boy = int(float(ana.get("Fontsize", 60) or 60))
    else:
        olaylar = srt_olaylari(srt) if srt else []
        kullanilir, boy = (W or 1920) * 0.9, int((H or 1080) * 0.05)
        if bicim == "uzun" and not srt:
            uyari.append("uzun belgesel .srt altyazısı yok")
            a_puan -= 30
    for o in olaylar:
        if o["stil"] not in ("Ana",):
            continue
        satirlar = o["metin"].split("\\N")
        if len(satirlar) > 2:
            tasan.append(o["metin"][:40])
        for s in satirlar:
            if len(s) > SATIR_KARAKTER:
                uzun_satir += 1
            if max((_metin_genisligi(w, boy) for w in s.split()), default=0) > kullanilir:
                tasan.append(s[:40])
    if tasan:
        kritik.append(f"altyazı taşması: {len(tasan)} satır (ör. {tasan[0]!r})")
    a_puan = _puan(a_puan - 5 * uzun_satir - 30 * len(tasan))

    # ---- thumbnail (uzun)
    if bicim == "uzun":
        th = thumbnail or (Path(cikti) / f"{plan['konu']}_thumbnail.png" if cikti else None)
        if not (th and Path(th).is_file()):
            kritik.append("uzun belgeselde thumbnail.png yok")

    puanlar = {"gorsel_cesitlilik": g_puan, "kurgu_tempo": t_puan, "harita": _puan(h_puan), "ses_senkron": s_puan,
               "altyazi": a_puan}
    return {
        "surum": SURUM, "not": NOT, "konu": plan["konu"], "bicim": bicim, "tarih": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "gecti": not kritik, "kritik_hatalar": kritik, "uyarilar": uyari, "puanlar": puanlar,
        "toplam": _puan(sum(puanlar.values()) / len(puanlar)),
        "metrikler": {
            "cekim": len(plan["cekimler"]), "ardisik_benzer_oran": round(len(benzer) / cift, 3), "ardisik_benzer": benzer,
            "en_yuksek_ardisik_benzerlik": max([benzerlik(imzalar[i - 1], imzalar[i]) for i in range(1, len(imzalar))
                                                if imzalar[i] is not None and imzalar[i - 1] is not None] or [0.0]),
            "aci_dagilimi": dagilim, "aci_tekrar": aci_tekrar, "gorsel_tekrari": tekrar,
            "sure_cv": round(cv, 3), "sure_min": round(min(sureler), 2) if sureler else None,
            "sure_max": round(max(sureler), 2) if sureler else None, "kelime_saniye": wps,
            "harita_cekim": len(hc), "harita_gerekli": gerekli, "harita_olcekleri": olcekler, "uzun_etiketler": uzun_etiket,
            "video_sn": pr.get("video_sn"), "ses_sn": pr.get("ses_sn"), "cozunurluk": [pr.get("W"), pr.get("H")],
            "uzun_sessizlik": len(sessiz), "altyazi_bandi": bant, "altyazi_tasma": len(tasan), "uzun_satir": uzun_satir}}


# ------------------------------------------------------------------ geçmiş

KARSILASTIRMA = {"ardisik_benzer_oran": "dusuk", "sure_cv": "aralik", "kelime_saniye": "aralik", "uzun_sessizlik": "dusuk",
                 "altyazi_tasma": "dusuk", "toplam": "yuksek"}


def gecmis_karsilastir(rapor: dict, gecmis: list[dict]) -> dict:
    """Aynı biçimdeki son üretimlerin ortalamasıyla teknik kıyas (izlenme verisi kullanılmaz, tahmin yapılmaz)."""
    onceki = [g for g in gecmis if g.get("bicim") == rapor["bicim"]][-GECMIS_EN_COK:]
    if not onceki:
        return {"karsilastirma": "ilk kayıt (geçmiş yok)", "onceki_sayisi": 0}
    out = {"onceki_sayisi": len(onceki), "metrikler": {}}
    for k, yon in KARSILASTIRMA.items():
        simdi = rapor["toplam"] if k == "toplam" else rapor["metrikler"].get(k)
        degerler = [g.get(k) for g in onceki if g.get(k) is not None]
        if simdi is None or not degerler:
            continue
        ort = float(np.mean(degerler))
        if yon == "aralik":
            hedef = {"sure_cv": SURE_CV, "kelime_saniye": KONUSMA_HIZI}[k]
            uz = lambda v: 0 if hedef[0] <= v <= hedef[1] else min(abs(v - hedef[0]), abs(v - hedef[1]))   # noqa: E731
            sonuc = "iyilesti" if uz(simdi) < uz(ort) - 1e-9 else "kotulesti" if uz(simdi) > uz(ort) + 1e-9 else "ayni"
        else:
            daha_iyi = simdi < ort if yon == "dusuk" else simdi > ort
            sonuc = "ayni" if abs(simdi - ort) < 1e-9 else ("iyilesti" if daha_iyi else "kotulesti")
        out["metrikler"][k] = {"simdi": simdi, "onceki_ortalama": round(ort, 3), "sonuc": sonuc}
    return out


def gecmise_ekle(rapor: dict, yol: Path) -> list[dict]:
    p = Path(yol)
    try:
        g = json.loads(p.read_text()) if p.exists() else []
    except ValueError:
        g = []
    g = [x for x in g if isinstance(x, dict)]
    g.append({"konu": rapor["konu"], "bicim": rapor["bicim"], "tarih": rapor["tarih"], "toplam": rapor["toplam"],
              "gecti": rapor["gecti"], **{k: rapor["metrikler"].get(k) for k in KARSILASTIRMA if k != "toplam"}})
    g = g[-GECMIS_EN_COK * 2:]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(g, ensure_ascii=False, indent=1))
    return g


def uret(is_: Path, video: Path, kurgu_dizini: Path, cikti: Path, ara: dict | None = None,
         gecmis_kaynak: Path | None = None, anlati: dict | None = None) -> dict:
    """kalite_raporu.json (iş klasörü + çıktı) ve kalite_gecmisi.json (çıktı). Ölçüm hatası raporu bozmaz: açık
    kritik hata olarak yazılır."""
    cikti = Path(cikti)
    try:
        r = kalite_raporu(is_, video, kurgu_dizini, cikti / "video" if (cikti / "video").is_dir() else cikti, ara)
    except Exception as e:   # noqa: BLE001
        r = {"surum": SURUM, "not": NOT, "gecti": False, "kritik_hatalar": [f"kalite ölçümü yapılamadı: {type(e).__name__}: {e}"[:300]],
             "uyarilar": [], "puanlar": {}, "toplam": 0, "metrikler": {}, "bicim": None, "konu": Path(is_).name,
             "tarih": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    su = Path(is_) / "senaryo_uyarilari.json"   # Faz-70: tolere edilen üslup/süre uyarıları
    if su.is_file():
        try:
            tol = json.loads(su.read_text()).get("uyarilar") or []
        except ValueError:
            tol = []
        if tol:
            r["senaryo_uyarilari"] = tol
            r["uyarilar"] = r.get("uyarilar", []) + [f"senaryo (tolere edildi): {x}" for x in tol]
    if anlati:   # senaryo anlatı denetimi (otonom_uret.anlati_kontrolu): rapor uyarısı, puan değil
        r["anlati"] = anlati
        r["uyarilar"] = r.get("uyarilar", []) + [f"anlatı: {x}" for x in anlati.get("hatalar", []) + anlati.get("uyarilar", [])]
    kaynak = Path(gecmis_kaynak or os.environ.get("KALITE_GECMISI") or cikti / "kalite_gecmisi.json")
    try:
        onceki = json.loads(kaynak.read_text()) if kaynak.is_file() else []
    except ValueError:
        onceki = []
    if r.get("bicim"):
        r["gecmis"] = gecmis_karsilastir(r, onceki if isinstance(onceki, list) else [])
        hedef = cikti / "kalite_gecmisi.json"
        if kaynak != hedef and kaynak.is_file():
            hedef.parent.mkdir(parents=True, exist_ok=True)
            hedef.write_text(kaynak.read_text())
        gecmise_ekle(r, hedef)
    for d in (Path(is_), cikti):
        d.mkdir(parents=True, exist_ok=True)
        (d / ("kalite_raporu.json" if d == Path(is_) else f"{r['konu']}_kalite_raporu.json")).write_text(
            json.dumps(r, ensure_ascii=False, indent=1, default=str))
    return r
