"""Kıyafet + zaman + mekân kütüphanesi: savaş adı ve birlikten görsel istemi kurar. Henüz üretim hattına bağlı değil.
python kutuphane.py denetle | python kutuphane.py istem malazgirt selcuklu.atli_okcu bizans_orta.katafrakt"""
import json, os, re, sys
B = os.path.dirname(os.path.abspath(__file__))
oku = lambda n: json.load(open(os.path.join(B, n + ".json"), encoding="utf-8"))
ORDU, ZAMAN, MEKAN, SAVAS = oku("ordular")["ordular"], oku("zaman"), oku("mekan"), oku("savaslar")
SILAH, ARAC, GOK = oku("silahlar"), oku("araclar"), oku("gokyuzu")
KISI, RAKIP, FILM = oku("karakterler"), oku("osmanli_rakipleri"), oku("filmler")


def donem(yil):
    return next((z for z in ZAMAN.values() if z["yil"][0] <= yil <= z["yil"][1]), None)


def icinde(yil, aralik):
    return not aralik or aralik[0] <= yil <= aralik[1]


def araclar(savas, ortam=None):
    """O savaşta kullanılabilecek araçlar: taraf + yıl + ortam + istisna süzgecinden geçenler."""
    s = SAVAS[savas]
    return [i for i, a in ARAC.items() if a["ordu"] in s["ordular"] and icinde(s["yil"], a["yil"]) and a["ortam"] in s["ortam"]
            and savas not in a.get("savas_disi", []) and ortam in (None, a["ortam"])]


def gokler(savas, saat=None):
    """O savaşın yılına, ayına, saatine, yerine uygun gökyüzleri."""
    s = SAVAS[savas]; ss = [saat] if saat else s.get("saat")
    return [i for i, g in GOK.items() if icinde(s["yil"], g.get("yil")) and (not s.get("ay") or s["ay"] in g["aylar"])
            and s["mekan"] not in g.get("yasak_mekan", []) and g.get("ortam") in (None, *s["ortam"]) and (not ss or set(ss) & set(g["saat"]))]


def kisiler(savas):
    return [i for i, c in KISI.items() if savas in c["savaslar"]]


def yas(kisi, savas):
    return SAVAS[savas]["yil"] - KISI[kisi]["dogum"]


def istem(savas, *ogeler, gok=None, sahne=""):
    """ogeler: kişi, 'ordu.birlik' veya araç adı. Savaşa uymayan her seçimde HATA verir (yanlış sahne üretime gitmesin)."""
    s = SAVAS[savas]; z, m = donem(s["yil"]), MEKAN[s["mekan"]]
    kart, kacin = [], [z["yok"]]
    for b in ogeler:
        if b in KISI:
            if savas not in KISI[b]["savaslar"]:
                raise ValueError(f"{KISI[b]['ad']} {savas} savaşında yoktu; olanlar: {kisiler(savas)}")
            if KISI[b].get("yakin_plan") is False: kacin.append("close-up of the face, visible facial features")
            c = KISI[b]; o = c["ordu"]; kart.append(f"{c['gorunus']}, about {yas(b, savas)} years old")
            if c.get("kacin"): kacin.append(c["kacin"])
        elif "." in b:
            o, t = b.split(".")
            if o not in s["ordular"]:
                raise ValueError(f"{o} bu savaşta yok: {savas}")
            kart.append(ORDU[o]["birlikler"][t])
        else:
            if b not in araclar(savas):
                raise ValueError(f"{b} aracı {savas} ({s['yil']}) için uygun değil; uygunlar: {araclar(savas)}")
            o = ARAC[b]["ordu"]; kart.append(ARAC[b]["tarif"])
        kacin.append(ORDU[o]["kacin"])
    if gok and gok not in gokler(savas):
        raise ValueError(f"{gok} göğü {savas} için uygun değil; uygunlar: {gokler(savas)}")
    hava = ", ".join(x for x in (GOK[gok]["tarif"] if gok else m["isik"], s.get("hava")) if x)
    bit = "" if m["bitki"] == "none" else ", " + m["bitki"]
    return (f"{sahne + '. ' if sahne else ''}{'. '.join(kart)}. Setting: {m['arazi']}{bit}. {hava}. "
            "Photorealistic historical epic film still, 35mm"), "; ".join(dict.fromkeys(kacin))


def olumlu(metin):
    """'no cannons', 'without stirrups', 'Avoid: ...' gibi olumsuz kısımları atar: yasak listesi yanlış alarm vermesin."""
    metin = re.split(r"\bavoid:", metin, flags=re.I)[0]
    return re.sub(r"\b(no|without|not|never)\b[^,.;]*", " ", metin, flags=re.I)


def uyumsuz(metin, yil):
    """İstemde o yılda bulunmayan silah/araç/donanım → [(ad, eşleşen, yıllar, öneri)]"""
    m = olumlu(metin); h = []
    for s in SILAH:
        if s["yil"][0] <= yil <= s["yil"][1]: continue
        e = re.search(s["desen"], m, re.I)
        if e: h.append((s["ad"], e.group(0), s["yil"], s["yerine"]))
    return h


def silahlar(yil, tur=None):
    return [s["ad"] for s in SILAH if s["yil"][0] <= yil <= s["yil"][1] and tur in (None, s["tur"])]


def denetle():
    h = []
    for i, s in SAVAS.items():
        if not donem(s["yil"]): h.append(f"{i}: {s['yil']} için zaman katmanı yok")
        if s["mekan"] not in MEKAN: h.append(f"{i}: mekân yok")
        for o in s["ordular"]:
            if o not in ORDU: h.append(f"{i}: ordu yok {o}")
            elif not ORDU[o]["yil"][0] <= s["yil"] <= ORDU[o]["yil"][1]: h.append(f"{i}: {o} bu yılı kapsamıyor")
        if len(s["ordular"]) < 2 and not s.get("eksik_ordu") and not s.get("ayni_ordu"): h.append(f"{i}: tek taraf, eksik_ordu belirtilmemiş")
        for a in araclar(i):
            for u in uyumsuz(ARAC[a]["tarif"], s["yil"]): h.append(f"{i} ({s['yil']}): {a} → {u[0]} {u[2]}")
        if not gokler(i): h.append(f"{i}: uygun gökyüzü yok")
        for ort in ("hava", "deniz"):
            if ort in s["ortam"] and not araclar(i, ort): h.append(f"{i}: {ort} ortamı var ama aracı yok")
        for o in s["ordular"]:
            for b, k in ORDU.get(o, {}).get("birlikler", {}).items():
                for u in uyumsuz(k, s["yil"]): h.append(f"{i} ({s['yil']}): {o}.{b} → {u[0]} {u[2]}")
    for i, c in KISI.items():
        if c["ordu"] not in ORDU: h.append(f"kişi {i}: ordu yok")
        for s in c["savaslar"]:
            if s not in SAVAS: h.append(f"kişi {i}: savaş yok {s}"); continue
            if not c["dogum"] < SAVAS[s]["yil"] <= c["olum"]: h.append(f"kişi {i}: {s} sırasında yaşamıyor")
            if not {c["ordu"], *c.get("ek_ordu", [])} & set(SAVAS[s]["ordular"]): h.append(f"kişi {i}: ordusu {s} savaşında yok")
    for f in FILM:
        for s in f["sahneler"]:
            try: istem(f["savas"], *s["ogeler"], gok=s["gok"], sahne=s["ad"])
            except (ValueError, KeyError) as e: h.append(f"film {f['savas']} / {s['ad']}: {e}")
        for a, b, _ in f["konusma"]:
            for x in (a, b):
                if f["savas"] not in KISI[x]["savaslar"] or KISI[x].get("konusma") is False: h.append(f"film {f['savas']}: {x} konuşturulamaz")
    for r in RAKIP:
        for s in r["savaslar"]:
            if s not in SAVAS or not r["yil"][0] <= SAVAS[s]["yil"] <= r["yil"][1]: h.append(f"rakip {r['rakip']}: {s} uymuyor")
    for i, a in ARAC.items():
        if a["ordu"] not in ORDU: h.append(f"araç {i}: ordu yok")
        if not any(i in araclar(x) for x in SAVAS): h.append(f"araç {i}: hiçbir savaşta kullanılamıyor")
    return h


if __name__ == "__main__":
    if sys.argv[1:2] == ["istem"]:
        print(*istem(sys.argv[2], *sys.argv[3:]), sep="\n\nKAÇIN: ")
    elif sys.argv[1:2] == ["film"]:                                 # python kutuphane.py film ankara → sahne istemleri
        f = next(x for x in FILM if x["savas"] == sys.argv[2]); print(f["tarih"], f["baslik"], "\n" + f["kanca"])
        for s in f["sahneler"]: print("\n#", s["ad"]); print(*istem(f["savas"], *s["ogeler"], gok=s["gok"]), sep="\nKAÇIN: ")
    elif sys.argv[1:2] == ["is"]:                                   # python kutuphane.py is IS.json YIL
        n = 0
        for i, c in enumerate(json.load(open(sys.argv[2]))["cekimler"]):
            for u in uyumsuz(c.get("kare_istem", "") + ". " + c.get("istem", ""), int(sys.argv[3])):
                n += 1; print(i, c.get("ad"), "→", u[0], f"({u[1]})", u[2], "öneri:", u[3] or "çıkar")
        print(n, "uyumsuzluk")
    else:
        h = denetle(); print(*(h or ["sorun yok"]), sep="\n")
        print(len(ORDU), "ordu,", sum(len(o["birlikler"]) for o in ORDU.values()), "birlik,", len(ZAMAN), "dönem,", len(MEKAN), "mekân,", len(SAVAS), "savaş,", len(FILM), "film planı,", len(KISI), "kişi,", len(RAKIP), "Osmanlı rakibi,", len(ARAC), "araç,", len(GOK), "gökyüzü,", len(SILAH), "silah,",
              sum(1 for s in SAVAS.values() if not s.get("eksik_ordu")), "tanesi iki taraflı tam")
        sys.exit(bool(h))
