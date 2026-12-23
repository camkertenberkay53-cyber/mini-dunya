"""KARAKTER SETİ: tarihî kişi için sabit referans seti işi üretir (ön, üç çeyrek, yan, yarım boy, savaş zırhı) + renk paleti.
Kaynak kart: kutuphane/karakterler.json. Yakın planı yasak kişiler (Atatürk, yakın tarih) için set ÜRETİLMEZ.
Kullanım: python karakter_seti.py SAVAS CIKTI_JSON     → on_kare.py ile çalıştırılacak iş dosyası; onaylanan ön portre
CIKTI/ref_<kisi>.jpg olur ve bütün filmlerde kimlik uyarlamasının tek kaynağıdır."""
import json, os, sys

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BURASI, "kutuphane"))
import kutuphane as kt  # noqa: E402

GORUNUS = {"on": "front view head-and-shoulders portrait, looking straight at the camera", "ceyrek": "three-quarter view head-and-shoulders portrait",
           "yan": "exact side profile portrait", "yarim": "waist-up shot showing the full costume, hands visible",
           "savas": "waist-up shot in battle equipment, helmet on, outdoors in daylight"}
PALET = {"osmanli_kurulus": ["#7a1f1f", "#e8e0cf", "#3b4a2f"], "osmanli_klasik": ["#8c1c1c", "#1f4d36", "#f0e8d8", "#b08d3c"], "osmanli_gerileme": ["#8c1c1c", "#2f3e5c", "#f0e8d8"],
         "akkoyunlu": ["#1f3f7a", "#6e7278", "#d9d2c0"], "timur": ["#3a4f63", "#7b5a2e", "#d8c9a6"], "eflak": ["#7a1626", "#2b2b2b", "#c9a24b"],
         "memluk": ["#c89b2c", "#f1ead8", "#5a2f1a"], "safevi": ["#a3202c", "#245b56", "#e3c676"], "macar": ["#8a8f96", "#7a1f2b", "#e6e0d2"], "bizans_orta": ["#5b2a6e", "#c7a24a", "#8a8f96"]}


def set_isi(kisi, savas):
    c = kt.KISI[kisi]
    if c.get("yakin_plan") is False:
        raise ValueError(f"{c['ad']}: yakın plan üretilmez ({c.get('neden', '')})")
    if savas not in c["savaslar"]:
        raise ValueError(f"{c['ad']} bu savaşta yok: {savas}")
    ortak = f"The same man in every picture: {c['gorunus']}, about {kt.yas(kisi, savas)} years old"
    return [{"ad": f"{kisi}_{g}", "sadece_kare": True, "plan": "yakin", "tohum": 101,
             "kare_istem": f"{t[0].upper() + t[1:]}. {ortak}. Costume colours: {', '.join(PALET.get(c['ordu'], [])) or 'natural undyed and dark dyes'}. "
                           "Plain dark tent background, soft natural light, photorealistic, historical epic film, no text."} for g, t in GORUNUS.items()]


def main(savas, hedef):
    isler, atla = [], []
    for k in kt.kisiler(savas):
        try:
            isler += set_isi(k, savas)
        except ValueError as e:
            atla.append(str(e))
    json.dump({"ad": f"set_{savas}", "cozunurluk": "1024*1024", "karakterler": [], "cekimler": isler}, open(hedef, "w"), ensure_ascii=False, indent=1)
    print(f"{len(isler) // len(GORUNUS)} kişi, {len(isler)} kare işi →", hedef); [print("atlandı:", a) for a in atla]


if __name__ == "__main__":
    main(*sys.argv[1:3])
