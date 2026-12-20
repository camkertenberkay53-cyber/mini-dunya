"""Faz-138: Görsel hafıza 2.0 + görsel özgünlük raporu (ücretsiz, yerel).

Her video için çok katmanlı bir GÖRSEL KİMLİK çıkarılır ve son videolarla karşılaştırılır:
  sahne     — sahne jetonları dizisi (tür + baskın öğe; uretim.gorsel_imza)
  animasyon — kullanılan animasyon öğeleri kümesi (savaş, ordular, nokta, arşiv…)
  kamera    — sahne başına kamera dili (yaklaş / uzaklaş / kay / sabit)
  varlik    — kullanılan görsel varlıklar (arşiv eseri aramaları, simgeler, fotoğraflar)
  zemin     — zemin ailesi ve görünüm (tema / stil / sahne türü ailesi)
  kare      — bitmiş görüntüden RENKTEN BAĞIMSIZ kare izleri: kenar özeti (dHash), kenar yön dağılımı ve 4x4
              yerleşim yoğunluğu. Aynı sahnenin başka renkte ya da başka yakınlıkta tekrarı burada yakalanır.

Özgünlük puanı = 100 × (1 − en benzer önceki videoya ağırlıklı benzerlik). Rapor markdown olarak yazılır.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

AGIRLIK = {"kare": 0.35, "sahne": 0.20, "animasyon": 0.15, "kamera": 0.10, "varlik": 0.10, "zemin": 0.10}
KARSILASTIR_SON = 10
KARE_ESIK = 0.88          # iki kare bu benzerliğin üstündeyse "aynı görüntü" (video içi ardışık kareler ~0,92; farklı videolar ~0,76-0,79)
UYARI_PUANI = 50          # bunun altı raporda "tekrar" uyarısı (Faz-138 ölçüm modu: yayını durdurmaz)
EN_COK_KARE = 48


# ----------------------------------------------------------------------------------------- spec katmanları
def _kamera_sinifi(s: dict) -> str:
    k = s.get("kamera") or {}
    bas = k.get("bas") or k
    son = s.get("kamera_son") or k.get("son") or {}
    try:
        g0, g1 = float(bas.get("genislik_km")), float(son.get("genislik_km") or bas.get("genislik_km"))
        m0, m1 = bas.get("merkez"), son.get("merkez") or bas.get("merkez")
    except (TypeError, ValueError, AttributeError):
        return "yok"
    if g1 < g0 * 0.8:
        return "yaklas"
    if g1 > g0 * 1.25:
        return "uzaklas"
    try:
        if abs(float(m1[0]) - float(m0[0])) + abs(float(m1[1]) - float(m0[1])) > 2.0:
            return "kay"
    except (TypeError, ValueError, IndexError):
        pass
    return "sabit"


def _ikonlar(x, out: set):
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "ikon" and isinstance(v, str):
                out.add("ikon:" + v)
            elif not k.startswith("_"):
                _ikonlar(v, out)
    elif isinstance(x, list):
        for v in x:
            _ikonlar(v, out)


def kimlik(sen: dict, rapor: dict | None = None) -> dict:
    from motor.anlatim import uretim as u
    sahneler = sen.get("sahneler") or []
    anim, varlik = set(), set()
    for s in sahneler:
        anim.add(str(s.get("tur")))
        anim |= {k for k in u.OGE_SIRASI if s.get(k)}
        if s.get("tur") == "arsiv" and s.get("ara"):
            varlik.add("eser:" + str(s["ara"]).lower()[:60])
        for f in s.get("foto") or []:
            if f.get("ara"):
                varlik.add("foto:" + str(f["ara"]).lower()[:60])
        _ikonlar(s, varlik)
    rapor = rapor or {}
    gorunum = rapor.get("tema") or rapor.get("gorunum") or ""
    aileler = sorted({str(s.get("tur")) for s in sahneler})
    return {"sahne": u.gorsel_imza(sen), "animasyon": sorted(anim), "kamera": [_kamera_sinifi(s) for s in sahneler],
            "varlik": sorted(varlik)[:60], "zemin": [f"gorunum:{gorunum}"] + [f"aile:{a}" for a in aileler]
            + (__import__("motor.anlatim.gorsel_kimlik", fromlist=["jetonlar"]).jetonlar(rapor["gorsel_birlesim"])
               if rapor.get("gorsel_birlesim") else [])}


# ----------------------------------------------------------------------------------------- kare izleri
def _ozet_kare(g: np.ndarray) -> str:
    """Gri kare (h, w, float) → 'dhash16|yon24|izgara32' (renkten bağımsız)."""
    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)
    h, w = mag.shape
    # kenar dHash (9x8)
    ys = np.linspace(0, h, 9, dtype=int)
    xs = np.linspace(0, w, 10, dtype=int)
    k = np.array([[mag[ys[i]:ys[i + 1], xs[j]:xs[j + 1]].mean() for j in range(9)] for i in range(8)])
    bit = (k[:, 1:] > k[:, :-1]).ravel()
    dh = int("".join("1" if b else "0" for b in bit), 2)
    # kenar yön dağılımı (12 kutu, büyüklük ağırlıklı)
    ang = (np.arctan2(gy, gx) % np.pi) / np.pi * 12
    hist = np.bincount(np.minimum(ang.astype(int), 11).ravel(), weights=mag.ravel(), minlength=12)
    hist = hist / max(1e-9, hist.sum())
    # 4x4 yerleşim yoğunluğu
    ys4, xs4 = np.linspace(0, h, 5, dtype=int), np.linspace(0, w, 5, dtype=int)
    grid = np.array([mag[ys4[i]:ys4[i + 1], xs4[j]:xs4[j + 1]].mean() for i in range(4) for j in range(4)])
    grid = grid / max(1e-9, grid.sum())
    q = lambda a: "".join(f"{min(255, int(v * 255 * 4)):02x}" for v in a)   # 4x ölçek: dağılım değerleri küçük
    return f"{dh:016x}|{q(hist)}|{q(grid)}"


def _coz(iz: str):
    dh, hist, grid = iz.split("|")
    hx = lambda s: np.array([int(s[i:i + 2], 16) for i in range(0, len(s), 2)], float)
    return int(dh, 16), hx(hist), hx(grid)


def kare_benzerligi(a: str, b: str) -> float:
    da, ha, ga = _coz(a)
    db, hb, gb = _coz(b)
    ham = bin(da ^ db).count("1")
    cos = float(ha @ hb / max(1e-9, np.linalg.norm(ha) * np.linalg.norm(hb)))
    l1 = float(np.abs(ga / max(1e-9, ga.sum()) - gb / max(1e-9, gb.sum())).sum()) / 2
    return round(0.4 * (1 - ham / 64) + 0.3 * cos + 0.3 * (1 - l1), 4)


def kare_izleri_video(video: Path, bicim: str) -> list[str]:
    aralik = 1.5 if bicim == "shorts" else 12.0
    w, h = (36, 64) if bicim == "shorts" else (64, 36)
    cmd = ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps=1/{aralik},scale={w}:{h}:flags=area,format=gray",
           "-f", "rawvideo", "-"]
    ham = subprocess.run(cmd, capture_output=True, check=True).stdout
    kareler = np.frombuffer(ham, np.uint8).reshape(-1, h, w).astype(float) / 255
    secim = np.linspace(0, len(kareler) - 1, min(EN_COK_KARE, len(kareler))).astype(int) if len(kareler) else []
    return [_ozet_kare(kareler[i]) for i in secim]


def kare_izleri_gorsel(kareler: list[np.ndarray]) -> list[str]:
    """Hazır gri karelerden (ör. kontrol mozaiği karoları) iz çıkarır — geçmiş videolar için."""
    return [_ozet_kare(k.astype(float) / 255 if k.max() > 1 else k) for k in kareler][:EN_COK_KARE]


# ----------------------------------------------------------------------------------------- karşılaştırma
def _jaccard(a, b) -> float:
    a, b = set(a or []), set(b or [])
    return len(a & b) / max(1, len(a | b)) if (a or b) else 0.0


def _dizi(a, b) -> float:
    from motor.anlatim import uretim as u
    return u.imza_benzerligi(list(a or []), list(b or [])) if (a and b) else 0.0


def kare_ortusmesi(yeni: list[str], eski: list[str]) -> float:
    """Yeni videonun karelerinden kaçının eski videoda neredeyse aynısı var (0..1)."""
    if not yeni or not eski:
        return 0.0
    eslesen = sum(1 for a in yeni if max(kare_benzerligi(a, b) for b in eski) >= KARE_ESIK)
    return eslesen / len(yeni)


def karsilastir(yeni: dict, eski: dict) -> dict:
    """yeni/eski: {'kimlik': {...}, 'kare': [...]} → katman benzerlikleri + ağırlıklı toplam (0..1)."""
    k1, k2 = yeni.get("kimlik") or {}, eski.get("kimlik") or {}
    b = {"sahne": _dizi(k1.get("sahne"), k2.get("sahne")),
         "animasyon": _jaccard(k1.get("animasyon"), k2.get("animasyon")),
         "kamera": _dizi(k1.get("kamera"), k2.get("kamera")),
         "varlik": _jaccard(k1.get("varlik"), k2.get("varlik")),
         "zemin": _jaccard(k1.get("zemin"), k2.get("zemin")),
         "kare": kare_ortusmesi(yeni.get("kare") or [], eski.get("kare") or [])}
    var = {k: v for k, v in b.items() if not (k == "kare" and not (yeni.get("kare") and eski.get("kare")))}
    top = sum(AGIRLIK[k] for k in var)
    b["toplam"] = round(sum(AGIRLIK[k] * v for k, v in var.items()) / max(1e-9, top), 3)
    return {k: round(v, 3) for k, v in b.items()}


def ozgunluk(yeni: dict, gecmis: list[tuple[str, dict]]) -> dict:
    """gecmis: [(görev kimliği, {'kimlik', 'kare'}), ...] en yeniler sonda. Dönüş: puan + en benzerler."""
    son = gecmis[-KARSILASTIR_SON:]
    sonuc = sorted(((k, karsilastir(yeni, v)) for k, v in son), key=lambda kv: -kv[1]["toplam"])
    en = sonuc[0][1]["toplam"] if sonuc else 0.0
    return {"puan": round(100 * (1 - en)), "karsilastirilan": len(son),
            "en_benzer": [{"video": k, **b} for k, b in sonuc[:3]]}


KATMAN_AD = {"kare": "görüntü (renkten bağımsız)", "sahne": "sahne dizilimi", "animasyon": "animasyon öğeleri",
             "kamera": "kamera dili", "varlik": "görsel varlıklar", "zemin": "zemin / görünüm"}


def rapor_md(kimlik_: str, oz: dict, yeni: dict) -> str:
    k = yeni.get("kimlik") or {}
    satir = [f"# Görsel özgünlük raporu — {kimlik_}", "",
             f"**Özgünlük puanı: {oz['puan']}/100** (son {oz['karsilastirilan']} videoyla karşılaştırıldı)", ""]
    if oz["puan"] < UYARI_PUANI:
        satir += ["⚠️ Önceki bir videoya fazla benziyor — aşağıdaki katmanlara bak.", ""]
    satir += ["| Benzer video | Toplam | " + " | ".join(KATMAN_AD[x] for x in AGIRLIK) + " |",
              "|---|---|" + "---|" * len(AGIRLIK)]
    for e in oz["en_benzer"]:
        satir.append(f"| {e['video']} | %{e['toplam'] * 100:.0f} | "
                     + " | ".join(f"%{e[x] * 100:.0f}" for x in AGIRLIK) + " |")
    satir += ["", "**Bu videonun görsel kimliği**", "",
              f"- Sahne dizilimi: {' → '.join(k.get('sahne') or [])}",
              f"- Kamera dili: {', '.join(k.get('kamera') or [])}",
              f"- Animasyon öğeleri: {', '.join(k.get('animasyon') or [])}",
              f"- Zemin: {', '.join(k.get('zemin') or [])}",
              f"- Varlıklar: {len(k.get('varlik') or [])} (eser/fotoğraf/simge)"]
    return "\n".join(satir) + "\n"


def gecmis_oku(durum_yolu: Path | None = None) -> list[tuple[str, dict]]:
    import json
    import os
    yol = Path(durum_yolu or os.environ.get("YAYIN_DURUM") or "yayin/durum.json")
    try:
        d = json.loads(yol.read_text()) if yol.exists() else {}
    except (OSError, ValueError):
        return []
    out = []
    for k, v in sorted(d.items(), key=lambda kv: str(kv[1].get("guncelleme") if isinstance(kv[1], dict) else "")):
        if isinstance(v, dict) and (v.get("gorsel_kimlik") or v.get("kare_izi")):
            out.append((k, {"kimlik": v.get("gorsel_kimlik") or {"sahne": v.get("gorsel_imza")},
                            "kare": v.get("kare_izi") or []}))
    return out
