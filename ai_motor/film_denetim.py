"""FİLM DENETİMİ: dersler.json'daki kuralların kodla ölçülebilenleri. Kart kiralanmadan ÖNCE çalışır; hata varsa çıkış kodu 1.
python film_denetim.py hannibal   (kutuphane/duzenler/<ad>_anlatim.json, <ad>_sahne.py, <ad>_kartlar.json)"""
import importlib, json, os, re, sys
BUR = os.path.dirname(os.path.abspath(__file__)); DUZ = os.path.join(BUR, "kutuphane", "duzenler"); sys.path[:0] = [BUR, DUZ]
GUN = re.compile(r"\b(her\s+)?(pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar)\b|\b\d{1,2}[:.]\d\d\b(?!\d)", re.I)


def yazilar(k):
    if isinstance(k, str): return [k]
    if isinstance(k, dict): return [y for a, v in k.items() if a not in ("tur", "bas", "son", "uc") for y in yazilar(v)]
    return [y for v in k for y in yazilar(v)] if isinstance(k, list) else []


def denetle(ad):
    L = json.load(open(f"{DUZ}/{ad}_anlatim.json")); C = json.load(open(f"{DUZ}/{ad}_kartlar.json")); R = importlib.import_module(f"{ad}_sahne").coz(); H = []
    sn = sum(len(x["metin"]) / 13.4 + .6 for x in L) + 6
    if not 7 * 60 <= sn <= 9 * 60: H.append(f"süre {sn / 60:.1f} dk (7-9 olmalı)")
    klip = [k for v in R.values() for t, a, _, _ in v if t == "c" for k in a]; kart = [c for v in R.values() for t, _, c, _ in v if t == "c"]
    H += [f"tekrar eden klip: {k}" for k in set(klip) if klip.count(k) > 1] + [f"tekrar eden kart: {k}" for k in set(kart) if k and kart.count(k) > 1]
    H += [f"bilgisiz klip: {i} {a}" for i, v in R.items() for t, a, c, _ in v if t == "c" and not c]
    for a, k in C.items():
        Y = [y for y in yazilar(k)]; H += [f"{a}: gün/saat yazısı → {y}" for y in Y if GUN.search(y)]
        if k["tur"] == "canli" and not k.get("ek"): H.append(f"{a}: tek satırlık zayıf bilgi")
        if any(len(y) > 62 for y in Y): H.append(f"{a}: uzun satır → {max(Y, key=len)}")
    for i, v in R.items():
        g = len(next(x["metin"] for x in L if x["id"] == i)) / 13.4 + .6; e = sum(x[3] for x in v)
        if e < g - .6: H.append(f"{i}: görüntü {g - e:.1f} sn eksik")
    H += [f"{x['id']}: metinde gün/saat" for x in L if GUN.search(x["metin"])]
    print(f"{ad}: {sn / 60:.1f} dk, {len(klip)} klip, {len(C)} bilgi ekranı"); print("\n".join("HATA " + h for h in H) or "TEMİZ"); return not H


if __name__ == "__main__": sys.exit(0 if denetle(sys.argv[1]) else 1)
