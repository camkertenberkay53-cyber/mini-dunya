"""Faz-148: Görsel Zekâ 2 sahneleri için ortak parçalar (zemin, başlık, çip, kart, harita tabanı, anahtarlar)."""
from __future__ import annotations

import math
import os
from functools import lru_cache

import cairo
import numpy as np

from motor.anlatim import cizim as z

ANAHTARLAR = {   # tur → anahtar (varsayılan kapalı; örnekler onaylanınca açılır)
    "gorunmez": "GORUNMEZ_DUNYA", "alternatif": "ALTERNATIF_GELECEK", "akis": "CANLI_AKIS",
    "panel": "COK_OLCEK_PANEL", "zaman_katman": "ZAMAN_KATMANLARI", "strateji": "STRATEJI_LAB",
    "kayip_sehir": "KAYIP_SEHIR",
    "astronomi": "ASTRONOMI_SIM", "deprem_lab": "DEPREM_LAB", "sehir_katman": "SEHIR_KATMAN",   # Faz-149
    "fay3b": "FAY_3B", "sehir3b": "SEHIR_3B",   # Faz-151
}


def acik(tur: str) -> bool:
    return os.environ.get(ANAHTARLAR[tur], "0") == "1"


def zemin(ctx, w, h, ust=(0.04, 0.06, 0.10), alt=(0.0, 0.01, 0.03)):
    u_, a_ = z.zemin_renkleri(ust, alt, 0.02)
    g = cairo.LinearGradient(0, 0, 0, h)
    g.add_color_stop_rgb(0, *u_)
    g.add_color_stop_rgb(1, *a_)
    ctx.set_source(g)
    ctx.paint()


def baslik(ctx, sahne, t, metin, y_oran=None):
    if not metin:
        return
    u = sahne.u
    ys = z.yazi(z.buyuk(str(metin)), int(48 * u), "kalin", (1, 1, 1), en_genis=int(sahne.w * 0.9), golge=int(3 * u))
    y = sahne.h * (y_oran or (0.075 if sahne.dikey else 0.07))
    z.yuzey_ciz(ctx, ys, sahne.w / 2, y, z.cikis(z.aralik(t, 0.05, 0.4)))


def cip(ctx, x, y, metin, renk, u, boy=16, a=1.0):
    ys = z.yazi(metin, int(boy * u), "kalin", (0.05, 0.05, 0.08))
    cw, ch = ys.get_width() + 20 * u, ys.get_height() + 10 * u
    r = ch / 2
    ctx.new_sub_path()
    ctx.arc(x + cw - r, y + r, r, -math.pi / 2, math.pi / 2)
    ctx.arc(x + r, y + r, r, math.pi / 2, 3 * math.pi / 2)
    ctx.close_path()
    ctx.set_source_rgba(*renk, 0.95 * a)
    ctx.fill()
    z.yuzey_ciz(ctx, ys, x + cw / 2, y + ch / 2, a)
    return cw


def cipler(ctx, sahne, liste, y=None):
    """[(metin, renk)] — ortalanmış çip satırı."""
    u = sahne.u
    gen = [z.yazi(m, int(16 * u), "kalin", (0, 0, 0)).get_width() + 30 * u for m, _ in liste]
    x = sahne.w / 2 - sum(gen) / 2
    y = y if y is not None else sahne.h * (0.115 if sahne.dikey else 0.11)
    for (m, r), g_ in zip(liste, gen):
        cip(ctx, x, y, m, r, u)
        x += g_


MODEL = (1.0, 0.74, 0.30)
BELGE = (0.40, 0.85, 0.55)
VARSAYIM = (1.0, 0.55, 0.45)
TEMSILI = (0.70, 0.70, 0.80)
VERI = (0.55, 0.80, 1.0)


def satirlar(ctx, sahne, satir, y, boy=16, renk=(0.78, 0.82, 0.9), a=0.9):
    u = sahne.u
    for s in satir:
        ys = z.yazi(s, int(boy * u), "duz", renk, en_genis=int(sahne.w * 0.9))
        z.yuzey_ciz(ctx, ys, sahne.w / 2, y + ys.get_height() / 2, a)
        y += ys.get_height() + 5 * u
    return y


def yuzey(bgr: np.ndarray, alfa: np.ndarray | None = None) -> cairo.ImageSurface:
    h, w = bgr.shape[:2]
    a = np.full((h, w), 255, np.uint8) if alfa is None else alfa
    b = bgr.astype(np.uint16) * a[..., None] // 255   # önçarpımlı alfa
    buf = np.dstack([b.astype(np.uint8), a]).tobytes()
    return cairo.ImageSurface.create_for_data(bytearray(buf), cairo.FORMAT_ARGB32, w, h, w * 4)


@lru_cache(maxsize=8)
def kara_kirp(lon0, lat0, lon1, lat1, w, h) -> np.ndarray:
    """Eşdikdörtgen kara oranı (0..1), istenen kutuya kırpılıp boyutlandırılmış (Natural Earth 10m)."""
    import cv2
    from motor.anlatim import kure_sahnesi as ks
    k = ks.kara_orani()
    TH, TW = k.shape
    x0, x1 = int((lon0 + 180) / 360 * TW), int(math.ceil((lon1 + 180) / 360 * TW))
    y0, y1 = int((90 - lat1) / 180 * TH), int(math.ceil((90 - lat0) / 180 * TH))
    parca = k[max(0, y0):min(TH, y1), max(0, x0):min(TW, x1)].astype(np.float32)
    return cv2.resize(parca, (w, h), interpolation=cv2.INTER_LINEAR)


class Harita:
    """Basit eşdikdörtgen projeksiyon: (lon, lat) → kutu içi piksel."""

    def __init__(self, bolge, kutu):
        self.lon0, self.lat0, self.lon1, self.lat1 = bolge
        self.x, self.y, self.w, self.h = kutu

    def xy(self, lon, lat):
        return (self.x + (lon - self.lon0) / (self.lon1 - self.lon0) * self.w,
                self.y + (self.lat1 - lat) / (self.lat1 - self.lat0) * self.h)

    def taban(self, ctx, kara=(0.20, 0.22, 0.24), deniz=(0.05, 0.09, 0.15), kiyi=(0.55, 0.62, 0.7), cozunurluk=1.0):
        w, h = int(self.w * cozunurluk), int(self.h * cozunurluk)
        k = kara_kirp(self.lon0, self.lat0, self.lon1, self.lat1, w, h)
        renk = np.array(deniz[::-1]) * (1 - k[..., None]) + np.array(kara[::-1]) * k[..., None]
        kenar = np.clip(1 - np.abs(k - 0.5) * 2, 0, 1) ** 2
        renk = renk * (1 - kenar[..., None]) + np.array(kiyi[::-1]) * kenar[..., None]
        s = yuzey((np.clip(renk, 0, 1) * 255).astype(np.uint8))
        ctx.save()
        ctx.translate(self.x, self.y)
        ctx.scale(self.w / w, self.h / h)
        ctx.set_source_surface(s, 0, 0)
        ctx.paint()
        ctx.restore()


def yay(ctx, p0, p1, egim=0.25, ilerleme=1.0, adim=40):
    """İki nokta arası kavisli çizgi (ilerleme 0..1 kadarını çizer)."""
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    nx, ny = -(y1 - y0), (x1 - x0)
    cx, cy = mx + nx * egim, my + ny * egim
    n = max(2, int(adim * ilerleme))
    for i in range(n + 1):
        q = i / adim
        if q > ilerleme:
            break
        x = (1 - q) ** 2 * x0 + 2 * (1 - q) * q * cx + q * q * x1
        y = (1 - q) ** 2 * y0 + 2 * (1 - q) * q * cy + q * q * y1
        (ctx.move_to if i == 0 else ctx.line_to)(x, y)
    return cx, cy


# ------------------------------------------------------------------ istem + denetim (anahtarlı)
ISTEMLER = {
    "gorunmez": """- "tur": "gorunmez" — GÖRÜNMEYEN DÜNYA (Faz-148; gözle görülmeyeni fizikle çizer; videoda en çok 1):
  {"tur": "gorunmez", "model": "manyetik|ic_yapi|yolculuk", "baslik": "DÜNYAYI KORUYAN GÖRÜNMEZ KALKAN"} —
  manyetik: dipol alan çizgileri + Güneş rüzgârı + manyetopoz; ic_yapi: PREM katmanlarıyla kesit; yolculuk: uzaydan
  çekirdeğe. Değerleri kod verir; anlatımda yuvarlak söyle ('çekirdek yaklaşık 3.500 km yarıçaplı').""",
    "alternatif": """- "tur": "alternatif" — ALTERNATİF GELECEK (Faz-148; 'şu farklı olsaydı?' sorusunu aynı modeli farklı
  değerlerle koşturup yan yana gösterir): {"tur": "alternatif", "model": "eksen_egikligi|gun_uzunlugu", "baslik":
  "EKSEN EĞİKLİĞİ DEĞİŞSEYDİ?", "degerler": [0, 23.44, 45, 90]} — ekranda "MODEL HESABI / İKLİM DEĞİL" yazar; bunu
  kesin iklim tahmini gibi anlatma ('Güneş'ten gelen enerji böyle dağılırdı').""",
    "akis": """- "tur": "akis" — CANLI DÜNYA AKIŞI (Faz-148; GERÇEK veri): {"tur": "akis", "model": "ucus|nufus",
  "baslik": "DÜNYANIN HAVA YOLU AĞI", "odak": "IST"} — ucus: OpenFlights 2014 rota ağı (odak IATA kodu verilirse o
  merkezin bağlantıları sayılır); nufus: Natural Earth kent nüfusları. Rakamları ekrandaki veriyle aynı söyle.""",
    "panel": """- "tur": "panel" — ÇOK ÖLÇEKLİ EŞ ZAMANLI GÖRÜNTÜ (Faz-148; aynı olayın 2-3 ölçeği aynı anda):
  {"tur": "panel", "baslik": "BİR DEPREM ÜÇ ÖLÇEKTE", "paneller": [{"etiket": "Bölge", "tur": "fizik", "model":
  "deprem", ...}, {"etiket": "Deniz", "tur": "fizik", "model": "tsunami", ...}, {"etiket": "Gezegen içi", "tur":
  "gorunmez", "model": "ic_yapi"}]} — her panel geçerli bir sahne; videoda en çok 1.""",
    "zaman_katman": """- "tur": "zaman_katman" — ZAMAN KATMANLARI (Faz-148; aynı coğrafya, sabit kamera, yüzyıllar katman katman):
  {"tur": "zaman_katman", "baslik": "İSTANBUL KİMİN ELİNDEYDİ?", "bolge": [18, 34, 46, 47], "yillar": [1100, 1300,
  1400, 1500], "devletler": ["Bizans", "Osmanlı"], "odak": {"ad": "İstanbul", "lon": 28.98, "lat": 41.01,
  "sahipler": {"1100": "Bizans", "1453": "Osmanlı"}, "kaynak": "k2"}} — sınırlar tarihî veriden; odak sahipleri
  kaynak kartından (vermezsen veriden hesaplanır, belirsizse 'belirsiz' yazar).""",
    "strateji": """- "tur": "strateji" — STRATEJİ LABORATUVARI (Faz-148; sefer/savaş katman katman: arazi → ordular → ikmal →
  kararlar): {"tur": "strateji", "baslik": "...", "bolge": [batı, güney, doğu, kuzey], "taraflar": [{"ad": "Osmanlı",
  "renk": "#c0392b"}, ...], "ordular": [{"ad", "taraf": 0, "lon", "lat", "hedef": [lon, lat], "kanit":
  "belgeli|varsayim", "kaynak": "k1"}], "ikmal": [{"taraf", "yol": [[lon, lat], ...], "kanit", "kaynak"}],
  "kararlar": [{"metin", "lon", "lat", "kanit", "kaynak"}]} — HER öğede kanit ZORUNLU: belgeli yalnız kaynak kartıyla;
  yorum ve 'olsaydı' seçenekleri 'varsayim'. Ekranda kesin ayrışır.""",
    "sehir_katman": """- "tur": "sehir_katman" — KATMANLI ŞEHİR REKONSTRÜKSİYONU (Faz-149; aynı şehir dönem dönem; yapılar
  kaynak verisine göre yükselir/yıkılır/dönüşür; kesinlik 3 kademe ve tarih belirsizliği ekranda):
  {"tur": "sehir_katman", "sehir": "konstantinopolis", "baslik": "BİR ŞEHRİN 1300 YILI", "donemler": [330, 560,
  1200, 1453, 1500, 1620]} — paket dışı şehir YOK; anlatım dönemlerle aynı sırada ilerlesin.""",
    "kayip_sehir": """- "tur": "kayip_sehir" — KAYIP ŞEHİR REKONSTRÜKSİYONU (Faz-148; 2.5D eğik bakış, belgeli konumlar):
  {"tur": "kayip_sehir", "sehir": "konstantinopolis", "yil": 1450, "baslik": "1453'TE KONSTANTİNOPOLİS",
  "vurgu": ["Theodosius Kara Surları", "Ayasofya", "Galata Kulesi"]} — şehir paketleri: """,
    "astronomi": """- "tur": "astronomi" — ASTRONOMİK MEVSİM SİMÜLATÖRÜ (Faz-149; Güneş'in konumu hesaplanır, küre gerçek
  ışıkla aydınlanır, gece tarafında gerçek kent ışıkları): {"tur": "astronomi", "model": "gun|yil|karsilastirma",
  "baslik": "MEVSİMLER NASIL OLUŞUR?", "tarih": "06-21", "egimler": [23.44], "merkez": [30, 25]} — gun: o tarihte
  24 saat (gece-gündüz sınırı döner); yil: bir yıl akar (kutup gecesi/gündüzü); karsilastirma: 2-4 eğiklik aynı
  saatte yan yana. Gündüz süreleri ekranda hesaplanır; anlatımda yuvarlak söyle.""",
    "deprem_lab": """- "tur": "deprem_lab" — SENKRON DEPREM LABORATUVARI (Faz-149; tek kaynak tek saat: yer altı kesiti →
  yüzey haritası, altta sismogramlar): {"tur": "deprem_lab", "baslik": "...", "buyukluk": 7.4, "derinlik_km": 15,
  "istasyonlar": [{"ad": "İstanbul", "mesafe_km": 90, "yon": 290}], "kaynak": "k2"} — 1-4 istasyon; büyüklük,
  derinlik ve mesafeler KAYNAK KARTINDAN; varış süreleri ve kırılma uzunluğu kodla hesaplanır (model, kesin değil).""",
    "fay3b": """- "tur": "fay3b" — 3B FAY KIRILMASI (Faz-151; fay düzlemi, kırılma cephesi, kayma dağılımı, zemin büyütmesi;
  dikey veri kartları): {"tur": "fay3b", "baslik": "...", "buyukluk": 7.4, "derinlik_km": 15, "yon": "iki|tek",
  "gozlenen": {"kirilma_km": 145, "kayma_m": 5, "kaynak": "k2"}, "zeminler": [{"ad": "Adapazarı ovası", "vs": 250,
  "x_km": -30}], "kaynak": "k1"} — kırılma uzunluğu/kayma Wells & Coppersmith ile HESAPLANIR; gözlenen değer
  kaynak kartıyla verilirse ÖLÇÜLMÜŞ olarak yanında gösterilir. Büyüklük 5,5-9.""",
    "sehir3b": """- "tur": "sehir3b" — TARİHÎ ŞEHİR ZAMAN MAKİNESİ 3B (Faz-151; perspektif kamera, surlar/kuleler/kapılar,
  anıtlar ölçülü, mahalle dokusu temsilî; dönemler aynı noktadan karşılaştırılır):
  {"tur": "sehir3b", "sehir": "konstantinopolis", "baslik": "KONSTANTİNOPOLİS: 1300 YIL", "donemler": [330, 560,
  1200, 1453, 1500, 1620], "yakin": "Ayasofya"} — paket dışı şehir yok; uzun videoda 20-30 sn ayır.""",
}
KANAL_TURLERI = {"dunya": ("gorunmez", "alternatif", "akis", "panel", "astronomi", "deprem_lab", "fay3b"),
                 "tarih": ("zaman_katman", "strateji", "kayip_sehir", "sehir_katman", "sehir3b")}


IMZA = {   # kanalın imza teknikleri (kullanıcı kararı 17 Aralık: yeni tekniklerle videolar öncelikli)
    "dunya": [("teleskop", "OLCEK_TELESKOP"), ("fizik", "FIZIK_SIM"), ("gorunmez", "GORUNMEZ_DUNYA"),
              ("alternatif", "ALTERNATIF_GELECEK"), ("akis", "CANLI_AKIS"), ("panel", "COK_OLCEK_PANEL"),
              ("astronomi", "ASTRONOMI_SIM"), ("deprem_lab", "DEPREM_LAB"), ("fay3b", "FAY_3B")],
    "tarih": [("nehir", "GUC_NEHRI"), ("zaman_katman", "ZAMAN_KATMANLARI"), ("strateji", "STRATEJI_LAB"),
              ("kayip_sehir", "KAYIP_SEHIR"), ("sehir_katman", "SEHIR_KATMAN"), ("sehir3b", "SEHIR_3B")],
}


def imza_acik(kanal: str) -> list[str]:
    return [t for t, a in IMZA[kanal] if os.environ.get(a, "0") == "1"]


def imza_en_az(bicim: str, bolum_mu: bool = False, kanal: str = "tarih") -> int:
    # Faz-155 (kullanıcı: "düz haritalar görmek istemiyorum"): Shorts ve her bölümde en az 2, tek parça uzunda 4.
    # Faz-158 (kullanıcı: "Bilgi Topu'nda geliştirdiğimiz özellikler daha çok olsun"): Bilgi Topu Shorts'ta en az 3.
    if kanal == "dunya":
        return 3 if (bicim == "shorts" or bolum_mu) else 5
    return 2 if (bicim == "shorts" or bolum_mu) else 4


DUZ_TURLER = ("harita", "dunya")   # imza tekniği olmayan düz harita / küre sahneleri


def duz_en_cok(bicim: str, bolum_mu: bool = False, kanal: str = "tarih") -> int:
    if kanal == "dunya":
        return 2 if bicim == "shorts" else (2 if bolum_mu else 4)
    return 2 if bicim == "shorts" else (3 if bolum_mu else 5)


def oncelik(kanal: str) -> str:
    from motor.studyo.konu_kurali import ISTEM_KURALI
    acik_ = imza_acik(kanal)
    if not acik_:
        return "\n" + ISTEM_KURALI
    return ISTEM_KURALI + "\n" + ("İMZA TEKNİKLERİ ZORUNLU (kullanıcı kararı: iki kanalda bütün Shorts ve uzun videolar bu tekniklerle "
            "üretilir): Tarih Sahnesi'nde her Shorts'ta ve uzun videonun her bölümünde en az 2 (tek parça uzunda 4); "
            "Bilgi Topu'nda en az 3 (tek parça uzunda 5) imza "
            "sahnesi kullan; DÜZ HARİTA ('harita' / 'dunya') Shorts'ta en çok 2 (kanca dahil), bölümde en çok 3 — "
            "kullanıcı düz harita görmek istemiyor. İmza teknikleri: " + ", ".join(f'"{t}"' for t in acik_) + ". Konuya en uyanı seç, videonun en çarpıcı anına "
            "koy; değerleri kaynak kartlarından ya da imza sahnesinin kendi kataloğundan/verisinden al. MECAZ YASAK: "
            "bilim sahnesi (gorunmez / astronomi / deprem_lab / fay3b) yalnız o fiziksel konu GERÇEKTEN anlatılıyorsa "
            "kullanılır — ör. savunma bütçesi için 'manyetik kalkan' YANLIŞ; o durumda akis / panel / alternatif / "
            "teleskop gibi konuya uyanı seç. strateji bölgesi en az ~3°×2° (kale/şehir tek başına değil, çevresiyle).")


def imza_denetle(sahneler_: list[dict], bicim: str, kanal: str, bolum_mu: bool = False) -> list[str]:
    """Faz-150: imza sahnesi zorunluluğu (açık teknik varsa)."""
    acik_ = imza_acik(kanal)
    if not acik_:
        return []
    n = sum(1 for s_ in sahneler_ if s_.get("tur") in acik_
            or (s_.get("tur") == "panel" and any(p.get("tur") in acik_ for p in s_.get("paneller") or [])))
    gerek = imza_en_az(bicim, bolum_mu, kanal)
    h = []
    if n < gerek:
        h.append(f"imza tekniği eksik: {n} var, en az {gerek} gerekli — konuya uyan birini ekle: " + ", ".join(acik_))
    duz = sum(1 for s_ in sahneler_ if s_.get("tur") in DUZ_TURLER)
    if duz > duz_en_cok(bicim, bolum_mu, kanal):
        h.append(f"düz harita fazla: {duz} düz harita/küre sahnesi var, en çok {duz_en_cok(bicim, bolum_mu, kanal)} — "
                 "fazlasını imza tekniğine çevir (aynı anlatım; ör. sefer → strateji, sınır değişimi → zaman_katman, "
                 "güç karşılaştırması → nehir)")
    return h


def imza_sorunu(hatalar: list[str]) -> bool:
    return any(str(x).startswith(("imza tekniği eksik", "düz harita fazla")) for x in hatalar or [])


def imza_eksik_mi(hatalar: list[str]) -> bool:
    return any(str(x).startswith("imza tekniği eksik") for x in hatalar or [])


def imza_yedek_tarih_hepsi(sahneler_: list[dict], gerek: int, yil_varsayilan: int = 1500) -> list[str]:
    """Faz-155: imza sayısı 'gerek'e ulaşana kadar (en çok 2 çevirme) yedek uygular."""
    notlar = []
    for _ in range(2):
        acik_ = imza_acik("tarih")
        n = sum(1 for s_ in sahneler_ if s_.get("tur") in acik_)
        if n >= gerek:
            break
        var_zk = any(s_.get("tur") == "zaman_katman" for s_ in sahneler_)
        not_ = (imza_yedek_nehir(sahneler_, yil_varsayilan) if var_zk else None) \
            or (None if var_zk else imza_yedek_tarih(sahneler_, yil_varsayilan, tek=False)) \
            or imza_yedek_nehir(sahneler_, yil_varsayilan)
        if not not_:
            break
        notlar.append(not_)
    return notlar


def imza_yedek_nehir(sahneler_: list[dict], yil_varsayilan: int = 1500) -> str | None:
    """Faz-155: ara harita sahnesi → GÜÇ NEHRİ (tarafların yüzölçümü yüzyıllar boyunca; sınır verisinden).
    Yalnız sınır verisi bulunan en az 2 taraf varsa uygulanır; anlatım korunur."""
    if "nehir" not in imza_acik("tarih") or any(s_.get("tur") == "nehir" for s_ in sahneler_):
        return None
    adaylar = [(i, s_) for i, s_ in enumerate(sahneler_) if s_.get("tur") == "harita" and i > 0]
    if not adaylar:
        return None
    i, s_ = adaylar[-1]
    try:
        yil = int(s_.get("yil") or yil_varsayilan)
    except (TypeError, ValueError):
        yil = yil_varsayilan
    y0, y1 = yil - 150, yil + 150
    adlar = []
    for h_ in [x for x in sahneler_ if x.get("tur") == "harita"]:
        for d in h_.get("devletler") or []:
            ad = str(d.get("ad") if isinstance(d, dict) else d).strip()
            if ad and ad not in adlar:
                adlar.append(ad)
    try:
        from motor.anlatim import guc_nehri as _gn
        adlar = [a for a in adlar if _gn.alan_serisi(a, y0, y1)][:4]
    except Exception:   # noqa: BLE001
        return None
    if len(adlar) < 2:
        return None
    sahneler_[i] = {"tur": "nehir", "baslik": "GÜÇ DENGESİ: " + " · ".join(a.upper() for a in adlar[:3]),
                    "yil_bas": y0, "yil_son": y1, "gosterge": "alan", "devletler": adlar,
                    "anlatim": s_.get("anlatim") or [], "_imza_yedek": True}
    return f"imza yedeği: sahne {i + 1} (harita) → nehir {adlar}"


def imza_yedek_tarih(sahneler_: list[dict], yil_varsayilan: int = 1500, tek: bool = True) -> str | None:
    """Faz-153: Gemini iki turda da imza sahnesi eklemediyse (Tarih kanalı) en geniş açılı ara harita sahnesi
    ZAMAN KATMANLARI'na çevrilir: aynı bölge, sabit kamera, yüzyıllar. Sınırlar tarihî veriden çizilir; odak/sahip
    iddiası EKLENMEZ (uydurma yok). Anlatım korunur. Değişiklik notu döner, uygun sahne yoksa None."""
    if "zaman_katman" not in imza_acik("tarih"):
        return None
    adaylar = [(i, s_) for i, s_ in enumerate(sahneler_) if s_.get("tur") == "harita" and i > 0
               and isinstance(s_.get("kamera"), dict) and (s_["kamera"].get("merkez") or [None])[0] is not None]
    if not adaylar and tek:
        adaylar = [(i, s_) for i, s_ in enumerate(sahneler_) if s_.get("tur") == "harita"
                   and isinstance(s_.get("kamera"), dict) and s_["kamera"].get("merkez")]
    if not adaylar:
        return None
    i, s_ = max(adaylar, key=lambda a: (float(a[1]["kamera"].get("genislik_km") or 0), a[0]))
    k = s_["kamera"]
    try:
        lon, lat = float(k["merkez"][0]), float(k["merkez"][1])
        gen = min(max(float(k.get("genislik_km") or 1600), 900.0), 4200.0)
        yil = int(s_.get("yil") or yil_varsayilan)
    except (TypeError, ValueError, IndexError, KeyError):
        return None
    import math as _m
    dy = gen / 111.0 * 0.5
    dx = dy / max(_m.cos(_m.radians(lat)), 0.3)
    devletler = []
    for h_ in [s_] + [x for x in sahneler_ if x.get("tur") == "harita"]:   # tüm haritalardaki taraflar (rakipler dahil)
        for d in h_.get("devletler") or []:
            ad = str(d.get("ad") if isinstance(d, dict) else d).strip()
            if ad and ad not in devletler:
                devletler.append(ad)
    devletler = devletler[:4]
    yeni = {"tur": "zaman_katman", "baslik": "AYNI TOPRAK, FARKLI YÜZYILLAR",
            "bolge": [round(lon - dx, 2), round(lat - dy, 2), round(lon + dx, 2), round(lat + dy, 2)],
            "yillar": sorted({yil - 200, yil - 100, yil, yil + 100}), "devletler": devletler,
            "anlatim": s_.get("anlatim") or [], "_imza_yedek": True}
    sahneler_[i] = yeni
    return f"imza yedeği: sahne {i + 1} (harita) → zaman_katman {yeni['yillar']}"


def istem(kanal: str) -> str:
    parca = [oncelik(kanal)] if oncelik(kanal) else []
    for tur in KANAL_TURLERI[kanal]:
        if acik(tur):
            metin = ISTEMLER[tur]
            if tur == "kayip_sehir":
                from motor.anlatim import kayip_sehir as ks
                p = ks.paketler()
                metin += "; ".join(f"{k} (yapılar: " + ", ".join(y["ad"] for y in v["yapilar"] + v["surlar"]) + ")"
                                   for k, v in p.items()) + ". Paket dışı şehir YOK."
            parca.append(metin)
    return "\n".join(parca)


KONU_ANAHTAR = {   # Faz-153: bilim imzaları mecaz olamaz — sahne anlatımı gerçekten o fiziksel konuyu anlatmalı
    "gorunmez:manyetik": ("manyet", "güneş rüzg", "kutup ışı", "aurora", "radyasyon", "pusula", "kozmik", "parçacık"),
    "gorunmez:ic_yapi": ("çekirdek", "manto", "kabuk", "iç yapı", "magma", "sismik", "katman", "derinlik"),
    "astronomi": ("güneş", "gündüz", "gece", "mevsim", "ekinoks", "gündönüm", "yörünge", "eksen", "doğ", "bat",
                  "saat", "ay ", "yıldız", "gezegen"),
    "alternatif": ("eksen", "eğik", "mevsim", "gün uzun", "güneş", "yörünge", "dönme", "iklim"),
    "deprem_lab": ("deprem", "fay", "sarsıntı", "büyüklü", "sismik", "kırıl", "artçı"),
    "fay3b": ("deprem", "fay", "sarsıntı", "büyüklü", "sismik", "kırıl", "zemin"),
}


def _kucuk(m: str) -> str:
    return str(m).replace("I", "ı").replace("İ", "i").lower()


def konu_uyumu(s_: dict) -> str | None:
    t_ = s_.get("tur")
    if t_ == "gorunmez":
        model = s_.get("model") or "manyetik"
        anahtar = KONU_ANAHTAR["gorunmez:ic_yapi"] + KONU_ANAHTAR["gorunmez:manyetik"] if model == "yolculuk" \
            else KONU_ANAHTAR.get(f"gorunmez:{model}", KONU_ANAHTAR["gorunmez:manyetik"])
    elif t_ in KONU_ANAHTAR:
        anahtar = KONU_ANAHTAR[t_]
    else:
        return None
    metin = _kucuk(" ".join(str(c.get("metin") or "") for c in s_.get("anlatim") or []) + " " + str(s_.get("baslik") or ""))
    if not metin.strip() or any(a in metin for a in anahtar):
        return None
    return (f"'{t_}' sahnesi anlatımla ilgisiz (mecaz kullanım yasak: ör. savunma bütçesi için manyetik kalkan) — "
            "bu sahneyi konuya gerçekten uyan bir imza türüne çevir (akis / panel / alternatif / teleskop ...)")


def denetle(sahneler_: list[dict], kimlikler: set) -> list[str]:
    from motor.anlatim import deprem_lab, fay3b, sehir_katman, strateji
    h = strateji.denetle(sahneler_, kimlikler) + deprem_lab.denetle(sahneler_, kimlikler) + \
        sehir_katman.denetle(sahneler_, kimlikler) + fay3b.denetle(sahneler_, kimlikler)
    for i, s_ in enumerate(sahneler_, 1):
        if s_.get("tur") == "sehir3b":
            from motor.anlatim import kayip_sehir as _ks
            if str(s_.get("sehir")) not in _ks.paketler():
                h.append(f"sahne {i}: sehir3b '{s_.get('sehir')}' paketi yok")
    for i, s_ in enumerate(sahneler_, 1):
        t_ = s_.get("tur")
        uy = konu_uyumu(s_)
        if uy:
            h.append(f"sahne {i}: {uy}")
        if t_ == "nehir" and not s_.get("veri"):   # Faz-154: veri bulunmayan devletler sessizce düşüyordu
            try:
                from motor.anlatim import guc_nehri as _gn
                y0, y1 = int(s_.get("yil_bas") or 0), int(s_.get("yil_son") or 0)
                adlar = [str(d.get("ad") if isinstance(d, dict) else d) for d in s_.get("devletler") or []]
                var = [a for a in adlar if _gn.alan_serisi(a, y0, y1)]
                if len(var) < 2:
                    yok = [a for a in adlar if a not in var]
                    h.append(f"sahne {i}: nehir — sınır verisi yalnız {var or 'hiçbiri'} için var ({', '.join(yok)} "
                             "verisi yok); veri bulunan en az 2 devlet ver (kısa ad dene: 'Tang', 'Bizans') ya da "
                             "'veri' ile kaynak kartından değer ver")
            except Exception:   # noqa: BLE001 — veri okunamazsa kapı karışmaz
                pass
        if t_ == "zaman_katman":
            try:   # Faz-160: veri dilimleri (1300, 1400 …) — istenen yıllar tek dilime düşerse sahne değişim göstermez
                from motor.anlatim import cografya as _cg
                dilim = {_cg.hb_yili(int(y)) for y in s_.get("yillar") or [] if str(y).lstrip("-").isdigit()}
                if len(dilim) < 2:
                    h.append(f"sahne {i}: zaman katmanı yılları tek veri dilimine düşüyor ({sorted(dilim)}) — "
                             f"en az iki farklı dilim seç (kullanılabilir: {', '.join(map(str, _cg.HB_YILLAR[-26:]))})")
            except (TypeError, ValueError):
                pass
            od = s_.get("odak") or {}
            if od.get("sahipler") and od.get("kaynak") not in kimlikler:
                h.append(f"sahne {i}: zaman katmanı odak sahipleri kaynak kartı olmadan — 'kaynak' ver ya da sahipleri sil")
        elif t_ == "kayip_sehir":
            from motor.anlatim import kayip_sehir as ks
            p = ks.paketler().get(str(s_.get("sehir")))
            if not p:
                h.append(f"sahne {i}: kayıp şehir '{s_.get('sehir')}' paketi yok (yalnız: {', '.join(ks.paketler())})")
            else:
                adlar = {y["ad"] for y in p["yapilar"] + p["surlar"]}
                yanlis = [v for v in s_.get("vurgu") or [] if v not in adlar]
                if yanlis:
                    h.append(f"sahne {i}: kayıp şehirde bilinmeyen yapı {yanlis[:3]} — yalnız paketteki adlar")
        elif t_ == "panel":
            if not 2 <= len(s_.get("paneller") or []) <= 4:
                h.append(f"sahne {i}: panel sahnesi 2-4 panel ister")
            h += [f"sahne {i}/panel: {x}" for x in denetle(s_.get("paneller") or [], kimlikler)]
    return h
