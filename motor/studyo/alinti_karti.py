"""Faz-68 — birincil kaynak alıntı kartları (ferman, kitabe, söz): parşömen ya da taş yazıt dokulu kart görseli.

Kart kodla çizilir (telif/lisans sorunu yok; lisans 'KOD-URETIMI', tarihi_gorsel kapısı yalnız bu kayıt biçimini
kabul eder). Cümlenin 'alinti' alanı {metin, kaynak}; alıntı metni araştırma kartlarında GEÇMELİDİR (uydurma alıntı
kart olmaz — alan düşürülür ve loglanır). Kart çekimi 2.5D 'yakin' ölçekli sabit kadraj; cümle ayrı ses tonuyla
(config voices.alinti) okunur."""
from __future__ import annotations

import hashlib
import json
import re
import textwrap
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

LISANS = "KOD-URETIMI"
YAZI_TIPLERI = ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf")


def _font(boy: int) -> ImageFont.FreeTypeFont:
    from kaos import paths
    for y in (*YAZI_TIPLERI, paths.FONT):
        try:
            return ImageFont.truetype(y, boy)
        except OSError:
            continue
    return ImageFont.load_default()


def _kelimeler(s: str) -> list[str]:
    s = s.lower().translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    return re.findall(r"[a-z0-9]+", s)


def kaynakta_var_mi(alinti: str, ara: dict, esik: float = 0.8) -> bool:
    """Alıntının içerik kelimelerinin en az %80'i tek bir araştırma kartında geçmeli (uydurma alıntı engeli)."""
    k = [w for w in _kelimeler(alinti) if len(w) > 2]
    if len(k) < 2:
        return False
    for c in ara.get("kartlar") or []:
        kk = set(_kelimeler(c.get("iddia", "")))
        if sum(w in kk for w in k) / len(k) >= esik:
            return True
    return False


def doku(W: int, H: int, tur: str = "parsomen", tohum: int = 0) -> Image.Image:
    rng = np.random.default_rng(tohum)
    if tur == "tas":
        taban = np.array([118, 114, 108], np.float32)
    else:
        taban = np.array([214, 188, 140], np.float32)
    g = rng.standard_normal((H // 8 + 1, W // 8 + 1)).astype(np.float32)
    g = np.array(Image.fromarray(((g - g.min()) / (np.ptp(g) + 1e-6) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC),
                 np.float32) / 255 - 0.5
    lif = rng.standard_normal((H, W)).astype(np.float32) * (0.05 if tur == "parsomen" else 0.09)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vinyet = 1 - 0.55 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    img = taban[None, None, :] * (1 + 0.18 * g[..., None] + lif[..., None]) * np.clip(vinyet, 0.35, 1)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def kart_ciz(metin: str, kaynak: str, W: int, H: int, tur: str = "parsomen", tohum: int = 0) -> Image.Image:
    img = doku(W, H, tur, tohum)
    d = ImageDraw.Draw(img)
    boy = int(min(W, H) * (0.065 if H > W else 0.058))
    f, fk = _font(boy), _font(int(boy * 0.62))
    satir_genislik = max(12, int(W * 0.78 / (boy * 0.52)))
    satirlar = textwrap.wrap(f"“{metin.strip()}”", satir_genislik)[:7]
    renk = (58, 34, 16) if tur == "parsomen" else (238, 232, 220)
    golge = (240, 220, 180) if tur == "parsomen" else (40, 36, 32)
    aralik = int(boy * 1.32)
    y = int(H / 2 - aralik * len(satirlar) / 2 - boy * 0.6)
    for s in satirlar:
        w = d.textlength(s, font=f)
        d.text(((W - w) / 2 + 2, y + 2), s, font=f, fill=golge)
        d.text(((W - w) / 2, y), s, font=f, fill=renk)
        y += aralik
    k = f"— {kaynak.strip()}"
    w = d.textlength(k, font=fk)
    d.text(((W - w) / 2, y + int(boy * 0.6)), k, font=fk, fill=renk)
    m = int(min(W, H) * 0.05)
    d.rectangle([m, m, W - m, H - m], outline=renk, width=max(2, boy // 14))
    return img


def kayit_yaz(hedef: Path, gid: str, cumle: dict, W: int, H: int, konu_bilgi: dict | None = None) -> dict:
    a = cumle["alinti"]
    tur = "tas" if re.search(r"kitabe|yazıt|yazit|inscription|stel|taş|tas ", f"{a['kaynak']} {a['metin']}".lower()) \
        else "parsomen"
    hedef.mkdir(parents=True, exist_ok=True)
    yol = hedef / f"{gid}.png"
    kart_ciz(a["metin"], a["kaynak"], W, H, tur, tohum=int(hashlib.sha1(gid.encode()).hexdigest()[:6], 16)).save(yol)
    sha = hashlib.sha256(yol.read_bytes()).hexdigest()
    kb = konu_bilgi or {}
    k = {"gorsel_id": gid, "kaynak_url": f"kod://alinti_karti/{sha[:16]}", "kaynak_kurum": "Kodla üretilmiş alıntı kartı",
         "eser_adi": f"Alıntı: {a['kaynak']}", "tarih": str(kb.get("yil") or "bilinmiyor"), "bolge": kb.get("yer") or "bilinmiyor",
         "donem": kb.get("donem") or "bilinmiyor", "kultur": "alıntı kartı", "taraf_faction": "yok",
         "gorsel_turu": "alinti_karti", "uygun_sahne_turleri": ["alinti"], "cozunurluk": [W, H],
         "ozne_bilgisi": {"kutu": [0.1, 0.1, 0.9, 0.9], "tur": "yazi", "kutu_kaynagi": "otomatik"},
         "onerilen_seviye": "kenburns", "derinlik_uygunlugu": "dusuk", "lisans_turu": LISANS,
         "lisans_kisa_adi": "Kodla üretildi (telifsiz)", "kamu_mali_gerekcesi": "Kaynak eser değil; kodla çizilmiş kart",
         "lisans_dogrulandi": True, "onay": {"kaynak_edinimi": "kod_uretimi", "insan_onayi": False, "tarih": str(date.today())},
         "alinti": {"metin": a["metin"], "kaynak": a["kaynak"], "doku": tur},
         "yerel_yol": str(yol), "sha256": sha}
    (hedef / f"{gid}.json").write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n")
    return k


def uygula(sen: dict, ara: dict, on: str, bicim: str, hedef: Path, konu_bilgi: dict | None = None,
           log=print) -> tuple[dict, list[dict]]:
    """Senaryo kopyası + kart görsel kayıtları. Alıntılı cümlenin niyeti kart çekimine (2.5D) çevrilir; kaynakta
    doğrulanamayan alıntı alanı düşürülür (cümle aynen kalır). Senaryo başına en çok 2 kart."""
    W, H = (1080, 1920) if bicim == "shorts" else (1920, 1080)
    o = json.loads(json.dumps(sen))
    kartlar = []
    for c in o.get("cumleler") or []:
        a = c.get("alinti")
        if not a:
            continue
        if len(kartlar) >= 2 or not isinstance(a, dict) or not kaynakta_var_mi(str(a.get("metin", "")), ara):
            c.pop("alinti", None)
            log(f"alinti ✗ {c['id']}: alıntı araştırma kartlarında doğrulanamadı ya da sınır aşıldı — kart yok")
            continue
        gid = f"{on}-alinti-{c['id'].lower()}"
        kartlar.append(kayit_yaz(hedef, gid, c, W, H, konu_bilgi))
        c["niyet"] = {"tur": "gorsel25d", "aciklama": f"alıntı kartı: {a['kaynak']}", "gorsel25d": {"gorsel_id": gid}}
    return o, kartlar
