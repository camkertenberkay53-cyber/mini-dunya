"""Faz-141: kâşif masası dekor kütüphanesi — istemler ve 'ortası boş' denetimi."""
import io

import numpy as np
from PIL import Image, ImageDraw

from motor.studyo import masa_dekor as md


def _jpg(ortada_nesne: bool) -> bytes:
    r = np.random.default_rng(1)
    a = (np.full((640, 360, 3), 90) + r.integers(-6, 6, (640, 360, 3))).astype(np.uint8)
    im = Image.fromarray(a)
    d = ImageDraw.Draw(im)
    for i in range(12):   # kenarlarda nesneler
        x, y = (10 + i * 29) % 330, (20 if i % 2 else 590)
        d.ellipse([x, y, x + 25, y + 25], fill=(220, 190, 90), outline=(20, 10, 0), width=3)
    if ortada_nesne:
        for i in range(30):
            d.rectangle([60 + i * 8, 200 + (i % 7) * 30, 70 + i * 8, 215 + (i % 7) * 30], fill=(250, 250, 250))
    b = io.BytesIO()
    im.save(b, "JPEG")
    return b.getvalue()


def test_istemler_benzersiz_ve_kurallar():
    ist = md.istemler(12)
    assert len({i["istem"] for i in ist}) == 12
    assert all("EMPTY" in i["istem"] and "no text" in i["istem"].lower() for i in ist)


def test_ortasi_bos_denetimi():
    assert md.merkez_bos_mu(_jpg(False))[0]
    assert not md.merkez_bos_mu(_jpg(True))[0]


def test_uret_sahte_uretici(tmp_path):
    class U:
        def uret(self, istem, oran):
            return {"veri": _jpg(False), "model": "sahte"}
    k = md.uret(2, "9:16", tmp_path, uretici=U())
    assert len(k) == 2 and all((tmp_path / x["dosya"]).exists() for x in k)
    assert all(x["dosya"].startswith("masa_9x16_") for x in k)
