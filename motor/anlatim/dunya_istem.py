"""Faz-96 — "Dünyanın En… / Ya Olsaydı?" biçimi: senaryo istemi ve kalite kapısı (tarz=dunya).

Yalnız 'dunya' sahneleri (yaolsaydi.Dunya): uydu haritası, ülke boyama, countryball'lar, oklar, rozetler, sayaçlar,
yer işaretleri, sıralama halkası. Resim/klip yok → video başına maliyet yalnız senaryo + seslendirme.
"""
from __future__ import annotations

HAREKETLI = ("ulkeler", "toplar", "oklar", "tasi", "rozetler", "takvim", "noktalar", "sira", "carpisma", "isgal", "ordular", "bilgi_karti", "buyuk_yazi")

KILAVUZ = """SAHNE TÜRÜ: "tur": "dunya" — uydu görüntülü dünya haritası üstünde canlı animasyon. Alanlar:
- "etiket": üstte küçük konu çipi "KONU | ALT BAŞLIK" (ör. "DEPREM | EN ÇOK", "TAKAS | TÜRK – İNGİLİZ"); her sahnede
  aynı ya da bölüme göre değişen kısa çip.
- "baslik": YALNIZ ilk sahnede, ekranda büyük kanca yazısı (en çok 7 kelime, soru ya da şok edici iddia).
- "kamera": {"merkez": [boylam, enlem], "genislik_km": 600-12000}, "kamera_son": {...} (yakınlaşma/kayma).
  Vermezsen kamera sahnedeki öğeleri otomatik kadrajlar.
- "ulkeler": [{"iso": "TR"}] — ISO 3166-1 alfa-2 kodu. Ülke şekli BAYRAĞIYLA dolar (kanalın imzası; parlayan
  kumaş). "renk": "#hex" verirsen düz renkle boyanır (yalnız tema rengi gerekiyorsa). Her sahnede en az 1 ülke boya.
- "ordular": [{"iso": "DE", "konum": [lon, lat], "hedef": [lon, lat], "sayi": 12}] — bayraklı küçük asker topları
  kümesi konumdan hedefe yürür ve cephe hattına açılır (saldırı, sefer, savunma anları).
- "bilgi_karti": {"ust": "POLONYA", "baslik": "SALDIRI BAŞLAR", "alt": "1 Eylül · Alman ordusu sınırı geçer",
  "deger": "1939", "ikon": "tank", "cumle": 0} — koyu bilgi kartı (önemli olay/rakam anında; videoda 2-4 kez).
- "buyuk_yazi": {"yazi": "NİSAN 1940", "ust": "DANİMARKA · NORVEÇ", "cumle": 0} — ekran ortasında büyük vurgu
  yazısı (tarih, "İŞGAL", "TESLİM", çarpıcı rakam); kartla aynı sahnede KULLANMA.
- "isgal": {"saldiran": "TR", "hedef": "GR"} — saldıranın bayrağı hedef ülkeye sınırdan ateşli bir cepheyle
  yayılır ("ya olsaydı / ele geçirir / işgal / birleşir" anlarında kullan).
- "toplar": [{"iso": "TR", "konum": [boylam, enlem], "ifade": "mutlu|kizgin|saskin|uzgun|kararli",
  "sapka": "asker|yok"}] — countryball (bayraklı sevimli top karakter); ülkeyi canlandırır, 1-3 tane.
- "oklar": [{"yol": [[boylam, enlem], ...], "ikon": "tank|ucak|gemi|asker|insan|ulasim", "renk": "#hex"}] — yol
  görünümlü hareketli ok (göç, sefer, ticaret, yolculuk).
- "tasi": {"iso": "GB", "hedef": [boylam, enlem]} — ülkenin şekli haritada kayarak başka yere gider (yer değiştirme,
  büyüklük karşılaştırması: 'Türkiye'yi Amerika'nın üstüne koyalım').
- "noktalar": [{"konum": [boylam, enlem], "etiket": "Oymyakon", "deger": "-71,2 °C", "ikon": "kar|sicak|soguk|sehir|
  nufus|deprem|hayvan|bitki|rekor|para|ev|ulasim", "renk": "#hex"}] — yer işareti + değer (dünyanın en … yeri).
- "rozetler": [{"ikon": "tank|insan|para|...", "deger": "2.700", "konum": [boylam, enlem], "renk": "#hex"}].
- "gorunum": "eski" — Faz-128: sepya/bej ESKİ HARİTA görünümü (tarihî dönem sahneleri); "yil": "1815" köşede yıl
  çipi (tarih/dönem değişince). Günümüz sahnelerinde kullanma.
- "efekt": {"tur": "yangin", "ulkeler": ["DE", "FR", ...], "cumle": 0} — ülkeler koyu kırmızıya boğulur, üstünde
  titreyen alevler (savaşın sardığı bölge). KONTRAST için hedef ülkeyi "ulkeler"de farklı düz renkle ver.
- "damga": {"yazi": "HEPSİ ÇÖKTÜ", "cumle": 1} — kırmızı lastik damga ekrana basılır (1-3 kelime, sonuç/hüküm).
- "belge": {"baslik": "İŞGAL PLANI", "alt": "Tannenbaum Harekâtı, 1940", "cumle": 0} — eski kâğıt belge kartı
  (gerçek bir belge/plan/antlaşma adı; alt satır kesin bilgi). Aynı sahnede bilgi_karti/buyuk_yazi YOK.
- "foto": [{"ara": "Swiss Alps military bunker", "konum": [boylam, enlem], "alt": "Alp sığınakları", "cumle": 1}] —
  haritaya iğnelenmiş GERÇEK fotoğraf (Wikimedia Commons'tan otomatik; "ara" İNGİLİZCE, somut arama: yer, yapı,
  manzara, nesne, harita, belge). İNSAN/portre fotoğrafı İSTEME. Sahne başına en çok 2, videoda en çok 4.
- "yakin": {"konum": [boylam, enlem]} — UYDUDAN YERE İNİŞ: kamera hedefe ~10 km'ye iner (gerçek uydu görüntüsü;
  küçük ada, kasaba, sınır noktası, baraj, kanal için). Videoda en çok 2 sahne; o sahnede "kamera_son" verme.
- "sira": {"no": 3, "baslik": "Filipinler", "alt": "yıllık ortalama deprem", "deger": "1471", "renk": "#hex"} —
  SIRALAMA videolarında her sahne bir sıra (5'ten 1'e geri sayım); ilgili ülke "ulkeler"de boyanır.
- "takvim": {"bas": 1, "son": 70, "etiket": "GÜN"} — sayarak artan gün/yıl sayacı (ne kadar sürerdi?).
- "carpisma": [boylam, enlem] — iki tarafın karşılaştığı yerde patlama/kıvılcım (yalnız tarihî savaşlarda).
Her sahnede EN AZ bir hareketli öğe; 2 cümleli sahnede EN AZ iki farklı öğe (ör. ulkeler + toplar, noktalar + rozetler).
Ekranda her 2-3 saniyede yeni bir şey olsun: kamera başka yere gitsin, yeni ülke boyansın, yeni top/rozet çıksın.
KAMERA ÇEŞİTLİLİĞİ (zorunlu): sahneler aynı yerde DURMAZ. Üç ölçeği karıştır — dünya/kıta (8000-15000 km),
bölge/ülke (2000-5000 km), yakın plan (600-1500 km); yan yana iki sahnenin kamerası farklı olsun. Karşılaştırma ve
'ya olsaydı'da başka ülkelere, okyanuslara, kıtalara git (ör. 'Türkiye'yi oraya koyalım', 'Kanada ile kıyasla').
YERLEŞİM: aynı konuma en çok bir 'nokta'; top ve rozetleri noktadan en az 3-4 derece uzağa koy (üst üste binmesin).

VERİ SAHNELERİ (Faz-136 — harita DIŞI, koyu modern zemin; video yalnız harita olmasın). Bilgiyi içeriğine göre sun:
- "tur": "nokta" — ORAN/DAĞILIM anlatırken (yüzde, "100 kişiden kaçı", nüfus payı): {"tur": "nokta", "baslik":
  "DÜNYA 100 KİŞİ OLSAYDI", "birim": "1 nokta = 80 milyon kişi", "gruplar": [{"etiket": "Asya", "deger": 59},
  {"etiket": "Afrika", "deger": 18}]} — 100 nokta gruplara ayrılır (2-5 grup, değerler gerçek ve kaynaklı).
- "tur": "olcek" — BÜYÜKLÜK KARŞILAŞTIRMASI (yükseklik, uzunluk, alan, hız, sayı): {"tur": "olcek", "baslik":
  "EN YÜKSEK YAPILAR", "birim": "m", "ogeler": [{"etiket": "Eyfel", "deger": 330}, {"etiket": "Burj Halife",
  "deger": 828}]} — 2-5 öğe sırayla büyür; oran çok büyükse otomatik daire (alan) olur.
- "tur": "yazi" — ÇARPICI TEK BİLGİ (rakam, tarih, sonuç): {"tur": "yazi", "satirlar": ["1 SAATTE", "1.670 KM"],
  "vurgu": 1, "alt": "Dünya ekvatorda bu hızla döner"} — 1-3 satır büyük yazı vurularak gelir.
Veri sahnelerinde de "anlatim" cümleleri olur; ekrandaki rakam cümlede söylenen rakamla AYNI olmalı.
- "tur": "kure" — İLLÜSTRASYON DÜNYA (Faz-140; küresel konu, iklim, rüzgâr, akıntı, kıtalar arası karşılaştırma):
  {"tur": "kure", "merkez": [35, 39], "merkez_son": [-20, 25], "ulkeler": [{"iso": "TR", "etiket": "Türkiye",
  "renk": "#e74c3c"}], "akis": "ruzgar|akinti" (isteğe bağlı), "baslik": "DÜNYANIN RÜZGÂRLARI",
  "panel": [{"baslik": "EN HIZLI", "deger": "408 km/sa"}]} — dönen 3B küre (iklim renkli kara, akan çizgiler, cam
  panel). Videoda en çok 2; uydu haritası ('dunya') ile yan yana iki sahne olmasın.
- "tur": "arsiv" — TARİHÎ KİŞİ/ESER (1900 öncesi): {"tur": "arsiv", "ara": "Wright brothers first flight 1903" gibi
  Wikimedia Commons İngilizce arama, "tip": "portre|minyatur|belge|gravur|harita", "baslik": "WRIGHT KARDEŞLER",
  "alt": "Kitty Hawk, 1903"} — gerçek eser ekranda belgesel çerçevesiyle; tarih konusunda 1-2 kez.
KARIŞIM: Shorts'ta en az 1, uzun videoda en az 3 veri sahnesi; art arda iki veri sahnesi koyma (araya harita gir);
her videoda farklı veri sahnesi türü öne çıksın."""

KONU_TURLERI = """BİÇİMİ KONUYA GÖRE SEÇ (birini):
- YA OLSAYDI: varsayımsal soru ("Türkler ile İngilizler yer değiştirse?", "Dünya dönmeyi dursaydı?"). Varsayım
  olduğunu açıkça söyle ('olsaydı', 'büyük ihtimalle'); gerçek veriler kartlardan, sonuçlar mantıklı çıkarım.
- SIRALAMA: "En … 5 ülke/şehir/yer" — 5'ten 1'e geri sayım, her sahnede 'sira' + boyalı ülke + değer.
- DÜNYANIN EN: tek bir aşırı yer/şey (en soğuk köy, en uzak ada, en kalabalık şehir) — 'noktalar' + yakınlaşma.
- KARŞILAŞTIR: iki yer/ülke ('tasi' ile şekli ötekinin üstüne taşı: gerçek büyüklük şaşırtır).
- NASIL OLDU: bir sınırın/ülkenin/şehrin kısa hikâyesi (oklar, boyama, takvim)."""


DIYALOG = """- KONUŞAN COUNTRYBALL'LAR (kanalın imzası, iki ses): anlatıcı bilgiyi verir; sahnedeki countryball'lar araya
  kendi sesleriyle kısa tepki repliği girer. Bir cümleyi top söylüyorsa o cümleye "konusan": "<ISO>" yaz (ISO, AYNI
  sahnenin 'toplar' listesinde olmalı). Kurallar: cümlelerin yaklaşık %20-35'i replik (uzun videoda %15-25); İLK
  cümle her zaman anlatıcının kancası; replik birinci tekil ve KISA (3-10 kelime): şaşkınlık, itiraz, övünme, espri
  ("Hey, o ada benim!", "Ciddi misin, 70 gün mü?"); replikte yeni rakam/iddia verirsen o da kartlardan olmalı ve
  'kartlar' alanını taşımalı. 'X ile Y savaşsa' / 'ya olsaydı' videolarında iki ülke topu karşılıklı atışsın.
  Topları alay konusu yapma, halklara hakaret yok; Türkiye topu sevimli ve özgüvenli."""


HARITA_KARMA = """İKİ SAHNE TÜRÜNÜ HARMANLA (ekran hiç durağan kalmasın):
- "dunya": uydu dünya haritası + countryball'lar + işaret/rozet/ok (yukarıdaki alanlar). İLK sahne her zaman "dunya".
- "harita": ÇİZİMLİ TARİH HARİTASI (dağlar, nehirler, devlet renkleri, ORDU BLOKLARI yürür ve ÇARPIŞIR, kavisli
  saldırı okları, savaş simgesi, tarih çipi, pusula, gemi). Konu tarih/savaş/sefer/sınır/imparatorluk/göç/icadın
  yayılması ise sahnelerin %40-60'ı "harita" olsun (savaş anlatılıyorsa en az bir "savas", yol anlatılıyorsa "rota",
  büyüme anlatılıyorsa "buyume"); modern/doğa/bilim konusunda en çok 1-2 "harita" ya da hiç. "harita" sahnesinde
  'madalyonlar' KULLANMA (bu kanalda resim üretilmez). Alanları:"""


def harita_ek() -> str:
    """Faz-103: Tarih Sahnesi'nin çizimli harita sahnesi (ordular, oklar) bu kanalda 'dunya' ile harmanlanır."""
    try:
        from motor.anlatim.uretim import SAHNE_KILAVUZU
        import re
        parca = next(p for p in re.split(r'\n(?=- "\w+":)', SAHNE_KILAVUZU) if p.startswith('- "harita"'))
        parca = "\n".join(x for x in parca.split("\n") if "madalyon" not in x)
        return HARITA_KARMA + "\n" + parca
    except Exception:   # noqa: BLE001
        return ""

VERI_TURLERI = ("nokta", "olcek", "yazi", "teleskop", "fizik", "gorunmez", "alternatif", "akis", "panel",
                "astronomi", "deprem_lab", "fay3b")   # Faz-148, Faz-149, Faz-151
DUNYA_TURLERI = ("dunya", "harita", "arsiv", "kure") + VERI_TURLERI   # Faz-137 arşiv, Faz-140 küre

TELESKOP_ISTEM = """- "tur": "teleskop" — ÖLÇEK TELESKOBU (Faz-144; çok farklı büyüklükleri — insan→dağ→gezegen→yıldız, hücre→insan,
  ülke→kıta→okyanus — bir yakınlaşma yolculuğuyla göster; videoda en çok 1): {"tur": "teleskop", "baslik":
  "EVRENDE NE KADAR KÜÇÜĞÜZ?", "boyut": "uzunluk|alan|hacim", "yon": "buyut|kucult", "nesneler": [{"ad": "İnsan",
  "deger": 1.7, "birim": "m", "kaynak": "k1"}, {"ad": "Dünya (çap)", "deger": 12742, "birim": "km", "kaynak": "k3",
  "guven": "yaklasik"}]} — 2-6 nesne, HEPSİ AYNI boyutta (çap ile alanı karıştırma); birimler: nm µm mm cm m km au
  ışık yılı / m² km² hektar / l m³ km³. Oranı SEN HESAPLAMA, kod hesaplar ve ekrana yazar; anlatımda oran söyleyeceksen
  yuvarlak ve doğru söyle ('yaklaşık 109 kat'). Her değer bir kaynak kartından; kaynakta yaklaşıksa "guven": "yaklasik".
  EVREN ÖLÇEK KATALOĞU (Faz-146 — ÖNCE BUNU KULLAN; doğrulanmış değer + kaynak + gerçekçi çizim hazır, kart gerekmez):
  {"katalog": "<kimlik>"} yaz, değer yazma. Kimlikler: """ + __import__("motor.anlatim.evren_katalog",
    fromlist=["x"]).katalog_istemi() + """. Atomdan galaksiye yolculuk için 4-8 katalog nesnesi seç (ör. proton,
  hidrojen_atomu, virus, alyuvar, insan / insan, everest, dunya, gunes, dunya_yorungesi, proxima, samanyolu, evren);
  katalog dışı nesne gerekiyorsa kaynak kartıyla değer ver. Sahne süresi nesne başına ≈2 sn olacak kadar anlatım yaz."""


FIZIK_ISTEM = """- "tur": "fizik" — FİZİK SİMÜLASYONU (Faz-145; doğa olayının NASIL işlediğini gösterir; videoda en çok 1). Kod
  gerçek denklemlerle hesaplar, ekranda "BASİTLEŞTİRİLMİŞ MODEL" yazar; bunu GERÇEK BİR TAHMİN gibi anlatma ("basit
  bir modelle bakalım", "yaklaşık olarak"). İki model:
  {"tur": "fizik", "model": "tsunami", "baslik": "TSUNAMİ NEDEN KIYIDA BÜYÜR?", "derinlik_m": 4000, "genlik_m": 1,
   "mesafe_km": 600, "kaynak": "k2"} — açık deniz derinliği/dalga yüksekliği/mesafe kartlardan; hız √(g·d), kıyıda
   yükselme Green yasası.
  {"tur": "fizik", "model": "deprem", "baslik": "DEPREM DALGALARI", "yerler": [{"ad": "İstanbul", "mesafe_km": 90}],
   "kaynak": "k4"} — P (6 km/s) ve S (3,5 km/s) dalgalarının yerlere varışı; 1-5 yer, mesafeler kartlardan.
  {"tur": "fizik", "model": "tsunami_harita", "baslik": "1755 LİZBON TSUNAMİSİ", "bolge": [-25, 25, 5, 50],
   "merkez": [-10.5, 36.5], "genlik_m": 5, "yaricap_km": 50, "sure_saat": 5, "yerler": [{"ad": "Lizbon",
   "lon": -9.14, "lat": 38.72}], "kaynak": "k3"} — Faz-147: GERÇEK deniz tabanı üzerinde 2B sığ su simülasyonu;
   dalga haritada yayılır, saatlik varış cepheleri ve yerlere varış süreleri hesaplanır. bolge [batı, güney, doğu,
   kuzey] derece (2-90° geniş), merkez denizde; yerlerin koordinatları gerçek olmalı. Varış sürelerini kesin rakam
   olarak SÖYLEME ('modelde yaklaşık yarım saat içinde'); gerçek tarihî kayıtlar kartlardan.
  Anlatımda rakam söyleyeceksen modelin çıktısıyla aynı ve yuvarlak söyle ('yaklaşık 700 km/sa')."""


def fizik_acik() -> bool:
    """Faz-145: fizik simülasyonu anahtarı (FIZIK_SIM=1) — örnek onaylanana dek kapalı."""
    import os
    return os.environ.get("FIZIK_SIM", "0") == "1"


def teleskop_acik() -> bool:
    """Faz-144: ölçek teleskobu anahtarı (OLCEK_TELESKOP=1) — örnek onaylanana dek kapalı."""
    import os
    return os.environ.get("OLCEK_TELESKOP", "0") == "1"

TEKNIKLER = {   # Faz-111: elimizdeki bütün animasyon teknikleri — her video farklı bir harman öne çıkarır
    "nokta": "nokta-veri oran sahnesi (tur: nokta)", "olcek": "ölçek karşılaştırması (tur: olcek)",
    "yazi": "kinetik büyük yazı (tur: yazi)", "kure": "dönen illüstrasyon küre + akış (tur: kure)",
    "isgal": "bayrak yayılması (isgal)", "ordular": "yürüyen bayraklı ordu birlikleri (ordular)",
    "bilgi_karti": "koyu bilgi kartı (bilgi_karti)", "buyuk_yazi": "ekran ortası büyük yazı (buyuk_yazi)",
    "tasi": "ülkeyi başka yere taşıma (tasi)", "carpisma": "iki topun çarpışması (carpisma)",
    "oklar": "yol/rota oku + araç simgesi (oklar)", "sira": "geri sayım halkası (sira)",
    "takvim": "akan tarih/sayaç (takvim)", "rozetler": "simgeli değer rozetleri (rozetler)",
    "harita": "çizimli tarih haritası sahnesi (tur: harita — ordular çarpışır, rota, büyüme)",
    # Faz-128 görsel paket
    "yakin": "uydudan yere iniş (yakin)", "foto": "haritaya iğnelenmiş gerçek fotoğraf (foto)",
    "belge": "eski kâğıt belge kartı (belge)", "damga": "kırmızı damga (damga)",
    "efekt": "yanan bölge efekti (efekt: yangin)", "gorunum": "eski harita görünümü + yıl çipi (gorunum: eski)",
}


def kullanilan_teknikler(sahneler: list[dict]) -> set:
    k = set()
    for s in sahneler:
        if s.get("tur") in ("harita", "kure") + VERI_TURLERI:
            k.add(s["tur"])
        k |= {t for t in TEKNIKLER if t not in ("harita", "kure") + VERI_TURLERI and s.get(t)}
        k |= {t for t in ("ulkeler", "toplar", "noktalar") if s.get(t)}
    return k


def teknik_karmasi(konu: str, bicim: str) -> str:
    """Her videoda aynı şablon olmasın: konuya göre dönen 4 'öne çıkan' teknik + genel çeşitlilik kuralı."""
    import zlib
    ad = list(TEKNIKLER)
    i = zlib.crc32((konu + bicim).encode()) % len(ad)
    sec = [ad[(i + k * 3) % len(ad)] for k in range(4)]
    en_az = 6 if bicim == "shorts" else 9
    return ("TEKNİK HARMANI (her video farklı görünsün): bu videoda şunları ÖNE ÇIKAR (konuya uymayanı zorlama, "
            "yerine uyan başka bir tekniği seç): " + ", ".join(TEKNIKLER[t] for t in sec)
            + f". Video boyunca toplam EN AZ {en_az} farklı teknik kullan (ulkeler/toplar/noktalar dahil); aynı "
              "tekniği art arda sahnelerde tekrarlama, sırayla değiştir.")

def istem(konu: str, ara: dict, bicim: str, ek: str = "", bolum: dict | None = None, taslak: list | None = None) -> str:
    from motor.anlatim.cizim import kanal
    kartlar = "\n".join(f"{k['id']} [{k['guven']}]: {k['iddia']}" for k in ara["kartlar"])
    if bicim == "shorts":
        uzunluk = ("Toplam 100-160 kelime (≈45-75 sn; 80 saniyeyi GEÇME), 8-14 'dunya' sahnesi, sahne başına 1-2 KISA "
                   "cümle (cümle en çok 15 kelime). Faz-127 (1,5 ayda 22 bin aboneye ulaşan rakip kanaldan dersler):\n"
                   "  • AÇILIŞ: ilk sahnede büyük yazı kısa bir merak kancası ('BİLİYOR MUYDUN?', 'GİZLİ KOMŞU', 'ENKLAV' "
                   "gibi 1-3 kelime) ve hedef ülke parlak bayrakla; mümkünse KONTRAST: çevresi tek düz renk (renk), hedef "
                   "farklı — göz ilk karede hedefi bulsun. İlk cümle şaşırtıcı iddia ya da soru.\n"
                   "  • YAPI: cevabı 2-4 NUMARALI sebep/örnekle ver; her birinin başında büyük yazı ('1. COĞRAFYA', "
                   "'2. PAHALI İŞGAL'). Her 2-3 sn yeni bir görsel olay (zoom, ok, rozet, bayrak dolması, işaret).\n"
                   "  • TÜRKİYE BAĞI (zorunlu, kartlardan): Türkiye/İstanbul ile kıyas (alan, nüfus, mesafe: 'nüfusu "
                   "İstanbul'un onda biri'), Türkçedeki adı/kökeni ya da Osmanlı/Türk tarihiyle bağlantısı.\n"
                   "  • KAPANIŞ: son sahnede büyük yazıyla izleyiciye YORUMDA cevaplayacağı, tartışma açan bir soru ('EN "
                   "TUHAF SINIR HANGİSİ?', 'SENCE BAŞKA VAR MI?'); son cümle aynı soruyu sorar. Veda/abone çağrısı YOK.")
    else:
        uzunluk = ("Toplam 900-1300 kelime (≈7-10 dk), 30-50 'dunya' sahnesi, sahne başına 1-3 cümle; bölümler arasında "
                   "'etiket' değişsin.")
    harita_bolumu = harita_ek() + "\n" + teknik_karmasi(konu, bicim)
    if teleskop_acik():
        harita_bolumu += "\n" + TELESKOP_ISTEM
    if fizik_acik():
        harita_bolumu += "\n" + FIZIK_ISTEM
    from motor.anlatim import gz_ortak as _gz
    if _gz.istem("dunya"):
        harita_bolumu += "\n" + _gz.istem("dunya")
    import zlib
    if harita_bolumu and zlib.crc32(konu.encode()) % 3 == 0:   # Faz-104: tarih dışı konularda da ara sıra çizimli harita
        harita_bolumu += ("\nBU VİDEODA (konu tarih olmasa da) en az 1 çizimli 'harita' sahnesi kullan: 'rota' (nehir, "
                          "göç, yol, sefer), 'konum' ya da 'karsilastirma' türünde; uydu sahneleriyle sırayla karıştır.")
    return f"""Sen Türkçe "{kanal()["ad"]}" kanalının yazar-yönetmenisin: dünya haritası üstünde hareketli animasyonlarla,
izleyiciyi ekranda tutan şaşırtıcı bilgiler (bilim, tarih, coğrafya, şehirler, ülkeler, hayvanlar, bitkiler, rekorlar,
'dünyanın en…'leri ve 'ya olsaydı?' soruları). Konu: {konu}.{ek}
{uzunluk}
{KONU_TURLERI}
{harita_bolumu}
KURALLAR:
- Yalnız aşağıdaki araştırma kartlarındaki bilgileri kullan. Sayı, yıl, ad ya da iddia içeren HER cümle "kartlar"
  alanında ilgili kart kimliklerini taşımalı. Uydurma rakam YOK. [tartismali] kartlarda 'tahminen', 'kaynaklara göre'.
- Dil sade, samimi, merak uyandırıcı Türkçe; izleyiciye 'sen' diye seslen. Sayıları RAKAMLA yaz (1.471, -71,2 °C).
- Din/etnik kışkırtma, halklara hakaret, felaket/ölümle alay ya da ölümü kutlama YOK; şu an süren gerçek bir savaşta
  taraf tutma YOK. Tarihî/sınır konularında (Hatay, Kıbrıs, Louisiana…) yalnız kartlardaki olgular, taraf tutmadan.
- ASKERÎ GÜÇ / "X ile Y savaşsa" / "X komşularına saldırsaydı" videoları (kanalın sevilen türü): bunun bir VARSAYIM
  olduğunu açıkça söyle ("bir senaryo düşünelim", "olsaydı"); asker, tank, uçak, gemi, bütçe gibi SAYILAR yalnız
  kartlardan; sonucu rakamlara, coğrafyaya ve ittifaklara dayanan bir yorum olarak anlat ("büyük ihtimalle"), kesin
  hüküm verme; nükleer silah/kitlesel ölüm sahnesi yok. Görseller: ordular, isgal, oklar, bilgi_karti (rakamlar),
  carpisma, rozetler.
- Kanal Türkiye'de, Türk izleyiciye: Türklerin büyük zaferlerini/fetihlerini tersine çeviren varsayımlar
  ("Malazgirt kaybedilseydi", "Bizans İstanbul'u koruyabilseydi", "Türkler Anadolu'ya gelmeseydi") ve Türk tarihini
  küçümseyen dil YOK; başlıklar merak uyandırsın ama saygılı olsun.
- ALTERNATİF TARİH ("Osmanlı yıkılmasaydı ne olurdu"): önce gerçekte ne olduğu (kartlardan), sonra varsayım kısmı
  açıkça "olsaydı" diliyle; varsayımı tarihî eğilimlere dayandır.
  Tarihî savaşlarda bile nefret sembolü (gamalı haç vb.) yok; countryball'lar bugünkü bayraklarla.
- Konum [boylam, enlem] doğru olsun (Oymyakon [143.2, 63.46]); ISO kodları doğru olsun.
{DIYALOG}
{KILAVUZ}

ARAŞTIRMA KARTLARI:
{kartlar}

YANIT: yalnız JSON:
{{"baslik": "video başlığı (Türkçe, en çok 70 karakter; kanalın en çok izlenen başlık kalıbı: şaşırtıcı gerçek ya da soru + 1-2 emoji, örn. «Haritalar Türkiye'yi Küçük Gösteriyor! 🤯 Gerçek Boyutu», «Hatay Neden 1939'da Türkiye'ye Katıldı? 🇹🇷»; Türkiye bağlantısı varsa öne çıkar; iddia kartlarla doğru olmalı, yalan vaat yok)",
  "aciklama": "2-3 cümlelik YouTube açıklaması",
  "sahneler": [{{"tur": "dunya", "etiket": "…", "baslik": "…", "ulkeler": [...], "toplar": [...],
                 "anlatim": [{{"metin": "…", "kartlar": ["C3"]}}, {{"metin": "…", "konusan": "TR"}}]}}]}}"""


def denetle(sahneler: list[dict], bicim: str) -> list[str]:
    from motor.anlatim import yaolsaydi as yo
    h = []
    try:
        isolar = set(yo.ulke_verisi())
    except Exception:   # noqa: BLE001 — veri inmezse ISO denetimi atlanır (render zaten hata verir)
        isolar = None
    yanlis = [i for i, s in enumerate(sahneler, 1) if s.get("tur") not in DUNYA_TURLERI]
    if yanlis:
        h.append(f"dünya biçimi: sahne {yanlis[:6]} geçersiz — sahneler yalnız {', '.join(DUNYA_TURLERI)} olabilir")
    veri = [i for i, s in enumerate(sahneler) if s.get("tur") in VERI_TURLERI]   # Faz-136: harita dışı veri sahneleri
    gerek_veri = 1 if bicim == "shorts" else max(3, len(sahneler) // 8)
    if len(sahneler) >= 5 and len(veri) < gerek_veri:
        h.append(f"yalnız {len(veri)} veri sahnesi var — en az {gerek_veri} ekle (oran → 'nokta', büyüklük → 'olcek', "
                 "çarpıcı rakam → 'yazi'); video yalnız harita olmasın")
    if any(b - a == 1 for a, b in zip(veri, veri[1:])):
        h.append("iki veri sahnesi art arda — araya bir harita sahnesi koy")
    if sum(1 for s in sahneler if s.get("tur") == "kure") > 2:   # Faz-140
        h.append("'kure' sahnesi en çok 2 olabilir")
    if sahneler and sahneler[0].get("tur") != "dunya":
        h.append("ilk sahne 'dunya' olmalı (büyük kanca yazısı 'baslik' ile)")
    if sahneler and not sahneler[0].get("baslik"):
        h.append("ilk sahnede 'baslik' (ekranda büyük kanca yazısı, en çok 7 kelime) yok")
    if sahneler and not sahneler[0].get("etiket"):
        h.append("ilk sahnede 'etiket' (KONU | ALT BAŞLIK) yok")
    # Faz-103: tarih anlatılıyorsa çizimli harita (ordular/oklar/büyüme) ZORUNLU — Gemini karmayı atlıyordu
    metin = " ".join(str(c.get("metin") or "") for s in sahneler for c in s.get("anlatim") or []).lower()
    import re as _re
    eski_yil = [int(y) for y in _re.findall(r"\b(1[0-8]\d\d|19[0-4]\d)\b", metin)]
    tarih_sozu = sum(metin.count(k) for k in ("savaş", "imparator", "sefer", "fetih", "fethet", "kuşat", "ordu", "yüzyıl",
                                              "krallı", "hanlığ", "sultan", "çar ", "işgal"))
    if len(eski_yil) >= 2 or tarih_sozu >= 2:
        harita_say = sum(1 for s in sahneler if s.get("tur") == "harita")
        gerek = 2 if bicim == "shorts" else max(3, len(sahneler) // 4)
        if harita_say < gerek:
            h.append(f"tarih anlatılıyor ama yalnız {harita_say} 'harita' sahnesi var — en az {gerek} çizimli 'harita' "
                     "sahnesi ekle (savas: iki ordu çarpışır / buyume: sınırlar yıllarla açılır / rota: sefer oku); "
                     "'dunya' sahneleriyle sırayla karıştır")
    en_az = 6 if bicim == "shorts" else 9   # Faz-111: teknik çeşitliliği (tek tip video olmasın)
    kul = kullanilan_teknikler(sahneler)
    if len(kul) < en_az:
        eksik = [TEKNIKLER[t] for t in TEKNIKLER if t not in kul][:5]
        h.append(f"yalnız {len(kul)} farklı animasyon tekniği var — en az {en_az} olsun; ekle: {', '.join(eksik)}")
    kameralar = []
    for s in sahneler:
        k = s.get("kamera") or {}
        m = k.get("merkez") or next((d.get("konum") for a in ("noktalar", "toplar", "rozetler") for d in (s.get(a) or [])
                                     if d.get("konum")), None)
        kameralar.append((round(m[0] / 4) if m else None, round(m[1] / 4) if m else None,
                          round(float(k.get("genislik_km") or 0) / 1500)))
    if len(sahneler) >= 5 and len(set(kameralar)) < len(sahneler) / 2:
        h.append(f"kamera hep aynı yerde/ölçekte ({len(set(kameralar))} farklı kadraj, {len(sahneler)} sahne) — "
                 "dünya/bölge/yakın ölçekleri ve farklı yerleri karıştır")
    for i, s in enumerate(sahneler, 1):   # Faz-113: üst üste binme olmasın
        if s.get("bilgi_karti") and s.get("buyuk_yazi"):
            h.append(f"sahne {i}: 'bilgi_karti' ve 'buyuk_yazi' aynı sahnede — birini sonraki sahneye taşı")
        if i == 1 and (s.get("bilgi_karti") or s.get("buyuk_yazi")):
            h.append("sahne 1: büyük kanca yazısı ('baslik') varken kart/büyük yazı kullanma — 2. sahneden itibaren")
    en_cok = 2 if bicim == "shorts" else 3   # Faz-107: uzun sahne = uzun donuk ekran; sahne başına en çok 2/3 cümle
    for i, s in enumerate(sahneler, 1):
        if len(s.get("anlatim") or []) > en_cok:
            h.append(f"sahne {i}: {len(s['anlatim'])} cümle — en çok {en_cok}; sahneyi böl (yeni kamera/öğe ile)")
        if s.get("tur") == "harita":   # Faz-103: çizimli tarih haritası — kendi denetimi uretim.senaryo_denetle'de
            for c in s.get("anlatim") or []:
                if len(str(c.get("metin") or "").split()) > (15 if bicim == "shorts" else 26):
                    h.append(f"sahne {i}: cümle uzun: '{str(c.get('metin'))[:50]}'")
            if s.get("madalyonlar"):
                h.append(f"sahne {i}: bu kanalda 'madalyonlar' (resim) YOK — çıkar")
            if not s.get("devletler") or not any(s.get(k) for k in ("savas", "rota", "buyume", "sehirler", "oklar")):
                h.append(f"sahne {i}: çizimli 'harita' boş kalıyor — 'devletler' (renkli ülkeler) + savas/rota/buyume/"
                         "sehirler'den en az biri olsun")
            continue
        n = sum(1 for k in HAREKETLI if s.get(k))
        noktalar = [d.get("konum") for a in ("noktalar", "toplar", "rozetler") for d in (s.get(a) or []) if d.get("konum")]
        if any(abs(p[0] - q[0]) < 1.0 and abs(p[1] - q[1]) < 1.0 for j, p in enumerate(noktalar) for q in noktalar[j + 1:]):
            h.append(f"sahne {i}: nokta/top/rozet aynı konumda üst üste — aralarında 3-4 derece bırak")
        cumle = len(s.get("anlatim") or [])
        if n == 0:
            h.append(f"sahne {i}: hareketli öğe yok (ulkeler/toplar/oklar/noktalar/rozetler/sira/takvim/tasi)")
        elif n < 2 and cumle >= 2:
            h.append(f"sahne {i}: {cumle} cümleye tek öğe — en az iki farklı hareketli öğe koy")
        if isolar is not None:
            kodlar = [d.get("iso") for k in ("ulkeler", "toplar") for d in (s.get(k) or [])]
            if s.get("tasi"):
                kodlar.append(s["tasi"].get("iso"))
            if s.get("isgal"):
                kodlar += [s["isgal"].get("saldiran"), s["isgal"].get("hedef")]
            kotu = [c for c in kodlar if not c or str(c).upper() not in isolar]
            if kotu:
                h.append(f"sahne {i}: geçersiz ISO kodu {kotu[:4]} (ISO 3166-1 alfa-2: TR, GB, US…)")
        for k in ("toplar", "noktalar", "rozetler"):
            for d in s.get(k) or []:
                kn = d.get("konum")
                if not (isinstance(kn, list | tuple) and len(kn) == 2 and -180 <= kn[0] <= 180 and -90 <= kn[1] <= 90):
                    h.append(f"sahne {i}: {k} konumu [boylam, enlem] değil: {kn}")
        for c in s.get("anlatim") or []:
            if len(str(c.get("metin") or "").split()) > (15 if bicim == "shorts" else 26):
                h.append(f"sahne {i}: cümle uzun (Shorts'ta en çok 15 kelime): '{str(c.get('metin'))[:50]}'")
    return h
