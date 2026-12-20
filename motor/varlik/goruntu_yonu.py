"""Faz-75b — görüntü yönü güvenliği: EXIF yön normalizasyonu + video döndürme etiketi + en-boy kapısı.

Kural:
  * Her görsel girişte EXIF 'Orientation' etiketine göre AÇIKÇA dik konuma getirilir (PIL ImageOps.exif_transpose);
    piksel verisi etiketle aynı yöne çekilir, etiket atılır. Böylece kameranın yan kaydettiği bir fotoğraf ekranda yan
    görünmez. Bu bir DÜZELTMEDİR, kadraja sığdırmak için döndürme değildir.
  * Kadraj uyumu için 90° döndürme ASLA yapılmaz: 9:16 Shorts'a yatay gelen görsel merkezden kırpılıp ölçeklenir
    (ai_gorsel.tam_ekran / yonelim_duzelt).
  * Videoda 'rotate' etiketi / Display Matrix varsa görüntülenen boyut buna göre hesaplanır; Hard QA'da görüntülenen boyut
    plan çözünürlüğüyle aynı ve döndürme etiketi 0 olmalıdır, aksi hâlde render FAIL."""
from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path

EXIF_YON = 0x0112


def exif_yonu(img) -> int:
    try:
        return int(img.getexif().get(EXIF_YON, 1) or 1)
    except Exception:   # noqa: BLE001
        return 1


def bayt_normalize(veri: bytes) -> tuple[bytes, dict]:
    """Görsel baytları → (dik konumda baytlar, bilgi). EXIF yönü 1 / yoksa baytlar aynen döner."""
    from PIL import Image, ImageOps
    try:
        im = Image.open(io.BytesIO(veri))
        yon = exif_yonu(im)
    except Exception:   # noqa: BLE001 — çözülemeyen veri: karar okuyucuya kalır (kalite kapısı reddeder)
        return veri, {"exif_yonu": None, "duzeltildi": False}
    if yon == 1:
        return veri, {"exif_yonu": 1, "duzeltildi": False}
    dik = ImageOps.exif_transpose(im)
    b = io.BytesIO()
    (dik.convert("RGBA") if dik.mode in ("P", "LA") else dik).save(b, "PNG")
    return b.getvalue(), {"exif_yonu": yon, "duzeltildi": True, "ozgun_boyut": list(im.size), "dik_boyut": list(dik.size)}


def dosya_normalize(yol: Path, hedef_klasor: Path) -> tuple[Path, dict]:
    """Dosya EXIF ile yan/ters kayıtlıysa dik bir PNG kopyası (hedef_klasor içinde) yazılır; özgün dosyaya dokunulmaz."""
    yol = Path(yol)
    veri = yol.read_bytes()
    yeni, bilgi = bayt_normalize(veri)
    if not bilgi.get("duzeltildi"):
        return yol, bilgi
    Path(hedef_klasor).mkdir(parents=True, exist_ok=True)
    p = Path(hedef_klasor) / f"{yol.stem}_dik.png"
    p.write_bytes(yeni)
    return p, bilgi


def akis_rotasyonu(akis: dict) -> int:
    """ffprobe akış sözlüğünden döndürme açısı (tags.rotate ya da side_data rotation), 0–359."""
    rot = 0
    if (akis.get("tags") or {}).get("rotate"):
        rot = int(float(akis["tags"]["rotate"]))
    for sd in akis.get("side_data_list") or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    return rot % 360


def video_yonu(yol: Path) -> dict:
    """{'W','H' (kodlanmış), 'rotasyon' (derece), 'gorunen' [w, h]} — ffprobe tags.rotate ya da Display Matrix."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:stream_tags=rotate:stream_side_data=rotation", "-of", "json", str(yol)],
                       capture_output=True, text=True, timeout=60)
    s = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
    W, H = int(s.get("width") or 0), int(s.get("height") or 0)
    rot = akis_rotasyonu(s)
    gorunen = [H, W] if rot in (90, 270) else [W, H]
    return {"W": W, "H": H, "rotasyon": rot, "gorunen": gorunen}


def yon_denetle(yol: Path, cozunurluk: list[int] | tuple[int, int]) -> list[str]:
    """Hard QA: görüntülenen boyut plan çözünürlüğüyle aynı ve döndürme etiketi yok mu? Boş liste = geçti."""
    v = video_yonu(yol)
    h = []
    if v["rotasyon"]:
        h.append(f"{Path(yol).name}: video döndürme etiketi {v['rotasyon']}° (yan/ters gösterim riski)")
    if list(v["gorunen"]) != list(cozunurluk):
        h.append(f"{Path(yol).name}: görüntü {v['gorunen'][0]}x{v['gorunen'][1]}, plan {cozunurluk[0]}x{cozunurluk[1]} "
                 f"(yön/en-boy bozuk)")
    return h
