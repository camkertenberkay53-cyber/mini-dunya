"""Faz-141: Tarih Sahnesi 'kâşif masası' DEKOR KÜTÜPHANESİ — bir defalık yapay zekâ ile (Gemini görsel) üretilir,
'masa-dekor' dalına konur; üretim koşuları dekorları oradan alır (video başına ek maliyet yok).

Dekor: yukarıdan bakış, antika ahşap masa; nesneler YALNIZ kenarlarda, ortası boş (harita / eser kâğıdı kodla
ortaya yerleştirilir). Varyasyonlar: ahşap türü × ışık × nesne takımı × yönelim (9:16 / 16:9).

    python3 -m motor.studyo.masa_dekor uret --adet 3 --oran 9:16 --cikti d/
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path

AHSAP = ("dark walnut wood with deep grain", "weathered oak planks", "polished mahogany", "rough dark pine boards",
         "aged olive wood")
ISIK = ("warm candlelight from the upper left, deep shadows", "soft cool daylight from a window on the right",
        "warm brass desk lamp light from the top, cozy glow", "golden late-afternoon sunbeam crossing diagonally")
TAKIM = ("a brass magnifying glass, an old leather-bound book, a lit candle in a brass holder, a quill pen and inkwell",
         "a vintage brass compass, a sextant, a rolled parchment scroll, an hourglass",
         "a red wax seal stamp and sealing wax sticks, an old dagger with an ornate hilt, a few gold coins, a candle",
         "an astrolabe, stacked antique books, a feather quill, a small brass oil lamp",
         "chess pieces, an old pocket watch, a magnifying glass, a dried rose, a leather pouch")

SABLON = ("Top-down flat lay photograph of an antique desk made of {ahsap}. {isik}. Props arranged ONLY along the "
          "outer edges and corners of the frame: {takim}. The CENTER of the desk (about two thirds of the frame) is "
          "completely EMPTY bare wood surface — no paper, no map, no objects, no text in the center. Photorealistic, "
          "high detail, cinematic, subtle film grain. No people, no hands, no letters, no writing, no watermark.")


def istemler(adet: int, tohum: int = 7) -> list[dict]:
    import random
    r = random.Random(tohum)
    out, gorulen = [], set()
    while len(out) < adet:
        a, i, t = r.randrange(len(AHSAP)), r.randrange(len(ISIK)), r.randrange(len(TAKIM))
        if (a, i, t) in gorulen:
            continue
        gorulen.add((a, i, t))
        out.append({"istem": SABLON.format(ahsap=AHSAP[a], isik=ISIK[i], takim=TAKIM[t]), "ahsap": a, "isik": i,
                    "takim": t})
    return out


def merkez_bos_mu(veri: bytes) -> tuple[bool, float]:
    """Ortası gerçekten boş mu? Orta bölgenin kenar yoğunluğu dış bölgeye göre düşük olmalı."""
    import numpy as np
    from PIL import Image, ImageFilter
    im = Image.open(io.BytesIO(veri)).convert("L")
    im = im.resize((180, int(180 * im.height / im.width)))
    e = np.asarray(im.filter(ImageFilter.FIND_EDGES), np.float32)
    h, w = e.shape
    orta = e[int(h * 0.25):int(h * 0.75), int(w * 0.22):int(w * 0.78)].mean()
    dis = (e.sum() - e[int(h * 0.25):int(h * 0.75), int(w * 0.22):int(w * 0.78)].sum()) / max(1, e.size - (
        int(h * 0.75) - int(h * 0.25)) * (int(w * 0.78) - int(w * 0.22)))
    oran = float(orta / max(1e-6, dis))
    return oran < 0.85, round(oran, 3)


def uret(adet: int, oran: str, cikti: Path, uretici=None, tohum: int = 7) -> list[dict]:
    from motor.varlik import ai_gorsel
    cikti.mkdir(parents=True, exist_ok=True)
    uretici = uretici or ai_gorsel.Uretici(os.environ["GEMINI_API_KEY"], eszamanli=2)
    katalog = []
    for i, d in enumerate(istemler(adet, tohum)):
        for deneme in range(2):   # ortası dolu çıkarsa bir kez daha
            try:
                r = uretici.uret(d["istem"], oran)
            except Exception as e:   # noqa: BLE001
                print(f"[dekor] {i}: üretilemedi: {e}", flush=True)
                break
            bos, o = merkez_bos_mu(r["veri"])
            print(f"[dekor] {i} deneme {deneme}: model={r['model']} orta/dış={o} {'BOŞ' if bos else 'DOLU'}", flush=True)
            if bos:
                ad = f"masa_{oran.replace(':', 'x')}_{hashlib.sha1(r['veri']).hexdigest()[:10]}.jpg"
                (cikti / ad).write_bytes(r["veri"])
                katalog.append({"dosya": ad, "oran": oran, "orta_dis": o, "model": r["model"], **d})
                break
    (cikti / f"katalog_{oran.replace(':', 'x')}.json").write_text(json.dumps(katalog, ensure_ascii=False, indent=1))
    return katalog


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=("uret", "istemler"))
    ap.add_argument("--adet", type=int, default=3)
    ap.add_argument("--oran", default="9:16")
    ap.add_argument("--cikti", default="dekor")
    ap.add_argument("--tohum", type=int, default=7)
    a = ap.parse_args(argv)
    if a.komut == "istemler":
        print(json.dumps(istemler(a.adet, a.tohum), ensure_ascii=False, indent=1))
        return 0
    k = uret(a.adet, a.oran, Path(a.cikti), tohum=a.tohum)
    print(f"[dekor] {len(k)}/{a.adet} dekor hazır")
    return 0 if k else 1


if __name__ == "__main__":
    raise SystemExit(main())
