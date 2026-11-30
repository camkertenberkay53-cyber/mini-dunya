"""Faz-75 gerçek Shorts render'ı — ÜCRETLİ/AĞ ÇAĞRISI YOK.

GERÇEK çalışan yol (taklit yok):
  uretim_hatti.planla (sözleşme + seslendirme ölçümü + sahne bölücü + planlayıcı + plan_denetim + uyum kapıları)
  → kurgu.uret: render.render (gerçek harita motoru; gerçek 2.5D derinlik/parallax motoru), Faz-75 LUT/overlay
    + güvenlik kapıları, yerel Piper TTS, Voice/Audio Director, ambiyans + ducking, true peak sınırlayıcı, altyazı vurgusu,
    FFmpeg kodlama, AAC sonrası true peak doğrulaması, kalite kontrol ve yerel Whisper dinleme.
YERİNE KONAN tek adım (açıkça): 2.5D çekimlerin KAYNAK RESİMLERİ. Gerçek üretimde bunlar AI (ücretli) ya da Commons
  görselleridir; burada kodla çizilmiş test resimleri kullanılır ve bu resimler için tarihî görsel LİSANS KAPISI atlanır
  (kayıtları 'TEST-KOD-CIZIMI' etiketlidir; dosya/sha denetimi yine yapılır). Senaryo, araştırma kartları ve konu dosyası
  elle yazılmıştır (LLM çağrısı yok).

    python3 deneyler/faz75/gercek_render.py /tmp/f75_render [shorts|uzun]

uzun: aynı gerçek yol (uzun_kurgu.uret, 16:9). Kısa bir test anlatısı olduğundan uzun belgeselin İÇERİK kapıları
  (6–8 bölüm × en az 6 cümle, 15–20 dk) bilerek karşılanmaz; planla() bu iki kapı dışında hata verirse render yapılmaz.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zlib
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
CALISMA = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/f75_render")
BICIM = sys.argv[2] if len(sys.argv) > 2 else "shorts"
shutil.rmtree(CALISMA, ignore_errors=True)
CALISMA.mkdir(parents=True)
os.environ["MOTOR_ONBELLEK"] = str(CALISMA / "onbellek")
os.environ["VARLIK_INDEKSI"] = str(CALISMA / "varlik_indeksi.json")     # depodaki indeks yeniden yazılmaz
os.environ["VARLIK_KULLANIMI"] = str(CALISMA / "kullanim.json")
os.environ["BUTCE_DEFTERI"] = str(CALISMA / "butce.json")
os.environ.pop("DILLER", None)
sys.path.insert(0, str(KOK))

import urllib.request  # noqa: E402


def _ag_yok(*a, **k):
    raise RuntimeError("Faz-75 gerçek render ağ/ücretli çağrı yapamaz")


urllib.request.urlopen = _ag_yok

import cv2  # noqa: E402
import numpy as np  # noqa: E402

W, H = (1920, 1080) if BICIM == "uzun" else (1080, 1920)
rng = np.random.default_rng(1071)


# ------------------------------------------------------------------ kodla çizilmiş test resimleri

def _fbm(w, h, tohum, okt=5):
    g = np.random.default_rng(tohum)
    out = np.zeros((h, w), np.float32)
    a = 1.0
    for o in range(okt):
        n = 3 * 2 ** o
        k = g.random((n + 1, n + 1)).astype(np.float32)
        out += a * cv2.resize(k, (w, h), interpolation=cv2.INTER_CUBIC)
        a *= 0.5
    return (out - out.min()) / (out.max() - out.min() + 1e-6)


def _sirt(w, taban, genlik, puruz, tohum):
    g = np.random.default_rng(tohum)
    x = np.cumsum(g.normal(0, puruz, w))
    x = cv2.GaussianBlur(x.reshape(1, -1).astype(np.float32), (0, 0), 25).ravel()
    x = (x - x.min()) / (x.max() - x.min() + 1e-6)
    return (taban - genlik * x).astype(int)


def _asker(img, x, y, s, renk, mizrak=True, bayrak=None):
    cv2.ellipse(img, (x, y), (int(9 * s), int(26 * s)), 0, 0, 360, renk, -1, cv2.LINE_AA)
    cv2.circle(img, (x, y - int(32 * s)), int(7 * s), renk, -1, cv2.LINE_AA)
    if mizrak:
        cv2.line(img, (x + int(8 * s), y + int(10 * s)), (x + int(14 * s), y - int(80 * s)), renk, max(1, int(2 * s)), cv2.LINE_AA)
    if bayrak is not None:
        p = np.array([[x + int(14 * s), y - int(80 * s)], [x + int(48 * s), y - int(70 * s)], [x + int(14 * s), y - int(58 * s)]])
        cv2.fillPoly(img, [p], bayrak, cv2.LINE_AA)


def _atli(img, x, y, s, renk, yon=1):
    cv2.ellipse(img, (x, y), (int(34 * s), int(14 * s)), 0, 0, 360, renk, -1, cv2.LINE_AA)
    cv2.ellipse(img, (x + yon * int(34 * s), y - int(16 * s)), (int(10 * s), int(16 * s)), yon * 30, 0, 360, renk, -1, cv2.LINE_AA)
    for dx, a in ((-22, -12), (-12, 14), (16, -16), (26, 10)):
        cv2.line(img, (x + int(dx * s), y + int(8 * s)), (x + int((dx + a) * s), y + int(40 * s)), renk, max(1, int(4 * s)), cv2.LINE_AA)
    cv2.ellipse(img, (x - yon * int(4 * s), y - int(30 * s)), (int(8 * s), int(18 * s)), 0, 0, 360, renk, -1, cv2.LINE_AA)
    cv2.circle(img, (x - yon * int(4 * s), y - int(54 * s)), int(6 * s), renk, -1, cv2.LINE_AA)
    cv2.line(img, (x - yon * int(4 * s), y - int(36 * s)), (x + yon * int(60 * s), y - int(56 * s)), renk, max(1, int(2 * s)), cv2.LINE_AA)


def resim(ad: str, tema: str) -> tuple[Path, list[float]]:
    pal = {"kanca": ((52, 62, 92), (120, 150, 196), (58, 70, 74)), "savas": ((70, 96, 140), (150, 180, 214), (66, 92, 104)),
           "final": ((118, 104, 150), (150, 200, 250), (84, 104, 118))}[tema]
    y = np.linspace(0, 1, H)[:, None, None]
    ufuk = int(H * 0.52)
    gok = np.array(pal[0], np.float32) * (1 - y) + np.array(pal[1], np.float32) * y
    img = np.repeat(gok, W, 1).astype(np.float32)
    bulut = _fbm(W, H, zlib.crc32(ad.encode()) % 999, 6)[..., None]   # belirlenimci (hash() tohumu değişken)
    img = img * (0.86 + 0.24 * bulut)
    for i, (taban, gen, ton) in enumerate(((ufuk - 40, 260, 0.82), (ufuk + 10, 160, 0.66), (ufuk + 60, 90, 0.5))):
        s = _sirt(W, taban, gen, 6, 7 + i * 13 + len(ad))
        renk = np.array(pal[2], np.float32) * ton + np.array(pal[1], np.float32) * (1 - ton) * 0.45
        for x in range(W):
            img[s[x]:, x] = renk * (0.92 + 0.08 * bulut[s[x], x])
    zemin = int(H * 0.60)
    yer = np.array([62, 98, 120], np.float32)
    doku = _fbm(W, H - zemin, 31 + len(ad), 6)[..., None]
    img[zemin:] = yer * (0.7 + 0.5 * doku) * np.linspace(0.85, 1.15, H - zemin)[:, None, None]
    img = np.clip(img, 0, 255).astype(np.uint8)
    koyu = (34, 30, 26)
    kutu = [0.3, 0.45, 0.7, 0.95]
    if tema == "kanca":       # ön planda tek figür (esir düşen imparator, temsilî), arkada asker sırası
        for i in range(60):
            _asker(img, int(rng.uniform(0, W)), int(rng.uniform(zemin + 20, zemin + 140)), rng.uniform(0.5, 0.8), (46, 40, 36))
        cv2.ellipse(img, (W // 2, int(H * 0.80)), (120, 330), 0, 0, 360, (40, 30, 70), -1, cv2.LINE_AA)
        cv2.circle(img, (W // 2, int(H * 0.80) - 380), 70, (60, 70, 90), -1, cv2.LINE_AA)
        cv2.ellipse(img, (W // 2, int(H * 0.80) - 430), (78, 30), 0, 180, 360, (40, 170, 210), -1, cv2.LINE_AA)   # taç
        kutu = [0.36, 0.55, 0.64, 0.98]
    elif tema == "savas":     # kanatlardan hücum eden atlılar, toz
        for i in range(70):
            x = int(rng.uniform(-50, W + 50))
            yy = int(rng.uniform(zemin + 40, H - 120))
            _atli(img, x, yy, rng.uniform(0.7, 1.6) * (yy / H), koyu, 1 if x < W / 2 else -1)
        toz = (_fbm(W, H, 77, 5) * 120).astype(np.uint8)
        img = cv2.addWeighted(img, 1.0, cv2.merge([toz, toz, toz]), 0.18, 0)
        kutu = [0.2, 0.6, 0.8, 0.95]
    else:                     # final: günbatımında bayraklar ve ufka bakan ordu
        for i in range(40):
            _asker(img, int(rng.uniform(0, W)), int(rng.uniform(zemin + 60, H - 200)), rng.uniform(0.9, 1.8),
                   (40, 34, 30), bayrak=(40, 50, 150) if i % 5 == 0 else None)
        kutu = [0.25, 0.6, 0.75, 0.98]
    img = cv2.GaussianBlur(img, (3, 3), 0)
    img = np.clip(img.astype(np.float32) + rng.normal(0, 4, img.shape), 0, 255).astype(np.uint8)
    p = CALISMA / "resim" / f"{ad}.png"
    p.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(p), img)
    return p, kutu


def kayit_kur(gorseller: dict[str, tuple[Path, list[float]]]) -> Path:
    kayitlar = []
    for gid, (p, kutu) in gorseller.items():
        kayitlar.append({
            "gorsel_id": gid, "kaynak_url": f"kod://faz75-test/{gid}", "kaynak_kurum": "Faz-75 test çizimi (kodla, depoya girmez)",
            "eser_adi": f"Test resmi {gid}", "tarih": "1071", "bolge": "Malazgirt", "donem": "evrensel", "kultur": "temsilî",
            "taraf_faction": "temsilî", "gorsel_turu": "sahne", "uygun_sahne_turleri": ["savas", "anlatim"],
            "cozunurluk": [W, H], "ozne_bilgisi": {"kutu": kutu, "tur": "insan", "kutu_kaynagi": "elle"},
            "derinlik_uygunlugu": "orta", "lisans_turu": "TEST-KOD-CIZIMI",
            "kamu_mali_gerekcesi": "Kaynak eser değil; Faz-75 gerçek render testi için kodla çizildi",
            "lisans_dogrulandi": False, "yerel_yol": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    y = CALISMA / "tarihi_gorsel_kaydi.json"
    y.write_text(json.dumps({"gorseller": kayitlar}, ensure_ascii=False, indent=1))
    return y


def is_klasoru() -> Path:
    from motor.uretim import konu_profili as kp, kunye
    k = CALISMA / "is" / "malazgirt-1071"
    k.mkdir(parents=True)
    t = kp.kurallar()["taraflar"]
    bl = [{"tur": "suvari", "ad": "Süvari", "harita": "suvari"}, {"tur": "piyade", "ad": "Piyade", "harita": "piyade"}]
    taraflar = [{"anahtar": a, "ad": t[a]["ad"], "renk": t[a]["renk"], "sozluk": a, "birlikler": bl} for a in ("selcuklu", "bizans")]
    kun = kunye.bul("Malazgirt Meydan Muharebesi")
    harita_v = kp.harita_kur("Malazgirt", {"metin": kunye.tarih_metni(kun), "kesinlik": "kesin"}, taraflar,
                             {"kesinlik": "kesin", "kazanan": "selcuklu"}, ["C1", "C2", "C3", "C4"], kunye.taktik(kun))
    konu = {"surum": 1, "kimlik": "malazgirt-1071", "baslik": "Malazgirt Meydan Muharebesi", "format": "shorts",
            "hedef_sure_sn": [15, 60], "donemler": ["evrensel"], "dil": "tr",
            "ozet": "26 Ağustos 1071: Alp Arslan komutasındaki Selçuklu ordusu, IV. Romanos Diogenes komutasındaki Bizans "
                    "ordusunu Malazgirt'te yendi.",
            "notlar": ["Faz-75 gerçek render testi: senaryo/kartlar elle yazıldı; 2.5D kaynak resimleri kodla çizildi."],
            "harita": harita_v}
    kaynaklar = [{"id": "K1", "baslik": "MALAZGİRT SAVAŞI (TDV İslâm Ansiklopedisi)", "tur": "ansiklopedi",
                  "url": "https://islamansiklopedisi.org.tr/malazgirt-savasi"},
                 {"id": "K2", "baslik": "Battle of Manzikert", "tur": "ansiklopedi",
                  "url": "https://en.wikipedia.org/wiki/Battle_of_Manzikert"},
                 {"id": "K3", "baslik": "Battle of Manzikert (Britannica)", "tur": "ansiklopedi",
                  "url": "https://www.britannica.com/event/Battle-of-Manzikert"}]
    kartlar = [
        {"id": "C1", "iddia": "Malazgirt Meydan Muharebesi 26 Ağustos 1071'de Malazgirt yakınlarında yapıldı.",
         "guven": "kesin", "kaynaklar": ["K1", "K2", "K3"]},
        {"id": "C2", "iddia": "Muharebe, Sultan Alp Arslan komutasındaki Selçuklu ordusu ile İmparator IV. Romanos "
                              "Diogenes (Romen Diyojen) komutasındaki Bizans ordusu arasında yapıldı.",
         "guven": "kesin", "kaynaklar": ["K1", "K2", "K3"]},
        {"id": "C3", "iddia": "Bizans ordusu yenildi ve İmparator Romen Diyojen esir düştü.", "guven": "kesin",
         "kaynaklar": ["K1", "K2", "K3"]},
        {"id": "C4", "iddia": "Selçuklu süvarisi geri çekilir görünerek Bizans ordusunu kanatlardan sardı.",
         "guven": "kesin", "kaynaklar": ["K1", "K2"]},
        {"id": "C5", "iddia": "Malazgirt zaferi Anadolu'nun Türk yerleşimine açılmasında dönüm noktası sayılır.",
         "guven": "kesin", "kaynaklar": ["K1", "K3"]}]
    sen = {"surum": 1, "konu": "malazgirt-1071", "format": "shorts", "baslik": "Malazgirt: Esir Düşen İmparator",
           "ana_fikir": "Malazgirt'te Bizans imparatoru esir düştü; zafer Anadolu'nun kapılarını Türklere açtı.",
           "kanca": "S1", "final": "S5", "cumleler": [
               {"id": "S1", "metin": "Bir imparator nasıl esir düştü?", "kartlar": ["C3"],
                "amac": "kanca", "niyet": {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": "f75-kanca"},
                                           "aciklama": "esir düşen imparator (temsilî)"}},
               {"id": "S2", "metin": "26 Ağustos 1071'de Malazgirt'te Selçuklu ve Bizans orduları karşılaştı.",
                "kartlar": ["C1", "C2"], "amac": "baglam", "niyet": {"tur": "harita", "evre": "E2"}},
               {"id": "S3", "metin": "Alp Arslan'ın süvarileri geri çekilir gibi yapıp kanatlardan saldırdı.",
                "kartlar": ["C4"], "amac": "olay", "niyet": {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": "f75-savas"},
                                                           "aciklama": "kanatlardan hücum eden atlılar"}},
               {"id": "S4", "metin": "Kuşatılan Bizans ordusu dağıldı, Romen Diyojen esir alındı.", "kartlar": ["C3", "C4"],
                "amac": "donum", "niyet": {"tur": "harita", "evre": "E3"}},
               {"id": "S5", "metin": "Malazgirt, Anadolu'nun kapılarını Türklere açtı.", "kartlar": ["C5"], "amac": "final",
                "niyet": {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": "f75-final"}, "aciklama": "ufka bakan ordu"}}]}
    if BICIM == "uzun":
        konu["format"] = "uzun"
        konu["hedef_sure_sn"] = [20, 240]

        def g(i, gid, metin, bolum, amac, kartlar, aciklama):
            return {"id": f"S{i}", "metin": metin, "kartlar": kartlar, "bolum": bolum, "amac": amac,
                    **({} if kartlar else {"olgusal": False}),
                    "niyet": {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": gid}, "aciklama": aciklama}}

        def hr(i, evre, metin, bolum, amac, kartlar):
            return {"id": f"S{i}", "metin": metin, "kartlar": kartlar, "bolum": bolum, "amac": amac,
                    "niyet": {"tur": "harita", "evre": evre}}
        sen = {"surum": 1, "konu": "malazgirt-1071", "format": "uzun", "baslik": "Malazgirt: Anadolu'nun Kapısı",
               "ana_fikir": sen["ana_fikir"], "kanca": "S1", "final": "S9",
               "bolumler": [{"id": "B1", "baslik": "Açılış ve Taraflar", "roller": ["kanca", "baglam", "taraflar"]},
                            {"id": "B2", "baslik": "Muharebe", "roller": ["savas_oncesi", "savas"]},
                            {"id": "B3", "baslik": "Sonuç ve Etkiler", "roller": ["sonuc", "etkiler", "kapanis"]}],
               "cumleler": [
                   g(1, "f75u-kanca", "Bir Bizans imparatoru, binlerce askerinin önünde nasıl esir düştü?", "B1", "kanca",
                     ["C3"], "esir düşen imparator (temsilî)"),
                   hr(2, "E1", "26 Ağustos 1071'de Malazgirt ovasında iki büyük ordu karşı karşıya geldi.", "B1", "baglam",
                      ["C1"]),
                   g(3, "f75u-taraf", "Bir yanda Sultan Alp Arslan'ın Selçuklu ordusu, öbür yanda İmparator Romen "
                                      "Diyojen'in Bizans ordusu vardı.", "B1", "baglam", ["C2"], "iki ordu"),
                   g(4, "f75u-bekleyis", "Ordular ovada saflarını düzenledi ve uzun bir bekleyiş başladı.", "B2",
                     "gerilim", [], "saf tutan ordu"),
                   hr(5, "E2", "Cepheler çarpıştığında Selçuklu süvarileri geri çekilir gibi yaptı.", "B2", "olay", ["C4"]),
                   g(6, "f75u-savas", "Ardından süvariler kanatlardan dolanarak Bizans ordusunu sardı.", "B2", "olay",
                     ["C4"], "kanatlardan hücum"),
                   hr(7, "E3", "Kuşatılan Bizans ordusu dağıldı ve İmparator Romen Diyojen esir alındı.", "B3", "donum",
                      ["C3"]),
                   g(8, "f75u-etki", "Bu zafer, Anadolu'nun Türk yerleşimine açılmasında dönüm noktası sayılır.", "B3",
                     "olay", ["C5"], "ufka bakan ordu"),
                   g(9, "f75u-final", "Malazgirt, Anadolu tarihinin akışını değiştiren gün olarak hatırlanır.", "B3",
                     "final", ["C5"], "günbatımında bayraklar")]}
    (k / "konu.json").write_text(json.dumps(konu, ensure_ascii=False, indent=1))
    (k / "arastirma.json").write_text(json.dumps({"surum": 1, "konu": "malazgirt-1071", "kaynaklar": kaynaklar,
                                                   "kartlar": kartlar}, ensure_ascii=False, indent=1))
    (k / "senaryo.json").write_text(json.dumps(sen, ensure_ascii=False, indent=1))
    (k / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": "sinematik"}))
    return k


def main() -> dict:
    t0 = time.time()
    from motor.varlik import tarihi_gorsel
    if BICIM == "uzun":
        gor = {f"f75u-{a}": resim(f"f75u-{a}", t) for a, t in (("kanca", "kanca"), ("taraf", "final"), ("bekleyis", "kanca"),
                                                                ("savas", "savas"), ("etki", "final"), ("final", "final"))}
    else:
        gor = {"f75-kanca": resim("f75-kanca", "kanca"), "f75-savas": resim("f75-savas", "savas"),
               "f75-final": resim("f75-final", "final")}
    tarihi_gorsel.KAYIT = kayit_kur(gor)
    tarihi_gorsel.YAN_DOSYA_KOK = CALISMA / "yan_yok"
    asil_denetle = tarihi_gorsel.denetle

    def denetle(g, dosya_kontrol=True):   # YALNIZ test çizimlerinde lisans maddeleri atlanır; dosya/sha denetimi kalır
        h = asil_denetle(g, dosya_kontrol)
        if g.get("lisans_turu") == "TEST-KOD-CIZIMI":
            h = [x for x in h if "lisans" not in x]
        return h
    tarihi_gorsel.denetle = denetle
    klasor = is_klasoru()
    from motor.uretim import kurgu, uretim_hatti
    if BICIM == "uzun":
        os.environ["ALTYAZI_GOM"] = "1"   # Faz-75 uzun altyazı stili (kontur + vurgu) görüntüde de sınanır
    plan_r = uretim_hatti.planla(klasor)
    hatalar = {k: v for k, v in plan_r["hatalar"].items() if v}
    bilerek = {}
    if BICIM == "uzun":   # kısa test anlatısı: yalnız bölüm sayısı/bölüm başına cümle ve 15–20 dk süre kapısı beklenir
        beklenen = ("bölüm; uzun belgesel için", "cümle; bölüm başına en az", "eksik bölüm rolleri", "toplam süre")
        for b in ("anlati", "sure"):
            bilerek[b] = [x for x in hatalar.get(b, []) if any(e in x for e in beklenen)]
            kalan = [x for x in hatalar.get(b, []) if x not in bilerek[b]]
            if kalan:
                hatalar[b] = kalan
            else:
                hatalar.pop(b, None)
    if hatalar:
        return {"durum": "PLAN KALDI", "hatalar": hatalar, "bilerek_karsilanmayan": bilerek}
    t1 = time.time()
    sonuc = kurgu.uret(klasor)
    t2 = time.time()
    ek = {}
    if BICIM == "shorts":   # Shorts planı tek harita çekimi kurdu; doğrulanmış hilal evresi (E3) gerçek harita motoruyla
        from motor.uretim import harita
        konu = json.loads((klasor / "konu.json").read_text())
        e3 = CALISMA / "harita_E3_hilal.mp4"
        harita.render(konu["harita"], "E3", 4.0, e3, 30, (W, H))
        ek["harita_E3"] = {"video": str(e3), "oklar": [o["tur"] for o in konu["harita"]["evreler"][2]["oklar"]],
                           "taktik": konu["harita"].get("taktik")}
    return {"plan": {"gecti": True, "toplam_sure_sn": plan_r["toplam_sure_sn"], "uyari": plan_r.get("uyarilar", [])[:6],
                     **({"bilerek_karsilanmayan_kapilar": bilerek} if bilerek else {})}, **ek,
            "kurgu": sonuc, "sure": {"planlama_sn": round(t1 - t0, 1), "kurgu_sn": round(t2 - t1, 1)},
            "klasor": str(klasor)}


if __name__ == "__main__":
    r = main()
    (CALISMA / "sonuc.json").write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str))
    print(json.dumps({k: v for k, v in r.items() if k != "kurgu"}, ensure_ascii=False, indent=1, default=str)[:3000])
    k = r.get("kurgu") or {}
    print(json.dumps({x: k.get(x) for x in ("durum", "video", "olculen", "kalite_kontrol")}, ensure_ascii=False,
                     indent=1, default=str)[:4000])
