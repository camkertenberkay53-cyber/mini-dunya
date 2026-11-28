"""Faz-68 — otomatik YouTube kapak resmi (thumbnail.png, 1280×720, ≤ 2 MB).

Görsel: (1) AI üretici verilmişse stil kilitli, 16:9, yüksek kontrastlı yeni bir 'key art' (gemini-3.1-flash-image,
ai_gorsel; yazısız), yoksa (2) videonun en dramatik sahne görseli (gorsel_raporu: olay/gerilim/kuşatma, geniş/orta
ölçek). Başlık: Gemini'nin önerdiği 3–4 kelimelik çarpıcı başlık (yoksa konu başlığından); yazı kodla basılır (AI
görsellerine yazı yazdırılmaz — stil kilidi yasaklar). Hata olursa kapak üretilmez ve rapor nedeni söyler."""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

W, H = 1280, 720
EN_COK_BAYT = 2 * 1024 * 1024
DRAMATIK = ("olay", "gerilim", "kusatma", "final")


def _font(boy: int):
    from kaos import paths
    for y in (paths.FONT, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(y, boy)
        except OSError:
            continue
    return ImageFont.load_default()


def yedek_baslik(konu: str) -> str:
    k = [w for w in re.findall(r"[\wÇĞİÖŞÜçğıöşü']+", konu) if w.lower() not in ("ve", "ile", "the", "of")]
    return " ".join(k[:3]).upper() or "TARİH"


def baslik_uret(saglayici, konu: str, ozet: str = "") -> tuple[str, str]:
    """(başlık, kaynak 'gemini'|'yedek'). 2–4 kelime, en çok 28 harf; uymazsa yedek."""
    if saglayici is not None:
        try:
            ham = saglayici.tamamla(
                f'YouTube tarih belgeseli kapağı için 3–4 kelimelik, merak uyandıran, abartısız ve DOĞRU bir Türkçe '
                f'başlık yaz. Konu: "{konu}". {ozet[:300]} Yanıt yalnız JSON: {{"baslik": "..."}}', "kapak_baslik", {})
            b = str((json.loads(re.search(r"\{.*\}", str(ham), re.S).group(0)) or {}).get("baslik", "")).strip()
            if 2 <= len(b.split()) <= 4 and len(b) <= 28:
                return b.upper(), "gemini"
        except Exception:   # noqa: BLE001 — başlık önerisi alınamazsa yedek başlık (kapak yine üretilir)
            pass
    return yedek_baslik(konu), "yedek"


def sahne_sec(gorsel_raporu: dict | None) -> str | None:
    plan = (gorsel_raporu or {}).get("sahne_plani") or []
    basarili = {s["gorsel_id"] for s in (gorsel_raporu or {}).get("sahneler") or [] if s.get("durum") == "tamam"}
    aday = [s for s in plan if s["gorsel_id"] in basarili]
    aday.sort(key=lambda s: (s.get("sahne") not in DRAMATIK, s.get("olcek") == "yakin"))
    return aday[0]["gorsel_id"] if aday else None


def _kapla(img: Image.Image) -> Image.Image:
    o = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * o + 0.5), int(img.height * o + 0.5)), Image.LANCZOS)
    x, y = (img.width - W) // 2, max(0, int((img.height - H) * 0.35))
    return img.crop((x, y, x + W, y + H))


def ciz(gorsel: Path, baslik: str, hedef: Path) -> dict:
    img = _kapla(Image.open(gorsel).convert("RGB"))
    img = ImageEnhance.Contrast(img).enhance(1.28)
    img = ImageEnhance.Color(img).enhance(1.15)
    img = ImageEnhance.Sharpness(img).enhance(1.3)
    gol = Image.new("L", (W, H))
    gd = ImageDraw.Draw(gol)
    for y in range(H):   # alttan yukarı koyulaşan gradyan (yazı okunurluğu)
        gd.line([(0, y), (W, y)], fill=int(max(0, (y / H - 0.35) / 0.65) ** 1.4 * 210))
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, gol)
    d = ImageDraw.Draw(img)
    kelimeler = baslik.split()
    satirlar = [" ".join(kelimeler[: (len(kelimeler) + 1) // 2]), " ".join(kelimeler[(len(kelimeler) + 1) // 2:])] \
        if len(kelimeler) > 2 else [baslik]
    satirlar = [s for s in satirlar if s]
    boy = 150
    while boy > 50 and max(d.textlength(s, font=_font(boy)) for s in satirlar) > W * 0.9:
        boy -= 6
    f = _font(boy)
    y = H - int(boy * 1.1) * len(satirlar) - 40
    for s in satirlar:
        d.text((48, y), s, font=f, fill=(255, 214, 40), stroke_width=max(4, boy // 14), stroke_fill=(0, 0, 0))
        y += int(boy * 1.1)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    img.save(hedef, optimize=True)
    r = {"dosya": str(hedef), "boyut": [W, H], "bayt": hedef.stat().st_size, "baslik": baslik, "font_boyu": boy}
    if r["bayt"] > EN_COK_BAYT:   # YouTube kapak sınırı 2 MB: aynı görüntü JPEG olarak da yazılır
        j = hedef.with_suffix(".jpg")
        img.save(j, quality=90, optimize=True)
        r["yukleme_dosyasi"] = str(j)
    else:
        r["yukleme_dosyasi"] = str(hedef)
    return r


def uret(is_: Path, konu: str, ozet: str = "", saglayici=None, uretici=None, stil: dict | None = None,
         gorsel_kok: Path | None = None, log=print, yedek: Path | None = None) -> dict:
    """is_/thumbnail.png ve is_/kapak.json. Hiçbir hata üretimi durdurmaz; rapor 'durum' alanı ile döner."""
    is_ = Path(is_)
    rapor: dict = {"durum": "yok"}
    try:
        gr = json.loads((is_ / "gorsel_raporu.json").read_text()) if (is_ / "gorsel_raporu.json").exists() else None
        kok = Path(gorsel_kok) if gorsel_kok else None
        kaynak = None
        if uretici is not None and stil is not None:
            from motor.varlik import ai_gorsel
            sahne = {"gorsel_id": f"{is_.name}-kapak", "aciklama": "kapak", "olcek": "genis", "sahne": "olay",
                     "istem_en": f"Dramatic high-contrast key art for a history documentary about {konu}: the decisive "
                                 "moment of the battle, strong silhouettes, dramatic sky, clear focal point in the right "
                                 "two thirds, empty darker area at the bottom left for a title"}
            k, r = ai_gorsel.sahne_uret(sahne, stil, "16:9", uretici, kok or is_, {"yil": None})
            if k:
                kaynak, rapor["gorsel_kaynagi"] = Path(k["yerel_yol"]), f"ai:{r['kaynak']}"
        if kaynak is None:
            gid = sahne_sec(gr)
            if gid and kok and (kok / f"{gid}.png").exists():
                kaynak, rapor["gorsel_kaynagi"] = kok / f"{gid}.png", f"sahne:{gid}"
        if kaynak is None and yedek is not None and Path(yedek).exists():
            kaynak, rapor["gorsel_kaynagi"] = Path(yedek), "kullanilan_ilk_gorsel"
        if kaynak is None:
            rapor.update(durum="yok", neden="kapak için görsel yok (AI üretici yok/başarısız ve sahne görseli bulunamadı)")
        else:
            baslik, bk = baslik_uret(saglayici, konu, ozet)
            rapor.update(ciz(kaynak, baslik, is_ / "thumbnail.png"), durum="tamam", baslik_kaynagi=bk)
    except Exception as e:   # noqa: BLE001
        rapor.update(durum="hata", neden=f"{type(e).__name__}: {str(e)[:200]}")
    (is_ / "kapak.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1))
    log(f"kapak: {rapor['durum']} {rapor.get('neden', '')}")
    return rapor
