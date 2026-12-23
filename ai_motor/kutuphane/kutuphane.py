"""Kıyafet + zaman + mekân kütüphanesi: savaş adı ve birlikten görsel istemi kurar. Henüz üretim hattına bağlı değil.
python kutuphane.py denetle | python kutuphane.py istem malazgirt selcuklu.atli_okcu bizans_orta.katafrakt"""
import json, os, re, sys
B = os.path.dirname(os.path.abspath(__file__))
oku = lambda n: json.load(open(os.path.join(B, n + ".json"), encoding="utf-8"))
ORDU, ZAMAN, MEKAN, SAVAS = oku("ordular")["ordular"], oku("zaman"), oku("mekan"), oku("savaslar")
SILAH = oku("silahlar")


def donem(yil):
    return next((z for z in ZAMAN.values() if z["yil"][0] <= yil <= z["yil"][1]), None)


def istem(savas, *birlikler, sahne=""):
    s = SAVAS[savas]; z, m = donem(s["yil"]), MEKAN[s["mekan"]]
    kart, kacin = [], [z["yok"]]
    for b in birlikler:
        o, t = b.split(".")
        if o not in s["ordular"]:
            raise ValueError(f"{o} bu savaşta yok: {savas}")
        kart.append(ORDU[o]["birlikler"][t]); kacin.append(ORDU[o]["kacin"])
    yer = f"{m['arazi']}, {m['bitki']}, {s.get('hava') or m['isik']}"
    return (f"{sahne + '. ' if sahne else ''}{'. Facing them: '.join(kart)}. Setting: {yer}. {z['doku']}. "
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
        for o in s["ordular"]:
            for b, k in ORDU.get(o, {}).get("birlikler", {}).items():
                for u in uyumsuz(k, s["yil"]): h.append(f"{i} ({s['yil']}): {o}.{b} → {u[0]} {u[2]}")
    return h


if __name__ == "__main__":
    if sys.argv[1:2] == ["istem"]:
        print(*istem(sys.argv[2], *sys.argv[3:]), sep="\n\nKAÇIN: ")
    elif sys.argv[1:2] == ["is"]:                                   # python kutuphane.py is IS.json YIL
        n = 0
        for i, c in enumerate(json.load(open(sys.argv[2]))["cekimler"]):
            for u in uyumsuz(c.get("kare_istem", "") + ". " + c.get("istem", ""), int(sys.argv[3])):
                n += 1; print(i, c.get("ad"), "→", u[0], f"({u[1]})", u[2], "öneri:", u[3] or "çıkar")
        print(n, "uyumsuzluk")
    else:
        h = denetle(); print(*(h or ["sorun yok"]), sep="\n")
        print(len(ORDU), "ordu,", sum(len(o["birlikler"]) for o in ORDU.values()), "birlik,", len(ZAMAN), "dönem,", len(MEKAN), "mekân,", len(SAVAS), "savaş,",
              sum(1 for s in SAVAS.values() if not s.get("eksik_ordu")), "tanesi iki taraflı tam")
        sys.exit(bool(h))
