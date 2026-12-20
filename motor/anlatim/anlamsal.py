"""Faz-142: ANLAMSAL YÖNETMEN — görüntü, anlatılan bilginin türüne göre seçilir (her cümleye aynı şablon değil).

Her anlatım cümlesi bir ANLAM taşır (senaryoyu yazan model 'anlam' alanını doldurur; eksikse buradaki sezgisel
etiketleyici tamamlar):
  olay · degisim · karsilastirma · buyukluk · neden · hareket · sure · tanim

Sahne düzeyinde:
  - ANLAM BLOĞU: sahnenin baskın anlamı. Aynı anlamı, aynı yerde sürdüren kısa sahneler gereksiz kırılmadır →
    birleştirme istenir (devamlılık: Shorts'ta sahne en az ~3 sn, uzunda ~6 sn).
  - GÖRSEL FİİL: anlam → o anlamı gösteren teknikler (karşılaştırma → ölçek/yan yana; değişim → büyüme/dönüşüm…).
    Baskın anlamı karşılayan teknik yoksa senaryo onarıma döner.
  - KAMERA NİYETİ: anlam → kamera dili (olay: olayın içine in; büyüklük: geri çekil; değişim: sabit kal, değişim
    ön planda). Modelin kamera hareketi vermediği sahnelerde kod uygular.
"""
from __future__ import annotations

import re

ANLAMLAR = ("olay", "degisim", "karsilastirma", "buyukluk", "neden", "hareket", "sure", "tanim")

ANAHTAR = [   # öncelik sırasıyla (ilk eşleşen kazanır)
    ("neden", r"\b(bu yüzden|bu nedenle|çünkü|nedeniyle|sonucunda|yol açtı|yol açar|sayesinde|dolayı|bu da)\b"),
    ("karsilastirma", r"\b(daha (büyük|küçük|uzun|kısa|hızlı|yavaş|fazla|az|yüksek|derin|kalabalık)|katı|kat daha|"
                      r"kıyasla|karşılaştır|oysa|ise\b.*\b(ise|kadar)|kadar büyük|yarısı|iki katı)"),
    ("degisim", r"\b(dönüştü|değişti|genişledi|küçüldü|arttı|azaldı|büyüdü|çöktü|yükseldi|düştü|haline geldi|"
                r"hâline geldi|yıkıldı|bölündü|birleşti|daraldı|eridi)\b"),
    ("hareket", r"\b(yürüdü|ilerledi|geçti|göç|sefer|akın|uzandı|ulaştı|kaçtı|çekildi|rota|yola çıktı|aktı|"
                r"sürüklendi|yayıldı|taşındı)\w*"),
    ("sure", r"\b(\d+[\.\d]*\s*(yıl|gün|ay|saat|dakika|yüzyıl)\s*(sürdü|boyunca)|boyunca|süresince|süre(n|si))\b"),
    ("buyukluk", r"(\d[\d\.,]*\s*(km²|km2|km|metre|m\b|ton|milyon|milyar|bin\b|kilogram|kg|°|derece|%)|"
                 r"yüzölçüm|büyüklüğ|uzunluğ|yüksekliğ|nüfus)"),
    ("olay", r"(\b1\d{3}\b|\b20\d\d\b|savaş|fethett|imzala|kuruldu|öldü|doğdu|patlak|başladı|ilan ett)"),
]

# anlam → onu gösteren teknikler ("tur:x" sahne türü, diğerleri sahne alanı)
FIIL = {
    "karsilastirma": {"tur:karsilastirma", "tur:olcek", "tur:nokta", "tasi", "alan_goster", "karsilastirma"},
    "buyukluk": {"tur:olcek", "tur:nokta", "tur:yazi", "tasi", "sayac", "alan_goster", "rozetler", "buyuk_yazi",
                 "bilgi_karti", "panel"},
    "degisim": {"buyume", "isgal", "tur:zaman", "efekt", "tasi", "gorunum", "ulkeler"},
    "hareket": {"rotalar", "oklar", "ordular", "ticaret", "akis", "savas", "kusatma"},
    "sure": {"tur:zaman", "takvim", "sayac"},
}
FIIL_AD = {"karsilastirma": "karşılaştırma (olcek / nokta / karsilastirma / tasi / alan_goster)",
           "buyukluk": "büyüklük (olcek / nokta / yazi / sayac / tasi)",
           "degisim": "değişim (buyume / isgal / zaman / efekt)",
           "hareket": "hareket (rotalar / oklar / ordular / akis)",
           "sure": "süre (zaman / takvim / sayac)"}
KAMERA_NIYET = {"olay": "yaklas", "buyukluk": "uzaklas", "degisim": "sabit", "sure": "sabit",
                "karsilastirma": "kay", "hareket": "takip", "neden": "kay", "tanim": "serbest"}
EN_AZ_SAHNE_KELIME = {"shorts": 7, "uzun": 14}   # ~2,3 kelime/sn → Shorts ~3 sn, uzun ~6 sn


def etiket_tahmin(metin: str) -> str:
    m = str(metin or "").lower()
    for anlam, desen in ANAHTAR:
        if re.search(desen, m):
            return anlam
    return "tanim"


def cumle_anlami(c: dict) -> str:
    a = str(c.get("anlam") or "").strip().lower()
    return a if a in ANLAMLAR else etiket_tahmin(c.get("metin", ""))


def _acik(c: dict) -> str | None:
    a = str(c.get("anlam") or "").strip().lower()
    return a if a in ANLAMLAR else None


def sahne_anlami(s: dict, yalniz_acik: bool = False) -> str | None:
    """Baskın anlam (tanım dışı en sık; yoksa tanım). yalniz_acik: yalnız modelin yazdığı etiketler (sezgisel tahmin
    yanlış pozitif verebilir — denetim ve kamera kararı yalnız açık etiketle). Etiket yoksa None."""
    say: dict = {}
    for c in s.get("anlatim") or []:
        a = _acik(c) if yalniz_acik else cumle_anlami(c)
        if a is None:
            continue
        say[a] = say.get(a, 0) + 1
    adaylar = [(n, -i, a) for i, (a, n) in enumerate(say.items()) if a != "tanim"]
    return max(adaylar)[2] if adaylar else ("tanim" if say else (None if yalniz_acik else "tanim"))


def teknikler(s: dict) -> set:
    t = {f"tur:{s.get('tur')}"}
    t |= {k for k, v in s.items() if v and not k.startswith("_")}
    for k in ("bilgi_karti", "buyuk_yazi"):
        if s.get(k):
            t.add(k)
    return t


def _kadraj(s):
    from motor.anlatim import uretim as u
    return u.kadraj(s)


def denetle(sahneler: list[dict], bicim: str) -> list[str]:
    h = []
    cumleler = [c for s in sahneler for c in s.get("anlatim") or []]
    if cumleler:
        eksik = sum(1 for c in cumleler if str(c.get("anlam") or "").lower() not in ANLAMLAR)
        if eksik / len(cumleler) > 0.3:
            h.append(f"{eksik}/{len(cumleler)} cümlede 'anlam' yok — her cümleye anlam ekle "
                     f"({' / '.join(ANLAMLAR)})")
    en_az = EN_AZ_SAHNE_KELIME.get(bicim, 7)
    onceki_a, onceki_k, onceki_t = None, None, None
    uyum = 0
    for i, s in enumerate(sahneler, 1):
        a = sahne_anlami(s, yalniz_acik=True)
        k = _kadraj(s)
        kelime = sum(len(str(c.get("metin") or "").split()) for c in s.get("anlatim") or [])
        ayni_yer = (k is None or onceki_k is None or
                    (abs(k[0] - onceki_k[0]) < 2 and abs(k[1] - onceki_k[1]) < 2))
        if (i > 1 and a and kelime < en_az and a == onceki_a and ayni_yer and s.get("tur") == onceki_t
                and s.get("tur") not in ("kanca",)):
            h.append(f"sahne {i}: gereksiz sahne kırılması — önceki sahneyle aynı anlamı ({a}) aynı yerde sürdürüyor "
                     f"ve çok kısa ({kelime} kelime); önceki sahneyle BİRLEŞTİR (yeni cümle aynı sahnede yeni hareket "
                     "başlatsın)")
        gerek = FIIL.get(a)
        if gerek and not (teknikler(s) & gerek) and uyum < 3:
            uyum += 1
            h.append(f"sahne {i}: anlatım {a.upper()} ama görsel bunu göstermiyor — {FIIL_AD[a]} kullan")
        onceki_a, onceki_k, onceki_t = a, k or onceki_k, s.get("tur")
    return h


def kamera_uygula(sahneler: list[dict]) -> list[str]:
    """Modelin kamera hareketi vermediği harita/dünya sahnelerine anlamın kamera niyetini uygular."""
    notlar, say = [], 0
    for s in sahneler:
        if s.get("tur") not in ("harita", "dunya"):
            continue
        niyet = KAMERA_NIYET.get(sahne_anlami(s, yalniz_acik=True))
        k = s.get("kamera")
        if not isinstance(k, dict) or s.get("kamera_son") or k.get("son") or niyet in (None, "serbest", "kay", "takip"):
            continue
        bas = k.get("bas") if isinstance(k.get("bas"), dict) else k
        try:
            g = float(bas["genislik_km"])
            m = list(bas["merkez"])
        except (KeyError, TypeError, ValueError):
            continue
        son = {"merkez": m, "genislik_km": g * {"yaklas": 0.55, "uzaklas": 1.8}.get(niyet, 1.0)}
        # Faz-154: harita ve dünya sahneleri kamerayı "kamera" + "kamera_son" olarak okur. Eskiden harita için
        # {"bas", "son"} yazılıyordu; Harita bunu tanımadığından merkez varsayılana (Akdeniz) düşüyor, harita
        # karanlık/boş çiziliyordu (Göktürk Shorts'u 14–22 sn).
        s["kamera"] = dict(bas)
        s["kamera_son"] = son
        s["_kamera_niyeti"] = niyet
        say += 1
    if say:
        notlar.append(f"anlamsal kamera: {say} sahneye anlama göre kamera hareketi verildi")
    return notlar


def plan(sahneler: list[dict]) -> list[dict]:
    from motor.anlatim import ozgunluk as oz
    out = []
    for i, s in enumerate(sahneler, 1):
        a = sahne_anlami(s)
        out.append({"sahne": i, "tur": s.get("tur"), "anlam": a,
                    "cumle_anlamlari": [cumle_anlami(c) for c in s.get("anlatim") or []],
                    "fiil_uyumu": (bool(teknikler(s) & FIIL[a]) if a in FIIL else None),
                    "kamera_niyeti": KAMERA_NIYET.get(a), "kamera": oz._kamera_sinifi(s)})
    return out


ISTEM = """ANLAMSAL YÖNETMEN (zorunlu): her anlatım cümlesine "anlam" ekle — "olay" (bir şey oldu), "degisim" (bir şey
dönüştü/büyüdü/küçüldü), "karsilastirma" (iki şey kıyaslanıyor), "buyukluk" (bir ölçü/sayı/büyüklük), "neden"
(neden-sonuç), "hareket" (yer değiştirme, sefer, göç, akış), "sure" (zaman uzunluğu), "tanim" (açıklama).
Görüntüyü cümlenin anlamı belirler: karşılaştırma → iki şeyi gerçek ölçekte yan yana göster (olcek / nokta /
karsilastirma / tasi); büyüklük → sayıyı ölçekle hissettir (olcek / nokta / sayac); değişim → dönüşümün kendisini
göster (buyume / isgal / zaman); hareket → yolu ve akışı göster (rotalar / oklar / ordular); süre → zamanın akışını
göster (zaman / takvim). Aynı anlamı aynı yerde sürdüren cümleler AYNI sahnede kalır (yeni cümle o sahnede yeni bir
hareket başlatır); sahne yalnız anlam, yer ya da zaman değişince değişir. Kamera anlamın parçasıdır: olayda olayın
içine in, büyüklükte geri çekil, değişimde sabit kal ki değişim görünsün."""
