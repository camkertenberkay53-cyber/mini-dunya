"""Faz-72 — Mini Dünya görsel kimliği: renk profili (LUT / FFmpeg yedeği) + sahne türüne göre hafif overlay.

Yalnız yerel dosyalar ve FFmpeg; API yok. Yalnız 2.5D/AI dönem sahnesi çekimlerine (tur 'gorsel25d') uygulanır.
Harita, kart ve diğer çekimler HİÇ işlenmez (dosya aynen geçer: yazı, sınır ve konumlar net kalır).

Sahne türü → profil / overlay (yoğunluk kurgu.yaml 'varlik_motoru'):
  savas    (çatışma, hücum, kırılma)   Historical Bronze + toz/kıvılcım (screen, ~%18)
  gerilim  (gerilim, gece)             Cold Tension + sis (screen, ~%15)
  komutan  (yakın plan, hook dramatik)  Neutral Cinematic + çok hafif film grain
  anlatim  (bilgi)                     Neutral Cinematic (overlay yok)
  final                                kendi profili, yoğunluk ×0.5
Güvenlik: overlay/LUT bulunmazsa ya da bozuksa efekt düşer (FFmpeg renk yedeği / efektsiz); efektli kare özgünden
çok saparsa ya da ayrıntı kaybederse çekim özgün haliyle kalır. Çıktı çekim dosyasının çözünürlük, kare hızı, piksel
biçimi ve zaman tabanında kodlanır (concat '-c copy' bozulmaz). Sonuçlar önbelleğe alınır (aynı girdi → aynı dosya).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

SURUM = "gorsel-efekt-1"
PROFILLER = ("historical_bronze", "cold_tension", "neutral_cinematic")
SAHNE_PROFILI = {"savas": "historical_bronze", "gerilim": "cold_tension", "komutan": "neutral_cinematic",
                 "anlatim": "neutral_cinematic"}
SAHNE_OVERLAY = {"savas": ("toz", "kivilcim"), "gerilim": ("sis",), "komutan": ("grain",)}
# LUT yoksa FFmpeg ile aynı yönde hafif renk düzeltmesi
YEDEK_FILTRE = {
    "historical_bronze": "colorbalance=rs=0.03:bs=-0.04:rm=0.03:bm=-0.03:rh=0.02:bh=-0.02,eq=contrast=1.04:saturation=0.96",
    "cold_tension": "colorbalance=rs=-0.03:bs=0.04:rm=-0.02:bm=0.03,eq=contrast=1.03:saturation=0.86:brightness=-0.01",
    "neutral_cinematic": "eq=contrast=1.04:saturation=0.97",
}


# ------------------------------------------------------------------ renk profilleri (.cube üretimi ile aynı matematik)

def _s_egri(x: np.ndarray, guc: float) -> np.ndarray:
    return np.clip(x + guc * (x - 0.5) * (1 - np.abs(2 * x - 1)), 0, 1)


def profil_rgb(rgb: np.ndarray, profil: str) -> np.ndarray:
    """rgb: [..., 3] 0–1. Hafif ve ten tonlarını koruyan dönüşümler (siyah/beyaz noktası korunur)."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    if profil == "historical_bronze":     # sıcak bronz, toprak tonları, kontrollü kontrast
        sat = 0.94
        r2, g2, b2 = r * 1.035 + 0.008 * (1 - r), g * 1.005, b * 0.93
        kontrast = 0.07
    elif profil == "cold_tension":        # soğuk gri, hafif koyu mavi, gölge kontrollü (siyah ezilmez)
        sat = 0.84
        r2, g2, b2 = r * 0.955, g * 0.985, b * 1.04 + 0.012 * (1 - b) * (1 - y)
        kontrast = 0.05
    else:                                 # neutral cinematic: dengeli kontrast, hafif sinematik ton
        sat = 0.97
        r2, g2, b2 = r * 1.01, g, b * 0.995
        kontrast = 0.06
    out = np.stack([r2, g2, b2], -1)
    y2 = (0.299 * out[..., 0] + 0.587 * out[..., 1] + 0.114 * out[..., 2])[..., None]
    out = y2 + (out - y2) * sat
    return _s_egri(np.clip(out, 0, 1), kontrast)


def cube_yaz(profil: str, yol: Path, boyut: int = 17) -> Path:
    """Profili .cube 3D LUT olarak yazar (R en hızlı değişen eksen; Adobe/Resolve/FFmpeg biçimi)."""
    a = np.linspace(0, 1, boyut)
    b_, g_, r_ = np.meshgrid(a, a, a, indexing="ij")
    rgb = profil_rgb(np.stack([r_, g_, b_], -1).reshape(-1, 3), profil)
    satir = [f"TITLE \"Mini Dunya {profil}\"", f"LUT_3D_SIZE {boyut}", "DOMAIN_MIN 0.0 0.0 0.0", "DOMAIN_MAX 1.0 1.0 1.0"]
    satir += [f"{x:.5f} {y:.5f} {z:.5f}" for x, y, z in rgb]
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("\n".join(satir) + "\n")
    return yol


# ------------------------------------------------------------------ sahne türü

def sahne_turu(cekim: dict, senaryo: dict, gorseller: dict | None = None) -> str:
    """'harita' | 'diger' (efekt yok) | savas | gerilim | komutan | anlatim | final."""
    if cekim.get("tur") == "harita":
        return "harita"
    if cekim.get("tur") != "gorsel25d":
        return "diger"
    from motor.uretim import ses_yonetmeni
    cid = cekim.get("cumle") or (cekim.get("cumleler") or [None])[0]
    c = next((x for x in senaryo.get("cumleler") or [] if x["id"] == cid), {})
    rol = (c.get("ses") or {}).get("rol")
    if rol == "final" or c.get("id") == senaryo.get("final"):
        return "final"
    tip = ses_yonetmeni.sahne_tipi(c) if isinstance(c.get("ses"), dict) else None
    if tip == "kirilma" or savas_mi(c):
        return "savas"
    if rol == "gerilim":
        return "gerilim"
    gid = ((c.get("niyet") or {}).get("gorsel25d") or {}).get("gorsel_id") or (cekim.get("gorsel25d") or {}).get("gorsel_id")
    if rol == "hook" or (gorseller or {}).get(gid, {}).get("olcek") == "yakin":
        return "komutan"
    return "anlatim"


def savas_mi(c: dict) -> bool:
    """Çatışma/hücum içerikli cümle (yerleşik SFX'in savaş anahtar kelimeleri: süvari, kılıç, top)."""
    from motor.studyo import sfx
    return bool(set(sfx.turler(c.get("metin", ""))) & {"suvari", "kilic", "top"})


def final_turu(senaryo: dict, cekim: dict) -> str:
    """Final sahnesinin profili: içerik savaş sonrası ise bronz, değilse nötr."""
    from motor.uretim import ses_yonetmeni
    cid = cekim.get("cumle") or (cekim.get("cumleler") or [None])[0]
    c = next((x for x in senaryo.get("cumleler") or [] if x["id"] == cid), {})
    m = (c.get("metin") or "").lower()
    return "savas" if any(k in m for k in ses_yonetmeni.KAYIP + ("savaş", "zafer")) else "anlatim"


# ------------------------------------------------------------------ filtre grafiği

def filtre(profil: str | None, lut: Path | None, guc: float, overlay: dict | None, opaklik: float,
           W: int, H: int, grain_yedek: float = 0.0) -> str:
    """[0:v] (+ [1:v] overlay) → [v]. Renk profili özgünle 'guc' oranında karışır (aşırı uygulanmaz)."""
    z = []
    son = "0:v"
    if profil and guc > 0 and lut is not None and guc >= 0.999:   # güç LUT'a gömülü (karma_lut): tek geçiş
        z.append(f"[{son}]lut3d=file='{_kacis(lut)}':interp=tetrahedral[c]")
        son = "c"
    elif profil and guc > 0:
        renk = f"lut3d=file='{_kacis(lut)}':interp=tetrahedral" if lut else YEDEK_FILTRE[profil]
        # blend 'normal': çıktı = üst·opaklık + alt·(1−opaklık) → üst katman renkli, alt katman özgün
        z.append(f"[{son}]split=2[o0][o1];[o1]{renk},format=yuv420p[r1];[o0]format=yuv420p[o2];"
                 f"[r1][o2]blend=all_mode=normal:all_opacity={guc:.3f}[c]")
        son = "c"
    if overlay and opaklik > 0:
        if overlay.get("alfa"):   # PNG / alfalı video: alfa kanalı korunur, toplam opaklık ölçeklenir
            z.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},format=rgba,"
                     f"colorchannelmixer=aa={opaklik:.3f}[ov];[{son}][ov]overlay=0:0:shortest=1:format=auto[o]")
        else:                     # alfasız: koyu zeminli efekt → screen (yalnız aydınlatır, görüntüyü örtmez)
            kip = "overlay" if overlay.get("kategori") == "grain" else "screen"
            z.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},format=gbrp[ov];"
                     f"[{son}]format=gbrp[bz];[bz][ov]blend=all_mode={kip}:all_opacity={opaklik:.3f}:shortest=1[o]")
        son = "o"
    if grain_yedek > 0:
        z.append(f"[{son}]noise=alls={grain_yedek:.1f}:allf=t[g]")
        son = "g"
    if not z:
        return ""
    z.append(f"[{son}]format=yuv420p[v]")
    return ";".join(z)


def lut_oku(yol: Path) -> tuple[int, np.ndarray]:
    boyut, deger = None, []
    for x in Path(yol).read_text(errors="replace").splitlines():
        x = x.strip()
        if x.upper().startswith("LUT_3D_SIZE"):
            boyut = int(x.split()[1])
        elif x and (x[0].isdigit() or x[0] in "-."):
            deger.append([float(v) for v in x.split()])
    a = np.array(deger, np.float64)
    if not boyut or a.shape != (boyut ** 3, 3):
        raise ValueError("LUT okunamadı")
    return boyut, a


def karma_lut(lut: Path, guc: float, hedef_klasor: Path) -> Path:
    """Performans (Faz-72): 'özgün·(1−g) + LUT·g' karışımını LUT'un kendisine gömer → split/blend yok, tek lut3d.
    Kimlik LUT'u ile doğrusal karışım; sonuç önbellekte (aynı LUT + güç → aynı dosya)."""
    boyut, a = lut_oku(lut)
    h = hedef_klasor / f"karma_{_ozet(SURUM, lut, round(guc, 3))}.cube"
    if h.is_file():
        return h
    e = np.linspace(0, 1, boyut)
    b_, g_, r_ = np.meshgrid(e, e, e, indexing="ij")
    kimlik = np.stack([r_, g_, b_], -1).reshape(-1, 3)
    k = kimlik + guc * (a - kimlik)
    h.parent.mkdir(parents=True, exist_ok=True)
    gecici = h.with_suffix(".yapim")
    gecici.write_text(f"LUT_3D_SIZE {boyut}\n" + "\n".join(f"{x:.5f} {y:.5f} {z:.5f}" for x, y, z in k) + "\n")
    gecici.replace(h)
    return h


def _kacis(p: Path | None) -> str:
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _ozet(*parcalar) -> str:
    h = hashlib.sha1()
    for x in parcalar:
        if isinstance(x, Path) and x.is_file():
            st = x.stat()
            h.update(f"{x}|{st.st_size}|{int(st.st_mtime)}".encode())
        else:
            h.update(json.dumps(x, sort_keys=True, default=str).encode())
    return h.hexdigest()[:20]


def _kare(yol: Path, t: float, W: int, H: int) -> np.ndarray | None:
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(yol), "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=120)
    if p.returncode != 0 or len(p.stdout) < W * H * 3:
        return None
    return np.frombuffer(p.stdout[: W * H * 3], np.uint8).reshape(H, W, 3)


def kalite_olc(ozgun: Path, yeni: Path, W: int, H: int, sure: float) -> dict:
    """Orta karede ortalama mutlak fark (0–255) ve ayrıntı oranı (Laplace varyansı yeni/özgün)."""
    import cv2
    a, b = _kare(ozgun, sure / 2, W, H), _kare(yeni, sure / 2, W, H)
    if a is None or b is None:
        return {"olculemedi": True}
    fark = float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())
    la = cv2.Laplacian(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY), cv2.CV_64F).var()
    lb = cv2.Laplacian(cv2.cvtColor(b, cv2.COLOR_RGB2GRAY), cv2.CV_64F).var()
    return {"ortalama_fark": round(fark, 2), "ayrinti_orani": round(float(lb / la) if la > 1e-6 else 1.0, 3)}


def uygula_klip(klip: Path, hedef_klasor: Path, profil: str | None, lut: Path | None, guc: float,
                overlay: dict | None, overlay_yolu: Path | None, opaklik: float, grain_yedek: float,
                koruma: dict) -> tuple[Path, dict]:
    """Tek çekim. Dönüş: (kullanılacak klip, rapor). Her hata/kalite ihlalinde özgün klip döner."""
    from motor.studyo import ai_klip, varlik_katalogu
    r = ai_klip._probe(klip)
    W, H = int(r["W"]), int(r["H"])
    ov_neden = None
    if overlay_yolu is not None:   # bozuk overlay FFmpeg'e hiç verilmez (döngülü girişte asılı kalmasın)
        try:
            bilgi = varlik_katalogu.overlay_bilgisi(Path(overlay_yolu))
            overlay = dict(overlay or {}, alfa=bilgi["alfa"])
        except Exception as e:   # noqa: BLE001
            ov_neden = f"overlay atlandı ({type(e).__name__}: {str(e)[:100]})"
            overlay, overlay_yolu = None, None
    from motor import ayar
    if lut is not None and 0 < guc < 0.999:
        try:
            lut, guc = karma_lut(Path(lut), guc, Path(ayar.ONBELLEK) / "gorsel_efekt"), 1.0
        except (OSError, ValueError):
            lut = None   # okunamayan LUT → FFmpeg renk yedeği
    fg = filtre(profil, lut, guc, overlay if overlay_yolu else None, opaklik, W, H, grain_yedek)
    if not fg:
        return klip, {"durum": "efektsiz", **({"overlay_hatasi": ov_neden} if ov_neden else {})}
    anahtar = _ozet(SURUM, klip, fg, overlay_yolu, lut)
    onb = Path(ayar.ONBELLEK) / "gorsel_efekt" / f"{anahtar}.mp4"
    if onb.is_file():
        return onb, {"durum": "uygulandi", "onbellekten": True}
    onb.parent.mkdir(parents=True, exist_ok=True)
    gecici = onb.with_suffix(".yapim.mp4")
    girdi = ["-i", str(klip)]
    if overlay_yolu:
        girdi += (["-loop", "1", "-i", str(overlay_yolu)] if overlay_yolu.suffix.lower() == ".png"
                  else ["-stream_loop", "-1", "-i", str(overlay_yolu)])
    komut = ["ffmpeg", "-loglevel", "error", "-y", *girdi, "-filter_complex", fg, "-map", "[v]", "-an",
             "-t", f"{r['sure']:.3f}", "-r", str(r["fps"]), "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
             "-pix_fmt", r["pix"], "-video_track_timescale", str(r["tb"]), str(gecici)]
    try:
        p = subprocess.run(komut, capture_output=True, text=True, timeout=max(120.0, 30 * float(r["sure"])))
    except subprocess.TimeoutExpired:
        gecici.unlink(missing_ok=True)
        return klip, {"durum": "yedek_ozgun", "neden": "ffmpeg zaman aşımı"}
    if p.returncode != 0:
        gecici.unlink(missing_ok=True)
        return klip, {"durum": "yedek_ozgun", "neden": (p.stderr or "ffmpeg hatası").strip()[-200:]}
    r2 = ai_klip._probe(gecici)
    if (r2["W"], r2["H"]) != (W, H) or abs(r2["sure"] - r["sure"]) > 0.1:
        gecici.unlink(missing_ok=True)
        return klip, {"durum": "yedek_ozgun", "neden": f"çıktı uyumsuz {r2['W']}x{r2['H']} {r2['sure']:.2f} sn"}
    k = kalite_olc(klip, gecici, W, H, r["sure"])
    if not k.get("olculemedi") and (k["ortalama_fark"] > koruma.get("en_cok_ortalama_fark", 22.0)
                                    or k["ayrinti_orani"] < koruma.get("en_az_ayrinti_orani", 0.8)):
        gecici.unlink(missing_ok=True)
        return klip, {"durum": "yedek_ozgun", "neden": "kalite koruması (efekt görüntüyü fazla değiştirdi)", "olcum": k}
    gecici.replace(onb)
    return onb, {"durum": "uygulandi", "olcum": k, **({"overlay_hatasi": ov_neden} if ov_neden else {})}


def uygula(klasor: Path, plan: dict, senaryo: dict, klipler: list[str], ayar_: dict, secici) -> tuple[list[str], list[dict]]:
    """Kurgu: her çekime sahne türüne göre profil/overlay. Dönüş: (yeni klip listesi, rapor)."""
    from motor.studyo import varlik_katalogu as vk
    ov_ayar, lut_ayar = ayar_.get("overlay") or {}, ayar_.get("lut") or {}
    koruma = ayar_.get("kalite_korumasi") or {}
    gorseller = {}
    try:
        for g in json.loads((Path(klasor) / "gorsel_raporu.json").read_text()).get("sahne_plani") or []:
            gorseller[g["gorsel_id"]] = g   # ölçek (yakın plan = komutan/dramatik)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    yeni, rapor = list(klipler), []
    onceki_overlay = None
    for i, c in enumerate(plan["cekimler"]):
        tur = sahne_turu(c, senaryo, gorseller)
        satir = {"cekim": c["id"], "sahne": tur}
        if tur in ("harita", "diger"):
            rapor.append(dict(satir, durum="dokunulmadi"))
            continue
        carpan, temel = (float(ov_ayar.get("final_carpani", 0.5)), final_turu(senaryo, c)) if tur == "final" else (1.0, tur)
        lcarp = float(lut_ayar.get("final_carpani", 0.5)) if tur == "final" else 1.0
        profil = SAHNE_PROFILI.get(temel) if lut_ayar.get("acik", True) else None
        guc = float((lut_ayar.get("guc") or {}).get(profil, 0.5)) * lcarp if profil else 0.0
        lut_k = secici.lut(profil) if profil else None
        lut = vk.tam_yol(lut_k) if lut_k else None
        overlay, ov_yol, opak, grain = None, None, 0.0, 0.0
        yog = float(ov_ayar.get("yogunluk", 1.0)) if ov_ayar.get("acik", True) else 0.0
        kats = SAHNE_OVERLAY.get(temel)
        if kats and yog > 0 and tur != "final":   # finalde overlay yok (yalnız hafif renk) — sadeleşme
            opak = min(0.22, float((ov_ayar.get("opaklik") or {}).get(temel, 0.15)) * yog * carpan)
            overlay = secici.overlay(kats, f"{c['id']}:{temel}")
            if overlay and overlay["yol"] == onceki_overlay:   # arka arkaya aynı overlay yok
                overlay = secici.overlay(kats, f"{c['id']}:{temel}:2")
                overlay = None if overlay and overlay["yol"] == onceki_overlay else overlay
            ov_yol = vk.tam_yol(overlay) if overlay else None
            if ov_yol is None and temel == "komutan":
                grain = round(2.5 * yog, 1)                      # grain dosyası yoksa FFmpeg ile çok hafif gren
        try:
            k, r = uygula_klip(Path(klipler[i]), Path(klasor), profil, lut, guc, overlay, ov_yol, opak, grain, koruma)
        except Exception as e:   # noqa: BLE001 — efekt motoru hiçbir koşulda kurguyu düşürmez
            k, r = Path(klipler[i]), {"durum": "yedek_ozgun", "neden": f"{type(e).__name__}: {str(e)[:160]}"}
        if r.get("durum") == "uygulandi":
            yeni[i] = str(k)
            onceki_overlay = overlay["yol"] if overlay else None
        else:
            onceki_overlay = None
        rapor.append(dict(satir, **r, profil=profil, lut=(lut_k or {}).get("ad") or ("ffmpeg_yedek" if profil else None),
                          guc=round(guc, 3), overlay=(overlay or {}).get("ad"), opaklik=round(opak, 3) if overlay else 0.0,
                          grain_yedek=grain))
    return yeni, rapor
