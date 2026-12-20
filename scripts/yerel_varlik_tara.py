#!/usr/bin/env python3
"""Faz-76E — yerel model tarayıcı: daha önce indirilmiş gerçekçi .glb/.gltf/.fbx dosyalarını bulur ve
assets/3d_library altındaki kategorilere (karakterler, hayvanlar, mimari, deniz_gemi, silah_kusatma, doga) kopyalar.

  python3 scripts/yerel_varlik_tara.py                       # ~/Downloads, ~/İndirilenler, assets/ (varsayılan)
  python3 scripts/yerel_varlik_tara.py ~/Desktop/modeller    # ek klasör
  python3 scripts/yerel_varlik_tara.py --kuru                # yalnız ne yapılacağını göster

- Kütüphanede aynı içerik (sha256) zaten varsa atlanır (tekrar kopyalama yok).
- Kategori dosya adından tahmin edilir; tahmin edilemeyen dosya kopyalanmaz, "SINIFLANAMADI" olarak listelenir
  (elle: python3 -m motor.sahne3d.varlik_ekle <dosya> <kategori>).
- Kütüphanenin kendi klasörü taranırken zaten kayıtlı dosyalar atlanır.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

KOK_PROJE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK_PROJE))

from motor.sahne3d import varlik_deposu as vd  # noqa: E402
from motor.sahne3d import varlik_ekle  # noqa: E402

UZANTILAR = (".glb", ".gltf", ".fbx")
# dosya adı anahtar sözcüğü → kategori (ilk eşleşen kazanır; sıra önemli: "horse_rider" → hayvanlar değil karakter)
KATEGORI_DESEN = [
    ("deniz_gemi", r"ship|gemi|galley|kadirga|galleon|caravel|karavel|boat|kayik|frigate|firkateyn|carrack|"
                   r"kalyon|baştarda|bastarda|vessel|warship"),
    ("silah_kusatma", r"sword|kilic|cannon|(?<![a-z])top(?![a-z])|shield|kalkan|spear|mizrak|lance|pike|"
                      r"banner|flag|sancak|bayrak|helmet|migfer|catapult|mancinik|trebuchet|ballista|axe|balta|"
                      r"bow(?![a-z])|yay(?![a-z])|arrow|ok(?![a-z])|weapon|silah|mace|topuz"),
    ("karakterler", r"human|man(?![a-z])|woman|soldier|asker|knight|sovalye|warrior|savasci|janissary|yeniceri|"
                    r"sipahi|commander|komutan|sultan|king|kral|sailor|denizci|infantry|piyade|character|karakter|"
                    r"person|rider|binici|archer|okcu|guard|muhafiz"),
    ("hayvanlar", r"horse|(?<![a-z])at(?![a-z])|camel|deve|ox(?![a-z])|okuz|dog|kopek|wolf|kurt|animal|hayvan|"
                  r"eagle|kartal|mule|katir|donkey|esek"),
    ("mimari", r"castle|kale|wall|sur(?![a-z])|tower|kule|gate|kapi|palace|saray|sponza|fort|hisar|mosque|cami|"
               r"house|ev(?![a-z])|building|bina|tent|cadir|otag|bridge|kopru|ruin|harabe|column|sutun|arch|kemer"),
    ("doga", r"tree|agac|oak|pine|fir|palm|grass|cimen|bush|cali|shrub|rock|kaya|stone|tas(?![a-z])|cliff|"
             r"fern|plant|bitki|flower|cicek|log|kutuk|mountain|dag"),
]


def _norm(ad: str) -> str:
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return ad.translate(tablo).lower()


def kategori_tahmin(yol: Path) -> str | None:
    a = _norm(" ".join([yol.parent.name, yol.stem]))
    for kat, desen in KATEGORI_DESEN:
        if re.search(desen, a):
            return kat
    return None


def sha(yol: Path) -> str:
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for p in iter(lambda: f.read(1 << 20), b""):
            h.update(p)
    return h.hexdigest()


def kutuphane_sha(kok: Path) -> set[str]:
    s = set()
    for y in kok.rglob("*"):
        if y.is_file() and y.suffix.lower() in UZANTILAR:
            try:
                s.add(sha(y))
            except OSError:
                pass
    return s


def varsayilan_klasorler() -> list[Path]:
    ev = Path.home()
    return [ev / "Downloads", ev / "İndirilenler", ev / "Indirilenler", KOK_PROJE / "assets"]


def tara(klasorler: list[Path], kok: Path, kuru: bool = False) -> dict:
    kok = Path(kok)
    vd.eski_yapidan_tasi(kok)
    var = kutuphane_sha(kok) if kok.exists() else set()
    sonuc = {"kopyalanan": [], "zaten_var": [], "siniflanamadi": [], "red": [], "taranan_klasor": []}
    for k in klasorler:
        k = Path(k).expanduser()
        if not k.is_dir():
            continue
        sonuc["taranan_klasor"].append(str(k))
        for y in sorted(k.rglob("*")):
            if not (y.is_file() and y.suffix.lower() in UZANTILAR):
                continue
            try:
                y.resolve().relative_to(kok.resolve())
                continue   # kütüphanenin kendi dosyası
            except ValueError:
                pass
            h = sha(y)
            if h in var:
                sonuc["zaten_var"].append(str(y))
                continue
            kat = kategori_tahmin(y)
            if kat is None:
                sonuc["siniflanamadi"].append(str(y))
                continue
            if kuru:
                sonuc["kopyalanan"].append({"dosya": str(y), "kategori": kat, "kuru": True})
                continue
            r = varlik_ekle.ekle(y, kat, kok=kok,   # .gltf: varlik_ekle yan dosyalarını (bin/doku) birlikte taşır kaynak_url=f"yerel:{y}",
                                 kaynak_turu="bilinmiyor", notu="yerel_varlik_tara (Faz-76E)")
            if r.get("durum") in ("EKLENDI", "TAMAM"):
                var.add(h)
                sonuc["kopyalanan"].append({"dosya": str(y), "kategori": kat, "id": r.get("id")})
            else:
                sonuc["red"].append({"dosya": str(y), "kategori": kat, "hatalar": r.get("hatalar")})
    return sonuc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("klasorler", nargs="*", type=Path)
    ap.add_argument("--kok", type=Path, default=vd.KOK)
    ap.add_argument("--kuru", action="store_true", help="kopyalamadan yalnız listele")
    a = ap.parse_args(argv)
    klasorler = a.klasorler or varsayilan_klasorler()
    s = tara(klasorler, a.kok, a.kuru)
    print(json.dumps(s, ensure_ascii=False, indent=1))
    print(f"\nÖZET: {len(s['kopyalanan'])} kopyalandı, {len(s['zaten_var'])} zaten vardı, "
          f"{len(s['siniflanamadi'])} sınıflanamadı, {len(s['red'])} reddedildi "
          f"(taranan: {', '.join(s['taranan_klasor']) or 'yok'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
