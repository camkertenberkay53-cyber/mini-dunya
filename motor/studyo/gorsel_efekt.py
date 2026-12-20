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
    if profil in FAZ75_PROFILLER:
        return _faz75_rgb(rgb, profil)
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


# Faz-75: kontrollü dönem profilleri (33³ .cube). Siyah ve beyaz noktası sabit; tonlama orta tonlarda ve bölgesel.
FAZ75_PROFILLER = ("savas_sicak_celik", "antik_parsomen", "puslu_destan")
FAZ75_DOSYA = {p: f"{p}.cube" for p in FAZ75_PROFILLER}


def _faz75_rgb(rgb: np.ndarray, profil: str) -> np.ndarray:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = (0.2126 * r + 0.7152 * g + 0.0722 * b)[..., None]
    golge = np.clip(1 - y / 0.45, 0, 1) ** 2 * np.clip(y / 0.06, 0, 1)    # en koyu uçta 0 → siyah ezilmez / renklenmez
    isik = np.clip((y - 0.45) / 0.55, 0, 1) ** 1.5 * np.clip((1 - y) / 0.06, 0, 1)   # beyaz uçta 0 → patlama yok
    if profil == "savas_sicak_celik":     # sıcak altın ışık + soğuk çelik gölge (kontrollü ayrık tonlama)
        out = rgb + golge * np.array([-0.030, 0.004, 0.032]) + isik * np.array([0.040, 0.018, -0.040])
        sat, kontrast = 0.95, 0.05
    elif profil == "antik_parsomen":      # hafif sıcak, parşömen kâğıdı tonu (orta tonlarda)
        orta = np.clip(1 - np.abs(2 * y - 1), 0, 1)
        out = rgb + orta * np.array([0.022, 0.010, -0.028])
        sat, kontrast = 0.93, 0.03
    else:                                 # puslu_destan: hafif desatüre, yumuşak üst ton (sisli dramatik)
        out = rgb + isik * np.array([-0.006, 0.004, 0.012]) - isik * 0.035 * (rgb - y)
        sat, kontrast = 0.80, 0.025
    y2 = (0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2])[..., None]
    out = y2 + (out - y2) * sat
    return _s_egri(np.clip(out, 0, 1), kontrast)


def lut_uygula(rgb: np.ndarray, boyut: int, tablo: np.ndarray, guc: float = 1.0) -> np.ndarray:
    """rgb [...,3] 0–1 → LUT (trilineer ara değer) ile özgünün 'guc' karışımı. Tablo .cube sırası (R en hızlı)."""
    t = np.asarray(tablo, np.float64).reshape(boyut, boyut, boyut, 3)   # [b][g][r]
    x = np.clip(np.asarray(rgb, np.float64), 0, 1) * (boyut - 1)
    i0 = np.minimum(np.floor(x).astype(np.int64), boyut - 2)
    f = x - i0
    r0, g0, b0 = i0[..., 0], i0[..., 1], i0[..., 2]
    fr, fg, fb = f[..., 0:1], f[..., 1:2], f[..., 2:3]
    out = np.zeros(x.shape, np.float64)
    for db, wb in ((0, 1 - fb), (1, fb)):
        for dg, wg in ((0, 1 - fg), (1, fg)):
            for dr, wr in ((0, 1 - fr), (1, fr)):
                out += wb * wg * wr * t[b0 + db, g0 + dg, r0 + dr]
    return np.clip(rgb + guc * (out - rgb), 0, 1)


def _luma8(rgb8: np.ndarray) -> np.ndarray:
    return rgb8[..., 0] * 0.2126 + rgb8[..., 1] * 0.7152 + rgb8[..., 2] * 0.0722


def lut_ihlali(ozgun8: np.ndarray, yeni8: np.ndarray, k: dict) -> list[str]:
    """LUT'lu karenin özgüne göre aşırı kontrast / siyah ezilmesi (black crush) / patlama (clipping) bulguları."""
    la, lb = _luma8(ozgun8.astype(np.float64)), _luma8(yeni8.astype(np.float64))
    h = []
    se = float(k.get("siyah_esik", 6))
    d_siyah = float(np.mean(lb <= se) - np.mean(la <= se))
    if d_siyah > float(k.get("en_cok_siyah_artisi", 0.015)):
        h.append(f"siyah ezilmesi +%{d_siyah * 100:.1f}")
    be = float(k.get("beyaz_esik", 250))
    d_beyaz = float(np.mean(yeni8.max(axis=-1) >= be) - np.mean(ozgun8.max(axis=-1) >= be))
    if d_beyaz > float(k.get("en_cok_beyaz_artisi", 0.015)):
        h.append(f"patlama (clipping) +%{d_beyaz * 100:.1f}")
    sa, sb = float(la.std()), float(lb.std())
    if sa > 1e-6 and sb / sa > float(k.get("en_cok_kontrast_orani", 1.2)):
        h.append(f"aşırı kontrast ×{sb / sa:.2f}")
    koyu = la <= np.percentile(la, 10)
    ga, gb = float(la[koyu].std()), float(lb[koyu].std())
    if ga > 0.5 and gb / ga < float(k.get("en_az_golge_ayrinti", 0.8)):
        h.append(f"gölge ayrıntısı kaybı ×{gb / ga:.2f}")
    return h


def lut_guvenligi(kareler: list[np.ndarray], boyut: int, tablo: np.ndarray, guc: float, k: dict) -> tuple[float, dict]:
    """Kodlamadan önce: özgün kare(ler)e LUT 'guc' ile uygulanır ve ölçülür; ihlal varsa güç azaltılır, en sonunda LUT
    atlanır (dönüş gücü 0). Dönüş: (kullanılacak güç, rapor)."""
    deneme = []
    g = float(guc)
    for _ in range(int(k.get("en_cok_deneme", 3)) + 1):
        if g < float(k.get("en_az_guc", 0.08)):
            break
        bulgu = []
        for kare in kareler:
            yeni = (lut_uygula(kare.astype(np.float64) / 255.0, boyut, tablo, g) * 255.0 + 0.5).astype(np.uint8)
            bulgu += lut_ihlali(kare, yeni, k)
        deneme.append({"guc": round(g, 3), "bulgu": bulgu})
        if not bulgu:
            return g, {"guc": round(g, 3), "istenen_guc": round(float(guc), 3), "denemeler": deneme,
                       "azaltildi": g < guc - 1e-9}
        g *= float(k.get("azaltma_carpani", 0.5))
    return 0.0, {"guc": 0.0, "istenen_guc": round(float(guc), 3), "denemeler": deneme, "atlandi": True}


def faz75_lutlari_yaz(klasor: Path, boyut: int = 33) -> list[Path]:
    """motor/studyo/luts/ altına üç Faz-75 profilini 33×33×33 .cube olarak yazar (belirlenimci)."""
    return [cube_yaz(p, Path(klasor) / FAZ75_DOSYA[p], boyut) for p in FAZ75_PROFILLER]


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
    if overlay and opaklik > 0 and overlay.get("gecis"):   # Faz-75 ışık sızması: döngü yok, bitince özgün aynen geçer
        z.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},format=gbrp[ov];"
                 f"[{son}]format=gbrp[bz];[bz][ov]blend=all_mode=screen:all_opacity={opaklik:.3f}:shortest=0:"
                 f"eof_action=pass[o]")
        son = "o"
    elif overlay and opaklik > 0:
        if overlay.get("alfa"):   # PNG / alfalı video: alfa kanalı korunur, toplam opaklık ölçeklenir
            z.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},format=rgba,"
                     f"colorchannelmixer=aa={opaklik:.3f}[ov];[{son}][ov]overlay=0:0:shortest=1:format=auto[o]")
        else:                     # alfasız: koyu zeminli efekt → screen (yalnız aydınlatır, görüntüyü örtmez)
            kip = "overlay" if overlay.get("kategori") == "grain" else "screen"
            # Faz-75b: gri tabanlı overlay'in siyah noktası sıfıra çekilir (+ soluk parçacıkta kontrast germe)
            duz = _seviye(float(overlay.get("siyah_nokta") or 0), float(overlay.get("ust_nokta") or 1.0))
            z.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{duz}format=gbrp[ov];"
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


def screen_taban_olc(yol: Path, hiz: float = 2.0, W: int = 270, H: int = 480, on_filtre: str = "") -> dict:
    """Faz-75: alfasız overlay'i SAF SİYAH zemin üzerine kurgudaki aynı FFmpeg screen blend ile (opaklık 1, en kötü durum)
    uygular ve sonucun karanlık bölgesini ölçer. Kirli gri perde (siyah seviyesi sıfırdan yüksek) varsa değerler büyür.
    Dönüş: {'medyan': en kötü karenin medyan parlaklığı, 'koyu_ortalama': en kötü karenin karanlık yarısının ortalaması
    (0–255), 'kare': ölçülen kare}. Sonuç önbellekte (dosya içeriği + ölçüm yöntemi)."""
    from motor import ayar
    from motor.studyo import varlik_katalogu
    yol = Path(yol)
    onb = Path(ayar.ONBELLEK) / "gorsel_efekt" / \
        f"screen3_{varlik_katalogu._ozet(yol)}_{hiz}_{W}x{H}_{hashlib.sha1(on_filtre.encode()).hexdigest()[:8]}.json"
    if onb.is_file():
        try:
            return json.loads(onb.read_text())
        except ValueError:
            pass
    sure = float(varlik_katalogu.overlay_bilgisi(yol)["sure_sn"] or 1.0)
    hiz = max(float(hiz), min(12.0, 8.0 / max(sure, 0.1)))   # kısa geçiş efektinde de tepe karesi örneklenir
    fg = (f"[1:v]fps={hiz},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{on_filtre}format=gbrp[ov];"
          f"[0:v]fps={hiz},format=gbrp[bz];[bz][ov]blend=all_mode=screen:all_opacity=1:shortest=1,format=gray[v]")
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:d={sure:.3f}:r=30",
                        "-i", str(yol), "-filter_complex", fg, "-map", "[v]", "-f", "rawvideo", "-"],
                       capture_output=True, timeout=300)
    if p.returncode != 0 or len(p.stdout) < W * H:
        raise ValueError("screen ölçümü yapılamadı: " + p.stderr.decode(errors="replace").strip()[-160:])
    kareler = np.frombuffer(p.stdout[: len(p.stdout) // (W * H) * W * H], np.uint8).reshape(-1, H * W).astype(np.float64)
    kareler.sort(axis=1)
    n_ = kareler.shape[1]
    sonuc = {"medyan": round(float(kareler[:, n_ // 2].max()), 3),
             "koyu_ortalama": round(float(kareler[:, : n_ // 2].mean(axis=1).max()), 3),
             "p70": round(float(kareler[:, int(n_ * 0.70)].max()), 3),
             "tepe": round(float(kareler[:, int(n_ * 0.999)].max()), 3),   # en parlak %0,1: efektin görünen gücü
             "kare": int(kareler.shape[0])}
    onb.parent.mkdir(parents=True, exist_ok=True)
    onb.write_text(json.dumps(sonuc))
    return sonuc


def _seviye(sn: float, ust: float = 1.0) -> str:
    if sn <= 0 and ust >= 1.0:
        return ""
    return f"colorlevels=rimin={sn:.4f}:gimin={sn:.4f}:bimin={sn:.4f}:rimax={ust:.4f}:gimax={ust:.4f}:bimax={ust:.4f},"


KONTRAST_HEDEF = 60.0    # düzeltilmiş overlay'in en parlak %0,1'i en az bu düzeyde görünsün (0–255)
KONTRAST_EN_COK = 4.0
GORUNMEZ_TEPE = 8.0       # düzeltme sonrası en parlak %0,1 bunun altındaysa overlay yalnız gri perdeydi


def screen_hazirla(yol: Path, k: dict | None, W: int = 1080, H: int = 1920) -> tuple[bool, dict]:
    """Faz-75b: önce ham ölçüm; gri tabanlıysa siyah nokta (en kötü karenin %70 parlaklığı + pay) sıfıra çekilir.
    Taban temizlenince efekt çok sönük kalırsa (soluk toz) parçacık kontrastı en çok 4× gerilir. Her adım AYNI FFmpeg
    screen ölçümüyle yeniden doğrulanır. Dönüş: (kullanılabilir mi, ölçüm + 'siyah_nokta' + 'ust_nokta')."""
    ok, o = screen_uygun(yol, k, W, H)
    sn, ham = 0.0, None
    if not ok:
        ham = o
        sn = round(min(0.6, (o["p70"] + 4.0) / 255.0), 4)
        ok, o = screen_uygun(yol, k, W, H, _seviye(sn))
        if not ok:
            return False, dict(o, siyah_nokta=sn, ust_nokta=1.0, ham=ham)
    if o["tepe"] < GORUNMEZ_TEPE:   # taban temizlenince geriye efekt kalmıyor: düz gri perde (işe yaramaz)
        return False, dict(o, siyah_nokta=sn, ust_nokta=1.0, gorunmez=True, **({"ham": ham} if ham else {}))
    ust = 1.0
    if 0 < o["tepe"] < KONTRAST_HEDEF:
        g = min(KONTRAST_EN_COK, KONTRAST_HEDEF / o["tepe"])
        ust = round(sn + (1.0 - sn) / g, 4)
        ok2, o2 = screen_uygun(yol, k, W, H, _seviye(sn, ust))
        if ok2:
            o = dict(o2, kontrast_kazanci=round(g, 2))
        else:
            ust = 1.0
    return True, dict(o, siyah_nokta=sn, ust_nokta=ust, **({"ham": ham} if ham else {}))


def screen_uygun(yol: Path, k: dict | None, W: int = 1080, H: int = 1920, on_filtre: str = "") -> tuple[bool, dict]:
    """Alfasız overlay screen blend'de siyahı temiz kaldırıyor mu (gri taban / perde yok)? Ölçüm, kullanılacağı
    kadrajın en-boy oranıyla (Shorts dikey / uzun yatay kırpım: scale + crop, sıkıştırma yok) yapılır."""
    k = k or {}
    o = screen_taban_olc(yol, float(k.get("ornek_kare_hizi", 2)), max(2, W // 2 // 2 * 2), max(2, H // 2 // 2 * 2),
                         on_filtre)
    ok = o["medyan"] <= float(k.get("en_cok_taban_medyan", 2.0)) and \
        o["koyu_ortalama"] <= float(k.get("en_cok_koyu_ortalama", 3.0))
    return ok, o


def _kareler(klip: Path, W: int, H: int, sure: float, n: int = 3) -> list[np.ndarray]:
    return [k for k in (_kare(klip, sure * (i + 1) / (n + 1), W, H) for i in range(n)) if k is not None]


def uygula_klip(klip: Path, hedef_klasor: Path, profil: str | None, lut: Path | None, guc: float,
                overlay: dict | None, overlay_yolu: Path | None, opaklik: float, grain_yedek: float,
                koruma: dict, lut_koruma: dict | None = None, overlay_koruma: dict | None = None) -> tuple[Path, dict]:
    """Tek çekim. Dönüş: (kullanılacak klip, rapor). Her hata/kalite ihlalinde özgün klip döner.
    Faz-75: lut_koruma verilirse LUT kodlamadan önce özgün karelerde sınanır (siyah ezilmesi / patlama / aşırı kontrast
    → güç azalır ya da LUT atlanır); overlay_koruma verilirse alfasız overlay screen siyah taban denetiminden geçmelidir."""
    from motor.studyo import ai_klip, varlik_katalogu
    r = ai_klip._probe(klip)
    W, H = int(r["W"]), int(r["H"])
    ov_neden = None
    ek: dict = {}
    if overlay_yolu is not None:   # bozuk overlay FFmpeg'e hiç verilmez (döngülü girişte asılı kalmasın)
        try:
            bilgi = varlik_katalogu.overlay_bilgisi(Path(overlay_yolu))
            overlay = dict(overlay or {}, alfa=bilgi["alfa"])
            if overlay_koruma is not None and not bilgi["alfa"] and overlay.get("kategori") != "grain":
                uygun, olcum = screen_hazirla(Path(overlay_yolu), overlay_koruma, W, H)
                ek["overlay_siyah_taban"] = olcum
                if not uygun:
                    raise ValueError("gri perde: taban temizlenince efekt kalmıyor" if olcum.get("gorunmez") else
                                     f"screen sonrası siyah taban temiz değil (medyan {olcum['medyan']}, "
                                     f"koyu ortalama {olcum['koyu_ortalama']})")
                if olcum.get("siyah_nokta") or olcum.get("ust_nokta", 1.0) < 1.0:
                    overlay = dict(overlay, siyah_nokta=olcum["siyah_nokta"], ust_nokta=olcum.get("ust_nokta", 1.0))
                hedef = float(overlay_koruma.get("gorunurluk_en_az", 0) or 0)
                if hedef and olcum["tepe"] > 0 and olcum["tepe"] * opaklik < hedef:   # gözle seçilir düzey
                    opaklik = min(float(overlay_koruma.get("en_cok_opaklik", 0.45)), hedef / olcum["tepe"])
                ek["overlay_opaklik"] = round(opaklik, 3)
                ek["overlay_gorunurluk"] = round(olcum["tepe"] * opaklik, 1)   # en parlak efekt pikselinin katkısı
        except Exception as e:   # noqa: BLE001
            ov_neden = f"overlay atlandı ({type(e).__name__}: {str(e)[:100]})"
            overlay, overlay_yolu = None, None
    from motor import ayar
    if lut is not None and profil and guc > 0 and lut_koruma is not None:
        try:
            boyut, tablo = lut_oku(Path(lut))
            kareler = _kareler(klip, W, H, float(r["sure"]))
            if kareler:
                guc, ek["lut_guvenligi"] = lut_guvenligi(kareler, boyut, tablo, guc, lut_koruma)
                if guc <= 0:
                    profil, lut = None, None
        except (OSError, ValueError):
            pass   # okunamayan LUT: aşağıdaki FFmpeg yedeği yolu
    if lut is not None and 0 < guc < 0.999:
        try:
            lut, guc = karma_lut(Path(lut), guc, Path(ayar.ONBELLEK) / "gorsel_efekt"), 1.0
        except (OSError, ValueError):
            lut = None   # okunamayan LUT → FFmpeg renk yedeği
    fg = filtre(profil, lut, guc, overlay if overlay_yolu else None, opaklik, W, H, grain_yedek)
    if not fg:
        return klip, {"durum": "efektsiz", **({"overlay_hatasi": ov_neden} if ov_neden else {}), **ek}
    anahtar = _ozet(SURUM, klip, fg, overlay_yolu, lut)
    onb = Path(ayar.ONBELLEK) / "gorsel_efekt" / f"{anahtar}.mp4"
    if onb.is_file():
        return onb, {"durum": "uygulandi", "onbellekten": True, **ek}
    onb.parent.mkdir(parents=True, exist_ok=True)
    gecici = onb.with_suffix(".yapim.mp4")
    girdi = ["-i", str(klip)]
    if overlay_yolu:
        girdi += (["-loop", "1", "-i", str(overlay_yolu)] if overlay_yolu.suffix.lower() == ".png"
                  else ["-i", str(overlay_yolu)] if (overlay or {}).get("gecis")   # ışık sızması: tek geçiş
                  else ["-stream_loop", "-1", "-i", str(overlay_yolu)])
    komut = ["ffmpeg", "-loglevel", "error", "-y", *girdi, "-filter_complex", fg, "-map", "[v]", "-an",
             "-t", f"{r['sure']:.3f}", "-r", str(r["fps"]), "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
             "-pix_fmt", r["pix"], "-video_track_timescale", str(r["tb"]), str(gecici)]
    try:
        p = subprocess.run(komut, capture_output=True, text=True, timeout=max(120.0, 30 * float(r["sure"])))
    except subprocess.TimeoutExpired:
        gecici.unlink(missing_ok=True)
        return klip, {"durum": "yedek_ozgun", "neden": "ffmpeg zaman aşımı", **ek}
    if p.returncode != 0:
        gecici.unlink(missing_ok=True)
        return klip, {"durum": "yedek_ozgun", "neden": (p.stderr or "ffmpeg hatası").strip()[-200:], **ek}
    r2 = ai_klip._probe(gecici)
    if (r2["W"], r2["H"]) != (W, H) or abs(r2["sure"] - r["sure"]) > 0.1:
        gecici.unlink(missing_ok=True)
        return klip, {"durum": "yedek_ozgun", "neden": f"çıktı uyumsuz {r2['W']}x{r2['H']} {r2['sure']:.2f} sn", **ek}
    k = kalite_olc(klip, gecici, W, H, r["sure"])
    if not k.get("olculemedi") and (k["ortalama_fark"] > koruma.get("en_cok_ortalama_fark", 22.0)
                                    or k["ayrinti_orani"] < koruma.get("en_az_ayrinti_orani", 0.8)):
        gecici.unlink(missing_ok=True)
        return klip, {"durum": "yedek_ozgun", "neden": "kalite koruması (efekt görüntüyü fazla değiştirdi)", "olcum": k, **ek}
    gecici.replace(onb)
    return onb, {"durum": "uygulandi", "olcum": k, **({"overlay_hatasi": ov_neden} if ov_neden else {}), **ek}


def kart_mi(cekim: dict, senaryo: dict) -> bool:
    """Faz-75: yazı / alıntı / bilgi kartı çekimi (2.5D olarak render edilse bile) — renk ve okunabilirlik korunur."""
    if cekim.get("tur") in ("kart", "alinti", "grafik", "bilgi_karti", "yazi") or cekim.get("kart"):
        return True
    cid = cekim.get("cumle") or (cekim.get("cumleler") or [None])[0]
    c = next((x for x in senaryo.get("cumleler") or [] if x.get("id") == cid), {})
    if c.get("alinti") or ((c.get("niyet") or {}).get("tur") in ("kart", "alinti", "grafik")):
        return True
    gid = str((cekim.get("gorsel25d") or {}).get("gorsel_id") or
              ((c.get("niyet") or {}).get("gorsel25d") or {}).get("gorsel_id") or "")
    if "-alinti-" in gid or "-kart-" in gid:
        return True
    if gid:
        try:
            from motor.varlik import tarihi_gorsel
            return tarihi_gorsel.bul(gid).get("gorsel_turu") in ("alinti_karti", "harita", "grafik", "bilgi_karti", "yazi")
        except Exception:   # noqa: BLE001 — kaydı olmayan görsel kart sayılmaz
            return False
    return False


def uygula(klasor: Path, plan: dict, senaryo: dict, klipler: list[str], ayar_: dict, secici) -> tuple[list[str], list[dict]]:
    """Kurgu: her çekime sahne türüne göre profil/overlay. Dönüş: (yeni klip listesi, rapor).
    Faz-75: ayar_['atmosfer'] (format bazlı, atmosfer.yaml) verilirse Faz-75 LUT profilleri + yoğunlukları, LUT güvenliği,
    overlay siyah taban denetimi ve (yalnız başka overlay yoksa) geçiş ışık sızması kullanılır. Harita, yazı, alıntı ve
    bilgi kartı çekimlerine hiçbir renk/overlay uygulanmaz."""
    from motor.studyo import varlik_katalogu as vk
    ov_ayar, lut_ayar = ayar_.get("overlay") or {}, ayar_.get("lut") or {}
    koruma = ayar_.get("kalite_korumasi") or {}
    atm = ayar_.get("atmosfer") or {}
    a_lut, a_ov = atm.get("lut") or {}, atm.get("overlay") or {}
    if atm:   # format bazlı yoğunluk/opaklık Faz-72 genel ayarının üstüne yazılır
        ov_ayar = dict(ov_ayar, **{k: a_ov[k] for k in ("yogunluk", "opaklik", "acik") if k in a_ov})
        if a_lut.get("acik") is False:
            lut_ayar = dict(lut_ayar, acik=False)
    lut_koruma = atm.get("lut_guvenligi") if atm else None
    ov_koruma = dict(atm.get("overlay_dogrulama") or {}, gorunurluk_en_az=a_ov.get("gorunurluk_en_az", 0),
                     en_cok_opaklik=a_ov.get("en_cok_opaklik", 0.22)) if atm else None
    ust_opak = float(a_ov.get("en_cok_opaklik", 0.22)) if atm else 0.22
    isik = (a_ov.get("isik_sizma") or {}) if atm else {}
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
        if tur not in ("harita", "diger") and kart_mi(c, senaryo):
            tur = "kart"
        satir = {"cekim": c["id"], "sahne": tur}
        if tur in ("harita", "diger", "kart"):
            rapor.append(dict(satir, durum="dokunulmadi"))
            continue
        carpan, temel = (float(ov_ayar.get("final_carpani", 0.5)), final_turu(senaryo, c)) if tur == "final" else (1.0, tur)
        lut_k, profil, guc = None, None, 0.0
        if lut_ayar.get("acik", True):
            p75 = (a_lut.get("sahne_profili") or {}).get(temel) if atm else None
            lut_k = secici.lut(p75) if p75 else None
            if lut_k:   # Faz-75 profili kütüphanede: format yoğunluğu
                profil = p75
                guc = float((a_lut.get("yogunluk") or {}).get(profil, 0.35)) * \
                    (float(a_lut.get("final_carpani", 0.6)) if tur == "final" else 1.0)
            else:       # Faz-72 profili (dosya yoksa FFmpeg renk yedeği)
                profil = SAHNE_PROFILI.get(temel)
                lcarp = float(lut_ayar.get("final_carpani", 0.5)) if tur == "final" else 1.0
                guc = float((lut_ayar.get("guc") or {}).get(profil, 0.5)) * lcarp if profil else 0.0
                lut_k = secici.lut(profil) if profil else None
        lut = vk.tam_yol(lut_k) if lut_k else None
        overlay, ov_yol, opak, grain = None, None, 0.0, 0.0
        yog = float(ov_ayar.get("yogunluk", 1.0)) if ov_ayar.get("acik", True) else 0.0
        kats = SAHNE_OVERLAY.get(temel)
        if kats and yog > 0 and tur != "final":   # finalde overlay yok (yalnız hafif renk) — sadeleşme
            opak = min(ust_opak, float((ov_ayar.get("opaklik") or {}).get(temel, 0.15)) * yog * carpan)
            overlay = secici.overlay(kats, f"{c['id']}:{temel}") if opak > 0 else None
            if overlay and overlay["yol"] == onceki_overlay:   # arka arkaya aynı overlay yok
                overlay = secici.overlay(kats, f"{c['id']}:{temel}:2")
                overlay = None if overlay and overlay["yol"] == onceki_overlay else overlay
            ov_yol = vk.tam_yol(overlay) if overlay else None
            if ov_yol is None and temel == "komutan":
                grain = round(2.5 * yog, 1)                      # grain dosyası yoksa FFmpeg ile çok hafif gren
        if ov_yol is None and isik.get("acik") and yog > 0 and temel in (isik.get("sahneler") or []) and tur != "final" \
                and i > 0:   # Faz-75: geçiş ışık sızması — sahne başına tek baskın overlay (başka overlay yoksa)
            o2 = secici.overlay(("isik",), f"{c['id']}:isik")
            if o2:
                overlay, ov_yol = dict(o2, gecis=True), vk.tam_yol(o2)
                opak, grain = min(0.4, float(isik.get("opaklik", 0.3)) * yog), 0.0
        try:
            k, r = uygula_klip(Path(klipler[i]), Path(klasor), profil, lut, guc, overlay, ov_yol, opak, grain, koruma,
                               lut_koruma, ov_koruma)
        except Exception as e:   # noqa: BLE001 — efekt motoru hiçbir koşulda kurguyu düşürmez
            k, r = Path(klipler[i]), {"durum": "yedek_ozgun", "neden": f"{type(e).__name__}: {str(e)[:160]}"}
        if r.get("overlay_hatasi"):
            overlay = None
        if r.get("durum") == "uygulandi":
            yeni[i] = str(k)
            onceki_overlay = overlay["yol"] if overlay else None
        else:
            onceki_overlay = None
        gercek_guc = (r.get("lut_guvenligi") or {}).get("guc", guc)
        rapor.append(dict(satir, **r, profil=profil if gercek_guc > 0 else None,
                          lut=((lut_k or {}).get("ad") or ("ffmpeg_yedek" if profil else None)) if gercek_guc > 0 else None,
                          guc=round(gercek_guc, 3), overlay=(overlay or {}).get("ad"),
                          opaklik=round(r.get("overlay_opaklik", opak), 3) if overlay else 0.0, grain_yedek=grain,
                          **({"overlay_turu": "gecis"} if (overlay or {}).get("gecis") else {})))
    return yeni, rapor
