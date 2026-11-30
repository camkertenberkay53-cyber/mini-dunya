"""Faz-72 — Sinematik varlık kataloğu: yerel SFX/Foley, overlay ve LUT dosyalarının indeksi + belirlenimci seçim.

Hiçbir ağ/API çağrısı yapmaz; yalnız yerel dosyaları okur.

Klasörler (VARLIK_KUTUPHANESI ortam değişkeniyle başka köke taşınabilir):
  motor/studyo/sfx_kutuphanesi/   .wav .mp3 .ogg
  motor/studyo/overlays/          .mp4 .mov .png
  motor/studyo/luts/              .cube
  motor/studyo/varlik_indeksi.json (VARLIK_INDEKSI ile başka yere)

Ses kategorisi dosya adındaki anahtar kelimelerden çıkar (birincil); süre yalnız yardımcı ölçüttür (tek başına kategori
vermez). Birden çok kategori eşleşirse güven puanı = en iyi puan / (en iyi + ikinci); eşik altı → 'unclassified'
(yanlış kategoriye zorla atanmaz). Yeniden tarama indeksi günceller: göreli yol anahtardır, yinelenen kayıt olmaz,
silinen dosyanın kaydı düşer. İndekste zaman damgası yoktur (aynı dosyalar → aynı indeks).

Kullanım sayısı ayrı bir günlükte (ONBELLEK/varlik_kullanimi.json) üretim kimliği başına tutulur. Seçim, AYNI üretimin
önceki koşularını saymaz → aynı üretim yeniden çalıştırıldığında aynı varlıklar seçilir (önbellek/tekrarlanabilirlik);
farklı üretimler az kullanılmış varlıklara yönelir.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

SURUM = "varlik-katalogu-1"
KOK = Path(__file__).resolve().parent
SES_UZANTI = (".wav", ".mp3", ".ogg")
OVERLAY_UZANTI = (".mp4", ".mov", ".png")
LUT_UZANTI = (".cube",)
GUVEN_ESIGI = 0.6

SES_KATEGORILERI = ("hook_impact", "riser", "march_ambient", "tension_drone", "battle_clash", "break_hit",
                    "outro_ambient", "general_whoosh", "general_impact")
# anahtar kelime → {kategori: ağırlık}. Genel 'impact/hit/boom/strike' en çok general_impact'e; 'hook' / 'break' gibi
# niyet kelimeleri kendi kategorisini belirler. 'wind' iki ambiyansta eşit → başka ipucu yoksa düşük güven.
_ANAHTAR: dict[str, dict[str, float]] = {}
for _k, _ks in {
    "general_impact": {"impact": 1.0, "hit": 1.0, "boom": 1.0, "strike": 1.0, "thud": 1.0, "punch": 1.0, "darbe": 1.0},
    "hook_impact": {"impact": 0.6, "hit": 0.6, "boom": 0.6, "strike": 0.6, "hook": 2.0, "intro": 1.5, "opening": 1.5,
                    "kanca": 2.0, "slam": 1.0},
    "break_hit": {"impact": 0.6, "hit": 0.6, "boom": 0.6, "break": 2.0, "kirilma": 2.0, "stinger": 2.0, "braam": 2.0,
                  "drop": 1.0, "slam": 1.0},
    "riser": {"riser": 2.0, "rise": 1.5, "build": 1.5, "buildup": 2.0, "swell": 1.5, "tension": 1.0, "uplifter": 2.0},
    "tension_drone": {"drone": 2.0, "heartbeat": 2.0, "pulse": 1.5, "tension": 0.5, "suspense": 1.5, "gerilim": 2.0},
    "battle_clash": {"sword": 2.0, "blade": 2.0, "metal": 1.5, "clash": 2.0, "battle": 1.5, "war": 1.0, "drum": 1.5,
                     "wardrum": 2.0, "kilic": 2.0, "savas": 1.5, "fight": 1.5, "melee": 2.0},
    "march_ambient": {"horse": 2.0, "horses": 2.0, "march": 2.0, "army": 2.0, "troops": 2.0, "hooves": 2.0,
                      "cavalry": 2.0, "wind": 1.0, "ordu": 2.0, "yuruyus": 2.0, "at": 1.0},
    "outro_ambient": {"ambience": 1.5, "ambient": 1.5, "calm": 1.5, "wind": 1.0, "atmosphere": 1.5, "outro": 2.0,
                      "ending": 2.0, "final": 1.5, "huzur": 1.5},
    "general_whoosh": {"whoosh": 2.0, "swoosh": 2.0, "woosh": 2.0, "swish": 2.0, "transition": 1.5, "sweep": 1.5},
}.items():
    for _a, _w in _ks.items():
        _ANAHTAR.setdefault(_a, {})[_k] = _w
# süre yardımcısı (sn): aralık içinde +0.25, çok dışında −0.25 (yalnız anahtar kelimesi eşleşen kategoriye)
SURE_ARALIGI = {"hook_impact": (0.2, 4.0), "general_impact": (0.1, 4.0), "break_hit": (0.3, 5.0), "riser": (1.0, 12.0),
                "tension_drone": (3.0, 600.0), "battle_clash": (0.2, 30.0), "march_ambient": (3.0, 600.0),
                "outro_ambient": (4.0, 600.0), "general_whoosh": (0.15, 3.0)}

OVERLAY_KATEGORILERI = {"toz": ("dust", "toz", "smoke", "duman", "particles", "debris"),
                        "kivilcim": ("spark", "sparks", "kivilcim", "ember", "embers", "fire", "ates"),
                        "grain": ("grain", "film", "noise", "gren"),
                        "sis": ("fog", "sis", "mist", "haze", "pus"),
                        "isik": ("isik", "sizma", "leak", "lightleak", "flare")}   # Faz-75: geçiş ışık sızması
# Faz-75 profilleri önce: ad tam eşleşir ('savas_sicak_celik' içindeki 'sicak' bronza düşmez)
LUT_PROFILLERI = {"savas_sicak_celik": ("celik", "steel"), "antik_parsomen": ("parsomen", "parchment"),
                  "puslu_destan": ("puslu", "destan"),
                  "historical_bronze": ("bronze", "bronz", "warm", "sicak", "historical", "tarihi", "earth"),
                  "cold_tension": ("cold", "soguk", "tension", "gerilim", "night", "gece", "blue", "mavi"),
                  "neutral_cinematic": ("neutral", "notr", "cinematic", "sinematik", "balanced")}


def klasorler() -> dict[str, Path]:
    k = Path(os.environ.get("VARLIK_KUTUPHANESI") or KOK)
    return {"sfx": k / "sfx_kutuphanesi", "overlay": k / "overlays", "lut": k / "luts"}


def indeks_yolu() -> Path:
    e = os.environ.get("VARLIK_INDEKSI")
    return Path(e) if e else Path(os.environ.get("VARLIK_KUTUPHANESI") or KOK) / "varlik_indeksi.json"


def _kullanim_yolu() -> Path:
    from motor import ayar
    return Path(os.environ.get("VARLIK_KULLANIMI") or ayar.ONBELLEK / "varlik_kullanimi.json")


def _tr(s: str) -> str:
    return s.lower().translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))


def kelimeler(ad: str) -> list[str]:
    """Dosya adı → küçük harf, Türkçe katlanmış sözcükler (rakamlar atılır; camelCase ve '_-. ' ayırır)."""
    ad = re.sub(r"([a-z])([A-Z])", r"\1 \2", Path(ad).stem)
    return [w for w in re.split(r"[^a-z]+", _tr(ad)) if w]


def ses_kategorisi(ad: str, sure_sn: float | None = None) -> tuple[str, float, dict]:
    """(kategori, güven 0–1, puanlar). Kategori adının kendisi dosya adında geçerse (ör. 'break_hit_02') kesin."""
    duz = "_".join(kelimeler(ad))
    for k in SES_KATEGORILERI:
        if k in duz:
            return k, 1.0, {k: 9.0}
    puan: dict[str, float] = {}
    for w in kelimeler(ad):
        for k, a in _ANAHTAR.get(w, {}).items():
            puan[k] = puan.get(k, 0.0) + a
    if not puan:
        return "unclassified", 0.0, {}
    def uyum(k):   # süre yardımcı ölçüt: 1 aralıkta, 0 yakın, -1 çok dışında (yalnız sıralama ve güven düzeltmesi)
        if sure_sn is None:
            return 0
        a, b = SURE_ARALIGI[k]
        return 1 if a <= sure_sn <= b else (-1 if sure_sn < a / 2 or sure_sn > b * 2 else 0)
    sira = sorted(puan.items(), key=lambda x: (-x[1], -uyum(x[0]), x[0]))
    s1 = sira[0][1]
    s2 = sira[1][1] if len(sira) > 1 else 0.0
    if len(sira) > 1 and s1 == s2 and uyum(sira[0][0]) > uyum(sira[1][0]):
        s2 = s1 * 0.6   # anahtar kelimede eşitlik: süre uyumu ayırır (ama tek başına kesinlik vermez)
    guven = (s1 / (s1 + s2) if s2 > 0 else 1.0) * min(1.0, s1 / 1.0)
    if uyum(sira[0][0]) < 0:
        guven *= 0.7
    guven = round(guven, 3)
    kat = sira[0][0] if guven >= GUVEN_ESIGI else "unclassified"
    return kat, guven, {k: round(v, 2) for k, v in sira}


def _ozet(p: Path) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        h.update(f.read(1 << 20))
    h.update(str(p.stat().st_size).encode())
    return h.hexdigest()[:16]


def _ffprobe(p: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,sample_rate,channels,width,height,pix_fmt:format=duration",
                        "-of", "json", str(p)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise ValueError((r.stderr or "ffprobe hatası").strip()[:160])
    return json.loads(r.stdout or "{}")


def ses_bilgisi(p: Path) -> dict:
    """Süre, biçim, örnekleme hızı, kanal. Önce soundfile, olmazsa ffprobe. Bozuk/desteklenmeyen → ValueError."""
    try:
        import soundfile as sf
        i = sf.info(str(p))
        if i.frames <= 0:
            raise ValueError("boş ses")
        return {"sure_sn": round(i.frames / i.samplerate, 3), "format": p.suffix.lower().lstrip("."),
                "sample_rate": int(i.samplerate), "kanal": int(i.channels)}
    except Exception:   # noqa: BLE001 — mp3 vb. için ffprobe
        d = _ffprobe(p)
        a = next((s for s in d.get("streams") or [] if s.get("codec_type") == "audio"), None)
        sure = float((d.get("format") or {}).get("duration") or 0)
        if not a or sure <= 0:
            raise ValueError("ses akışı yok ya da süre okunamadı")
        return {"sure_sn": round(sure, 3), "format": p.suffix.lower().lstrip("."),
                "sample_rate": int(a.get("sample_rate") or 0), "kanal": int(a.get("channels") or 0)}


def overlay_bilgisi(p: Path) -> dict:
    d = _ffprobe(p)
    v = next((s for s in d.get("streams") or [] if s.get("codec_type") == "video"), None)
    if not v or not v.get("width"):
        raise ValueError("görüntü akışı yok")
    pix = str(v.get("pix_fmt") or "")
    return {"genislik": int(v["width"]), "yukseklik": int(v["height"]), "pix_fmt": pix,
            "alfa": bool(re.search(r"(yuva|rgba|argb|bgra|abgr|gbrap|ya8|ya16|pal8)", pix)),
            "sure_sn": round(float((d.get("format") or {}).get("duration") or 0), 3),
            "hareketli": p.suffix.lower() != ".png"}


def lut_bilgisi(p: Path) -> dict:
    boyut, satir = None, 0
    for x in p.read_text(errors="replace").splitlines():
        x = x.strip()
        if x.upper().startswith("LUT_3D_SIZE"):
            boyut = int(x.split()[1])
        elif x and (x[0].isdigit() or x[0] in "-."):
            if len(x.split()) != 3:
                raise ValueError("bozuk LUT satırı")
            satir += 1
    if not boyut or satir != boyut ** 3:
        raise ValueError(f"LUT boyutu tutarsız (LUT_3D_SIZE={boyut}, satır={satir})")
    return {"boyut": boyut}


def _etiket(ad: str, sozluk: dict) -> str:
    w = set(kelimeler(ad))
    duz = "_".join(kelimeler(ad))
    for k, ks in sozluk.items():
        if k in duz or w & set(ks):
            return k
    return "unclassified"


def _tara(klasor: Path, uzantilar: tuple) -> list[Path]:
    if not klasor.is_dir():
        return []
    return sorted(p for p in klasor.rglob("*") if p.is_file() and p.suffix.lower() in uzantilar)


def guncelle(yaz: bool = True) -> dict:
    """Klasörleri tarar, indeksi günceller (yinelenen kayıt yok; değişmeyen dosya yeniden ölçülmez)."""
    k = klasorler()
    eski = oku()
    onceki = {(t, x["yol"]): x for t in ("sesler", "overlays", "luts") for x in eski.get(t) or []}
    kullan = kullanim_sayilari()
    out = {"surum": SURUM, "sesler": [], "overlays": [], "luts": []}
    for tur, klasor, uz, bilgi in (("sesler", k["sfx"], SES_UZANTI, ses_bilgisi),
                                   ("overlays", k["overlay"], OVERLAY_UZANTI, overlay_bilgisi),
                                   ("luts", k["lut"], LUT_UZANTI, lut_bilgisi)):
        for p in _tara(klasor, uz):
            yol = p.relative_to(klasor.parent).as_posix()
            oz = _ozet(p)
            e = onceki.get((tur, yol))
            if e and e.get("ozet") == oz:
                r = dict(e)
            else:
                r = {"ad": p.name, "yol": yol, "ozet": oz}
                try:
                    r.update(bilgi(p), gecerli=True)
                except Exception as ex:   # noqa: BLE001 — bozuk/desteklenmeyen dosya: kayıtlı ama seçilmez
                    r.update(gecerli=False, hata=f"{type(ex).__name__}: {str(ex)[:120]}")
                if tur == "sesler":
                    kat, guven, puan = ses_kategorisi(p.name, r.get("sure_sn"))
                    r.update(kategori=kat, guven=guven, puanlar=puan)
                elif tur == "overlays":
                    r["kategori"] = _etiket(p.name, OVERLAY_KATEGORILERI)
                else:
                    r["profil"] = _etiket(p.name, LUT_PROFILLERI)
            if tur == "sesler":
                r["kullanim_sayisi"] = kullan.get(yol, 0)
            out[tur].append(r)
    if yaz:
        y = indeks_yolu()
        metin = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
        try:
            if not y.exists() or y.read_text() != metin:
                y.parent.mkdir(parents=True, exist_ok=True)
                y.write_text(metin)
        except OSError:
            pass   # salt okunur depo: indeks bellekte kullanılır
    return out


def oku() -> dict:
    try:
        return json.loads(indeks_yolu().read_text())
    except (OSError, ValueError):
        return {}


def tam_yol(kayit: dict) -> Path:
    return Path(os.environ.get("VARLIK_KUTUPHANESI") or KOK) / kayit["yol"]


# ------------------------------------------------------------------ kullanım günlüğü + belirlenimci seçim

def _kullanim() -> dict:
    try:
        return json.loads(_kullanim_yolu().read_text())
    except (OSError, ValueError):
        return {}


def kullanim_sayilari(haric_uretim: str | None = None) -> dict[str, int]:
    say: dict[str, int] = {}
    for u, yollar in (_kullanim().get("uretimler") or {}).items():
        if u == haric_uretim:
            continue
        for y in set(yollar):
            say[y] = say.get(y, 0) + 1
    return say


def kullanim_kaydet(uretim: str, yollar: list[str]) -> None:
    """Bu üretimin kullandığı varlıklar (üzerine yazılır: aynı üretimin yeniden koşusu sayacı şişirmez)."""
    d = _kullanim()
    d.setdefault("uretimler", {})[uretim] = sorted(set(yollar))
    try:
        y = _kullanim_yolu()
        y.parent.mkdir(parents=True, exist_ok=True)
        y.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    except OSError:
        pass


class Secici:
    """Bir üretim için belirlenimci seçim: (başka üretimlerdeki kullanım ↑, güven ↓, süre uyumu, ad) sırası; en az
    kullanılanlar arasından üretim + anahtar özetine göre biri. Videoda arka arkaya aynı varlık yok; mümkünse hiç
    tekrar yok."""

    def __init__(self, indeks: dict, uretim: str):
        self.indeks, self.uretim = indeks, uretim
        self.dis_kullanim = kullanim_sayilari(haric_uretim=uretim)
        self.kullanilan: list[str] = []
        self.son: dict[str, str] = {}

    def _sec(self, adaylar: list[dict], anahtar: str, grup: str, sure: float | None = None,
             haric: tuple = (), tercih: tuple = ()) -> dict | None:
        adaylar = [a for a in adaylar if a.get("gecerli") and not (set(kelimeler(a["ad"])) & set(haric))]
        if not adaylar:
            return None
        yeni = [a for a in adaylar if a["yol"] not in self.kullanilan] or \
               [a for a in adaylar if a["yol"] != self.son.get(grup)] or adaylar
        def ol(a):
            uyum = abs((a.get("sure_sn") or 0) - sure) if sure else 0.0
            t = 0 if not tercih or set(kelimeler(a["ad"])) & set(tercih) else 1   # Faz-73: tercih edilen ton önce
            return (t, self.dis_kullanim.get(a["yol"], 0), -float(a.get("guven", 1.0)), round(uyum, 1), a["yol"])
        yeni.sort(key=ol)
        en_az = ol(yeni[0])[:3]
        kume = [a for a in yeni if ol(a)[:3] == en_az]
        i = int(hashlib.sha1(f"{self.uretim}|{anahtar}".encode()).hexdigest(), 16) % len(kume)
        s = kume[i]
        self.kullanilan.append(s["yol"])
        self.son[grup] = s["yol"]
        return s

    def ses(self, kategori: str, anahtar: str, sure: float | None = None, haric: tuple = (),
            tercih: tuple = ()) -> dict | None:
        return self._sec([x for x in self.indeks.get("sesler") or [] if x.get("kategori") == kategori],
                         anahtar, "ses:" + kategori, sure, haric, tercih)

    def overlay(self, kategoriler: tuple, anahtar: str) -> dict | None:
        return self._sec([x for x in self.indeks.get("overlays") or [] if x.get("kategori") in kategoriler],
                         anahtar, "overlay")

    def lut(self, profil: str) -> dict | None:
        c = sorted((x for x in self.indeks.get("luts") or [] if x.get("profil") == profil and x.get("gecerli")),
                   key=lambda x: (not x["ad"].startswith("mini_dunya_"), x["yol"]))
        return c[0] if c else None   # LUT: profil başına sabit (görsel kimlik tutarlılığı)

    def kaydet(self) -> None:
        kullanim_kaydet(self.uretim, [y for y in self.kullanilan if not y.endswith(".cube")])
