"""Malazgirt için modern strateji haritası MP4 önizlemesi.

Bu, daha önce kullanılan Malazgirt regresyon fikstürünü konu profili motorundan geçirir:
doğrulama kapısı -> tarihî künye -> E1/E2/E3 harita evreleri -> hilal taktiği -> MP4.
Dış API, ücretli servis, Colab veya GPU kullanmaz. Bir tam belgesel değil, harita motoru testidir.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Betik deneyler/faz80 altından doğrudan çalıştırılır; repo kökünü modül arama yoluna ekle.
REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from motor.uretim import harita, konu_profili as kp


def _kayit(i: int, metin: str, yil: int) -> dict:
    return {
        "id": f"ark_{i:03d}",
        "iddia": metin,
        "durum": "dogrulanmis",
        "yil": None,
        "iddia_atomlari": {"yil": [yil]},
        "bagimsiz_kaynak_sayisi": 2,
        "kaynaklar": [
            {
                "id": "wp",
                "url": "https://x",
                "eser": "çevrimdışı regresyon fikstürü",
                "tur": "ansiklopedi",
            }
        ],
    }


# motor/testler/test_faz67_sinematik.py içindeki daha önce kullanılan Malazgirt fikstürü.
MALAZGIRT = {
    "kayitlar": [
        _kayit(1, "Malazgirt Meydan Muharebesi 1071'de Selçuklu ordusu ile Bizans ordusu arasında yapıldı.", 1071),
        _kayit(2, "Selçuklu sultanı Alparslan Bizans imparatoru Romen Diyojen'i yendi.", 1071),
        _kayit(3, "Selçuklu atlı okçuları Bizans ordusunu kuşattı.", 1071),
        _kayit(4, "Bizans ordusunun bir kısmı 1071'de savaş alanından çekildi.", 1071),
    ]
}


def main() -> int:
    hedef = Path(sys.argv[1] if len(sys.argv) > 1 else "malazgirt-stratejik-harita.mp4")
    hedef.parent.mkdir(parents=True, exist_ok=True)

    konu, meta, katalog = kp.olustur(
        "Malazgirt Meydan Muharebesi",
        MALAZGIRT,
        gorsel_motoru="sinematik",
    )
    kapı = kp.profil_denetle(
        konu, meta, katalog, ("shorts",), gorsel_motoru="sinematik"
    )
    if not kapı["gecti"]:
        raise RuntimeError("Malazgirt konu profili doğrulama kapısından geçmedi: " + "; ".join(kapı["hatalar"]))

    veri = konu.get("harita")
    if not veri:
        raise RuntimeError("Malazgirt profili harita üretmedi")

    evreler = veri.get("evreler") or []
    evre_ids = [x.get("id") for x in evreler]
    if evre_ids != ["E1", "E2", "E3"]:
        raise RuntimeError(f"Beklenen Malazgirt evreleri E1/E2/E3, gelen: {evre_ids}")

    e2 = next(x for x in evreler if x["id"] == "E2")
    e3 = next(x for x in evreler if x["id"] == "E3")
    taktikler = [o.get("tur") for o in e3.get("oklar", [])]
    # Künye, sonuc ve birim eşleşmesini birlikte raporla: yalnızca varsayılan oklarla geçmiş sayma.
    from motor.uretim import kunye
    tarih_kunye = kunye.bul(konu["baslik"], konu["kimlik"])
    dogrulanmis_taktik = kunye.taktik(tarih_kunye)
    profil_taktik = veri.get("taktik")
    birlik_raporu = {
        taraf: sorted({b.get("tur") for b in e2.get("birlikler", []) if b.get("taraf") == taraf})
        for taraf in veri.get("taraflar", {})
    }
    if not dogrulanmis_taktik or dogrulanmis_taktik.get("tur") != "hilal":
        raise RuntimeError(
            "Malazgirt tarihî künye taktiği yüklenmedi: "
            + json.dumps({"kunye": tarih_kunye, "taktik": dogrulanmis_taktik}, ensure_ascii=False)
        )
    if not profil_taktik or profil_taktik.get("tur") != "hilal":
        raise RuntimeError(
            "Doğrulanmış Malazgirt taktiği harita profiline taşınmadı: "
            + json.dumps({"kunye_taktigi": dogrulanmis_taktik, "profil_taktigi": profil_taktik,
                          "sonuc": meta.get("sonuc"), "birlikler": birlik_raporu,
                          "ok_turleri": taktikler}, ensure_ascii=False)
        )
    if taktikler.count("hilal") < 2:
        raise RuntimeError(
            "Malazgirt hilal taktiği iki kanat oku olarak çizilemedi: "
            + json.dumps({"kunye_taktigi": dogrulanmis_taktik, "profil_taktigi": profil_taktik,
                          "sonuc": meta.get("sonuc"), "birlikler": birlik_raporu,
                          "ok_turleri": taktikler}, ensure_ascii=False)
        )

    fps = 24
    sure = 8.0
    rapor = harita.render(
        veri,
        evre_ids,
        sure,
        hedef,
        fps=fps,
        boyut=(1080, 1920),
        tema="stratejik",
    )
    beklenen_kare = round(sure * fps)
    if rapor.get("kare") != beklenen_kare or not hedef.exists() or hedef.stat().st_size < 20_000:
        raise RuntimeError(f"MP4 doğrulanamadı: {rapor}")

    sonuc = {
        "konu": konu["baslik"],
        "kimlik": konu["kimlik"],
        "profil_kapisi": kapı,
        "donemler": konu.get("donemler"),
        "tarih": meta.get("tarih"),
        "taraflar": [t.get("ad") for t in meta.get("taraflar", [])],
        "evreler": [
            {
                "id": e["id"],
                "baslik": e.get("baslik"),
                "alt_baslik": e.get("alt_baslik"),
                "birlik_sayisi": len(e.get("birlikler", [])),
                "ok_turleri": [o.get("tur", "saldiri") for o in e.get("oklar", [])],
            }
            for e in evreler
        ],
        "hilal_kanat_oku_sayisi": taktikler.count("hilal"),
        "tema": "stratejik",
        "cozunurluk": [1080, 1920],
        "fps": fps,
        "sure_sn": sure,
        "kare": rapor["kare"],
        "video": str(hedef),
        "video_boyut_bayt": hedef.stat().st_size,
        "not": "Şematik taktik harita önizlemesidir; tam anlatımlı Shorts değildir.",
    }
    hedef.with_suffix(".json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
