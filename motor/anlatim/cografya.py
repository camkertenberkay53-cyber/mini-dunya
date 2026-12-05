"""Faz-81 — anlatım haritalarının coğrafyası.

- Taban harita: Natural Earth 1:50m (kara, göl, nehir, deniz adları, yerleşimler) — kamu malı.
- Tarihî devlet sınırları: historical-basemaps (A. Ourednik, GPL-3.0) — istenen yıla en yakın ÖNCEKİ dilim.
  Sınırlar yaklaşık (kaynağın BORDERPRECISION alanı) ve video açıklamasında atıf yapılır (ATIF).
Veri yoksa iner (GitHub raw) ve MOTOR_ONBELLEK/cografya'ya yazılır; ANLATIM_COGRAFYA ile yerel klasör verilebilir.
Koordinat/ad uydurulmaz: bilinmeyen şehir ya da devlet adı açık hatayla raporlanır (senaryo kapısı yakalar).
"""
from __future__ import annotations

import json
import math
import os
import re
import unicodedata
import urllib.request
from functools import lru_cache
from pathlib import Path

NE_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/{ad}.geojson"
HB_URL = "https://raw.githubusercontent.com/aourednik/historical-basemaps/master/geojson/world_{yil}.geojson"
NE_DOSYALAR = ("ne_50m_land", "ne_50m_lakes", "ne_50m_rivers_lake_centerlines", "ne_50m_geography_marine_polys",
               "ne_50m_geography_regions_polys",
               "ne_50m_populated_places_simple")
HB_YILLAR = (-2000, -1500, -1000, -700, -500, -400, -323, -300, -200, -100, -1, 100, 200, 300, 400, 500, 600, 700,
             800, 900, 1000, 1100, 1200, 1279, 1300, 1400, 1492, 1500, 1530, 1600, 1650, 1700, 1715, 1783, 1800, 1815,
             1880, 1900, 1914, 1920, 1930, 1938, 1945, 1960, 1994, 2010)
ATIF = ("Harita: Natural Earth (kamu malı); tarihî sınırlar yaklaşıktır — historical-basemaps, A. Ourednik (GPL-3.0); "
        "simgeler: game-icons.net (CC BY 3.0).")


class CografyaHatasi(Exception):
    pass


def _kok() -> Path:
    e = os.environ.get("ANLATIM_COGRAFYA")
    if e:
        return Path(e)
    from motor import ayar
    return Path(ayar.ONBELLEK) / "cografya"


def _getir(ad: str, url: str) -> dict:
    for aday in (_kok() / f"{ad}.geojson", _kok() / "geojson" / f"{ad}.geojson"):
        if aday.exists():
            return json.loads(aday.read_text(encoding="utf-8"))
    hedef = _kok() / f"{ad}.geojson"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            veri = r.read()
    except Exception as e:   # noqa: BLE001
        raise CografyaHatasi(f"coğrafya verisi indirilemedi ({ad}): {type(e).__name__}: {str(e)[:120]}") from None
    gecici = hedef.with_suffix(".tmp")
    gecici.write_bytes(veri)
    gecici.replace(hedef)
    return json.loads(veri.decode("utf-8"))


def _hb_dosya_adi(yil: int) -> str:
    return f"world_bc{-yil}" if yil < 0 else f"world_{yil}"


def hb_yili(yil: int) -> int:
    """İstenen yıla eşit ya da en yakın ÖNCEKİ dilim (sonraki sınırı geçmişe taşımamak için); en eskiden önceyse ilk."""
    onceki = [y for y in HB_YILLAR if y <= yil]
    return onceki[-1] if onceki else HB_YILLAR[0]


@lru_cache(maxsize=8)
def ne(ad: str) -> dict:
    return _getir(ad, NE_URL.format(ad=ad))


@lru_cache(maxsize=6)
def devletler_yili(yil: int) -> dict:
    y = hb_yili(yil)
    ad = _hb_dosya_adi(y)
    return _getir(ad, HB_URL.format(yil=ad.removeprefix("world_")))


# ------------------------------------------------------------------ adlar

def sade(s: str) -> str:
    s = s.replace("ı", "i").replace("İ", "I")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# Türkçe → kaynaktaki (İngilizce) devlet adı. Liste dışı adlar doğrudan kaynakta aranır.
DEVLET_ADLARI = {
    "osmanli": ["Ottoman Empire", "Ottoman Sultanate", "Ottomans"], "osmanli devleti": ["Ottoman Empire", "Ottoman Sultanate"],
    "bizans": ["Byzantine Empire", "Eastern Roman Empire"], "dogu roma": ["Byzantine Empire", "Eastern Roman Empire"],
    "safevi": ["Safavid Empire"], "safevi devleti": ["Safavid Empire"], "memluk": ["Mamluk Sultanate", "Mameluke Sultanate", "Mamluke Sultanate"],
    "memlukler": ["Mamluk Sultanate", "Mamluke Sultanate"], "akkoyunlu": ["Emirate of the White Sheep Turks", "Ak Koyunlu", "Aq Qoyunlu"],
    "karakoyunlu": ["Emirate of the Black Sheep Turks", "Kara Koyunlu", "Qara Qoyunlu"], "timurlu": ["Timurid Empire", "Timurid Emirates"], "timur": ["Timurid Empire"],
    "altin orda": ["Golden Horde"], "kirim hanligi": ["Crimean Khanate"], "venedik": ["Venice"], "ceneviz": ["Genoa"],
    "kutsal roma": ["Holy Roman Empire"], "habsburg": ["Habsburg Netherlands", "Austria", "Holy Roman Empire"],
    "macaristan": ["Hungary", "Kingdom of Hungary"], "lehistan": ["Poland-Lithuania", "Poland"], "rusya": ["Tsardom of Muscovy", "Russian Empire", "Russia"],
    "moskova": ["Tsardom of Muscovy", "Muscovy"], "selcuklu": ["Seljuk Empire", "Great Seljuk Empire", "Seljuk Sultanate"],
    "buyuk selcuklu": ["Seljuk Empire", "Great Seljuk Empire"], "anadolu selcuklu": ["Sultanate of Rum", "Seljuk Sultanate of Rum", "Rum"],
    "turkiye selcuklu": ["Sultanate of Rum", "Seljuk Sultanate of Rum"], "gokturk": ["Göktürk Khaganate", "Turkic Khaganate", "Gokturk Khaganate"],
    "hunlar": ["Huns", "Hunnic Empire", "Xiongnu"], "mogol": ["Mongol Empire"], "ilhanli": ["Ilkhanate"], "eyyubi": ["Ayyubid Sultanate"],
    "abbasi": ["Abbasid Caliphate"], "emevi": ["Umayyad Caliphate"], "endulus emevi": ["Umayyad Emirate of Cordoba", "Caliphate of Cordoba"],
    "roma": ["Roman Empire", "Roman Republic"], "roma imparatorlugu": ["Roman Empire"], "bati roma": ["Western Roman Empire"],
    "pers": ["Achaemenid Empire", "Persia"], "ahameniş": ["Achaemenid Empire"], "makedonya": ["Macedon", "Macedonia"],
    "kartaca": ["Carthage", "Carthaginian Empire"], "hitit": ["Hittites", "Hittite Empire"], "misir": ["Egypt"],
    "babur": ["Mughal Empire"], "fransa": ["France"], "ingiltere": ["England", "United Kingdom"], "ispanya": ["Spain", "Castile"],
    "portekiz": ["Portugal"], "sirbistan": ["Serbia"], "bulgaristan": ["Bulgaria"], "eflak": ["Wallachia"], "bogdan": ["Moldavia"],
    "arnavutluk": ["Albania"], "gurcistan": ["Georgia"], "ermenistan": ["Armenia"], "dulkadir": ["Dulkadirids"],
    "karamanogullari": ["Karamanids"], "turkiye": ["Turkey"], "yunanistan": ["Greece"], "rusya imparatorlugu": ["Russian Empire"],
    "avusturya": ["Austria", "Austrian Empire", "Austria-Hungary"], "avusturya macaristan": ["Austria-Hungary"],
    "ingiliz": ["United Kingdom", "British Empire"], "almanya": ["Germany", "German Empire"], "italya": ["Italy"],
    # Faz-87: kaynakta geçen diğer adlar
    "karahanli": ["Karkhanids", "Kara-Khanid Khanate"], "karahanlilar": ["Karkhanids", "Kara-Khanid Khanate"],
    "gazneli": ["Ghaznavid Emirate", "Ghaznavids"], "gazneliler": ["Ghaznavid Emirate", "Ghaznavids"],
    "fatimi": ["Fatimid Caliphate"], "fatimiler": ["Fatimid Caliphate"], "kipcak": ["Cuman-Kipchak confederation"],
    "kumanlar": ["Cuman-Kipchak confederation"], "oguz": ["Oghuz"], "oguzlar": ["Oghuz"], "kiev rus": ["Kievan Rus"],
    "volga bulgar": ["Volga Bulgars"], "cagatay": ["Chagatai Khanate"], "cagatay hanligi": ["Chagatai Khanate"],
    "hafsi": ["Hafsid Caliphate"], "songay": ["Songhai"], "mali": ["Mali"], "delhi sultanligi": ["Sultanate of Delhi"],
    "ming": ["Ming Chinese Empire"], "cin": ["Ming Chinese Empire", "Song Empire", "Qing Empire", "China"],
    "song": ["Song Empire"], "moskova knezligi": ["Grand Duchy of Moscow", "Tsardom of Muscovy"],
    "kastilya": ["Castille", "Castilla"], "aragon": ["Aragón"], "mogollar": ["Mongol Empire", "Mongols"],
    "cengiz": ["Mongol Empire"], "hazar": ["Khazar Khaganate", "Khazars"], "hazarlar": ["Khazar Khaganate", "Khazars"],
    "avar": ["Avar Khaganate", "Avars"], "uygur": ["Uyghur Khaganate", "Uighur Khaganate"], "harzemsah": ["Khwarezmian Empire", "Khwarazm"],
    "teutonic": ["Teutonic Knights"], "cermen sovalyeleri": ["Teutonic Knights"], "papalik": ["Papal States"],
    "inka": ["Inca Empire"], "aztek": ["Aztec Empire"], "safeviler": ["Safavid Empire"], "babur imparatorlugu": ["Mughal Empire"],
    "kalmar": ["Kalmar Union"], "isvec": ["Sweden"], "danimarka": ["Denmark", "Denmark-Norway"], "norvec": ["Norway"],
    "iskocya": ["Scotland"], "polonya": ["Poland", "Poland-Lithuania"], "litvanya": ["Lithuania", "Poland-Lithuania"],
    "sibir hanligi": ["Khanate of Sibir"], "kazan hanligi": ["Khanate of Kazan"], "astrahan": ["Khanate of Astrakhan"],
    "etiyopya": ["Ethiopia"], "habesistan": ["Ethiopia"], "fas": ["Morocco", "Wattasid Caliphate", "Saadi Sultanate"],
    "yemen": ["Yemen"], "umman": ["Muscat", "Oman"], "japonya": ["Japan", "Imperial Japan"], "kore": ["Korea"],
    "tibet": ["Tibet"], "ilhanlilar": ["Ilkhanate"], "anadolu beylikleri": ["Karamanids"], "sasani": ["Sasanian Empire", "Sassanid Empire"],
    "sasaniler": ["Sasanian Empire", "Sassanid Empire"], "part": ["Parthian Empire", "Parthia"], "partlar": ["Parthian Empire", "Parthia"],
    "makedon": ["Macedon", "Macedonia"], "selevkos": ["Seleucid Empire", "Seleucid Kingdom"], "ptolemaios": ["Ptolemaic Kingdom"],
    "frank": ["Frankish Kingdom", "Francia", "Carolingian Empire"], "frank kralligi": ["Frankish Kingdom", "Francia"],
    "vizigot": ["Visigothic Kingdom", "Visigoths"], "ostrogot": ["Ostrogothic Kingdom", "Ostrogoths"],
}


YAKIN_YIL = 80   # istenen dilimde yoksa ±80 yıl içindeki en yakın dilim (kullanılan yıl rapora yazılır)


def devlet_bul(ad: str, yil: int):
    """(shapely geometrisi, kaynaktaki ad, sinir_hassasiyeti, kullanılan_yıl). ±YAKIN_YIL içinde yıla en yakın dilim
    (eşitlikte önceki), adı orada yoksa sıradaki yakın dilim. Bulunamazsa CografyaHatasi (sınır uydurulmaz)."""
    # önceki dilim 40 yıldan yakınsa o (fetihten sonraki sınır geçmişe taşınmasın), değilse en yakın dilim;
    # ad orada yoksa ±YAKIN_YIL içindeki diğer dilimler yakınlık sırasıyla
    yakin = sorted((y for y in HB_YILLAR if abs(y - yil) <= YAKIN_YIL), key=lambda y: (abs(y - yil), y > yil))
    onceki = hb_yili(yil)
    sira = ([onceki] if yil - onceki <= 40 else []) + [y for y in yakin if not (y == onceki and yil - onceki <= 40)]
    sira = sira or [onceki]
    son = None
    for y in sira:
        try:
            return (*_devlet_dilimde(ad, y), y)
        except CografyaHatasi as e:
            son = e
    raise son


def _devlet_dilimde(ad: str, yil: int):
    from shapely.geometry import shape
    from shapely.ops import unary_union
    d = devletler_yili(yil)
    adaylar = DEVLET_ADLARI.get(sade(ad), []) + [ad]
    s_adaylar = [sade(a) for a in adaylar]
    eslesen = [f for f in d["features"] if sade(f["properties"].get("NAME") or "") in s_adaylar]
    if not eslesen:   # gevşek: kaynak adı aday içerir ya da tersi (ör. "Ottoman Empire" ⊃ "ottoman")
        eslesen = [f for f in d["features"] for a in s_adaylar
                   if a and len(a) > 3 and a in sade(f["properties"].get("NAME") or "")]
    if not eslesen:
        raise CografyaHatasi(f"'{ad}' {hb_yili(yil)} sınır verisinde yok")
    g = unary_union([shape(f["geometry"]).buffer(0) for f in eslesen if f.get("geometry")])
    p = min((f["properties"].get("BORDERPRECISION") or 1) for f in eslesen)
    return g, eslesen[0]["properties"].get("NAME"), p


# Tarihî/Türkçe şehir adları → koordinat (lon, lat). Natural Earth'te olmayan ya da adı değişmiş yerler; hepsi
# yaygın başvuru kaynaklarındaki yaklaşık konumlardır (savaş alanı = yakındaki yerleşim).
SEHIRLER = {
    "malatya": (38.31, 38.35), "maras": (36.93, 37.58), "antep": (37.38, 37.07), "urfa": (38.79, 37.16), "adana": (35.32, 37.00),
    "tarsus": (34.89, 36.92), "antakya": (36.16, 36.20), "mardin": (40.74, 37.31), "kars": (43.10, 40.60),
    "amasya": (35.83, 40.65), "tokat": (36.55, 40.31), "kastamonu": (33.78, 41.38), "kutahya": (29.98, 39.42), "manisa": (27.43, 38.61),
    "antalya": (30.71, 36.89), "alanya": (31.99, 36.54), "sogut": (30.18, 40.02), "eskisehir": (30.52, 39.78), "nigde": (34.68, 37.97),
    "karaman": (33.22, 37.18), "erzincan": (39.49, 39.75), "hama": (36.75, 35.13), "humus": (36.72, 34.73), "tebriz": (46.29, 38.08),
    "tiflis": (44.79, 41.72), "rodos": (28.22, 36.43), "nis": (21.90, 43.32), "sofya": (23.32, 42.70),
    "selanik": (22.94, 40.64), "viyana": (16.37, 48.21), "venedik": (12.33, 45.44), "roma": (12.50, 41.90), "sam": (36.29, 33.51),
    "nigbolu": (24.90, 43.70), "preveze": (20.75, 38.96),
    "istanbul": (28.98, 41.01), "konstantinopolis": (28.98, 41.01), "kostantiniyye": (28.98, 41.01), "bizantion": (28.98, 41.01),
    "edirne": (26.56, 41.68), "bursa": (29.06, 40.19), "iznik": (29.72, 40.43), "konya": (32.49, 37.87), "kayseri": (35.49, 38.73),
    "sivas": (37.02, 39.75), "erzurum": (41.27, 39.90), "trabzon": (39.72, 41.00), "sinop": (35.15, 42.03), "ankara": (32.86, 39.93),
    "kahire": (31.24, 30.04), "iskenderiye": (29.92, 31.20), "sam": (36.29, 33.51), "halep": (37.16, 36.20), "bagdat": (44.37, 33.31),
    "tebriz": (46.29, 38.08), "isfahan": (51.67, 32.65), "kudus": (35.23, 31.78), "mekke": (39.83, 21.42), "medine": (39.61, 24.47),
    "gazze": (34.47, 31.50), "beyrut": (35.50, 33.89), "musul": (43.13, 36.34), "diyarbakir": (40.23, 37.91), "van": (43.38, 38.50),
    "malazgirt": (42.54, 39.15), "caldiran": (44.00, 39.14), "otlukbeli": (40.03, 39.84), "tercan": (40.39, 39.78),
    "mercidabik": (37.20, 36.50), "ridaniye": (31.27, 30.07), "mohac": (18.68, 45.99), "budin": (19.04, 47.50), "buda": (19.04, 47.50),
    "belgrad": (20.46, 44.82), "viyana": (16.37, 48.21), "nigbolu": (24.90, 43.70), "varna": (27.92, 43.21), "kosova": (21.10, 42.68),
    "preveze": (20.75, 38.96), "inebahti": (21.83, 38.39), "rodos": (28.22, 36.43), "girit": (24.81, 35.24), "kandiye": (25.13, 35.34),
    "kibris": (33.36, 35.17), "lefkosa": (33.36, 35.17), "magosa": (33.94, 35.12), "atina": (23.73, 37.98), "selanik": (22.94, 40.64),
    "sofya": (23.32, 42.70), "kefe": (35.38, 45.03), "bahcesaray": (33.86, 44.75), "kirim": (34.10, 45.00), "azak": (39.42, 47.11),
    "venedik": (12.33, 45.44), "ceneviz": (8.93, 44.41), "roma": (12.50, 41.90), "napoli": (14.27, 40.85), "paris": (2.35, 48.86),
    "londra": (-0.13, 51.51), "madrid": (-3.70, 40.42), "lizbon": (-9.14, 38.72), "moskova": (37.62, 55.75), "kiev": (30.52, 50.45),
    "semerkant": (66.96, 39.65), "buhara": (64.42, 39.77), "merv": (61.84, 37.66), "dandanakan": (61.95, 37.45), "talas": (72.24, 42.52),
    "otuken": (101.0, 47.5), "karakurum": (102.83, 47.20), "orhun": (102.0, 47.6), "pekin": (116.40, 39.90), "delhi": (77.21, 28.61),
    "kadeş": (36.51, 34.56), "kades": (36.51, 34.56), "hattusa": (34.62, 40.02), "truva": (26.24, 39.96), "gobeklitepe": (38.92, 37.22),
    "catalhoyuk": (32.83, 37.67), "sardes": (28.04, 38.49), "persepolis": (52.89, 29.93), "gaugamela": (43.45, 36.36),
    "kartaca": (10.32, 36.85), "cannae": (16.13, 41.30), "kurtuba": (-4.78, 37.88), "gırnata": (-3.60, 37.18), "granada": (-3.60, 37.18),
    "miryokefalon": (30.85, 38.05), "kosedag": (38.70, 40.10), "canakkale": (26.41, 40.15), "gelibolu": (26.67, 40.41),
    "sarikamis": (42.59, 40.33), "kutulamare": (45.82, 32.50), "kut": (45.82, 32.50), "sakarya": (31.95, 39.55), "polatli": (32.15, 39.58),
    "afyon": (30.54, 38.76), "dumlupinar": (30.00, 38.85), "izmir": (27.14, 38.42), "lozan": (6.63, 46.52), "tunus": (10.18, 36.81),
    "cezayir": (3.06, 36.75), "trablusgarp": (13.19, 32.89), "yemen": (44.21, 15.35), "sana": (44.21, 15.35), "basra": (47.81, 30.51),
    "aden": (45.03, 12.79), "hurmuz": (56.27, 27.10), "diu": (70.98, 20.71), "azerbaycan": (47.0, 40.4), "tiflis": (44.79, 41.72),
}


@lru_cache(maxsize=1)
def _ne_yerlesim() -> dict:
    out = {}
    for f in ne("ne_50m_populated_places_simple")["features"]:
        p = f["properties"]
        for k in ("name", "nameascii", "name_en"):
            if p.get(k):
                out.setdefault(sade(p[k]), tuple(f["geometry"]["coordinates"]))
    return out


def sehir_konumu(ad: str, konum=None) -> tuple[float, float]:
    """(lon, lat). Öncelik: senaryonun verdiği konum (makul aralıkta) → tarihî ad sözlüğü → Natural Earth."""
    if konum and len(konum) == 2 and -180 <= float(konum[0]) <= 180 and -70 <= float(konum[1]) <= 80:
        return float(konum[0]), float(konum[1])
    s = sade(ad)
    for k, v in SEHIRLER.items():
        if sade(k) == s:
            return v
    v = _ne_yerlesim().get(s)
    if v:
        return float(v[0]), float(v[1])
    raise CografyaHatasi(f"'{ad}' konumu bilinmiyor (konum: [boylam, enlem] verilmeli)")


# ------------------------------------------------------------------ izdüşüm

class Izdusum:
    """Eşdikdörtgen (merkez enlemine göre boylam ölçekli) izdüşüm: (lon, lat) → piksel. km cinsinden genişlik."""

    def __init__(self, merkez: tuple[float, float], genislik_km: float, w: int, h: int, k: float | None = None):
        self.lon0, self.lat0 = merkez
        self.w, self.h = w, h
        self.k = k if k is not None else math.cos(math.radians(self.lat0))
        derece = genislik_km / 111.32
        self.olcek = w / derece   # piksel / (izdüşüm derecesi)

    def p(self, lon: float, lat: float) -> tuple[float, float]:
        return (self.w / 2 + (lon - self.lon0) * self.k * self.olcek, self.h / 2 - (lat - self.lat0) * self.olcek)

    def sinir(self, pay: float = 0.15) -> tuple[float, float, float, float]:
        """Görünen alan (lon_min, lat_min, lon_max, lat_max) + pay."""
        dlon = self.w / self.olcek / self.k / 2 * (1 + pay)
        dlat = self.h / self.olcek / 2 * (1 + pay)
        return self.lon0 - dlon, self.lat0 - dlat, self.lon0 + dlon, self.lat0 + dlat


def ara_izdusum(a: dict, b: dict, t: float, w: int, h: int, k: float | None = None) -> Izdusum:
    """İki kamera arasında (merkez doğrusal, genişlik logaritmik) ara izdüşüm. k: sabit boylam katsayısı (taban
    bitmap'iyle aynı izdüşüm — kamera hareketi bitmap üzerinde benzerlik dönüşümü olur)."""
    lon = a["merkez"][0] + (b["merkez"][0] - a["merkez"][0]) * t
    lat = a["merkez"][1] + (b["merkez"][1] - a["merkez"][1]) * t
    gk = math.exp(math.log(a["genislik_km"]) + (math.log(b["genislik_km"]) - math.log(a["genislik_km"])) * t)
    return Izdusum((lon, lat), gk, w, h, k)
