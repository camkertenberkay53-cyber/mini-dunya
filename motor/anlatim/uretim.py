"""Faz-81 — "anlatım" üretim hattı: hareketli harita + infografik + dönem görseli ağırlıklı tarih videoları.

  python3 -m motor.anlatim.uretim uret --konu "Mısır Seferi" --mod shorts|uzun --kimlik K --is /tmp/is --cikti /tmp/c

Akış (her adım mevcut parçaları kullanır):
  1. Araştırma: otonom_uret.havuz_kur + kartlar_kur (doğrulanmış/tartışmalı kartlar; kaynaklı)
  2. Senaryo: Gemini → sahne listesi (her sahne: görsel tarif + anlatım cümleleri + kart kimlikleri). Kapı: sayı/yıl
     içeren cümle kart göstermeli; kart kimlikleri araştırmada olmalı; süre hedefi; sahne türleri geçerli. Bir kez onarım.
  3. Sahne kurulumu: coğrafya çözülemeyen öğe (bilinmeyen şehir/devlet) ATILIR ve rapora yazılır (uydurulmaz).
  4. Dönem görselleri: Gemini görsel (ai_gorsel) — olmazsa sahne bir önceki harita sahnesiyle sürer (raporlanır).
  5. Seslendirme: seslendirme.olc (Gemini TTS; yedek Edge → Piper) → cümle süreleri → sahne süreleri.
  6. Görüntü: anlatim.video (CPU) → ses: anlatım + kodla üretilen müzik yatağı (ducking) → loudnorm.
  7. Altyazı (Shorts gömülü, uzun SRT), kapak (uzun), yayın sözleşmesi: otonom_kurgu_<kimlik>.json + senaryo/konu.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

KOK = Path(__file__).resolve().parents[2]
# Faz-127: Shorts 45-75 sn — rakip analizi (Haritalogy: 1,5 ayda 22 bin abone; Shorts'ları 56-102 sn): uzunluk
# değil, sıkı yapı (numaralı sebepler + sürekli hareket) izlenme tutuyor. Faz-126'daki 32-48 sn geri alındı.
# Faz-132 (masraf): Shorts'ta en çok 3 AI resmi (önceden 10). Resimli Tarih Sahnesi Shorts'ları 21-24 TL'ye çıkıyordu
# (resim başına ~2 TL); harita/fotoğraf/uydu katmanları (ücretsiz) görsel çeşitliliği zaten sağlıyor.
BICIM = {"shorts": {"w": 1080, "h": 1920, "hedef_sn": (45, 75), "kelime": (100, 160), "sahne": (8, 14), "ai_gorsel": 3},
         # Faz-130 (kullanıcı kararı): uzun video 10-12 dk (önceden 14-21 dk). İzleyici ~2 dk'da çıkıyordu; 22 dk'lık
         # videoda bu %10 izlenme oranı demek (algoritma cezası) ve maliyet 2,3 kat. 8 dk üstü → ara reklam hakkı korunur.
         "uzun": {"w": 1920, "h": 1080, "hedef_sn": (600, 740), "kelime": (1350, 1600), "sahne": (40, 70), "ai_gorsel": 32}}
# Faz-82: kurgu düzeni — anlatım süresinin (kelime) yarısı dönem resmi (kanca + 'gorsel'), yarısı harita; kart/zaman/
# karşılaştırma/alıntı gibi infografikler en çok %15 (harita payından düşer). Shorts ve uzun için aynı kural.
DUZEN = {"gorsel": (0.40, 0.60), "harita": (0.30, 0.60), "infografik": (0.0, 0.18)}
# Faz-84: sinematik hikâye düzeni (referans: hikâye anlatan, neredeyse tamamı sahne olan Shorts) — harita yalnız
# "nerede" anları için. Shorts: sahne %70-90, harita %10-30; uzun: sahne %55-80, harita %15-40.
# Faz-90 (kullanıcı kararı, kalıcı plan): harita %60, hareketli dönem resmi %20, fal video %20 — Shorts ve uzun aynı.
# 'gorsel' payı = resim + video (%40); videonun ekran payı klip.KLIP_ORANI (%20).
DUZEN_BICIM = {"shorts": {"gorsel": (0.30, 0.48), "harita": (0.52, 0.70), "infografik": (0.0, 0.06)},
               "uzun": {"gorsel": (0.30, 0.48), "harita": (0.52, 0.70), "infografik": (0.0, 0.06)}}
GORSEL_TURLERI = ("kanca", "gorsel")
# Uzunda resim çok olduğundan kanca dışındakiler ekonomik modelle (lite ~$0.034); Shorts'ta hepsi en iyi modelle.
EKONOMIK_MODEL = {"uzun": True, "shorts": "hepsi"}   # Faz-84b: Shorts'ta kanca dahil ekonomik model (maliyet)   # Faz-84: kanca en iyi model, diğerleri ekonomik
FPS = 30
CUMLE_ARASI = 0.12   # Faz-84: parçalı seslendirmede cümle sonu duraklaması zaten sesin içinde
IKON_ATIF = "Simge yazarları: Lorc, Delapouite ve diğerleri. Yazı tipleri: Cardo, Poppins (OFL)."
SAHNE_TURLERI = ("kanca", "harita", "kart", "zaman", "karsilastirma", "gorsel", "alinti", "dunya", "nokta", "olcek", "yazi",
                 "arsiv", "kure", "nehir", "teleskop", "fizik",
                 "gorunmez", "alternatif", "akis", "panel", "zaman_katman", "strateji", "kayip_sehir",
                 "astronomi", "deprem_lab", "sehir_katman", "fay3b", "sehir3b")


def log(m: str) -> None:
    print(f"[anlatim] {m}", flush=True)


class AnlatimHatasi(Exception):
    def __init__(self, asama: str, mesaj: str):
        super().__init__(f"{asama}: {mesaj}")
        self.asama = asama


# ====================================================================== senaryo

def tarz() -> str:
    """Faz-89: 'karma' (harita + dönem resmi + video klip) ya da 'harita' (YALNIZ hareketli harita — düşük maliyet:
    yalnız senaryo + seslendirme). ANLATIM_TARZ ortam değişkeni."""
    return (os.environ.get("ANLATIM_TARZ") or "karma").lower()


def dunya_istemi(konu: str, ara: dict, bicim: str, bolum: dict | None = None, taslak: list | None = None) -> str:
    from motor.anlatim import dunya_istem
    ek = cesitlilik_istemi(konu, bicim) if (bicim == "shorts" or (bolum or {}).get("no") in (None, 1, "1")) else ""
    return dunya_istem.istem(konu, ara, bicim, ek + "\n\n" + GORSEL_CESITLILIK, bolum, taslak)


def dunya_denetle(sahneler: list[dict], bicim: str) -> list[str]:
    from motor.anlatim import dunya_istem
    return dunya_istem.denetle(sahneler, bicim)


GORSEL_CESITLILIK = """GÖRSEL ÇEŞİTLİLİK (her video farklı görünmeli; tekrar eden görüntü izleyiciyi kaçırır):
- Kamera her sahnede FARKLI bir kadraj kursun: ölçeği değiştir (kıta ~6000 km → bölge ~1500 km → şehir ~300 km), ya
  da başka bir yere geç. Aynı merkez ve aynı ölçek iki sahneden fazla art arda GELMEZ.
- Aynı efekt/kart türü (belge, damga, bilgi kartı, büyük yazı) art arda iki sahnede kullanılmaz; 'belge' Shorts'ta en
  çok 1, uzun videoda en çok 3 kez.
- Kamera hareketini çeşitlendir: yakınlaşma, uzaklaşma, kayma (kamera_son ile); hepsi aynı yöne gitmesin.

""" + __import__("motor.anlatim.anlamsal", fromlist=["ISTEM"]).ISTEM


def kadraj(s: dict) -> tuple[float, float, float] | None:
    """Faz-134: sahnenin son kamera kadrajı (boylam, enlem, genişlik km) — tekrar denetimi için."""
    k = s.get("kamera_son") or (s.get("kamera") or {}).get("son") or s.get("kamera") or {}
    m, g = k.get("merkez"), k.get("genislik_km")
    try:
        return float(m[0]), float(m[1]), float(g)
    except (TypeError, ValueError, IndexError, KeyError):
        return None


def kadraj_tekrari(sahneler: list[dict]) -> list[str]:
    """Aynı kadraj (merkez ~1,5° ve genişlik ±%35 içinde) üç sahne art arda → hata; 'belge' art arda → hata."""
    h, seri, onceki = [], 1, None
    for i, s in enumerate(sahneler, 1):
        k = kadraj(s)
        if k and onceki and abs(k[0] - onceki[0]) < 1.5 and abs(k[1] - onceki[1]) < 1.5 \
                and 0.65 < k[2] / max(1.0, onceki[2]) < 1.55:
            seri += 1
            if seri == 3:
                h.append(f"sahne {i}: aynı kadraj üç sahne art arda ({k[2]:.0f} km, {k[1]:.1f}°K {k[0]:.1f}°D) — "
                         "ölçeği değiştir ya da başka yere geç (GÖRSEL ÇEŞİTLİLİK)")
        else:
            seri = 1
        onceki = k or onceki
        if i > 1 and s.get("belge") and sahneler[i - 2].get("belge"):
            h.append(f"sahne {i}: 'belge' art arda iki sahnede — birini başka bir öğeyle değiştir")
    return h


# Faz-135: GÖRSEL HAFIZA — her videonun görsel imzası (sahne jetonları dizisi) durum kaydına yazılır; yeni senaryo
# son videoların imzalarıyla karşılaştırılır. Yalnız renk/yakınlık değişimi yeni sahne sayılmaz: jeton = sahne türü +
# baskın anlatım öğesi (ör. 'harita:savas', 'dunya:ordular', 'zaman', 'kart').
# ayırt edici öğeler önce; her sahnede bulunan genel öğeler (ülkeler, işaretler) en sonda
OGE_SIRASI = ("akis", "savas", "kusatma", "buyume", "ticaret", "alan_goster", "ordular", "isgal", "belge", "foto", "yakin",
              "damga", "toplar", "bilgi_karti", "buyuk_yazi", "sayac", "rotalar", "isaretler", "ulkeler")
HAFIZA_SON = 10
HAFIZA_BENZERLIK_ESIGI = 0.70


def sahne_jetonu(s: dict) -> str:
    oge = next((k for k in OGE_SIRASI if s.get(k)), None)
    return f"{s.get('tur')}:{oge}" if oge else str(s.get("tur"))


def gorsel_imza(sen: dict) -> list[str]:
    return [sahne_jetonu(s) for s in sen.get("sahneler") or []]


def _ikili(imza: list[str]) -> set:
    return {(a, b) for a, b in zip(imza, imza[1:])} | {(x,) for x in imza}


def imza_benzerligi(a: list[str], b: list[str]) -> float:
    x, y = _ikili(a), _ikili(b)
    return len(x & y) / max(1, len(x | y))


def hafiza_denetle(sen: dict, durum_yolu: Path | None = None) -> list[str]:
    """Son HAFIZA_SON videonun imzasına fazla benzeyen sahne dizilimi → onarım."""
    yol = Path(durum_yolu or os.environ.get("YAYIN_DURUM") or "yayin/durum.json")
    try:
        durum = json.loads(yol.read_text()) if yol.exists() else {}
    except (OSError, ValueError):
        return []
    yeni = gorsel_imza(sen)
    if len(yeni) < 4:
        return []
    eski = [(k, v["gorsel_imza"]) for k, v in sorted(durum.items(), key=lambda kv: str(kv[1].get("guncelleme")))
            if isinstance(v, dict) and v.get("gorsel_imza")][-HAFIZA_SON:]
    en, hangi = 0.0, ""
    for k, im in eski:
        o = imza_benzerligi(yeni, im)
        if o > en:
            en, hangi = o, k
    if en >= HAFIZA_BENZERLIK_ESIGI:
        return [f"görsel hafıza: sahne dizilimi önceki bir videoya %{en * 100:.0f} benziyor ({hangi[2:12]}) — "
                "sahne türlerini ve sırasını değiştir; aynı anlatım öğelerini aynı sırayla kullanma"]
    # Faz-138: çok katmanlı karşılaştırma (sahne dizilimi + animasyon öğeleri + kamera dili)
    from motor.anlatim import ozgunluk as oz
    k = oz.kimlik(sen)
    en, hangi, katman = 0.0, "", {}
    for kk, v in [(kk, v) for kk, v in durum.items() if isinstance(v, dict) and v.get("gorsel_kimlik")][-HAFIZA_SON:]:
        e = v["gorsel_kimlik"]
        b = {"sahne": oz._dizi(k["sahne"], e.get("sahne")), "animasyon": oz._jaccard(k["animasyon"], e.get("animasyon")),
             "kamera": oz._dizi(k["kamera"], e.get("kamera"))}
        t = 0.45 * b["sahne"] + 0.30 * b["animasyon"] + 0.25 * b["kamera"]
        if t > en:
            en, hangi, katman = t, kk, b
    if en >= HAFIZA_BENZERLIK_ESIGI:
        ad = {"sahne": "sahne dizilimi", "animasyon": "animasyon öğeleri", "kamera": "kamera hareketleri"}
        yuksek = [f"{ad[x]} %{v * 100:.0f}" for x, v in sorted(katman.items(), key=lambda kv: -kv[1]) if v >= 0.6]
        return [f"görsel hafıza: önceki bir videoya %{en * 100:.0f} benziyor ({hangi[2:12]}; {', '.join(yuksek)}) — "
                "farklı animasyon öğeleri ve farklı kamera hareketleri (yaklaş/uzaklaş/kay) kullan, sırayı değiştir"]
    return []


def gorselsiz() -> bool:
    """Faz-96: resim/klip üretilmeyen (yalnız ses maliyetli) biçimler: 'harita' ve 'dunya' (Ya Olsaydı / Dünyanın En)."""
    return tarz() in ("harita", "dunya")


def dil() -> str:
    from motor.anlatim.cizim import dil as _d
    return _d()


def dil_yonergesi() -> str:
    from motor.anlatim.cizim import dil
    if dil() != "en":
        return ""
    return ("\nLANGUAGE: Write EVERYTHING the viewer sees or hears in ENGLISH — narration ('metin'), 'baslik', "
            "'aciklama', 'kanca_yazi', bölüm adları, 'etiket' values, state/city/route names (English exonyms, e.g. "
            "'Constantinople', 'Ottoman Empire'). Numbers in English format (60,000; 24 August 1516). The JSON keys "
            "stay exactly as specified.\n")


HARITA_YALNIZ = """HARİTA AĞIRLIKLI FORMAT (Faz-135: yalnız harita değil — her video farklı görünmeli). Resim ('kanca', 'gorsel',
madalyon) YOK; bunun yerine haritanın yanında ücretsiz anlatım sahneleri: 'zaman' (zaman çizelgesi), 'karsilastirma'
(sayı/güç karşılaştırması), 'kart' (kurum/sistem/ordu yapısı, simgeli maddeler), 'alinti' (birincil kaynaktan söz,
ferman, kitabe). İlk sahne 'harita': "kanca_yazi" (ekranda büyük çıkan 3-6 kelimelik merak cümlesi) ve
"kure_acilis": true taşır. Harita sahneleri farklı ve hareketli: sınır büyümesi (buyume), savaş (savas), kuşatma
(kusatma), sefer rotası, ticaret yolu, devlet karşılaştırması (alan_goster).
SAHNE KARIŞIMI ZORUNLU: sahnelerin en çok %60'ı (uzunda %50'si) harita; Shorts'ta en az 3, uzunda en az 4 farklı
sahne türü. Hangi türün nerede kullanılacağını İÇERİK belirler: tarih/sıra → zaman, sayı/güç → karsilastirma,
kurum/düzen → kart, tarihî söz → alinti, yer/hareket → harita, KİŞİ/ESER/BELGE → arsiv. Her videoda aynı sırayı
kullanma.
ARŞİV SAHNESİ (Faz-137 — kanalı belgesel yapan tür; Shorts'ta 1-2, uzunda 3-6): gerçek tarihî eser — padişah/komutan
portresi, Osmanlı minyatürü, ferman/antlaşma metni, gravür, eski harita. {"tur": "arsiv", "ara": "<Wikimedia Commons
İngilizce arama: kişi/eser + sanatçı/yıl, ör. 'Mehmed II portrait Gentile Bellini', 'Siege of Vienna 1529
Ottoman miniature', 'Treaty of Karlowitz 1699 document'>", "tip": "portre|minyatur|belge|gravur|harita",
"baslik": "FATİH SULTAN MEHMET", "alt": "Gentile Bellini, 1480"}. Yalnız 1900 öncesi kişi/olay (eser kamu malı
olmalı); 'alt' eserin gerçek sanatçısı/tarihi ya da belgenin gerçek adı — bilmiyorsan yalnız dönem yaz, UYDURMA."""

HARITA_TURLERI = ("harita", "zaman", "karsilastirma", "kart", "alinti", "arsiv", "nehir", "zaman_katman", "strateji",
                  "kayip_sehir", "sehir_katman", "sehir3b")
HARITA_ORANI_EN_COK = {"shorts": 0.60, "uzun": 0.50}
EN_AZ_TUR = {"shorts": 3, "uzun": 4}


NEHIR_ISTEM = """GÜÇ NEHRİ (Faz-143 — onlarca/yüzlerce yıllık güç dengesi, büyüme, çöküş; videoda en çok 1): {"tur": "nehir",
"baslik": "OSMANLI NASIL BÜYÜDÜ?", "yil_bas": 1300, "yil_son": 1700, "gosterge": "alan", "devletler": ["Osmanlı",
"Bizans", "Memlük", "Safevi"], "olaylar": [{"yil": 1453, "etiket": "İstanbul'un fethi", "devlet": "Osmanlı"}]} —
devletler zaman içinde akan şeritler; yüzölçümü sınır verisinden KODLA hesaplanır (sen sayı verme). "nufus" /
"ekonomi" / "ordu" göstergesi YALNIZ kaynak kartında değer varsa: "veri": [{"devlet": "Osmanlı", "yil": 1600,
"deger": 22, "guven": "olculmus|yaklasik|tahmin|belirsiz", "kaynak": "<kart id>"}]; kaynaksız değer ÇİZİLMEZ."""


def nehir_acik() -> bool:
    """Faz-143: güç nehri anahtarı (GUC_NEHRI=1) — örnekler onaylanana dek kapalı."""
    return os.environ.get("GUC_NEHRI", "0") == "1"


def harita_kilavuzu() -> str:
    """Faz-89: yalnız harita formatında kılavuzdan resim/kart türleri ÇIKARILIR (Gemini 'kanca'/'gorsel' yazmasın)."""
    parcalar = re.split(r'\n(?=- "\w+":)', SAHNE_KILAVUZU)
    tut = [p for p in parcalar[1:] if p.startswith(tuple(f'- "{t}"' for t in HARITA_TURLERI))]
    son = parcalar[-1].split("\nSimge adları", 1)
    ek = ("\nSimge adları" + son[1]) if len(son) == 2 else ""
    from motor.anlatim import gz_ortak as _gz
    turler = [t for t in HARITA_TURLERI if (t != "nehir" or nehir_acik())
              and (t not in _gz.ANAHTARLAR or _gz.acik(t))]
    return (HARITA_YALNIZ + ("\n" + NEHIR_ISTEM if nehir_acik() else "")
            + ("\n" + _gz.istem("tarih") if _gz.istem("tarih") else "") + "\n\n" + GORSEL_CESITLILIK
            + "\n\nSAHNE TÜRLERİ: \"tur\": "
            + " / ".join(f'"{t}"' for t in turler) + ". Harita sahneleri birbirinden farklı harita "
            "hareketleriyle çeşitlenir (buyume / savas / kusatma / rota / ticaret / alan_goster / kamera).\n"
            + "\n".join(tut) + ek)


def sahne_karisimi(sahneler: list[dict], bicim: str, izinli: tuple, harita_turleri=("harita",)) -> list[str]:
    """Faz-135: videoda tek tür hâkim olmasın — harita oranı sınırı + en az N farklı sahne türü."""
    h = []
    turler = [s.get("tur") for s in sahneler]
    yanlis = [i for i, t in enumerate(turler, 1) if t not in izinli]
    if yanlis:
        h.append(f"sahne {yanlis[:6]}: tür bu kanalda yok — yalnız {', '.join(izinli)}")
    n = len(turler)
    if n >= 5:
        oran = sum(1 for t in turler if t in harita_turleri) / n
        sinir = HARITA_ORANI_EN_COK.get(bicim, 0.6)
        if oran > sinir + 1e-9:
            h.append(f"harita sahnesi oranı %{oran * 100:.0f} (en çok %{sinir * 100:.0f}) — bazı sahneleri içeriğine "
                     "göre zaman / karsilastirma / kart / alinti yap")
        cesit = len(set(turler))
        if cesit < EN_AZ_TUR.get(bicim, 3):
            h.append(f"yalnız {cesit} farklı sahne türü (en az {EN_AZ_TUR.get(bicim, 3)})")
    return h



SAHNE_KILAVUZU = """SAHNE TÜRLERİ (görsel çeşitlilik ZORUNLU; aynı tür arka arkaya en çok 2 kez):
- "kanca": videonun AÇILIŞI (yalnız ilk sahne). Tam ekran çarpıcı dönem resmi + ekrana çarpan 2-5 kelimelik
  "vurgu_metni" (ör. "1 YILDA YOK OLDU"). Alanlar: "gorsel_istemi" (İNGİLİZCE, sinematik, dramatik, tek güçlü odak:
  bir yüz, bir an, bir çatışma), "vurgu_metni". Anlatımı yalnız kanca cümlesi (1 cümle, en çok 14 kelime).
- "harita": gerçek coğrafya. Alanlar: "yil" (sınırların yılı), "kamera": {"merkez": [boylam, enlem], "genislik_km": 300-6000},
  isteğe bağlı "kamera_son" (yavaş yakınlaşma/kayma hedefi), "devletler": [{"ad": "Osmanlı", "rakip": false,
  "yayilma_merkezi": "İstanbul"}] (Türkçe yaygın adlar: Osmanlı, Bizans, Safevi, Memlük, Akkoyunlu, Venedik, Habsburg,
  Macaristan, Timurlu, Altın Orda, Kırım Hanlığı, Selçuklu, Roma, Pers…; rakipler "rakip": true taranır),
  "sehirler": [{"ad": "Kahire", "vurgu": true, "konum": [boylam, enlem]}] (tarihî küçük yerlerde konum VER),
  "rotalar": [{"yol": ["İstanbul", "Halep", "Kahire"], "ikon": "ordu|kervan|gemi|atli|deve", "etiket": "kısa",
  "tur": "rota|ok"}] ("ok" = saldırı/hamle oku), "isaretler": [{"ikon": "savas|kale|tac|altin|gemi|defter|bayrak",
  "yer": "Mercidabık", "etiket": "Mercidabık 1516"}], "serpistir": {"devlet": "Osmanlı", "adet": 60, "ikon": null}
  (ülke geneline yayılmış şeyler: köyler, kaleler), "sayac": {"deger": "400.000 altın", "etiket": "yıllık", "ikon": "altin"},
  "madalyonlar": [{"yer": "Kahire", "gorsel_istemi": "İNGİLİZCE sahne/portre tarifi", "etiket": "Kahire, 1517"}]
  (haritada o yere iğneli YUVARLAK dönem resmi: kişi, kale, ordu, şehir. Sahne başına en çok 2; anlatılan yerde olmalı).
  HARİTA SAHNE TÜRLERİ (her haritaya "harita_turu" yaz; ardışık iki harita aynı türde olmasın, hepsi gerçek veriyle):
  * "rota": sefer/göç yolu ("rotalar", tur "rota" ya da saldırı için "ok").
  * "savas": meydan muharebesi — "savas": {"yer": "Mercidabık", "taraflar": ["Osmanlı", "Memlük"], "kazanan": "Osmanlı",
    "etiket": "Mercidabık 1516"} (iki ordu birbirine yürür, çarpışır; kazanan ilerler). Taraflar "devletler"de de olsun.
  * "kusatma": şehir kuşatması — "kusatma": {"yer": "İstanbul", "kusatan": "Osmanlı", "sonuc": "dustu|dayandi",
    "etiket": "Kuşatma, 1453"} (şehri saran ordu, top atışları; düştüyse kale kuşatanın rengine döner).
  * "buyume": bir devletin yıllar içinde büyümesi — "buyume": {"devlet": "Osmanlı", "yillar": [1300, 1400, 1500, 1600]}
    (2-5 yıl; gerçek sınırlar sırayla açılır, büyük yıl sayacı akar). Kamera son sınırın tamamını göstermeli.
  * "ticaret": ticaret yolu — rota "tur": "ticaret" (rota boyunca sürekli giden kervanlar), ikon kervan|deve|gemi.
  * "karsilastirma": iki devletin büyüklüğü — "devletler" + "alan_goster": true (yaklaşık km² yazılır).
  * "konum": olayın yeri — şehir + işaret + madalyon.
  İsteğe bağlı "egim": true → harita masaya yatırılmış gibi 3B eğik görünür (savaş/kuşatma için çok etkili).
- "kart": kurum/sistem anlatımı. "kart_basligi", "ogeler": [{"ikon": "...", "etiket": "Buğday"}] (2-6 öğe).
- "zaman": zaman çizelgesi. "olaylar": [{"yil": 1514, "etiket": "Çaldıran", "ikon": "savas"}] (3-6 olay).
- "karsilastirma": sayı karşılaştırması. "ogeler": [{"etiket": "Osmanlı", "deger": 60000, "ikon": "asker"}] (yalnız
  kaynaklı sayılar; tahminse cümlede 'tahminen' de).
- "gorsel": sinematik dönem sahnesi (insanlar, yüzler, anlar; geniş plan, yakın plan, omuz üstü çeşitli). "gorsel_istemi":
  İNGİLİZCE, ayrıntılı, tarihî doğru giyim/silah/mimari, kamera açısı ve ışık; metin/yazı YOK; isteğe bağlı "karakter",
  "hareket", "hareket_istemi";
  "etiket": kısa alt bilgi (ör. "Ridaniye, 1517").
- "alinti": birincil kaynaktan kısa söz/kitabe. "metin", "kaynak".
Simge adları: ordu, savas, suvari, atli, piyade, okcu, top, gemi, kervan, deve, kale, kule, bayrak, sancak, tac, sultan,
asker, altin, para, hazine, vergi, defter, ferman, harita, bugday, koyun, kovan, kilise, tapinak, yuruyus, at.
Her sahneye isteğe bağlı "baslik": {"no": "1", "metin": "Defter"} (bölüm/aşama başlığı) ve "yil_damgasi": 1516."""


KANCA_KURALLARI = """İZLEYİCİYİ TUTMA TEKNİKLERİ (zorunlu):
- Faz-127 YAPI: konu bir "neden/nasıl" sorusuysa cevabı 2-4 NUMARALI sebep/adımla ver ("Birincisi coğrafya…",
  "İkincisi…"); her sebebin başında ekranda büyük numaralı yazı (ör. "1. COĞRAFYA"). İzleyici kaç sebep kaldığını
  bildiği için sonuna kadar izler. Mümkünse bir TÜRKİYE KIYASI ver (alan/nüfus/mesafe İstanbul ya da Türkiye ile).
- Faz-122/123 AÇILIŞ: UZUN belgeselde ekrandaki ilk büyük yazı (kanca_yazi / vurgu_metni) mümkünse "TARİH · YER"
  biçiminde olsun (ör. "29 AĞUSTOS 1526 · MOHAÇ"). SHORTS'ta ilk büyük yazı kısa bir MERAK SORUSU olsun (kanalda en
  çok izlenen Shorts'ların hepsi soruyla açıldı: "Tahta kanatlarla Boğaz'ı uçarak geçebilir mi?").
- İlk 2 saniye: "kanca" sahnesi. Kanca cümlesi ya belirli bir ANIN sahnesi (tarih + yer + kişi), ya şaşırtıcı bir sonuç ("Bir yıl içinde 250 yıllık bir devlet yok oldu"),
  ya bir çelişki ("Sayıca az olan ordu, üç kat büyüğünü nasıl yendi?"), ya da doğrudan bir soru olmalı. Selamlama,
  "bu videoda" gibi girişler YASAK.
- Açık döngü: ilk 10 saniyede bir soru bırak, cevabını sona sakla ("ama asıl şaşırtıcı olan sonradan geldi").
- Her 3-6 saniyede görsel değişim: yeni sahne, haritada yeni hareket ya da madalyon. Uzun sahne yok.
- HİKÂYE: konuyu bir ansiklopedi maddesi gibi değil, TEK BİR HİKÂYE olarak anlat. Bir ana kahraman (kişi) seç;
  yapı: şaşırtıcı açılış → kahramanın durumu → çatışma/zorluk → dönüm noktası → sonuç → BUGÜNE bağ (bugün o yerde/
  o olaydan ne kaldı, eğer kartlarda varsa). İzleyici kahramanla birlikte yaşasın: duygu, karar, risk.
- HARİTA HİÇBİR ZAMAN BOŞ OLMAZ: her harita sahnesinde anlatılanı gösteren en az bir hareketli öğe (ordu/kervan
  rotası ya da saldırı oku, savaş/kale işareti, yuvarlak madalyon resim, sayaç); varsa yayılan devlet de.
- KURGU DÜZENİ (zorunlu oran, anlatım süresine göre): ~%60 HARİTA, ~%40 SİNEMATİK DÖNEM SAHNESİ ('kanca' + 'gorsel').
  HARİTALAR VİDEONUN EN GÜÇLÜ KALEMİ: her haritada mutlaka hareket (sınır büyümesi, ordu, kuşatma, rota, kervan).
  Harita sahneleri anlatının yerini, hareketini ve sonucunu gösterir (rota, ok, yayılma, işaret, madalyon); sahneler
  insanları ve anları. HARİTALAR ÇOK ÖNEMLİ — her harita sahnesi farklı ve etkileyici olsun: geniş açıdan yakına
  ('kamera' → 'kamera_son' ile yaklaşma ya da kayma), devletlerin yayılması ve rakipler, ordu rotaları ve saldırı
  okları, savaş/kale işaretleri, olayın geçtiği yere iğneli madalyon resim, gerekirse sayaç ya da serpiştirme.
  Ardışık iki harita aynı kamera ve aynı öğelerle tekrarlanmaz; her harita FARKLI bir "harita_turu" kullanır
  (savas, kusatma, buyume, ticaret, rota, karsilastirma, konum) — konuya uyanı seç: meydan savaşı → savas,
  şehir fethi → kusatma, devletin yükselişi → buyume.
- HARİTA-ANLATIM-GÖRSEL UYUMU: harita sahnesinin cümleleri haritada görüneni SIRAYLA anlatır; animasyon cümlelere
  bağlıdır: buyume → 1. cümle devleti/ilk yılı tanıtır, sonraki HER cümle sıradaki yılın büyümesini anlatır (cümle
  sayısı = yıl sayısı, yıllar cümlelerde geçen yıllarla aynı); savas → 1. cümle orduları/yeri tanıtır, 2. cümle
  çarpışmayı, 3. cümle sonucu; kusatma → 1. cümle kuşatmayı, 2. cümleden itibaren toplar ve sonuç; rota → cümleler
  yolun duraklarını sırayla anar. Haritadan sonraki 'gorsel' sahnesi haritada gösterilen anın/yerin dönem resmi
  olur (harita "nerede", resim "nasıl"). Haritada olmayan yeri anlatma, anlatılan yeri haritada göster. Bilgi kartı/zaman/karşılaştırma/alıntı KULLANMA (en çok 1 kez, çok gerekirse).
- KARAKTER: ana kahraman ve önemli kişiler "karakterler" listesinde bir kez tarif edilir; o kişinin göründüğü her
  sahnede "karakter": "<ad>" yazılır (aynı yüz, aynı kıyafet tutarlılığı için).
- HAREKET: 'gorsel' sahnelerinin yarısından fazlasına "hareket": true ve "hareket_istemi" (İNGİLİZCE, kısa: ne hareket ediyor —
  "the janissary slowly raises his sword, snow falling") ekle; bunlar gerçek videoya çevrilir.
- Somutluk: yuvarlak rakamlar, kişi adları, yer adları (yalnız kartlardaki bilgiler).
- Kapanış: döngüyü kapatan çarpıcı tek cümle; Shorts'ta başa dönmeye çağıran (izleyici tekrar izlesin)."""


# Faz-92 — çeşitlilik motoru: YouTube'un "genel/tekrarlayan içerik" kuralı kanalın bütününe bakar; her video aynı
# kalıptan çıkmasın diye kanca tarzı, anlatı açısı ve kapanış sorusu konuya göre (belirlenimci) döner.
KANCA_TARZLARI = [
    ("sayi", "şaşırtıcı bir SAYI ya da oranla aç (kartlardan)"),
    ("soru", "izleyiciye doğrudan bir SORU sorarak aç"),
    ("paradoks", "bir ZITLIK/paradoksla aç (küçük olanın büyüğü yenmesi, kazananın kaybetmesi vb.)"),
    ("sonbas", "SONUCU baştan söyle, sonra 'peki nasıl?' diye geri sar"),
    ("karar", "tek bir kişinin tek bir KARARIYLA aç"),
    ("efsane", "yaygın bir EFSANEYİ söyleyip 'gerçek farklı' diye aç (yalnız kartlarla doğrulanabiliyorsa)"),
    ("harita", "bir HARİTA bilmecesiyle aç (bu sınır/rota neden böyle?)"),
    ("gun", "tek bir GÜNÜN/anın dünyayı değiştirmesiyle aç"),
    # Faz-122: belgesel 'soğuk açılış' — tarih kanallarının en güçlü açılışı; listede iki kez (daha sık seçilir)
    ("sahne", "SAHNEYLE (soğuk açılış) aç: belirli bir AN — tarih + yer + kişi ('29 Ağustos 1526 sabahı. Mohaç Ovası. "
              "Kanuni'nin ordusu bataklığın kıyısında bekliyor.'), sonra o anın büyük sorusu"),
    ("sahne", "SAHNEYLE (soğuk açılış) aç: olayın en gergin ANI — tarih + yer + kişi, kısa ve görsel cümlelerle; "
              "ardından bu ana nasıl gelindiği sorusu"),
]
ANLATI_ACILARI = [
    ("cografya", "coğrafyanın (dağ, nehir, boğaz, bozkır) sonucu nasıl belirlediği"),
    ("kaybeden", "olayı kaybeden tarafın gözünden anlat"),
    ("hata", "her şeyi değiştiren tek bir hata ya da fırsat"),
    ("teknoloji", "silah, taktik ya da teknoloji farkı"),
    ("ekonomi", "ticaret yolları, para ve kaynakların rolü"),
    ("lider", "liderlerin karakteri ve kararları"),
    ("miras", "olayın bugüne kalan izi (sınırlar, adlar, kültür)"),
    ("zincir", "bir olayın ötekini tetiklediği domino zinciri"),
]
KAPANIS_SORULARI = [
    ("haklı", "'Sence kim haklıydı?' türünden taraf seçtiren"),
    ("sen", "'Siz o gün orada olsaydınız hangi kararı verirdiniz?' türünden izleyiciyi yerine koyan"),
    ("olmasaydi", "'Bu olmasaydı harita nasıl olurdu?' türünden alternatif tarih"),
    ("en", "'Sence en büyük hata/etken hangisiydi?' türünden seçtiren"),
]


def kanca_havuzu(bicim: str) -> list[tuple[str, str]]:
    """Faz-123 (kanal verisi): Shorts'ta en çok izlenen üç kancanın üçü de SORU — Shorts'ta sahneyle açılış yok, soru
    iki kat ağırlıklı; sahneyle (soğuk) açılış uzun belgesellerde."""
    if bicim == "shorts":
        soru = [k for k in KANCA_TARZLARI if k[0] == "soru"]
        return [k for k in KANCA_TARZLARI if k[0] != "sahne"] + soru
    return list(KANCA_TARZLARI)


def cesitlilik(konu: str, bicim: str) -> dict:
    h = int(hashlib.sha256(f"{konu}|{bicim}".encode()).hexdigest(), 16)
    kh = kanca_havuzu(bicim)
    k, a, q = (kh[h % len(kh)], ANLATI_ACILARI[(h // 8) % len(ANLATI_ACILARI)],
               KAPANIS_SORULARI[(h // 64) % len(KAPANIS_SORULARI)])
    return {"kanca": k[0], "aci": a[0], "kapanis": q[0], "_metin": (k[1], a[1], q[1])}


def cesitlilik_istemi(konu: str, bicim: str) -> str:
    c = cesitlilik(konu, bicim)
    k, a, q = c["_metin"]
    son = ("SON cümle hem ilk cümleye geri bağlansın hem de izleyiciye yorumda cevaplayacağı kısa bir soru bıraksın: "
           if bicim == "shorts" else "Videonun son cümlesi izleyiciye yorumda cevaplayacağı kısa bir soru bıraksın: ")
    return (f"\nBU VİDEONUN ÖZGÜN KURGUSU (kanaldaki öteki videolardan farklı olsun): kanca — {k}; anlatı açısı — {a} "
            f"(olayı bu açıdan yorumla, kartların izin verdiği ölçüde 'neden' sorusuna cevap ver); {son}{q} soru.")


# Faz-121 — Tarih Sahnesi bir TARİH kanalı: Bilgi Topu'nun eğlenceli/esprili dilinden ayrı, ciddi ve bilgi yoğun anlatım
TARIH_USLUBU = """ÜSLUP (TARİH KANALI — zorunlu): ciddi, ağırbaşlı bir tarih belgeseli anlatıcısı gibi yaz.
- Her cümle BİLGİ taşısın: kim, ne zaman, nerede, ne oldu, neden, sonucu ne oldu. Boş heyecan/dolgu cümlesi yok.
- Espri, argo, sokak ağzı, 'vay be / inanılmaz / şok' gibi abartı, ünlem yağmuru ve emoji YOK; izleyiciyle laubali
  'sen' konuşması yok (gerekirse ölçülü 'siz' ya da genel anlatım).
- Merak, olayın kendisinden doğsun: çelişki, belirsiz sonuç, bilinmeyen ayrıntı — abartıyla değil.
- Tarihî kişilere ve halklara saygılı, tarafsız dil; savaş ve ölüm ciddiyetle anlatılır, kahramanlık/düşmanlık
  söylemi yok. Tartışmalı bilgide kaynak dili ('kroniklere göre', 'tarihçilerin çoğuna göre').
- Dönem terimlerini doğru kullan ve kısaca açıkla (tımar, yeniçeri, beylik…); tarih ve sayıları kesin ver."""


def ortak_araclar_istemi(bicim: str) -> str:
    """Faz-112: Bilgi Topu TV'nin animasyon araçları Tarih Sahnesi'nde de (iki kanal ortak, harmanlanarak)."""
    from motor.anlatim import dunya_istem as di
    import re as _re
    bloklar = _re.split(r'\n(?=- ")', di.KILAVUZ)
    # Faz-121: Tarih Sahnesi ciddi tarih kanalı — countryball (sevimli top karakter) bu kanalda yok
    alanlar = "\n".join(b_ for b_ in bloklar if b_.startswith(('- "kamera"', '- "ulkeler"', '- "isgal"', '- "ordular"',
                                                              '- "gorunum"', '- "efekt"', '- "damga"', '- "belge"',
                                                              '- "foto"', '- "yakin"')))
    return ("\n\nEK ANİMASYON ARAÇLARI (kanallar arası ortak; videoyu tek tip yapma, harmanla):\n"
            "- Her 'harita' sahnesine eklenebilir: \"bilgi_karti\": {\"ust\": \"MOHAÇ\", \"baslik\": \"SAVAŞ BAŞLAR\", "
            "\"alt\": \"29 Ağustos · Osmanlı ordusu ovaya iner\", \"deger\": \"1526\", \"ikon\": \"kilic\", \"cumle\": 0} "
            "(önemli olay/rakam; videoda 1-3 kez) ve \"buyuk_yazi\": {\"yazi\": \"29 AĞUSTOS 1526\", \"ust\": "
            "\"MOHAÇ OVASI\", \"cumle\": 0} (çarpıcı tarih/söz; kartla aynı sahnede değil).\n"
            f"- 'dunya' sahnesi (uydu görüntüsü + GÜNÜMÜZ bayraklı ülkeler, işgal yayılması, yürüyen ordular; "
            f"countryball YOK): YALNIZ olay günümüz coğrafyasına bağlanırken (\"bugün bu topraklar…\", \"günümüz "
            f"sınırlarıyla\") — {'en çok 1' if bicim == 'shorts' else 'en çok 3'} sahne; tarihî devletleri günümüz "
            "bayrağıyla GÖSTERME. Alanları:\n" + alanlar)


def senaryo_istemi(konu: str, ara: dict, bicim: str, bolum: dict | None = None, taslak: list | None = None) -> str:
    if tarz() == "dunya":   # Faz-96: Ya Olsaydı / Dünyanın En — ayrı istem (uzunda bölüm bölüm)
        return dunya_istemi(konu, ara, bicim, bolum, taslak)
    metin = _senaryo_istemi_ham(konu, ara, bicim, bolum, taslak) + ortak_araclar_istemi(bicim)
    if tarz() != "harita":
        return metin
    # Faz-89: yalnız harita — resim sahnesine işaret eden satırlar çıkarılır, örnek JSON 'harita' olur
    satirlar = [x for x in metin.split("\n") if not any(k in x for k in (
        "Haritadan sonraki 'gorsel'", "HAREKET: 'gorsel'", '"madalyonlar": [{', '"karakter": "<ad>"'))]
    return "\n".join(satirlar).replace('{"tur": "gorsel", ...görsel alanlar...', '{"tur": "harita", ...harita alanları...')


def _senaryo_istemi_ham(konu: str, ara: dict, bicim: str, bolum: dict | None = None, taslak: list | None = None) -> str:
    b = BICIM[bicim]
    kartlar = "\n".join(f"{k['id']} [{k['guven']}]: {k['iddia']}" for k in ara["kartlar"])
    if bicim == "shorts":
        uzunluk = (f"EN ÇOK {b['kelime'][1]} kelime (video 80 saniyeyi GEÇMEMELİ); toplam {b['kelime'][0]}-{b['kelime'][1]} kelime (≈{b['hedef_sn'][0]}-{b['hedef_sn'][1]} sn), "
                   f"{b['sahne'][0]}-{b['sahne'][1]} sahne, sahne başına 1-3 kısa cümle (cümle en çok 16 kelime). "
                   "İLK cümle merak uyandıran güçlü bir kanca (soru ya da şaşırtıcı bilgi), SON cümle akılda kalan bir "
                   f"kapanış. İlk sahne 'kanca'. Sonra 2 'gorsel' sahnesi ve 4-5 'harita' (anlatımın ~%60'ı harita; her biri farklı harita_turu). "
                   f"Kanca + 'gorsel' + madalyon toplamı en çok {b['ai_gorsel']} resim. "
                   "DÖNGÜ: SON cümle ilk cümledeki soruya/ana fikre geri bağlansın; video baştan izlenince akış kopmasın.")
        if tarz() == "harita":
            uzunluk = uzunluk.split("İlk sahne 'kanca'.")[0] + (
                "6-9 'harita' sahnesi, her biri 1-3 cümle; ilk sahnede kanca_yazi. DÖNGÜ: SON cümle ilk cümledeki "
                "soruya geri bağlansın; video baştan izlenince akış kopmasın.")
        kapsam = ""
    else:
        uzunluk = (f"BU BÖLÜM: EN AZ {bolum['kelime']} kelime, 9-16 sahne, sahne başına 1-5 cümle (cümle en çok 24 "
                   "kelime). Bölümün ilk sahnesinde 'baslik' {\"no\": bölüm no, \"metin\": bölüm adı} olsun (1. bölümde ilk "
                   "sahne 'kanca', başlık ikinci sahnede). Bölümün ~%40'ı 'gorsel' (sinematik dönem sahnesi), ~%60'ı 'harita'; "
                   "bölümde en çok 5 resim ('gorsel' + madalyon); bir resim sahnesi 2-3 cümle taşıyabilir.")
        if tarz() == "harita":
            uzunluk = (f"BU BÖLÜM: EN AZ {bolum['kelime']} kelime, 8-14 'harita' sahnesi, sahne başına 2-5 cümle (cümle en "
                       "çok 24 kelime). Bölümün ilk sahnesinde 'baslik' {\"no\": bölüm no, \"metin\": bölüm adı}; 1. bölümün "
                       "ilk sahnesi kanca_yazi ve kure_acilis taşır.")
        kapsam = (f"\nBÖLÜM {bolum['no']}/{bolum['toplam']}: {bolum['ad']} — {bolum['ozet']}\n"
                  f"Önceki bölümler (tekrar etme): {'; '.join(taslak or []) or '-'}\n")
    from motor.anlatim.cizim import kanal, dil
    kilavuz = harita_kilavuzu() if tarz() == "harita" else SAHNE_KILAVUZU
    kanca_k = KANCA_KURALLARI
    if tarz() == "harita":
        kanca_k = kanca_k.replace('"kanca" sahnesi.', 'ilk harita sahnesi + kanca_yazi (ekranda büyük).')
        kanca_k = (kanca_k.replace("~%60 HARİTA, ~%40 SİNEMATİK DÖNEM SAHNESİ ('kanca' + 'gorsel').",
                                   "%100 HARİTA — 'kanca'/'gorsel'/resim/madalyon sahnesi YOK.")
                   .replace(", yuvarlak madalyon resim", "").replace(", iğneli madalyon resim", "")
                   .replace("olayın geçtiği yere iğneli madalyon resim, ", ""))
    dil_adi = "İngilizce (English)" if dil() == "en" else "Türkçe"
    return f"""Sen {dil_adi} bir tarih anlatımı kanalının ({kanal()["ad"]}) yazar-yönetmenisin. Konu: {konu}.{dil_yonergesi()}
Hedef: hareketli haritalar, simgeler ve dönem resimleriyle anlatılan, akıcı, merak uyandıran, DOĞRU bir anlatım.
{uzunluk}{kapsam}{cesitlilik_istemi(konu, bicim)}
KURALLAR:
- Yalnız aşağıdaki araştırma kartlarındaki bilgileri kullan. Sayı, yıl, ad ya da iddia içeren HER cümle "kartlar"
  alanında ilgili kart kimliklerini taşımalı. [tartismali] kartlarda temkinli dil ('kaynaklara göre', 'tahminen').
- Bağlam/geçiş cümleleri bilgi taşımıyorsa "kartlar": [] olabilir. Uydurma rakam, söz ya da olay YOK.
- Anlatım sade, canlı, {dil_adi}. Yıl, tarih ve sayıları RAKAMLA yaz (1516, 24 Ağustos 1516, 60.000); seslendirme
  doğru okur. Yazıyla yazılmış yıl/sayı ('bin beş yüz on altı') YASAK.
- Görsel her cümlede bir şey anlatmalı: haritada hareket (rota/ok/yayılma), kartta simgeler, zaman çizelgesinde yıllar.
{TARIH_USLUBU}
{kilavuz}

{kanca_k if (bicim == "shorts" or (bolum or {}).get("no") == "1") else "Bu bölümün ilk cümlesi de bölümü merak ettiren kısa bir kanca olsun."}

ARAŞTIRMA KARTLARI:
{kartlar}

YANIT: yalnız JSON:
{{"baslik": "video başlığı ({dil_adi}, en çok 70 karakter; ciddi ve bilgi vaat eden: olay + yıl/yer ya da gerçek bir tarih sorusu, ör. «Mohaç 1526: Osmanlı Bir Ordunun 2 Saatte Yenilgisi», «Tımar Sistemi Osmanlı'yı Nasıl Ayakta Tuttu?»; en çok 1 emoji ya da hiç; abartı/yalan vaat yok)",
  "aciklama": "2-3 cümlelik, bilgi veren YouTube açıklaması (konu, dönem, yer, sonuç)",
  "karakterler": [{{"ad": "kısa ad", "tarif": "İNGİLİZCE görünüş: yaş, yüz, sakal, kıyafet, renkler"}}],
  "sahneler": [{{"tur": "gorsel", ...görsel alanlar..., "anlatim": [{{"metin": "…", "kartlar": ["C3"]}}]}}]}}"""


def taslak_istemi(konu: str, ara: dict) -> str:
    kartlar = "\n".join(f"{k['id']}: {k['iddia']}" for k in ara["kartlar"])
    from motor.anlatim.cizim import dil
    dil_adi = "İngilizce (English)" if dil() == "en" else "Türkçe"
    tur_ = "merak/bilgi belgeseli (dünya haritası üstünde)" if tarz() == "dunya" else "tarih belgeseli"
    return f"""{dil_adi} {tur_} (10-12 dk) için bölüm planı yaz (başlık ve bölüm adları {dil_adi}). Konu: {konu}.
Yalnız bu kartlara dayan:
{kartlar}
YANIT yalnız JSON: {{"baslik": "…", "aciklama": "…", "bolumler": [{{"ad": "…", "ozet": "1-2 cümle"}}]}} (5-6 bölüm;
ilki güçlü bir giriş/kanca, sonuncusu sonuç ve mirası). Her bölüm bir SORUYA cevap versin ve bir sonraki bölümün
sorusunu doğursun (izleyici "peki sonra ne oldu?" diye devam etsin)."""


SAYI = re.compile(r"\d")
YAZIYLA_YIL = re.compile(r"\bbin (dokuz|sekiz|yedi|altı|beş|dört|üç|iki)? ?yüz\b|\bbin \w+ yüz", re.I)


def senaryo_denetle(sen: dict, ara: dict, bicim: str, bolum_mu: bool = False, hedef_kelime: int | None = None) -> list[str]:
    h = []
    kimlikler = {k["id"] for k in ara["kartlar"]}
    if isinstance(sen, list):   # Faz-115c: model bazen yalnız sahne listesi döndürüyor
        sen = {"sahneler": sen}
    sahneler = sen.get("sahneler") if isinstance(sen, dict) else None
    if not isinstance(sahneler, list) or not sahneler:
        return ["sahneler yok"]
    kelime = 0
    onceki, ust_uste = None, 0
    from motor.anlatim import olcek_teleskobu as _ot
    h += _ot.denetle(sahneler, kimlikler)   # Faz-144: ölçek teleskobu birim/boyut/oran/kaynak denetimi
    from motor.anlatim import fizik_sahnesi as _fz
    h += _fz.denetle(sahneler, kimlikler)   # Faz-145: fizik modeli girdileri aralıkta ve kaynaklı
    from motor.anlatim import gz_ortak as _gz
    h += _gz.denetle(sahneler, kimlikler)   # Faz-148: strateji kanıtları, zaman katmanı, kayıp şehir, panel
    h += _gz.imza_denetle(sahneler, bicim, "dunya" if tarz() == "dunya" else "tarih", bolum_mu)   # Faz-150
    for i, s_ in enumerate(sahneler, 1):   # Faz-143: güç nehri verisi kaynaklı ve güven seviyeli olmalı
        if s_.get("tur") != "nehir":
            continue
        for d in s_.get("veri") or []:
            if d.get("kaynak") not in kimlikler:
                h.append(f"sahne {i}: güç nehri değeri ({d.get('devlet')} {d.get('yil')}) kaynak kartı olmadan — "
                         "kaynaksız değer çizilmez; ya kaynak kartı ver ya kaldır")
            if d.get("guven") not in ("olculmus", "yaklasik", "tahmin", "belirsiz"):
                h.append(f"sahne {i}: güç nehri değerinde 'guven' yok (olculmus / yaklasik / tahmin / belirsiz)")
        if s_.get("gosterge", "alan") != "alan" and not s_.get("veri"):
            h.append(f"sahne {i}: '{s_.get('gosterge')}' göstergesi için kaynaklı 'veri' yok — gosterge 'alan' yap")
    h += kadraj_tekrari(sahneler)   # Faz-134: iki kanal için görsel tekrar denetimi
    from motor.anlatim import anlamsal   # Faz-142: anlam ↔ görsel uyumu + sahne devamlılığı
    h += anlamsal.denetle(sahneler, bicim)
    if not bolum_mu:   # Faz-135: görsel hafıza (önceki videolarla karşılaştırma)
        h += hafiza_denetle({"sahneler": sahneler})
    if tarz() == "dunya":   # Faz-96: dünya biçimi kendi kuralları + ortak kart/sayı denetimleri
        h += dunya_denetle(sahneler, bicim)
    elif tarz() == "harita":   # Faz-89 → Faz-135: harita ağırlıklı, ücretsiz sahne türleriyle karışık
        h += sahne_karisimi(sahneler, bicim, HARITA_TURLERI)   # uzunda her bölüm kendi içinde karışık
        if not bolum_mu and sahneler[0].get("tur") != "harita":
            h.append("ilk sahne 'harita' olmalı (kanca_yazi + kure_acilis)")
        if not bolum_mu and not sahneler[0].get("kanca_yazi"):
            h.append("ilk harita sahnesinde 'kanca_yazi' (3-6 kelimelik büyük merak cümlesi) yok")
    elif bicim == "shorts" and not bolum_mu and sahneler[0].get("tur") != "kanca":
        h.append("Shorts ilk sahnesi 'kanca' olmalı (çarpıcı resim + vurgu metni)")
    for i, s in enumerate(sahneler, 1):
        tur = s.get("tur")
        if tur not in SAHNE_TURLERI:
            h.append(f"sahne {i}: tür '{tur}' geçersiz")
        hareketli = sum(1 for k in ("rotalar", "isaretler", "madalyonlar", "serpistir", "sayac", "savas", "kusatma",
                                    "buyume", "ticaret", "alan_goster") if s.get(k))
        if tur == "harita" and hareketli == 0:
            h.append(f"sahne {i}: harita boş/durgun — en az bir hareketli öğe ekle (rota/ok, işaret, madalyon, sayaç)")
        elif tur == "harita" and hareketli < 2 and len(s.get("anlatim") or []) >= 3:
            # Faz-95: uzun harita sahnesi tek öğeyle 'resim gibi' kalıyordu — her cümleye bir hareket düşsün
            h.append(f"sahne {i}: harita az hareketli — {len(s.get('anlatim') or [])} cümleye en az iki farklı hareketli "
                     "öğe (rota/ok, savaş, sayaç, işaret, büyüme...) koy; her cümle haritada bir şey oynatsın")
        if tur == "kanca" and i > 1:
            h.append(f"sahne {i}: 'kanca' yalnız ilk sahne olabilir")
        ust_uste = ust_uste + 1 if tur == onceki else 1
        if ust_uste > 3 and tarz() != "dunya":   # Faz-135: harita formatı da artık karışık (dünya formatı ayrı denetlenir)
            h.append(f"sahne {i}: aynı tür ({tur}) üst üste 3'ten fazla")
        onceki = tur
        an = s.get("anlatim")
        if not isinstance(an, list) or not an:
            h.append(f"sahne {i}: anlatım cümlesi yok")
            continue
        for c in an:
            m = str(c.get("metin") or "").strip()
            if not m:
                h.append(f"sahne {i}: boş cümle")
                continue
            kelime += len(m.split())
            kk = c.get("kartlar") or []
            bilinmeyen = [k for k in kk if k not in kimlikler]
            if bilinmeyen:
                h.append(f"sahne {i}: bilinmeyen kart {bilinmeyen}")
            if dil() == "en" and TURKCE.search(m):   # Faz-95: İngilizce kanalda Türkçe cümle yayınlanmaz
                h.append(f"sahne {i}: cümle İngilizce değil, İngilizce yaz: '{m[:60]}'")
            if YAZIYLA_YIL.search(m):
                h.append(f"sahne {i}: yıl/sayı yazıyla yazılmış, rakam kullan: '{m[:60]}'")
            if SAYI.search(m) and not kk:
                h.append(f"sahne {i}: sayı/yıl içeren cümle kaynak kartı göstermiyor: '{m[:60]}'")
    if hedef_kelime and tarz() == "dunya" and kelime > 1.2 * hedef_kelime:   # Faz-116: belgesel 20 dk oluyordu
        h.append(f"bölüm uzun: {kelime} kelime; en çok {hedef_kelime} kelime (gereksiz ayrıntıyı ve tekrarı çıkar)")
    if hedef_kelime and kelime < 0.8 * hedef_kelime:   # Faz-83: uzun bölümler kısa kalıyordu (10 dk video)
        h.append(f"bölüm kısa: {kelime} kelime; en az {int(0.8 * hedef_kelime)} kelime yaz (daha çok sahne, ayrıntı, "
                 "bağlam ve sonuç ekle)")
    if not bolum_mu:
        a, b = BICIM[bicim]["kelime"]
        if not a * 0.85 <= kelime <= b * 1.15:
            h.append(f"toplam {kelime} kelime; hedef {a}-{b}")
        h += duzen_denetle(sahneler, bicim)
    return h


def duzen_paylari(sahneler: list[dict]) -> dict:
    """Anlatım kelimelerinin sahne türü gruplarına dağılımı (görsel / harita / infografik)."""
    say = {"gorsel": 0, "harita": 0, "infografik": 0}
    for s in sahneler:
        k = sum(len(str(c.get("metin") or "").split()) for c in s.get("anlatim") or [])
        tur = s.get("tur")
        say["gorsel" if tur in GORSEL_TURLERI else "harita" if tur == "harita" else "infografik"] += k
    top = sum(say.values()) or 1
    return {k: v / top for k, v in say.items()}


def harita_cesitlilik(sahneler: list[dict]) -> list[str]:
    """Faz-87: ardışık iki harita aynı türde olmasın (izleyici aynı haritayı tekrar görmesin)."""
    h, onceki = [], None
    for i, s in enumerate(sahneler, 1):
        if s.get("tur") != "harita":
            continue
        tur = harita_turu(s)
        if onceki and tur == onceki[1] and tur in ("rota", "konum"):
            h.append(f"sahne {i}: harita türü ({tur}) bir önceki haritayla (sahne {onceki[0]}) aynı — farklı tür seç "
                     "(savas, kusatma, buyume, ticaret, karsilastirma)")
        onceki = (i, tur)
    return h


def harita_turu(s: dict) -> str:
    if s.get("savas"):
        return "savas"
    if s.get("kusatma"):
        return "kusatma"
    if s.get("buyume"):
        return "buyume"
    if any((r.get("tur") == "ticaret") for r in s.get("rotalar") or []):
        return "ticaret"
    if s.get("alan_goster"):
        return "karsilastirma"
    if s.get("rotalar"):
        return "rota"
    return str(s.get("harita_turu") or "konum")


def haritalari_zenginlestir(sen: dict) -> list[str]:
    """Faz-87: ücretsiz görsel zenginlik (ek Gemini çağrısı yok) — ilk harita dünyadan yakınlaşarak açılır;
    savaş/kuşatma, her üçüncü harita ve bir öncekiyle aynı türdeki harita 3B eğik (art arda iki harita aynı görünmesin)."""
    notlar, sira = [], 0
    tekrar = {int(x.split()[1].rstrip(":")) for x in harita_cesitlilik(sen["sahneler"])}
    for i, s in enumerate(sen["sahneler"], 1):
        if s.get("tur") != "harita":
            continue
        sira += 1
        if sira == 1 and "kure_acilis" not in s:
            s["kure_acilis"] = True
        if "egim" not in s:
            s["egim"] = bool(s.get("savas") or s.get("kusatma")) or sira % 3 == 0 or i in tekrar
        s["harita_turu"] = harita_turu(s)
    notlar.append(f"haritalar: {[harita_turu(s) for s in sen['sahneler'] if s.get('tur') == 'harita']}")
    return notlar


def duzen_denetle(sahneler: list[dict], bicim: str | None = None) -> list[str]:
    pay = duzen_paylari(sahneler)
    h = []
    if gorselsiz():   # Faz-89/96: yalnız harita / dünya — tür denetimi senaryo_denetle'de
        return h
    for k, (a, b) in DUZEN_BICIM.get(bicim, DUZEN).items():
        if not a <= pay[k] <= b:
            h.append(f"kurgu düzeni: {k} payı %{pay[k] * 100:.0f} (hedef %{a * 100:.0f}-%{b * 100:.0f}; yarısı hareketli "
                     "harita, yarısı sinematik sahne)")
    return h


def _gemini_json(g, istem: str, adim: str, baglam: dict | None = None):
    """Faz-124: model bozuk JSON döndürürse (eksik virgül vb.) bir kez daha sorulur — tüm video düşmesin."""
    import otonom_uret as ou
    try:
        return ou.json_ayikla(g.tamamla(istem, adim, baglam or {}))
    except ValueError as e:   # JSONDecodeError bir ValueError
        log(f"{adim}: bozuk JSON ({str(e)[:80]}) → bir kez daha")
        return ou.json_ayikla(g.tamamla(istem + "\n\nYANITIN YALNIZ GEÇERLİ JSON OLSUN (virgüller, tırnaklar eksiksiz).",
                                        adim + "_tekrar", baglam or {}))


def senaryo_uret(g, konu: str, ara: dict, bicim: str) -> dict:
    if bicim == "shorts":
        return _sahneli_senaryo(g, konu, ara, bicim)
    plan = _gemini_json(g, taslak_istemi(konu, ara), "anlatim_taslak")
    bolumler = plan.get("bolumler") or []
    if not 4 <= len(bolumler) <= 10:
        raise AnlatimHatasi("senaryo", f"bölüm planı {len(bolumler)} bölüm (4-10 bekleniyor)")
    hedef = int(BICIM["uzun"]["kelime"][1] * 0.95)   # Faz-83: modeller hedefin altında yazıyor; üst banda yakın iste
    sen = {"baslik": plan.get("baslik") or konu, "aciklama": plan.get("aciklama") or "", "sahneler": [], "bolumler": []}
    ozetler = []
    for i, b in enumerate(bolumler, 1):
        bol = {"no": str(i), "toplam": len(bolumler), "ad": b.get("ad") or f"Bölüm {i}", "ozet": b.get("ozet") or "",
               "kelime": (hedef if tarz() != "dunya" else int(BICIM["uzun"]["kelime"][1])) // len(bolumler),
               "sonraki": [f"{x.get('ad')}: {x.get('ozet')}" for x in bolumler[i:]],
               "yazilan": " ".join(c.get("metin", "") for s_ in sen["sahneler"] for c in s_.get("anlatim") or [])}
        s = _sahneli_senaryo(g, konu, ara, "uzun", bol, ozetler)
        sen["bolumler"].append({"no": i, "ad": bol["ad"], "ozet": bol["ozet"], "ilk_sahne": len(sen["sahneler"])})
        sen["sahneler"] += s["sahneler"]
        ozetler.append(f"{bol['ad']}: {bol['ozet']}")
    for s_ in sen["sahneler"][1:]:   # Faz-85b: bölümler kendi 'kanca'sını koyabiliyor — yalnız ilk sahne kanca kalır
        if s_.get("tur") == "kanca":
            s_["tur"] = "gorsel"
            s_.pop("vurgu_metni", None)
    h = senaryo_denetle(sen, ara, "uzun")
    if h:
        log("uyarı (uzun bütün): " + "; ".join(h[:5]))
    return sen


# Faz-130: uzun videoda izleyici ortalama ~2 dk'da çıkıyordu (%17-19 izlenme oranı). Hedef %35+: ilk 30 sn'de söz
# verilen merak, her bölüm sonunda açık bırakılan bir soru (merak köprüsü), yavaş giriş/selamlama yok.
ILK_30_SN = ("\n\nİLK 30 SANİYE KURALI: ilk ~70 kelimede selamlama, 'bu videoda…' ya da genel tarih girişi YOK. "
             "En çarpıcı anla/çelişkiyle başla, sonra izleyiciye videonun sonunda neyi öğreneceğini somut bir SORUYLA "
             "vaat et (cevabı verme). İlk 3 cümlede somut bir yer, yıl ya da kişi olsun.")
IZLENME_KURALI = ("\n\nİZLENME KURALI: bölümü yeni bir merakla aç (tek cümle) ve bölümün SON cümlesini bir merak "
                  "köprüsü yap — bir sonraki bölümün sorusunu sor ya da 'ama asıl şaşırtıcı olan henüz gelmedi' gibi "
                  "bir sonraki gelişmeyi ima et; cevabı bu bölümde verme. (Son bölümde köprü yok: girişteki soruyu "
                  "cevapla ve izleyiciye bir yorum sorusu sor.)")


def bolum_kurali(bolum: dict | None) -> str:
    """Faz-115: uzun videoda giriş her şeyi özetliyor, sonra aynı bilgiler tekrar duyuluyordu. Giriş yalnız merak
    kurar; her bölüm yalnız kendi konusunu anlatır ve önceki bölümlerde söyleneni tekrar etmez."""
    if not bolum:
        return ""
    sonraki = "\n".join(f"- {x}" for x in bolum.get("sonraki") or []) or "-"
    if str(bolum.get("no")) == "1":
        return (ILK_30_SN + "\n\nGİRİŞ BÖLÜMÜ KURALI (ÇOK ÖNEMLİ): yalnız MERAK kur — en çarpıcı soruyu/sahneyi aç, izleyiciye "
                "neyi keşfedeceğini VAAT et; ama sonraki bölümlerin bilgilerini, sonuçlarını, tarihlerini ve rakamlarını "
                "SÖYLEME (yoksa izleyici videonun geri kalanında aynı şeyleri ikinci kez duyar). Özet/ön izleme cümlesi "
                f"yazma. En çok ~{max(120, int(bolum.get('kelime') or 200) // 2)} kelime.\nSonraki bölümler (bunları "
                f"anlatma, yalnız merak uyandır):\n{sonraki}")
    yazilan = (bolum.get("yazilan") or "")[-2500:]
    return (IZLENME_KURALI + "\n\nTEKRAR YASAĞI: aşağıda şimdiye kadar söylenenler var — bu olguları, rakamları ve cümleleri TEKRAR "
            "ETME; yalnız bu bölümün yeni bilgisini anlat (gerekirse tek kısa cümleyle bağla).\nŞİMDİYE KADAR "
            f"ANLATILAN:\n{yazilan or '-'}\nSonraki bölümlerin konuları (onlara geçme):\n{sonraki}")


def _sahneli_senaryo(g, konu, ara, bicim, bolum=None, ozetler=None) -> dict:
    istem = (senaryo_istemi(konu, ara, bicim, bolum, ozetler) + anma_ek(bolum) + bolum_kurali(bolum) + _TUREV_ODAK
             + geri_besleme_ek(bicim, bolum) + _BENZERLIK_EK)
    sen = _gemini_json(g, istem, "anlatim_senaryo", {"bolum": (bolum or {}).get("no")})
    if isinstance(sen, list):   # Faz-115c: üst düzey JSON dizi gelirse sarılır
        sen = {"sahneler": sen}
    h = senaryo_denetle(sen, ara, bicim, bolum_mu=bolum is not None, hedef_kelime=(bolum or {}).get("kelime"))
    if h:   # bir onarım turu
        log(f"senaryo kapısı ({len(h)}): {'; '.join(h[:4])} → onarım")
        sen2 = _gemini_json(g, istem + "\n\nÖNCEKİ YANITIN SORUNLARI (hepsini düzelt, aynı JSON biçimi):\n- "
                            + "\n- ".join(h[:15]) + "\n\nÖNCEKİ YANIT:\n" + json.dumps(sen, ensure_ascii=False)[:12000]
                            + ("\n\nIMPORTANT: every narration sentence ('metin') and every on-screen label must be in "
                               "ENGLISH." if dil() == "en" else ""),
                            "anlatim_onarim", {"bolum": (bolum or {}).get("no")})
        if isinstance(sen2, list):
            sen2 = {"sahneler": sen2}
        h2 = senaryo_denetle(sen2, ara, bicim, bolum_mu=bolum is not None, hedef_kelime=(bolum or {}).get("kelime"))
        if len(h2) > len(h):
            sen2, h2 = sen, h
        sen = sen2
        from motor.anlatim import gz_ortak as _gz
        if _gz.imza_sorunu(h2):   # Faz-153/155: imza zorunlu + düz harita sınırı — hedefli ikinci onarım, sonra yedek
            imz = [x for x in h2 if x.startswith(("imza tekniği eksik", "düz harita fazla"))]
            log(f"imza kapısı: {imz[0][:120]} → hedefli onarım")
            sen3 = _gemini_json(g, istem + "\n\nTEK DÜZELTME: aşağıdaki senaryoya, istemdeki İMZA TEKNİKLERİ listesinden "
                                "konuya en uygun sahne(ler)i EKLE ya da mevcut düz harita sahnelerini o türlere ÇEVİR (" + " | ".join(imz)
                                + "). Anlatım cümlelerini, kart kimliklerini ve diğer sahneleri değiştirme; aynı JSON "
                                "biçimi.\n\nSENARYO:\n" + json.dumps(sen, ensure_ascii=False)[:12000],
                                "anlatim_imza", {"bolum": (bolum or {}).get("no")})
            if isinstance(sen3, list):
                sen3 = {"sahneler": sen3}
            if isinstance(sen3, dict) and sen3.get("sahneler"):
                h3 = senaryo_denetle(sen3, ara, bicim, bolum_mu=bolum is not None,
                                     hedef_kelime=(bolum or {}).get("kelime"))
                _diger = lambda hs: [x for x in hs if not _gz.imza_sorunu([x])]   # noqa: E731
                if sum(_gz.imza_sorunu([x]) for x in h3) < sum(_gz.imza_sorunu([x]) for x in h2) \
                        and len(_diger(h3)) <= len(_diger(h2)) + 1:
                    sen, h2 = sen3, h3
                    log("imza kapısı: hedefli onarım tuttu")
            if _gz.imza_eksik_mi(h2) and tarz() != "dunya":
                notlar_ = _gz.imza_yedek_tarih_hepsi(sen.get("sahneler") or [],
                                                     _gz.imza_en_az(bicim, bolum is not None),
                                                     int(sen.get("yil") or 1500))
                if not notlar_:   # hiç çevrilemediyse son çare tek sahne (kanca haritası dahil)
                    n1 = _gz.imza_yedek_tarih(sen.get("sahneler") or [], int(sen.get("yil") or 1500))
                    notlar_ = [n1] if n1 else []
                log(f"imza kapısı: {'; '.join(notlar_) or 'yedek uygulanamadı'}")
                if notlar_:
                    h2 = [x for x in h2 if not x.startswith("imza tekniği eksik")]
        kritik = [x for x in h2 if "bilinmeyen kart" in x or "kaynak kartı" in x or "sahneler yok" in x
                  or "yazıyla" in x]
        if kritik:   # kaynaksız iddia içeren cümleler çıkarılır (uydurma yayınlanmaz)
            sen = _kaynaksizlari_at(sen, ara)
        if dil() == "en":   # Faz-95: onarımdan sonra hâlâ Türkçe kalan cümle çıkarılır (yanlış dilde ses yayınlanmaz)
            for s_ in sen.get("sahneler") or []:
                s_["anlatim"] = [c for c in s_.get("anlatim") or [] if not TURKCE.search(str(c.get("metin") or ""))]
            sen["sahneler"] = [s_ for s_ in sen.get("sahneler") or [] if s_.get("anlatim")]
        if senaryo_denetle(sen, ara, bicim, bolum_mu=bolum is not None) and not sen.get("sahneler"):
            raise AnlatimHatasi("senaryo", "; ".join(h2[:5]))
    return sen


_TR_KELIME = re.compile(r"\b(?:[Vv]e|[Bb]ir|[Ii]le|için|olarak|daha|ama|çok|[Bb]u|şu|sonra|kadar|gibi|değil)\b")
_TR_HARF = re.compile(r"[ğışĞŞ]")


class _Turkce:
    """Faz-95: İngilizce metinde Türkçe cümle sezgisi — Türkçe bağlaç ya da ğ/ı/ş harfi (İ tek başına sayılmaz: İzmir)."""
    @staticmethod
    def search(m: str) -> bool:
        return bool(_TR_KELIME.search(m) or _TR_HARF.search(m))


TURKCE = _Turkce()


def madde_onerisi(g, konu: str) -> list[str]:
    """Faz-97: soru/kanca biçimli başlık ("Haritalar Türkiye'yi küçük gösteriyor…") için doğru Wikipedia maddeleri.
    Gemini yoksa ya da hata olursa [] (arama başlığın sadeleştirilmiş hâlleriyle sürer)."""
    if g is None:
        return []
    try:
        y = _gemini_json(g, (
            f'YouTube videosu konusu: "{konu}"\nBu konuyu doğru anlatmak için okunması gereken EN İLGİLİ Wikipedia '
            "maddelerinin TAM Türkçe Vikipedi başlıkları (en çok 3; ilki konunun ASIL öznesi, sonrakiler sayı/olgu için "
            "gereken diğer özneler). Ör. 'Haritalar Türkiye'yi küçük gösteriyor' → 'Mercator projeksiyonu', 'Türkiye', "
            "'Grönland'; 'Hatay neden 1939'da katıldı' → 'Hatay Devleti', 'Hatay'ın Türkiye'ye katılımı'. "
            'Yanıt yalnız JSON: {"maddeler": ["…"]}'), "madde_onerisi", {})
        return [str(m).strip()[:120] for m in (y or {}).get("maddeler") or [] if str(m).strip()][:4]
    except Exception:   # noqa: BLE001
        return []


DOGRULA_ISTEMI = """Sen titiz bir doğruluk editörüsün. Aşağıdaki ARAŞTIRMA KARTLARI tek doğruluk kaynağıdır.
Her numaralı anlatım cümlesini kartlarla karşılaştır. SORUNLU say: kartlarda olmayan ya da kartlarla ÇELİŞEN sayı, yıl,
sıralama, ad, rekor, 'ilk/en' iddiası; kartın söylediğinden daha kesin ifade; yanlış ülke/şehir/kişi. Soru, geçiş, yorum
ya da açıkça varsayım olan cümleler ('olsaydı', 'büyük ihtimalle') sorunlu DEĞİLDİR.
Sorunlu cümle için "duzeltme": aynı akışta, YALNIZ kartlara dayanan düzeltilmiş cümle (aynı dil, en çok aynı uzunluk);
düzeltilemiyorsa null (cümle çıkarılır).

ARAŞTIRMA KARTLARI:
{kartlar}

CÜMLELER:
{cumleler}

YANIT yalnız JSON: {{"sorunlu": [{{"no": 3, "neden": "kısa", "duzeltme": "…" ya da null}}]}}"""


def dogrula(g, sen: dict, ara: dict) -> list[str]:
    """Faz-97: senaryo cümlelerini araştırma kartlarıyla Gemini'ye denetletir; çelişen/desteksiz cümle düzeltilir ya da
    çıkarılır. Hata olursa senaryo olduğu gibi kalır (notlara yazılır)."""
    liste = [(si, ci, str(c.get("metin") or "")) for si, s_ in enumerate(sen.get("sahneler") or [])
             for ci, c in enumerate(s_.get("anlatim") or [])]
    if not liste or g is None:
        return []
    kartlar = "\n".join(f"{k['id']} [{k['guven']}]: {k['iddia']}" for k in ara["kartlar"])
    cumleler = "\n".join(f"{i}. {m}" for i, (_, _, m) in enumerate(liste, 1))
    try:
        y = _gemini_json(g, DOGRULA_ISTEMI.format(kartlar=kartlar, cumleler=cumleler), "dogrulama", {})
    except Exception as e:   # noqa: BLE001
        return [f"doğrulama yapılamadı: {type(e).__name__}"]
    notlar, sil = [], set()
    if isinstance(y, list):   # Faz-129: model bazen {"sorunlu": [...]} yerine doğrudan listeyi döndürüyor
        y = {"sorunlu": y}
    for o in (y if isinstance(y, dict) else {}).get("sorunlu") or []:
        if not isinstance(o, dict):
            continue
        try:
            n = int(o.get("no")) - 1
        except (TypeError, ValueError):
            continue
        if not 0 <= n < len(liste):
            continue
        si, ci, eski = liste[n]
        yeni = o.get("duzeltme")
        if isinstance(yeni, str) and yeni.strip():
            sen["sahneler"][si]["anlatim"][ci]["metin"] = yeni.strip()
            notlar.append(f"düzeltildi: '{eski[:50]}' → '{yeni.strip()[:50]}' ({str(o.get('neden'))[:60]})")
        else:
            sil.add((si, ci))
            notlar.append(f"çıkarıldı: '{eski[:60]}' ({str(o.get('neden'))[:60]})")
    for si, s_ in enumerate(sen.get("sahneler") or []):
        s_["anlatim"] = [c for ci, c in enumerate(s_.get("anlatim") or []) if (si, ci) not in sil]
    bos = [s_ for s_ in sen.get("sahneler") or [] if not s_.get("anlatim")]
    sen["sahneler"] = [s_ for s_ in sen.get("sahneler") or [] if s_.get("anlatim")]
    if bos:
        notlar.append(f"{len(bos)} sahne cümlesi kalmadığı için çıkarıldı")
    if notlar:
        log("doğrulama: " + "; ".join(notlar[:6]))
    return notlar


def harita_yalniz_duzelt(sen: dict) -> list[str]:
    """Faz-89: yalnız harita formatı. Gemini onarımdan sonra da 'gorsel'/'kanca' gibi resim isteyen bir sahne
    bırakırsa (resim üretilmediği için) o sahne önceki — yoksa sonraki — haritanın devamı olur; anlatım korunur."""
    notlar = []
    sahneler = sen["sahneler"]
    haritalar = [i for i, s in enumerate(sahneler) if s.get("tur") == "harita"]
    for i, s in enumerate(sahneler):
        if s.get("tur") in HARITA_TURLERI:   # Faz-135: ücretsiz türler (zaman/karşılaştırma/kart/alıntı) kalır
            continue
        kaynak = max((j for j in haritalar if j < i), default=None)
        if kaynak is None:
            kaynak = min((j for j in haritalar if j > i), default=None)
        if kaynak is None:
            yedek = {"tur": "harita", "yil": sen.get("yil") or 1500, "kamera": {"merkez": [30, 40], "genislik_km": 5000}}
        else:
            yedek = {k: v for k, v in sahneler[kaynak].items()
                     if k not in ("anlatim", "madalyonlar", "kure_acilis", "kanca_yazi", "baslik", "savas", "kusatma",
                                  "buyume", "rotalar", "kamera_son") and not k.startswith("_")}
            k = dict(yedek.get("kamera") or {})
            gen = float(k.get("genislik_km") or 1600)
            if k.get("merkez"):   # aynı kare tekrar etmesin: öncesi → geniş açıdan yaklaş, sonrası → yakına in
                if kaynak > i:
                    yedek["kamera"] = dict(k, genislik_km=round(gen * 1.8))
                    yedek["kamera_son"] = dict(k, genislik_km=round(gen * 1.1))
                else:
                    yedek["kamera"] = dict(k, genislik_km=round(gen * 0.86))
                    yedek["kamera_son"] = dict(k, genislik_km=round(gen * 0.62))
        if s.get("tur") == "kanca" and s.get("vurgu_metni") and i == 0:
            yedek["kanca_yazi"] = s["vurgu_metni"]
        yedek["anlatim"] = s.get("anlatim") or []
        sahneler[i] = yedek
        notlar.append(f"sahne {i + 1}: '{s.get('tur')}' → harita (yalnız harita formatı)")
    return notlar


_BENZERLIK_EK = ""   # Faz-123: kanca son videolara çok benzediyse yeniden yazımda eklenen uyarı


def geri_besleme_ek(bicim: str, bolum: dict | None = None) -> str:
    """Faz-123: kanalın performans özetinden en iyi kancalar (kalıp örneği) — Shorts'ta ve uzunun giriş bölümünde."""
    if bolum and str(bolum.get("no")) != "1":
        return ""
    try:
        from motor.studyo import analitik_geri_besleme as ag
        return ag.istem_kurali()
    except Exception:   # noqa: BLE001
        return ""


def _normal(m: str) -> str:
    tr = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiucgiosuaiu")
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", str(m).translate(tr).lower()).split())


def benzerlik(sen: dict, durum_yolu: Path | None = None, son: int = 40) -> tuple[float, str]:
    """Faz-123: 'özgün olmayan / tekrarlayan içerik' sigortası — yeni videonun kancası (ilk cümle) son videoların
    kancalarına ne kadar benziyor? Dönüş: (en yüksek oran 0..1, en benzer kanca)."""
    import difflib
    yol = Path(durum_yolu or os.environ.get("YAYIN_DURUM") or "yayin/durum.json")
    try:
        durum = json.loads(yol.read_text()) if yol.exists() else {}
    except (OSError, ValueError):
        return 0.0, ""
    ilk = next((c.get("metin") for s_ in sen.get("sahneler") or [] for c in s_.get("anlatim") or []), "") or ""
    yeni = _normal(ilk)
    if not yeni:
        return 0.0, ""
    eski = [v.get("kanca") for k, v in sorted(durum.items(), key=lambda kv: str(kv[1].get("guncelleme") or kv[0]))
            if v.get("kanca")][-son:]
    en, hangi = 0.0, ""
    for e in eski:
        o = difflib.SequenceMatcher(None, yeni, _normal(e)).ratio()
        if o > en:
            en, hangi = o, e
    return round(en, 2), hangi


BENZERLIK_ESIGI = 0.72


def video_sirasi(durum_yolu: Path | None = None) -> int:
    """Faz-134: kanalın bugüne kadar ürettiği video sayısı (görsel tema/stil sırası için; art arda farklı)."""
    yol = Path(durum_yolu or os.environ.get("YAYIN_DURUM") or "yayin/durum.json")
    try:
        d = json.loads(yol.read_text()) if yol.exists() else {}
    except (OSError, ValueError):
        return 0
    return sum(1 for v in d.values() if isinstance(v, dict) and v.get("durum") in ("yuklendi", "uretildi"))


_TUREV_ODAK = ""   # Faz-122: türev Shorts'ta senaryo istemine eklenen odak (uret başında sıfırlanır)
TUREV_KLASOR = Path(os.environ.get("TUREV_KLASOR") or "yayin")


def turev_dosyasi(uzun_gorev: str) -> Path:
    return TUREV_KLASOR / f"turev_{uzun_gorev}.json"


def parca_odagi(no: int) -> str:
    """Faz-126: iki bölümlü Shorts istemi. 1. bölüm arka plan → doruk anında keser; 2. bölüm 'dün kaldığımız yer'den
    sonuca. Başlık sonuna '(1. Bölüm)' / '(2. Bölüm)'."""
    if no == 1:
        return ("\n\nİKİ BÖLÜMLÜ HİKÂYE — BU 1. BÖLÜM: olayın arka planını ve gerilimin yükselişini anlat; en kritik "
                "anda, sonucu SÖYLEMEDEN kes. Son cümle merakta bıraksın ve kısaca '2. bölüm yarın' desin (döngü "
                "kuralı bu bölümde yok). Başlığın sonuna ' (1. Bölüm)' ekle; başlık hikâyenin merak noktasını sorsun.")
    return ("\n\nİKİ BÖLÜMLÜ HİKÂYE — BU 2. BÖLÜM: ilk cümle tek cümlelik bir hatırlatmayla dünkü kritik ana dönsün "
            "('Dün o anda kalmıştık: …'); sonra olayın doruğunu, sonucunu ve etkisini anlat. 1. bölümün arka planını "
            "tekrar ANLATMA. Başlığın sonuna ' (2. Bölüm)' ekle.")


def turev_yukle(konu: str) -> dict:
    """'@uzun:<uzun görev>:<açı no>' → {"konu", "odak", "arastirma", "uzun", "aci"} (yayin/turev_<görev>.json)."""
    try:
        _, gorev, no = konu.split(":", 2)
        veri = json.loads(turev_dosyasi(gorev).read_text())
        aci = veri["acilar"][int(no) - 1]
    except (ValueError, OSError, KeyError, IndexError) as e:
        raise AnlatimHatasi("turev", f"uzun belgesel türevi bulunamadı ({konu}): {e}") from None
    odak = (f"\n\nBU SHORTS, kanaldaki '{veri.get('baslik') or veri['konu']}' belgeselinden TEK BİR ANI anlatır: "
            f"«{aci['ad']}» — {aci['ozet']}. Konunun tamamını özetleme; yalnız bu anı, kendi başına anlaşılır, "
            "sahneyle açılan ve merak bırakan bir hikâye olarak anlat. Son cümle, olayın devamının kanaldaki tam "
            "belgeselde anlatıldığını ölçülü biçimde hatırlatsın.")
    return {"konu": f"{veri['konu']}: {aci['ad']}", "odak": odak, "arastirma": veri["arastirma"],
            "uzun": gorev, "aci": aci["ad"]}


def anma_ek(bolum: dict | None = None) -> str:
    """Faz-85: yıldönümü günü yayınlanan videoda kanca bugüne bağlanır ("Tam 700 yıl önce bugün…")."""
    anma = os.environ.get("ANMA", "").strip()
    if not anma or (bolum and str(bolum.get("no")) != "1"):
        return ""
    yil = int(anma.split()[-1])
    from datetime import date
    fark = date.today().year - yil
    return (f"\n\nYILDÖNÜMÜ: Bu video olayın yıldönümünde yayınlanıyor ({anma}; Y1 kartı). Kanca cümlesi bugüne bağlansın: "
            f"\"Tam {fark} yıl önce bugün…\" gibi (Y1 kartını göster). Kapanışta da bugüne kısa bir bağ kur.")


def _kaynaksizlari_at(sen: dict, ara: dict) -> dict:
    kimlikler = {k["id"] for k in ara["kartlar"]}
    out = []
    for s in sen.get("sahneler") or []:
        an = [c for c in s.get("anlatim") or [] if str(c.get("metin") or "").strip()
              and not any(k not in kimlikler for k in c.get("kartlar") or [])
              and not ((SAYI.search(c["metin"]) or YAZIYLA_YIL.search(c["metin"])) and not c.get("kartlar"))]
        if an:
            out.append(dict(s, anlatim=an))
        else:
            log(f"sahne atıldı (kaynaksız cümleler): {s.get('tur')}")
    return dict(sen, sahneler=out)


# ====================================================================== sahne kurulumu

def _yer_adlari(sen: dict) -> set[str]:
    out = set()
    for s in sen["sahneler"]:
        if s.get("tur") != "harita":
            continue
        for c in s.get("sehirler") or []:
            if isinstance(c, dict) and not c.get("konum"):
                out.add(str(c.get("ad")))
        for r in s.get("rotalar") or []:
            out |= {x for x in r.get("yol") or [] if isinstance(x, str)}
        for alan in ("isaretler", "madalyonlar"):
            for m in s.get(alan) or []:
                if isinstance(m.get("yer"), str) and not m.get("konum"):
                    out.add(m["yer"])
        for d in s.get("devletler") or []:
            if isinstance(d, dict) and isinstance(d.get("yayilma_merkezi"), str):
                out.add(d["yayilma_merkezi"])
        for alan in ("savas", "kusatma"):   # Faz-87
            o = s.get(alan) or {}
            if isinstance(o.get("yer"), str) and not o.get("konum"):
                out.add(o["yer"])
    return {x for x in out if x and x != "None"}


def konumlari_tamamla(sen: dict, g, onbellek: Path) -> dict:
    """Faz-83: bilinmeyen tarihî yer adlarını (Sivrihisar, Eflak, İnceğiz…) tek bir Gemini çağrısıyla boylam/enlemle
    tamamlar; makul sınır dışı yanıtlar atılır. Sonuç önbelleğe yazılır ve coğrafya modülüne eklenir."""
    from motor.anlatim import cografya as cg
    bilinen = json.loads(onbellek.read_text()) if onbellek.exists() else {}
    eksik = []
    for ad in sorted(_yer_adlari(sen)):
        if ad in bilinen:
            continue
        try:
            cg.sehir_konumu(ad)
        except cg.CografyaHatasi:
            eksik.append(ad)
    if eksik and g is not None:
        try:
            y = _gemini_json(g, "Aşağıdaki tarihî yer adlarının (şehir, kale, ova, bölge) yaklaşık konumunu ver. Bölge "
                             "ise bölgenin ortası. Bilmiyorsan o adı yanıta koyma. Yalnız JSON: {\"Ad\": [boylam, enlem]}\n"
                             + "\n".join(f"- {a}" for a in eksik), "anlatim_konum")
            for ad, v in (y or {}).items():
                if (ad in eksik and isinstance(v, (list, tuple)) and len(v) == 2
                        and -30 <= float(v[0]) <= 150 and -10 <= float(v[1]) <= 75):
                    bilinen[ad] = [round(float(v[0]), 3), round(float(v[1]), 3)]
        except Exception as e:   # noqa: BLE001 — konum yoksa öğe yine atılır (uydurulmaz)
            log(f"konum tamamlama yapılamadı: {type(e).__name__}: {str(e)[:120]}")
    for ad, v in bilinen.items():
        cg.SEHIRLER.setdefault(cg.sade(ad), tuple(v))
    onbellek.write_text(json.dumps(bilinen, ensure_ascii=False, indent=1))
    return bilinen


def sahneleri_dogrula(sen: dict, w: int, h: int) -> list[str]:
    """Her harita sahnesini kurar; çözülemeyen öğeleri (şehir/devlet/rota) ATAR, raporlar. Dönüş: atılanlar."""
    from motor.anlatim import cografya as cg, sahneler as sh
    atilan = []
    for i, s in enumerate(sen["sahneler"]):
        if s.get("tur") != "harita":
            continue
        bos = dict(devletler=[], sehirler=[], rotalar=[], isaretler=[], serpistir=None, savas=None, kusatma=None,
                   buyume=None, kure_acilis=False, egim=False, alan_goster=False)
        for alan in ("savas", "kusatma", "buyume"):   # Faz-87: özel harita sahneleri ayrı denenir
            if not s.get(alan):
                continue
            try:
                hh = sh.Harita(dict(s, **dict(bos, **{alan: s[alan]})), 64, 64, 4.0)
                if alan == "buyume" and hh.buyume is None:
                    raise cg.CografyaHatasi("büyüme için en az 2 yılın sınırı bulunamadı")
            except (cg.CografyaHatasi, KeyError, TypeError, ValueError) as e:
                atilan.append(f"sahne {i + 1} {alan}: {json.dumps(s[alan], ensure_ascii=False)[:60]} → {e}")
                s[alan] = None
        for alan in ("devletler", "sehirler", "rotalar", "isaretler"):
            iyi = []
            for o in s.get(alan) or []:
                tek = dict(s, **bos)
                tek[alan] = [o]
                try:
                    sh.Harita(tek, 64, 64, 1.0)
                    iyi.append(o)
                except (cg.CografyaHatasi, KeyError, TypeError, ValueError) as e:
                    atilan.append(f"sahne {i + 1} {alan}: {json.dumps(o, ensure_ascii=False)[:60]} → {e}")
            s[alan] = iyi
        iyi = []
        for m in s.get("madalyonlar") or []:
            try:
                yer = m.get("konum") or m.get("yer")
                if isinstance(yer, str):
                    cg.sehir_konumu(yer)
                elif not (isinstance(yer, (list, tuple)) and len(yer) == 2):
                    raise cg.CografyaHatasi("madalyon yeri yok")
                iyi.append(m)
            except cg.CografyaHatasi as e:
                atilan.append(f"sahne {i + 1} madalyon: {m.get('yer')} → {e}")
        s["madalyonlar"] = iyi[:2]
        sp = s.get("serpistir")
        if sp and not any(cg.sade(str(d.get("ad") if isinstance(d, dict) else d)) == cg.sade(str(sp.get("devlet")))
                          for d in s.get("devletler") or []):
            s["serpistir"] = None
    return atilan


STIL = ("Cinematic historical painting, dramatic natural light, rich detail, accurate period clothing, armor and "
        "architecture, strong single focal point, no text, no letters, no watermark, no modern objects.")


def gorselleri_uret(sen: dict, konu: str, cikti: Path, en_cok: int, uretici=None, ekonomik: bool = False,
                    uretici_ekonomik=None) -> list[str]:
    """Dönem resimleri (Gemini görsel). Öncelik: kanca → madalyonlar → tam ekran 'gorsel'. Bütçe: en_cok resim.
    Olmazsa: kanca metinle sürer, madalyon düşer, 'gorsel' sahnesi önceki haritayla sürer (hepsi raporlanır)."""
    notlar = []
    if uretici is None and os.environ.get("GEMINI_API_KEY"):
        try:
            from motor.varlik import ai_gorsel
            uretici = ai_gorsel.Uretici(os.environ["GEMINI_API_KEY"], eszamanli=4)
            if ekonomik and uretici_ekonomik is None:   # kanca dışı resimler önce ekonomik modelle
                uretici_ekonomik = ai_gorsel.Uretici(os.environ["GEMINI_API_KEY"],
                                                     modeller_=tuple(reversed(ai_gorsel.MODELLER)), eszamanli=4)
        except Exception as e:   # noqa: BLE001
            notlar.append(f"görsel üretici açılamadı: {e}")
    dikey = sen.get("_dikey", True)
    tam = "9:16" if dikey else "16:9"
    isler = []   # (öncelik, hedef sözlük, dosya, oran, etiket)
    for i, s in enumerate(sen["sahneler"]):
        if s.get("tur") == "kanca":
            isler.append((0, s, cikti / f"kanca_{i:03d}.png", tam, f"sahne {i + 1} kanca"))
        for j, m in enumerate(s.get("madalyonlar") or [] if s.get("tur") == "harita" else []):
            isler.append((1, m, cikti / f"madalyon_{i:03d}_{j}.png", "1:1", f"sahne {i + 1} madalyon {j + 1}"))
        if s.get("tur") == "gorsel":
            isler.append((2, s, cikti / f"gorsel_{i:03d}.png", tam, f"sahne {i + 1} görsel"))
    # Faz-84: karakter referansları (en çok 2) — aynı yüz/kıyafet için sahnelere referans resim olarak verilir
    referans = {}
    for k in (sen.get("karakterler") or [])[:2]:
        ad_k, tarif = str(k.get("ad") or "").strip(), str(k.get("tarif") or "").strip()
        if not (ad_k and tarif):
            continue
        dosya = cikti / f"karakter_{re.sub(r'[^a-z0-9]+', '-', ad_k.lower())[:30]}.png"
        try:
            if not dosya.exists() and uretici:
                r = (uretici_ekonomik if ekonomik and uretici_ekonomik else uretici).uret(
                    f"Character reference portrait, waist-up, neutral background, facing camera: {tarif}. {STIL}", "1:1")
                dosya.write_bytes(r["veri"])
            if dosya.exists():
                referans[ad_k] = (dosya.read_bytes(), tarif)
        except Exception as e:   # noqa: BLE001 — referans yoksa sahneler yine çizilir (tutarlılık zayıf)
            notlar.append(f"karakter referansı ({ad_k}) üretilemedi: {type(e).__name__}: {str(e)[:80]}")
    # Faz-84: bütçe sırasına göre seçilir, sonra 4'lü paralel üretilir (uzun videoda ~50 resim sırayla çok yavaştı)
    from concurrent.futures import ThreadPoolExecutor
    bekleyen = []
    for _, hedef, dosya, oran, ad in sorted(isler, key=lambda x: x[0]):
        if dosya.exists():
            hedef["dosya"] = str(dosya)
        elif not uretici or not hedef.get("gorsel_istemi"):
            notlar.append(f"{ad}: resim yok ({'üretici yok' if not uretici else 'istem yok'})")
        elif len(bekleyen) >= en_cok:
            notlar.append(f"{ad}: resim sınırı ({en_cok}) doldu")
        else:
            bekleyen.append((hedef, dosya, oran, ad))

    def tek(is_):
        hedef, dosya, oran, ad = is_
        try:
            u = uretici_ekonomik if (ekonomik and uretici_ekonomik and ("kanca" not in ad or ekonomik == "hepsi")) \
                else uretici
            ref = referans.get(str(hedef.get("karakter") or "").strip())
            if ref:   # aynı kişi: referans resim + tarif
                r = u.uret(f"The person shown in the reference image ({ref[1]}) appears in this scene with the same face, "
                           f"beard and clothing: {hedef['gorsel_istemi']}. {STIL}", oran, referanslar=[ref[0]])
            else:
                r = u.uret(f"{hedef['gorsel_istemi']}. {STIL}", oran)
            dosya.write_bytes(r["veri"])
            hedef["dosya"] = str(dosya)
            return None
        except Exception as e:   # noqa: BLE001
            return f"{ad} üretilemedi: {type(e).__name__}: {str(e)[:100]}"
    with ThreadPoolExecutor(max_workers=4) as ex:
        notlar += [n for n in ex.map(tek, bekleyen) if n]
    # resmi olmayan tam ekran 'gorsel' sahneleri → önceki harita (ya da kart)
    onceki = None
    for i, s in enumerate(sen["sahneler"]):
        if s.get("tur") == "harita":
            onceki = {k: v for k, v in s.items() if k not in ("anlatim", "madalyonlar")}
        if s.get("tur") == "gorsel" and not s.get("dosya"):
            yedek = dict(onceki or {"tur": "kart", "kart_basligi": konu, "ogeler": [{"ikon": "harita", "etiket": konu}]})
            yedek["anlatim"] = s["anlatim"]
            sen["sahneler"][i] = yedek
            notlar.append(f"sahne {i + 1}: dönem görseli yok → {yedek['tur']} sahnesiyle sürdü")
    return notlar


# ====================================================================== ses, altyazı, kurgu

SHORTS_EN_COK_SN = 89.5   # Faz-127: Shorts 3 dk'ya kadar olabilir; hedef 45-75 sn, güvenlik sınırı 90 sn


# Faz-88b: anlatım temposu (karakter/sn). Gemini ağır okursa hafifçe hızlandırılır (perde değişmez); belgesel
# anlatımı için Shorts daha canlı, uzun video daha sakin. Hızlı okunan ses yavaşlatılmaz.
HEDEF_TEMPO = {"shorts": 15.0, "uzun": 14.0}
EN_COK_TEMPO = {"shorts": 1.08, "uzun": 1.10}


def tempo_ayarla(cs: list[dict], sureler: dict, bicim: str, rapor: dict, hizlandir_fn=None) -> list[str]:
    hizlandir_fn = hizlandir_fn or hizlandir
    if not sureler or not all(v.get("wav") for v in sureler.values()):
        return []
    kr = sum(len(c["metin"]) for c in cs)
    sn = sum(float(v["sure_sn"]) for v in sureler.values())
    if sn <= 0:
        return []
    hiz = kr / sn
    hedef = HEDEF_TEMPO.get(bicim, 14.0)
    rapor["ses_temposu"] = {"once": round(hiz, 2), "sonra": round(hiz, 2), "hedef": hedef}
    if hiz >= hedef * 0.98:
        return []
    oran = min(EN_COK_TEMPO.get(bicim, 1.08), hedef / hiz)
    rapor["_tempo_orani"] = oran
    for v in sureler.values():
        v["sure_sn"] = hizlandir_fn(Path(v["wav"]), oran)
    rapor["ses_temposu"]["sonra"] = round(kr / sum(float(v["sure_sn"]) for v in sureler.values()), 2)
    return [f"anlatım temposu {hiz:.1f} → {rapor['ses_temposu']['sonra']:.1f} kr/sn (%{(oran - 1) * 100:.0f} hızlandırıldı)"]


def hizlandir(wav: Path, oran: float) -> float:
    """WAV'ı perde değiştirmeden hızlandırır (ffmpeg atempo); yeni süreyi döndürür."""
    gecici = wav.with_suffix(".hiz.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-filter:a", f"atempo={oran:.4f}", str(gecici)],
                   check=True)
    gecici.replace(wav)
    return sf.info(str(wav)).duration


def kalite_kapisi(rapor: dict, sen: dict) -> list[str]:
    """Faz-83: yayın öncesi kalite kapısı. Hata varsa video YÜKLENMEZ; görev 'hata' olur ve sonraki turda yeniden
    denenir (EN_COK_DENEME). Düzen payları yalnız uyarıdır (rapor['duzen'])."""
    h = []
    yedek = [m for m in (rapor.get("ses_motoru") or []) if m != "gemini"]
    if yedek:   # Faz-87a: Edge de yedek sayılır (Göktürk uzun videosu Edge sesiyle 'geçti' sayılmıştı)
        h.append(f"seslendirme düşük kaliteli yedeğe ({', '.join(yedek)}) düştü")
    kanca = next((x for x in sen["sahneler"] if x.get("tur") == "kanca"), None)
    if kanca is not None and not kanca.get("dosya"):
        h.append("kanca resmi üretilemedi")
    gt = rapor.get("gorsel_tekrar") or {}
    if gt.get("tekrar_orani") is not None:   # Faz-134: aynı görüntü videoda defalarca dönüyorsa yayınlanmaz
        from motor.anlatim import gorsel_denetim as _gd
        sinir = _gd.TEKRAR_EN_COK.get(rapor.get("format") or "shorts", 0.35)
        if gt["tekrar_orani"] > sinir:
            h.append(f"görüntü tekrarı %{gt['tekrar_orani'] * 100:.0f} (sınır %{sinir * 100:.0f}) — aynı kadraj tekrar ediyor")
    if rapor.get("format") == "shorts" and (rapor.get("sure_sn") or 0) > SHORTS_EN_COK_SN + 0.5:
        h.append(f"Shorts {rapor['sure_sn']:.0f} sn — {SHORTS_EN_COK_SN + 0.5:.0f} sn sınırını aşıyor (senaryo yeniden yazılacak)")
    r = rapor.get("resim") or {}
    if r.get("planli") and r.get("uretilen", 0) < 0.5 * r["planli"]:
        h.append(f"resimlerin çoğu üretilemedi ({r.get('uretilen')}/{r['planli']})")
    return h


def cumleler(sen: dict) -> list[dict]:
    out = []
    for i, s in enumerate(sen["sahneler"]):
        for c in s["anlatim"]:
            out.append({"id": f"S{len(out) + 1}", "metin": c["metin"].strip(), "kartlar": c.get("kartlar") or [], "sahne": i,
                        **({"konusan": c["konusan"]} if c.get("konusan") else {})})
    return out


def zamanla(cs: list[dict], sureler: dict, n_sahne: int) -> tuple[list[dict], list[float]]:
    t = 0.35
    for c in cs:
        c["bas"] = t
        c["sure"] = float(sureler[c["id"]]["sure_sn"])
        t += c["sure"] + CUMLE_ARASI
    sahne_sure = [0.0] * n_sahne
    for j in range(n_sahne):
        ic = [c for c in cs if c["sahne"] == j]
        if not ic:
            continue
        bas = ic[0]["bas"] if j else 0.0
        sonraki = next((c["bas"] for c in cs if c["sahne"] > j), t + 0.8)
        sahne_sure[j] = sonraki - bas
    return cs, sahne_sure


def kaynakca(cs: list[dict], ara: dict, en_cok: int = 8) -> list[dict]:
    """Faz-122: açıklamaya 'Kaynaklar' — videoda GERÇEKTEN kullanılan kartların kaynakları, en çok kullanılandan
    başlayarak (kitap/makale önce, ansiklopedi sonra). Dönüş: [{"baslik", "url"}]."""
    kart = {k["id"]: k for k in ara.get("kartlar") or []}
    kaynak = {k["id"]: k for k in ara.get("kaynaklar") or []}
    sayac: dict[str, int] = {}
    for c in cs:
        for kid in c.get("kartlar") or []:
            for kn in (kart.get(kid) or {}).get("kaynaklar") or []:
                sayac[kn] = sayac.get(kn, 0) + 1
    sira = sorted(sayac, key=lambda x: ((kaynak.get(x) or {}).get("tur") == "ansiklopedi", -sayac[x], x))
    out, gorulen = [], set()
    for kn in sira:
        k = kaynak.get(kn)
        if not k or not str(k.get("baslik") or "").strip():
            continue
        anahtar = (k.get("url") or k["baslik"]).strip().lower()
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        out.append({"baslik": str(k["baslik"]).strip()[:120], "url": str(k.get("url") or "").strip()})
        if len(out) >= en_cok:
            break
    return out


def konusma_zarfi(cs: list[dict], sureler: dict, toplam: float, fps: int = 30) -> list[float]:
    """Faz-120: dudak senkronu — anlatım sesinin kare başına (30/sn) 0..1 açıklık zarfı. Cümle başına normalize
    (kısık cümlede de ağız açılır), hafif yumuşatma; sessiz yerler 0."""
    n = int(math.ceil(toplam * fps)) + fps
    z_ = np.zeros(n, np.float32)
    for c in cs:
        try:
            x, sr = sf.read(str(sureler[c["id"]]["wav"]), dtype="float32")
        except Exception:   # noqa: BLE001 — sesi okunamayan cümlede ağız kapalı kalır
            continue
        if x.ndim > 1:
            x = x.mean(axis=1)
        p = max(1, sr // fps)
        m = len(x) // p
        if m == 0:
            continue
        e = np.sqrt((x[: m * p].reshape(m, p) ** 2).mean(axis=1))
        ref = float(np.percentile(e, 90)) + 1e-6
        e = np.clip((e / ref - 0.12) / 0.88, 0, 1) ** 0.8
        e = np.convolve(e, np.array([0.25, 0.5, 0.25], np.float32), mode="same")
        b = int(round(c["bas"] * fps))
        k = min(len(e), n - b)
        if k > 0:
            z_[b:b + k] = np.maximum(z_[b:b + k], e[:k])
    return [round(float(v), 2) for v in z_]


def konusmacilari_duzelt(sen: dict) -> list[str]:
    """Faz-120: 'konusan' yalnız o sahnede countryball'ı olan bir ülke olabilir; değilse alan silinir (anlatıcı
    okur). İlk cümle her zaman anlatıcı (kanca)."""
    notlar, ilk = [], True
    for i, s_ in enumerate(sen.get("sahneler") or [], 1):
        toplar = {str(d.get("iso") or "").upper() for d in s_.get("toplar") or []}
        for c in s_.get("anlatim") or []:
            k = c.get("konusan")
            if k is not None:
                k = str(k).strip().upper()
                if ilk or k in ("", "ANLATICI", "NARRATOR") or k not in toplar:
                    c.pop("konusan", None)
                    if k not in ("", "ANLATICI", "NARRATOR"):
                        notlar.append(f"sahne {i}: konuşan '{k}' sahnede top değil — anlatıcıya verildi")
                else:
                    c["konusan"] = k
            ilk = False
    return notlar


def ses_karisimi(cs: list[dict], sureler: dict, toplam: float, yol: Path, efektler=None) -> None:
    from motor.uretim import uzun_kurgu as uk
    SR = uk.SR
    n = int(math.ceil(toplam * SR)) + SR
    anlatim = np.zeros(n, np.float32)
    for c in cs:
        x = uk._wav(sureler[c["id"]]["wav"])
        x = x / (np.abs(x).max() + 1e-6) * 0.89
        b = int(c["bas"] * SR)
        anlatim[b:b + len(x)] += x[: max(0, n - b)]
    sinir = [{"bas": 0.0, "son": toplam}]
    muzik = uk.muzik_yatagi(sinir, n / SR)[:n] * 0.16
    zarf = uk._zarf(anlatim)
    karisim = anlatim + muzik * (1 - 0.65 * zarf)
    if efektler:   # Faz-87: harita efektleri (konuşma varken biraz kısılır)
        from motor.anlatim import efekt
        karisim = karisim + efekt.yerlestir(n, SR, efektler) * (1 - 0.45 * zarf)
    karisim /= (np.abs(karisim).max() + 1e-6) / 0.95
    sf.write(str(yol), karisim, SR)


def _ass_zaman(t: float) -> str:
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def altyazi(cs: list[dict], w: int, h: int, ass: Path, srt: Path) -> None:
    """Shorts: 2-5 kelimelik parçalar (karaoke ritmi); SRT: cümle başına. Parça süresi harf sayısıyla orantılı."""
    dikey = h > w
    boy = 66 if dikey else 52
    alt = int(h * 0.20) if dikey else 70
    satirlar = [f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\n\n[V4+ Styles]\n"
                "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
                "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
                "MarginL, MarginR, MarginV, Encoding\n"
                f"Style: A,Poppins,{boy},&H00FFFFFF,&H0000D7FF,&H00101010,&H64000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,{alt},1\n\n"
                "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    srt_sat = []
    for i, c in enumerate(cs, 1):
        srt_sat.append(f"{i}\n{_srt(c['bas'])} --> {_srt(c['bas'] + c['sure'])}\n{c['metin']}\n")
        kel = c["metin"].split()
        parca = 3 if dikey else 9   # Faz-84: Shorts'ta 2-3 kelimelik parçalar
        gruplar = [kel[k:k + parca] for k in range(0, len(kel), parca)]
        harf = sum(len(" ".join(g)) for g in gruplar) or 1
        t = c["bas"]
        for gr in gruplar:
            d = c["sure"] * len(" ".join(gr)) / harf
            metin = vurgulu(gr) if dikey else " ".join(gr)
            satirlar.append(f"Dialogue: 0,{_ass_zaman(t)},{_ass_zaman(t + d)},A,,0,0,0,,{metin}")
            t += d
    ass.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    srt.write_text("\n".join(srt_sat), encoding="utf-8")


SARI = "&H28D7FF&"


def vurgulu(kelimeler: list[str]) -> str:
    """Faz-84 altyazı stili: küçük harf, parçada bir anahtar kelime sarı (özel ad / sayı, yoksa en uzun kelime)."""
    def kucuk(x):
        return x.replace("I", "ı").replace("İ", "i").lower()
    aday = [i for i, k in enumerate(kelimeler) if any(ch.isdigit() for ch in k)] or \
           [i for i, k in enumerate(kelimeler) if i > 0 and k[:1].isupper()]
    if not aday:
        uz = max(range(len(kelimeler)), key=lambda i: len(kelimeler[i]))
        aday = [uz] if len(kelimeler[uz]) >= 6 else []
    out = []
    for i, k in enumerate(kelimeler):
        k2 = kucuk(k)
        out.append(f"{{\\c{SARI}}}{k2}{{\\c&HFFFFFF&}}" if aday and i == aday[0] else k2)
    return " ".join(out)


def _srt(t: float) -> str:
    return f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(t * 1000 % 1000):03d}"


def kurgu(video: Path, ses: Path, ass: Path, cikti: Path, gom: bool) -> None:
    fontlar = KOK / "assets" / "fonts" / "anlatim"
    vf = f"subtitles={ass}:fontsdir={fontlar}" if gom else "null"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(ses), "-filter_complex",
                    f"[0:v]{vf}[v];[1:a]loudnorm=I=-14:TP=-1.5:LRA=11[a]", "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(cikti)], check=True)


def kapak(sen: dict, w: int, h: int, yol: Path) -> None:
    """Uzun video kapağı (1280×720). Faz-83: kanca resmi (çarpıcı dönem sahnesi) zemin; yoksa ilk tam ekran resim,
    o da yoksa ilk harita karesi. Üstte kancanın vurgu metni (kısa, büyük, sarı), altta küçük başlık şeridi."""
    import cairo
    from PIL import Image
    from motor.anlatim import cizim as z, sahneler as sh
    W, H = 1280, 720
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(srf)
    resim = next((x.get("dosya") for x in sen["sahneler"] if x.get("tur") in GORSEL_TURLERI and x.get("dosya")), None)
    kanca = next((x for x in sen["sahneler"] if x.get("tur") == "kanca"), {})
    if resim:
        im = Image.open(resim).convert("RGB")
        o = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * o) + 1, int(im.height * o) + 1), Image.LANCZOS)
        x0, y0 = (im.width - W) // 2, int((im.height - H) * 0.3)
        c.set_source_surface(z.pil_yuzey(im.crop((x0, y0, x0 + W, y0 + H))), 0, 0)
        c.paint()
    else:
        spec = next((x for x in sen["sahneler"] if x.get("tur") == "harita"), sen["sahneler"][0])
        sh.sahne({k: v for k, v in spec.items() if k not in ("baslik", "sayac", "kanca_yazi", "kure_acilis")},
                 W, H, 4.0).ciz(c, 3.9)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.05)
    g.add_color_stop_rgba(0.55, 0, 0, 0, 0.25)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.85)
    c.set_source(g)
    c.paint()
    ilk_harita = next((x for x in sen["sahneler"] if x.get("kanca_yazi")), {})
    vurgu = kanca.get("vurgu_metni") or ilk_harita.get("kanca_yazi") or sen.get("baslik", "")
    ys = z.yazi(z.buyuk(vurgu), 110, "kalin", (1, 0.86, 0.25), kontur=8, kontur_renk=(0.08, 0.05, 0.02), golge=10,
                en_genis=1150)
    z.yuzey_ciz(c, ys, W / 2, H * 0.62)
    bs = z.yazi(sen.get("baslik", ""), 40, "baslik", (1, 0.97, 0.9), kontur=3, kontur_renk=(0, 0, 0), golge=5, en_genis=1180)
    z.yuzey_ciz(c, bs, W / 2, H - 30 - bs.get_height() / 2)
    gecici = yol.with_suffix(".png")
    srf.write_to_png(str(gecici))
    Image.open(gecici).convert("RGB").save(yol, quality=90)
    gecici.unlink()


# ====================================================================== ana akış

DUNYA_UZUN = {"kelime": (1250, 1550), "hedef_sn": (570, 760)}   # Faz-103: Bilgi Topu TV belgeseli 10-12 dk (~25 TL)


def uret(konu: str, bicim: str, kimlik: str, is_kok: Path, cikti: Path, g=None, havuz_fn=None, olc_fn=None) -> dict:
    import otonom_uret as ou
    if tarz() == "dunya":
        BICIM["uzun"] = dict(BICIM["uzun"], **DUNYA_UZUN)
    from motor.anlatim import cografya as cg, video
    from motor.uretim import seslendirme
    b = BICIM[bicim]
    w, h = b["w"], b["h"]
    is_ = Path(is_kok) / kimlik
    is_.mkdir(parents=True, exist_ok=True)
    vid = Path(cikti) / "video"
    vid.mkdir(parents=True, exist_ok=True)
    gundem_bilgi = None
    if konu.strip().startswith("@gundem"):   # Faz-96: konu üretim anında gündemden (önbellekli: tekrar denemede aynı)
        from motor.studyo import gundem
        gb = is_ / "gundem.json"
        if gb.exists():
            gundem_bilgi = json.loads(gb.read_text())
        else:
            if g is None and os.environ.get("GEMINI_API_KEY"):
                g = ou.gemini(os.environ["GEMINI_API_KEY"], 900.0)
            kul = gundem.kullanilmis()
            gundem_bilgi = gundem.konu_sec(g, kul) if g is not None else {"konu": None, "neden": "Gemini yok"}
            if not gundem_bilgi.get("konu"):
                gundem_bilgi["konu"] = gundem.yedek_konu(None, kul)
                gundem_bilgi["yedek"] = True
            gb.write_text(json.dumps(gundem_bilgi, ensure_ascii=False))
        konu = gundem_bilgi["konu"]
        log(f"gündem konusu: {konu} ({gundem_bilgi.get('gundem') or gundem_bilgi.get('neden')})")
    global _TUREV_ODAK, _BENZERLIK_EK
    _TUREV_ODAK = ""
    _BENZERLIK_EK = ""
    turev = None
    if konu.strip().startswith("@uzun:"):   # Faz-122: uzun belgeselden türeyen Shorts — araştırma yeniden kullanılır
        turev = turev_yukle(konu.strip())
        konu = turev["konu"]
        _TUREV_ODAK = turev["odak"]
        if not (is_ / "arastirma.json").exists():
            (is_ / "arastirma.json").write_text(json.dumps(turev["arastirma"], ensure_ascii=False, indent=1))
        log(f"uzun belgeselden Shorts: {konu}")
    parca = None
    if konu.strip().startswith("@parca:"):   # Faz-126: iki bölümlü Shorts (1. bölüm merakta bırakır → takip)
        _, no, konu = konu.strip().split(":", 2)
        parca = int(no)
        _TUREV_ODAK = parca_odagi(parca)
        log(f"iki bölümlü hikâye: {parca}. bölüm — {konu}")
    from motor.anlatim.cizim import dil
    rapor = {"konu": konu, "format": bicim, "kimlik": kimlik, "motor": "anlatim", "notlar": [], "tarz": tarz(),
             **({"parca": parca} if parca else {}),
             **({"turev": {k: turev[k] for k in ("uzun", "aci")}} if turev else {}),
             "cesitlilik": {k: v for k, v in cesitlilik(konu, bicim).items() if not k.startswith("_")},
             "dil": dil(), **({"gundem": gundem_bilgi} if gundem_bilgi else {})}
    t0 = time.time()
    # 1) araştırma (önbellekli)
    if (is_ / "arastirma.json").exists():
        ara = json.loads((is_ / "arastirma.json").read_text())
    else:
        if gorselsiz() and havuz_fn is None and g is None and os.environ.get("GEMINI_API_KEY"):
            g = ou.gemini(os.environ["GEMINI_API_KEY"], 900.0)
        arama = madde_onerisi(g, konu) if gorselsiz() and havuz_fn is None else []
        if arama:
            rapor["arama"] = arama
            log(f"araştırma maddeleri: {arama}")
        havuz = havuz_fn(konu) if havuz_fn else ou.havuz_kur(konu, arama)
        ara, _ = ou.kartlar_kur(havuz, kimlik, en_cok=30 if bicim == "shorts" else 60)
        (is_ / "arastirma.json").write_text(json.dumps(ara, ensure_ascii=False, indent=1))
    log(f"araştırma: {len(ara['kartlar'])} kart")
    anma = os.environ.get("ANMA", "").strip()
    if anma and not any(k["id"] == "Y1" for k in ara["kartlar"]):   # Faz-85: yıldönümü (kuyruktan, elle doğrulanmış)
        ara["kartlar"].insert(0, {"id": "Y1", "guven": "dogrulanmis", "iddia": f"{konu} tarihi: {anma}"})
        rapor["yildonumu"] = anma
    # 2) senaryo (önbellekli)
    if (is_ / "anlatim_senaryo.json").exists():
        sen = json.loads((is_ / "anlatim_senaryo.json").read_text())
    else:
        if g is None:
            anahtar = os.environ.get("GEMINI_API_KEY")
            if not anahtar:
                raise AnlatimHatasi("anahtar", "GEMINI_API_KEY yok")
            g = ou.gemini(anahtar, 900.0 if bicim == "shorts" else 3000.0)   # uzun: 8+ bölüm çağrısı
        sen = senaryo_uret(g, konu, ara, bicim)
        oran, eski = benzerlik(sen)
        if bicim == "shorts" and oran >= BENZERLIK_ESIGI:   # Faz-123: kanalda tekrar eden kanca — bir kez yeniden yaz
            log(f"kanca son videolardan birine çok benziyor (%{oran * 100:.0f}: '{eski[:60]}') → yeniden yazım")
            _BENZERLIK_EK = (f"\n\nÖZGÜNLÜK: kanaldaki şu kancaya çok benzeyen bir açılış YAZMA: “{eski}”. Farklı bir "
                             "açılış kalıbı, farklı kelimeler ve farklı bir merak noktası seç.")
            sen = senaryo_uret(g, konu, ara, bicim)
            _BENZERLIK_EK = ""
            oran, eski = benzerlik(sen)
        rapor["kanca_benzerligi"] = {"oran": oran, "en_benzer": eski[:120]}
        rapor["dogrulama"] = dogrula(g, sen, ara)   # Faz-97: her cümle kartlarla karşılaştırılır (hatalı bilgi yok)
        sen["_dikey"] = h > w
        (is_ / "anlatim_senaryo.json").write_text(json.dumps(sen, ensure_ascii=False, indent=1))
    # 3) sahne doğrulama (önce bilinmeyen yer adları Gemini'yle konumlanır) + 4) görseller
    try:
        if g is None and os.environ.get("GEMINI_API_KEY"):
            g = ou.gemini(os.environ["GEMINI_API_KEY"], 120.0)
    except Exception:   # noqa: BLE001
        g = None
    rapor["tamamlanan_konumlar"] = len(konumlari_tamamla(sen, g, is_ / "konumlar.json"))
    rapor["atilan_ogeler"] = sahneleri_dogrula(sen, w, h)
    rapor["notlar"] += haritalari_zenginlestir(sen)
    # Faz-117: ÖN KAPI — ses/resim/render (asıl maliyet) başlamadan süre tahmini; hedefin çok üstündeyse dur
    toplam_kelime = sum(len(str(c.get("metin") or "").split()) for s_ in sen["sahneler"] for c in s_.get("anlatim") or [])
    ust = BICIM[bicim]["kelime"][1]
    rapor["kelime"] = toplam_kelime
    if toplam_kelime > ust * 1.3:
        raise AnlatimHatasi("on_kapi", f"senaryo {toplam_kelime} kelime (üst sınır {ust}) — video hedeften çok uzun "
                                       "olacak; ses/resim/render maliyeti harcanmadan durduruldu")
    # 5) seslendirme — Faz-87c: görsel/klipten ÖNCE: ses başarısız olursa pahalı görsellere para harcanmaz
    if tarz() == "dunya":   # Faz-120: iki sesli diyalog — geçersiz konuşmacılar anlatıcıya
        rapor["notlar"] += konusmacilari_duzelt(sen)
    cs = cumleler(sen)
    girdi = [{"id": c["id"], "metin": c["metin"], **({"konusan": c["konusan"]} if c.get("konusan") else {})}
             for c in cs]
    rapor["diyalog_cumle"] = sum(1 for c in cs if c.get("konusan"))
    sureler = None
    if olc_fn is None and seslendirme.tercih() == "gemini" and os.environ.get("GEMINI_API_KEY"):
        try:   # Faz-84: tutarlı ses — büyük parçalar, tek model, anormal süre denetimi
            from motor.anlatim import seslendir
            sureler = seslendir.seslendir(girdi, is_)
            rapor["ses_modeli"] = next(iter(sureler.values())).get("model")
        except Exception as e:   # noqa: BLE001
            # Faz-87a: Edge/Piper ya da cümle cümle (her cümlede farklı ton) yedeğe DÜŞÜLMEZ — kötü sesli video
            # yayınlanmaz; iş hata verir, görev sonraki turda yeniden denenir.
            raise AnlatimHatasi("seslendirme", f"Gemini seslendirme tamamlanamadı: {str(e)[:200]}") from None
    if sureler is None:
        sureler = (olc_fn or seslendirme.olc)(girdi)
    motorlar = {v["motor"] for v in sureler.values()}
    rapor["ses_motoru"] = sorted(motorlar)
    if tarz() == "harita":   # Faz-89: onarımdan sonra kalan harita dışı sahne haritaya çevrilir (resim üretilmez)
        rapor["notlar"] += harita_yalniz_duzelt(sen)
    from motor.anlatim import anlamsal as _an   # Faz-142: anlama göre kamera niyeti + anlamsal plan (rapor)
    rapor["notlar"] += _an.kamera_uygula(sen["sahneler"])
    rapor["anlamsal_plan"] = [{k: v for k, v in p_.items() if k != "cumle_anlamlari"} for p_ in _an.plan(sen["sahneler"])]
    birlesim = None
    if os.environ.get("GORSEL_KIMLIK", "0") == "1":   # Faz-139: görsel kimlik üreteci (açma-kapama anahtarı)
        from motor.anlatim import gorsel_kimlik as gk
        _aile = "dunya" if tarz() == "dunya" else "tarih"
        birlesim = gk.sec(_aile, kimlik, gk.gecmis())
        gk.uygula(birlesim, _aile, dikey=(bicim == "shorts"))
        rapor["gorsel_birlesim"] = birlesim
    if tarz() == "dunya":   # Faz-103: karma — çizimli haritada madalyon (resim) yok; dunya/harita dışı tür kalmasın
        stil = os.environ.get("DUNYA_STIL") or (birlesim or {}).get("palet") \
            or ("canli", "gece", "altin")[video_sirasi() % 3]   # Faz-134: art arda aynı değil
        rapor["gorunum"] = stil   # Faz-109: video başına görünüm çeşitliliği (gece ağırlıklı: çok izlenen tarz)
        for s_ in sen["sahneler"]:
            s_.setdefault("_stil", stil)
            if s_.get("tur") == "harita":
                s_.pop("madalyonlar", None)
        from motor.anlatim import dunya_istem as _di, veri_sahneleri  # noqa: F401 — Faz-136: veri sahneleri kaydı
        sen["sahneler"] = [s_ for s_ in sen["sahneler"] if s_.get("tur") in _di.DUNYA_TURLERI] or sen["sahneler"]
    if tarz() != "dunya" and birlesim:   # Faz-139: palet kimlik üretecinden (uygula'da uygulandı)
        rapor["tema"] = birlesim["palet"]
    elif tarz() != "dunya":   # Faz-134: harita teması video başına döner (art arda iki video aynı görünmez)
        from motor.anlatim import cizim as _cz
        rapor["tema"] = _cz.tema_uygula(_cz.TEMA_SIRASI[video_sirasi() % len(_cz.TEMA_SIRASI)])
    planli_resim = sum(1 for s in sen["sahneler"] if s.get("tur") in GORSEL_TURLERI)
    if not gorselsiz():   # Faz-89/96: harita ve dünya biçimlerinde resim yok (maliyet: senaryo + ses)
        rapor["notlar"] += gorselleri_uret(sen, konu, is_, b["ai_gorsel"], ekonomik=EKONOMIK_MODEL[bicim])
    uretilen_resim = sum(1 for s in sen["sahneler"] if s.get("tur") in GORSEL_TURLERI and s.get("dosya"))
    rapor["resim"] = {"planli": planli_resim, "uretilen": uretilen_resim}
    rapor["duzen"] = {k: round(v, 2) for k, v in duzen_paylari(sen["sahneler"]).items()}
    rapor["notlar"] += tempo_ayarla(cs, sureler, bicim, rapor)
    cs, sahne_sure = zamanla(cs, sureler, len(sen["sahneler"]))
    toplam = sum(sahne_sure)
    if bicim == "shorts" and toplam > SHORTS_EN_COK_SN:   # Faz-84/127: Shorts sınırı geçmez — en çok %12 hızlandır
        oran = toplam / (SHORTS_EN_COK_SN - 1.0)
        if oran * rapor.get("_tempo_orani", 1.0) <= 1.15:   # tempo + 60 sn: toplam en çok %15
            for v in sureler.values():
                v["sure_sn"] = hizlandir(Path(v["wav"]), oran)
            cs, sahne_sure = zamanla(cs, sureler, len(sen["sahneler"]))
            toplam = sum(sahne_sure)
            rapor["notlar"].append(f"anlatım %{(oran - 1) * 100:.0f} hızlandırıldı (Shorts süre sınırı)")
    rapor["sure_sn"] = round(toplam, 2)
    lo, hi = b["hedef_sn"]
    if not lo * 0.8 <= toplam <= hi * 1.25:
        rapor["notlar"].append(f"süre {toplam:.1f} sn (hedef {lo}-{hi})")
    # Faz-86b: klipler seslendirmeden SONRA — sahne süreleri bilinince ekran süresinin KLIP_ORANI'ı (%25) video olur
    from motor.anlatim import klip
    if not gorselsiz():
        rapor["notlar"] += klip.klipleri_uret(sen, bicim, is_, w, h, sahne_sureleri=sahne_sure,
                                              hedef_sn=klip.KLIP_ORANI * toplam)
    klipli = [s for s in sen["sahneler"] if s.get("klip")]
    rapor["klip"] = {"adet": len(klipli), "ekran_sn": round(sum(s.get("klip_sn", 0) for s in klipli), 1),
                     "oran": round(sum(min(s.get("klip_sn", 0), d) for s, d in zip(sen["sahneler"], sahne_sure)
                                       if s.get("klip")) / max(1.0, toplam), 2)}
    # 6) görüntü
    for j, s in enumerate(sen["sahneler"]):   # Faz-88: harita animasyonu anlatımla uyumlu (cümle başlangıç anları)
        if s.get("tur") in ("harita", "dunya", "gorsel", "kanca"):   # Faz-115: görselde de cümle başına yeni çekim
            ic = [c for c in cs if c["sahne"] == j]
            if ic:
                sb = ic[0]["bas"] if j else 0.0
                s["_cumle_anlari"] = [round(c["bas"] - sb, 2) for c in ic]
    zarf = konusma_zarfi(cs, sureler, toplam, FPS)   # Faz-120: konuşan countryball (dudak senkronu)
    diyalog = any(c.get("konusan") for c in cs)
    for j, s in enumerate(sen["sahneler"]):
        if s.get("tur") == "dunya" and tarz() != "dunya":   # Faz-121: Tarih Sahnesi — konuşan top/pop sesi yok
            s["_ciddi"] = True
            s.pop("toplar", None)
            continue
        if s.get("tur") == "dunya" and s.get("toplar"):
            ic = [c for c in cs if c["sahne"] == j]
            if ic:
                sb = ic[0]["bas"] if j else 0.0
                k0 = int(sb * FPS)
                son = (ic[-1]["bas"] + ic[-1]["sure"] + 1.0 - sb)
                s["_ses_zarfi"] = zarf[k0:k0 + int(son * FPS) + FPS]
                s["_konusma"] = [{"bas": round(c["bas"] - sb, 2), "son": round(c["bas"] - sb + c["sure"], 2),
                                  **({"konusan": c["konusan"]} if c.get("konusan") else {})} for c in ic]
                s["_diyalog"] = diyalog
    from motor.anlatim import gorsel_paket as gp_   # Faz-128: fotoğraf (Commons) + uydudan yere iniş (Sentinel-2)
    try:
        rapor["gorsel_atif"] = gp_.on_hazirlik(sen)
    except Exception as e:   # noqa: BLE001 — indirme sorunu videoyu düşürmez (öğe atlanır)
        rapor["gorsel_atif"] = []
        rapor["notlar"].append(f"görsel paket indirilemedi: {str(e)[:120]}")
    rapor["foto_sayisi"] = sum(1 for s_ in sen["sahneler"] for f in s_.get("foto") or [] if f.get("_dosya"))
    rapor["yakin_sayisi"] = sum(1 for s_ in sen["sahneler"] if (s_.get("yakin") or {}).get("_katmanlar"))
    from motor.anlatim import yaolsaydi  # noqa: F401,E402 — 'dunya' sahne türünü kaydeder (Faz-112: iki kanalda)
    from motor.anlatim import veri_sahneleri  # noqa: F401,E402 — Faz-136: nokta / olcek / yazi
    from motor.anlatim import arsiv_sahnesi  # noqa: F401,E402 — Faz-137: tarihî eser (portre/minyatür/ferman)
    from motor.anlatim import kure_sahnesi  # noqa: F401,E402 — Faz-140: illüstrasyon küre + akış
    from motor.anlatim import guc_nehri  # noqa: F401,E402 — Faz-143: güç nehri
    from motor.anlatim import olcek_teleskobu as _ot  # noqa: E402 — Faz-144: ölçek teleskobu
    from motor.anlatim import (gorunmez, alternatif, akis_motoru, cok_olcek, zaman_katman, strateji,  # noqa: F401,E402
                               kayip_sehir, astronomi, deprem_lab, sehir_katman, fay3b, sehir3b)   # Faz-148/149/151
    rapor["olcek_hesap"] = [_ot.hesap_kaydi(s_) for s_ in sen["sahneler"] if s_.get("tur") == "teleskop"]
    from motor.anlatim import fizik_sahnesi as _fz  # noqa: E402 — Faz-145: fizik simülasyonu + model kartı
    rapor["fizik_model"] = []
    for s_ in sen["sahneler"]:
        if s_.get("tur") == "fizik":
            try:
                rapor["fizik_model"].append(_fz.model_karti(s_))
            except _fz.FizikHatasi as e:
                rapor["fizik_model"].append({"hata": str(e)})
    for s_ in sen["sahneler"]:   # güç nehri yalnız araştırma kartındaki kaynaklı değerleri çizer
        if s_.get("tur") == "nehir":
            s_["_kaynaklar"] = [k_["id"] for k_ in ara.get("kartlar") or []]
    rapor["arsiv_sayisi"] = sum(1 for s_ in sen["sahneler"] if s_.get("tur") == "arsiv" and s_.get("_dosya"))
    liste = [{"spec": s, "sure": d} for s, d in zip(sen["sahneler"], sahne_sure) if d > 0]
    sessiz = is_ / "goruntu.mp4"
    if tarz() == "dunya":
        from motor.anlatim import yaolsaydi as _yo
        _yo.CAKISMA.clear()
    r = video.render(liste, sessiz, w, h, FPS, log)
    if tarz() == "dunya":   # Faz-99: yazı çakışması canlı denetimi (saniye sayısı; 0 olmalı)
        rapor["yazi_cakismasi"] = len(_yo.CAKISMA)
        rapor["uydu_doku"] = dict(_yo.DOKU_KAYNAK)   # Faz-101: hangi uydu dokusu (net: nasa_21600 / ssc_8k)
        if _yo.CAKISMA:
            log(f"UYARI yazı çakışması: {len(_yo.CAKISMA)} saniyede örtüşen etiket")
    try:   # Faz-134: görüntü tekrar ölçümü (kalite kapısı aşırı tekrarı durdurur)
        from motor.anlatim import gorsel_denetim
        rapor["gorsel_tekrar"] = gorsel_denetim.olc(sessiz, bicim)
    except Exception as e:   # noqa: BLE001 — ölçüm yapılamazsa video düşmez
        rapor["notlar"].append(f"görsel tekrar ölçülemedi: {str(e)[:100]}")
    rapor["sinir_kaynaklari"] = r["raporlar"]
    if r.get("harita_denetim"):
        rapor["harita_denetim"] = r["harita_denetim"]
    ses = is_ / "ses.wav"
    ses_karisimi(cs, sureler, toplam, ses, efektler=r.get("sesler"))
    ass, srt = is_ / "altyazi.ass", vid / f"{kimlik}.srt"
    altyazi(cs, w, h, ass, srt)
    mp4 = vid / f"{kimlik}.mp4"
    kurgu(sessiz, ses, ass, mp4, gom=(bicim == "shorts"))
    if bicim == "uzun":
        try:
            kapak(sen, w, h, vid / f"{kimlik}_thumbnail.jpg")
        except Exception as e:   # noqa: BLE001
            rapor["notlar"].append(f"kapak üretilemedi: {e}")
    # 7) yayın sözleşmesi (yayin_isi.py bunları okur)
    senaryo_yayin = {"baslik": sen.get("baslik"), "aciklama": sen.get("aciklama") or "", "atif": cg.ATIF + " " + IKON_ATIF
                     + ("\nGörseller: " + "; ".join(rapor.get("gorsel_atif") or []) if rapor.get("gorsel_atif") else ""),
                     "kaynakca": kaynakca(cs, ara),
                     "kanca": "S1", "cumleler": [{"id": c["id"], "metin": c["metin"], "kartlar": c["kartlar"]} for c in cs]}
    (is_ / "senaryo.json").write_text(json.dumps(senaryo_yayin, ensure_ascii=False, indent=1))
    (is_ / "konu.json").write_text(json.dumps({"baslik": sen.get("baslik") or konu, "konu": konu}, ensure_ascii=False))
    bolumler = None
    if bicim == "uzun" and sen.get("bolumler"):
        bas = {}
        for c in cs:
            bas.setdefault(c["sahne"], c["bas"])
        bolumler = [{"baslik": bl["ad"], "bas_sn": round(bas.get(bl["ilk_sahne"], 0.0) if i else 0.0, 1)}
                    for i, bl in enumerate(sen["bolumler"])]
    rapor["gorsel_imza"] = gorsel_imza(sen)   # Faz-135: görsel hafızaya yazılır (yayin_isi → durum)
    try:   # Faz-138: görsel özgünlük raporu (son 10 videoyla; ölçüm modu — yayını durdurmaz)
        from motor.anlatim import ozgunluk as oz
        yeni = {"kimlik": oz.kimlik(sen, rapor), "kare": oz.kare_izleri_video(sessiz, bicim)}
        o = oz.ozgunluk(yeni, oz.gecmis_oku())
        rapor.update(gorsel_kimlik=yeni["kimlik"], kare_izi=yeni["kare"],
                     ozgunluk={"puan": o["puan"], "karsilastirilan": o["karsilastirilan"],
                               "en_benzer": o["en_benzer"][:1]})
        (Path(cikti) / f"ozgunluk_{kimlik}.md").write_text(oz.rapor_md(kimlik, o, yeni))
        if o["puan"] < oz.UYARI_PUANI:
            rapor["notlar"].append(f"görsel özgünlük düşük: {o['puan']}/100 (en benzer: "
                                   f"{(o['en_benzer'] or [{}])[0].get('video')})")
    except Exception as e:   # noqa: BLE001 — ölçüm yapılamazsa video düşmez
        rapor["notlar"].append(f"özgünlük ölçülemedi: {str(e)[:100]}")
    rapor["kalite_hatalari"] = kalite_kapisi(rapor, sen)
    gecti = (mp4.exists() and mp4.stat().st_size > 100_000 and lo * 0.6 <= toplam <= hi * 1.4
             and not rapor["kalite_hatalari"])
    rapor.update(gecti=gecti, mp4={"yol": str(mp4), "boyut": mp4.stat().st_size if mp4.exists() else 0},
                 bolumler=bolumler, sure_toplam_sn=round(time.time() - t0, 1))
    (Path(cikti) / f"otonom_kurgu_{kimlik}.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1))
    log(f"bitti: {mp4} ({toplam:.1f} sn video, {rapor['sure_toplam_sn']} sn iş) gecti={gecti}")
    return rapor


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=("uret",))
    ap.add_argument("--konu", required=True)
    ap.add_argument("--mod", choices=tuple(BICIM), default="shorts")
    ap.add_argument("--kimlik", required=True)
    ap.add_argument("--is", dest="is_", default="/tmp/otonom_is")
    ap.add_argument("--cikti", default="/tmp/otonom_cikti")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(KOK))
    from motor.orkestrasyon import butce, maliyet
    cikti = Path(a.cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    maliyet.baslat([])   # maliyet fişi; harcama sınırı yalnız kullanıcı HAFTALIK_LIMIT_TL koyduysa (butce)
    kosu_id = (f"{os.environ['GITHUB_RUN_ID']}-{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}"
               if os.environ.get("GITHUB_RUN_ID") else f"yerel-{int(time.time())}")
    kilit = butce.baslat(kosu_id, a.mod, [a.mod])
    rapor_yolu = cikti / f"otonom_kurgu_{a.kimlik}.json"
    try:
        r = uret(a.konu, a.mod, a.kimlik, Path(a.is_), cikti)
        kod = 0 if r["gecti"] else 3
    except AnlatimHatasi as e:
        log(f"HATA {e}")
        r, kod = {"gecti": False, "asama": e.asama, "hata": str(e)}, 2
    except butce.ButceKilidiAsildi as e:
        log(f"HAFTALIK LİMİT: {e}")
        r, kod = {"gecti": False, "asama": "butce", "hata": str(e)}, 2
    except Exception as e:   # noqa: BLE001 — Faz-83: neden rapora yazılsın (sağlık uyarısı gösterir), koşu yine başarısız
        neden = str(e)
        if "prepayment credits are depleted" in neden or "HTTP 402" in neden:
            neden = "Gemini ön ödemeli bakiyesi bitti (HTTP 402) — AI Studio'dan bakiye yüklenmeli"
        log(f"HATA {type(e).__name__}: {neden[:300]}")
        import traceback
        print("".join(traceback.format_exc().splitlines(True)[-12:]), file=sys.stderr, flush=True)
        r, kod = {"gecti": False, "asama": "beklenmeyen", "hata": neden[:400]}, 2
    finally:
        oz = maliyet.aktif().ozet()
        (cikti / "maliyet_fisi.json").write_text(json.dumps({"ozet": oz, "kayitlar": maliyet.aktif().kayitlar},
                                                           ensure_ascii=False, indent=1))
    r["maliyet"] = {"usd": oz["toplam"].get("usd"), "tl": oz["toplam"].get("tl")}
    log(f"maliyet: {r['maliyet']}")
    rapor_yolu.write_text(json.dumps(r, ensure_ascii=False, indent=1))
    kilit.bitir("tamam" if r.get("gecti") else "hata")
    butce.kapat()
    return kod


if __name__ == "__main__":
    sys.exit(main())
