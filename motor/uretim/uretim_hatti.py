"""Üretim hattı (kontrol noktası 2 kapsamı): konu + araştırma + senaryo -> ölçülmüş zaman çizelgesi -> çekim planı
-> bütün denetimler -> rapor. Render YAPMAZ.

python3 -m motor.uretim.uretim_hatti <klasor>    (klasörde konu.json, arastirma.json, senaryo.json)
Çıktı: <klasor>/cekim_plani.json, <klasor>/plan_raporu.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from motor.uretim import (anlati, arastirma, cesitlilik, plan_denetim, planlayici, sahne_bolucu, seslendirme,
                          sozlesme, uyum, veri)


def _eksik_turu(metin: str) -> str:
    for anahtar, tur in (("animasyon", "animasyon"), ("binek", "binek"), ("çevre", "ortam"), ("arazi", "ortam"),
                         ("karakter", "karakter"), ("rol", "karakter"), ("nesne", "ekipman"), ("taşı", "ekipman")):
        if anahtar in metin:
            return tur
    return "diger"


def format_profili(konu: dict) -> tuple[str, dict]:
    """Faz-53A: konu 'format' alanından çıktı profili (kurallar/format.yaml). Bilinmeyen/eksik → varsayılan (shorts)."""
    k = veri.kural("format")
    ad = konu.get("format") or k["varsayilan"]
    if ad not in k["profiller"]:
        ad = k["varsayilan"]
    return ad, k["profiller"][ad]


def planla(klasor: Path, tohum: int = 7) -> dict:
    t0 = time.time()
    konu = json.loads((klasor / "konu.json").read_text())
    ara = json.loads((klasor / "arastirma.json").read_text())
    sen = json.loads((klasor / "senaryo.json").read_text())
    rapor: dict = {"konu": konu["kimlik"], "hatalar": {}, "uyarilar": []}
    rapor["hatalar"]["konu"] = sozlesme.konu_denetle(konu)
    rapor["hatalar"]["arastirma"] = arastirma.kart_denetle(ara)
    rapor["hatalar"]["senaryo"] = sozlesme.senaryo_denetle(sen, ara)
    if any(rapor["hatalar"].values()):
        rapor["gecti"] = False
        return rapor
    sureler = seslendirme.olc(sen["cumleler"])
    rapor["seslendirme"] = {k: {"sure_sn": v["sure_sn"], "harf_sn": v["harf_sn"], "motor": v["motor"], "okunus": v["metin"]}
                            for k, v in sureler.items()}
    ayar_yolu = klasor / "uretim_ayari.json"   # Faz-67: otonom üretimin görsel motoru (sinematik | blender3d)
    gmotor = (json.loads(ayar_yolu.read_text()).get("gorsel_motoru") if ayar_yolu.exists() else None) or "blender3d"
    rapor["hatalar"]["anlati"], rapor["anlati_olcum"] = (   # Faz-62c: biçime göre; Faz-67c: sinematik serbest anlatım
        anlati.denetle(sen, sureler, sinematik=True) if gmotor == "sinematik" else anlati.denetle(sen, sureler))
    cizelge = sahne_bolucu.zaman_cizelgesi(sen, sureler)
    toplam = sahne_bolucu.toplam_sure(cizelge)
    rapor["toplam_sure_sn"] = toplam
    a, b = konu["hedef_sure_sn"]
    rapor["hatalar"]["sure"] = [] if a <= toplam <= b else [f"toplam süre {toplam} sn; hedef {a}-{b} sn"]
    # Faz-64: isteğe bağlı görsel havuzu (otonom üretim yazar): uzun 2.5D cümlenin ikinci çekimi yalnız havuzda
    # kullanılmamış, ilgili bir görsel varsa açılır; yoksa tek çekim kalır (aynı görüntü iki kez çekilmez)
    havuz_yolu = klasor / "gorsel_havuzu.json"
    havuz = json.loads(havuz_yolu.read_text()) if havuz_yolu.exists() else None
    taslaklar = sahne_bolucu.cekimlere_bol(sen, cizelge, havuz)
    donem = konu["donemler"][0]
    fmt, prf = format_profili(konu)
    w, hgt = prf["cozunurluk"]
    cekimler, eksikler, gecmis = [], [], []
    uc_d = [i for i, t in enumerate(taslaklar) if t["niyet"]["tur"] == "3d"]
    esik = cesitlilik.esikler(fmt, len(uc_d))
    for i, t in enumerate(taslaklar):
        # yalnızca SONRAKİ cümlelerin tercih ettiği kamera türleri saklı tutulur
        tercihler = {x["niyet"].get("kamera") for x in taslaklar[i + 1:]} - {None, t["niyet"].get("kamera")}
        hedef = {"kalan": sum(1 for j in uc_d if j >= i), "toplam": len(uc_d), "esik": esik}   # Faz-64
        metin = next((x["metin"] for x in sen["cumleler"] if x["id"] == t["cumle"]), None)   # Faz-65: birlik kuralı için
        c, eks, kayit = planlayici.cekim_kur(dict(t, metin=metin), donem, w / hgt, gecmis, tohum + i, tercihler,
                                             list(konu["donemler"]),
                                             konu.get("harita"), hedef)
        cekimler.append(c)
        if kayit:
            gecmis.append(kayit)
        eksikler += [{"tur": _eksik_turu(e), "ne": e.split(": ", 1)[-1], "nerede": t["id"]} for e in eks]
    plan = {"surum": 1, "konu": konu["kimlik"], "donem": donem, "donemler": list(konu["donemler"]), "fps": prf["fps"], "cozunurluk": [w, hgt], "tohum": tohum,
            **({"format": fmt} if fmt != "shorts" else {}),   # shorts planı Faz 5.x ile bayt bayt aynı kalır
            "cekimler": cekimler, "eksikler": eksikler,
            **({"atmosfer": konu["atmosfer"]} if konu.get("atmosfer") else {}),
            "ses": {"motor": next(iter(sureler.values()))["motor"], "cizelge": cizelge, "toplam_sn": toplam}}
    den = plan_denetim.denetle(plan)
    rapor["hatalar"]["plan_denetimi"] = den["hatalar"]
    rapor["uyarilar"] += den["uyarilar"]
    rapor["hatalar"]["ortu"] = sozlesme.plan_ortusu(plan, sen)
    if gmotor == "sinematik" and fmt == "shorts":   # Faz-75b: savaş konusunda taktik harita zorunlu (çok evreli taktik)
        from motor.uretim import harita
        rapor["hatalar"]["harita_zorunlu"] = harita.harita_zorunlulugu(plan, konu)
    rapor["gorsel_motoru"] = gmotor
    uc_d_var = any(c["tur"] == "3d" for c in plan["cekimler"])
    if gmotor == "sinematik" and not uc_d_var:   # 3D kamera çeşitliliği kuralları 3D çekim olmayan planda uygulanmaz
        rapor["hatalar"]["cesitlilik"], rapor["cesitlilik"] = [], {"atlandi": "sinematik: 3D çekim yok"}
    else:
        rapor["hatalar"]["cesitlilik"], rapor["cesitlilik"] = cesitlilik.denetle(plan, den)
    rapor["hatalar"]["uyum"], rapor["uyum"] = uyum.denetle(sen, plan, den)
    rapor["kaynak_izi"] = arastirma.kaynak_izi(sen, ara)
    rapor["kullanilmayan_kartlar"] = arastirma.kullanilmayan_kartlar(sen, ara)
    rapor["eksikler"] = eksikler
    rapor["olcum"] = {k: v["olcum"] for k, v in den["cekimler"].items()}
    rapor["planlama_sn"] = round(time.time() - t0, 2)
    rapor["gecti"] = not any(rapor["hatalar"].values())
    try:   # Faz-76C: savaş/kuşatma/saray çekimlerinin 3D sahne yönetmeni yönlendirmesi (planı değiştirmez)
        from motor.sahne3d import yonlendirme
        rapor["sahne3d"] = yonlendirme.yaz(klasor, plan, sen, konu)
    except Exception as e:   # noqa: BLE001 — yönlendirme planlamayı düşürmez; rapora yazılır
        rapor["uyarilar"].append(f"sahne3d yönlendirmesi kurulamadı: {type(e).__name__}: {str(e)[:120]}")
    (klasor / "cekim_plani.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    (klasor / "plan_raporu.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1))
    return rapor


if __name__ == "__main__":
    r = planla(Path(sys.argv[1]))
    for bolum, h in r["hatalar"].items():
        for x in h:
            print("HATA", bolum, x)
    for u in r.get("uyarilar", []):
        print("UYARI", u)
    print("GEÇTİ" if r["gecti"] else "KALDI", r.get("toplam_sure_sn"), "sn")
