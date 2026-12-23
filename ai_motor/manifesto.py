"""ÜRETİM KAYIT DEFTERİ: film başına tek dosya (CIKTI/manifesto.json). Hangi sahne ne durumda, hangi istem/tohum/modelle
çıktı, kaç kez çekildi, elle nasıl kurgulandı. Colab kapansa da durum Drive'daki dosyalardan yeniden kurulur.
Kullanım: python manifesto.py kur IS.json CIKTI        # oluştur / dosyalardan tazele (elle girilenler korunur)
          python manifesto.py durum CIKTI              # özet + bekleyenler
          python manifesto.py onayla|reddet CIKTI s042 ["neden"]
          python manifesto.py kurgu CIKTI s064 "cekim1 0-43 + cekim2 42-80 yakın"
Modül: kaydet(CIKTI, ad, alan=değer, ...) — hata üretimi asla durdurmaz."""
import hashlib, json, os, re, sys, time

SURUM = 1


def _yol(c): return os.path.join(c, "manifesto.json")


def oku(cikti):
    try:
        return json.load(open(_yol(cikti), encoding="utf-8"))
    except (OSError, ValueError):
        return {"surum": SURUM, "film": "", "sahneler": {}}


def yaz(cikti, m):
    m["guncellendi"] = time.strftime("%Y-%m-%d %H:%M:%S")
    g = _yol(cikti) + ".tmp"
    with open(g, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    os.replace(g, _yol(cikti))                       # yarım yazılmış dosya kalmaz


def ozet(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for p in iter(lambda: f.read(1 << 20), b""):
            h.update(p)
    return h.hexdigest()[:16]


def kur(is_json, cikti):
    j = json.load(open(is_json, encoding="utf-8")); m = oku(cikti); m["film"] = j.get("ad", ""); m["surum"] = SURUM
    dosyalar = set(os.listdir(cikti)); yeni = {}
    for i, c in enumerate(j["cekimler"]):
        s = m["sahneler"].get(c["ad"], {}); n = f"{i:02d}"
        kare, video = f"{n}_kare.jpg", f"{n}_{c['ad']}.mp4"
        s.update(sira=i, tur="kare" if c.get("sadece_kare") else "konusma" if c.get("konusma") else "video",
                 karakterler=c.get("karakterler", []), kare_istem=c.get("kare_istem", ""), istem=c.get("istem", ""),
                 kare_durum="hazir" if kare in dosyalar else "bekliyor",
                 video_durum="gerekmez" if c.get("sadece_kare") else "hazir" if video in dosyalar else "bekliyor")
        s.setdefault("tohum", c.get("tohum")); s.setdefault("revizyon", 0); s.setdefault("onay", "bekliyor"); s.setdefault("gecmis", [])
        if kare in dosyalar:
            o = ozet(os.path.join(cikti, kare))
            if s.get("kare_ozet") not in (None, o) and s["onay"] == "onayli":
                s["onay"] = "bekliyor"; s["gecmis"].append({"t": time.strftime("%F %T"), "olay": "kare değişti, onay düştü"})
            s["kare_ozet"] = o
        yeni[c["ad"]] = s
    m["sahneler"] = yeni; yaz(cikti, m); return m


def kaydet(cikti, ad, olay=None, **alan):
    try:
        m = oku(cikti); s = m["sahneler"].setdefault(ad, {"revizyon": 0, "onay": "bekliyor", "gecmis": []})
        if alan.pop("yeni_cekim", False):
            s["revizyon"] = s.get("revizyon", 0) + 1
        s.update(alan); s.setdefault("gecmis", []).append({"t": time.strftime("%F %T"), "olay": olay or ", ".join(alan)})
        yaz(cikti, m); return True
    except Exception as e:
        print("manifesto yazılamadı:", type(e).__name__, str(e)[:120], flush=True); return False


def bekleyenler(m):
    return [a for a, s in sorted(m["sahneler"].items(), key=lambda x: x[1].get("sira", 0))
            if "bekliyor" in (s.get("kare_durum"), s.get("video_durum")) or s.get("onay") == "red" or s.get("donem") == "ret"]


def main(a):
    if a[0] == "kur":
        m = kur(a[1], a[2]); a = ["durum", a[2]]
    c = a[1]; m = oku(c)
    if a[0] == "durum":
        S = m["sahneler"].values()
        say = lambda k, v: sum(1 for s in S if s.get(k) == v)
        print(f"{m['film']}: {len(m['sahneler'])} sahne | kare hazır {say('kare_durum', 'hazir')} | video hazır {say('video_durum', 'hazir')} | "
              f"onaylı {say('onay', 'onayli')} | ret {say('onay', 'red') + say('donem', 'ret')} | elle kurgulu {sum(1 for s in S if s.get('kurgu'))}")
        print("bekleyen:", " ".join(bekleyenler(m)) or "yok"); return 0
    ad = a[2]
    if ad not in m["sahneler"]:
        print("böyle bir sahne yok:", ad); return 1
    if re.fullmatch("onayla|reddet", a[0]):
        d = "onayli" if a[0] == "onayla" else "red"
        kaydet(c, ad, olay=f"{d}: {' '.join(a[3:])}", onay=d, **({"neden": " ".join(a[3:])} if a[3:] else {}))
    elif a[0] == "kurgu":
        kaydet(c, ad, olay="elle kurgu", kurgu=" ".join(a[3:]))
    else:
        print(__doc__); return 2
    print("tamam", ad); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) if len(sys.argv) > 2 else (print(__doc__) or 2))
