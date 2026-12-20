"""M6 + M9 — Çekim planlayıcı: bir görsel niyeti (rol, eylem, mesafe, ortam) çekilebilir bir 3D çekime çevirir.

1. Oyuncu seçimi: her rol için secici.sec (dönem, kalite/mesafe, animasyon izni, nesne). Tek bir nesneyi (sancak)
   taşıyan karakterler, o nesne açıkça istenmedikçe kalabalığa katılmaz (bir birlikte iki ana sancak olmasın).
2. Diziliş: kurallar/dizilis.yaml (kol, sıra, dağınık, tek). Odak karakter önde.
3. Kamera (Faz 5.3): kurallar/kamera.yaml kataloğundan tercih sırası anlatı amacına, eyleme, odağın rolüne ve
   kalabalığa göre kurulur (amac_kamera, eylem_kamera, rol_kamera, kalabalik_kamera); çeşitlilik kuralları (ardışık
   aynı hareket yasak, tekrar cezası) korunur. Tür başına lens ve hedef ekran oranı; uzaklık kadraj ÖLÇÜMÜYLE
   doğrulanıp düzeltilir. Her aday kamera_denetim ile denetlenir; kusurlu aday reddedilir, sıradakine geçilir
   ve gerekçe çekimin meta kaydına yazılır.
4. Çevre varlıkları: istenen dönem varlıkları kameranın baktığı yönde, sahnenin arkasına yerleştirilir.

Hiçbir şey uydurulmaz: rol, eylem ya da nesne için uygun karakter yoksa çekim "eksik" kaydıyla döner.
"""
from __future__ import annotations

import json
import math
import re

import numpy as np

from motor.uretim import binek, animasyon_izni, kadraj, kamera_denetim, secici, veri

ALTIN = 0.6180339887


def _sancakli(ad: str) -> bool:
    return any(e["kategori"] == "sancak" for e in veri.takimlar()[ad]["takilanlar"])


def oyuncu_sec(niyet: dict, donem: str) -> tuple[list[dict], list[str]]:
    """Dönüş: ([{takim, animasyon, rol, odak}], eksikler)"""
    eylem = niyet.get("eylem")
    mesafe = niyet.get("mesafe", "orta")
    secilen, eksik, kullanilan = [], [], set()
    for r in niyet.get("roller", []):
        rd = r.get("donem") or donem   # çok taraflı konular: rol kendi dönemini (tarafını) taşıyabilir
        bn = None
        for e in [eylem] + list(veri.kural("animasyon").get("eylem_yedekleri", {}).get(eylem, [])):
            bn = binek.plan_bilgisi(e)   # sinematik paket: atlı eylemde binek sahnede (yalnız 'binek' taşıyan takımlar)
            s = secici.sec(r["rol"], rd, mesafe, e, r.get("nesne"), {"binek": bn is not None, "nesneler": []})
            uygun = [(a, an) for a, an in s["uygun"] if (r.get("nesne") or not _sancakli(a))
                     and (bn is None or veri.takimlar()[a].get("binek") == bn["id"])]
            if uygun:
                break
        if not uygun:
            eksik.append(s["eksik"] or f"{rd}: '{r['rol']}' rolü için sancaksız uygun karakter yok")
            continue
        adet = r.get("adet", 1)
        # aynı karakterin yan yana tekrarını azaltmak için uygun listede sırayla dolaş; odak/nesne istenen ilk uygunu alır
        tazeler = [x for x in uygun if x[0] not in kullanilan] or uygun
        for i in range(adet):
            ad, an = tazeler[i % len(tazeler)]
            secilen.append({"takim": ad, "animasyon": an, "rol": r["rol"], "odak": bool(r.get("odak")) and i == 0,
                            **({"binek": dict(bn)} if bn else {})})
            kullanilan.add(ad)
    if secilen and not any(x["odak"] for x in secilen):
        secilen[0]["odak"] = True
    return secilen, eksik


def _katla(metin: str) -> list[str]:
    m = (metin or "").replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("çğıöşüâî", "cgiosuai"))
    return re.findall(r"[a-z]+", m)


def toplu_olcek(metin: str | None, niyet: dict) -> str | None:
    """Cümle metni ya da niyet eylemi toplu askerî ölçek anlatıyorsa gerekçe, değilse None (kurallar/kalabalik.yaml)."""
    k = veri.kural("kalabalik").get("birlik") or {}
    if niyet.get("eylem") in set(k.get("eylemler", [])):
        return f"eylem '{niyet['eylem']}'"
    kelimeler, kokler = set(k.get("kelimeler", [])), tuple(k.get("kokler", []))
    for w in _katla(metin):
        if w in kelimeler or w.startswith(kokler):
            return f"metin '{w}'"
    return None


def genis_kadraj(niyet: dict) -> bool:
    """Geniş/kuşbakışı: mesafe 'uzak' ya da niyetin istediği kamera yüksek (≥ genis_kamera_en_az_yukseklik_m)."""
    if niyet.get("mesafe") == "uzak":
        return True
    x = veri.kural("kamera")["cekimler"].get(niyet.get("kamera") or "")
    esik = float((veri.kural("kalabalik").get("birlik") or {}).get("genis_kamera_en_az_yukseklik_m", 4.0))
    return bool(x) and float(x["yukseklik_m"]) >= esik


def birlik_tamamla(niyet: dict, metin: str | None) -> tuple[dict, dict | None]:
    """Faz-65: toplu askerî ölçek + geniş kadraj + toplam adet < en_az → askerî rolün adedi hedef'e tamamlanır.
    Dönüş: (niyet — değiştiyse kopya, kayıt — uygulanmadıysa None). Özgün niyet değişmez."""
    k = veri.kural("kalabalik").get("birlik") or {}
    if niyet.get("tur") != "3d" or not k or not genis_kadraj(niyet):
        return niyet, None
    neden = toplu_olcek(metin, niyet)
    roller = niyet.get("roller") or []
    toplam = sum(int(r.get("adet", 1)) for r in roller if isinstance(r, dict))
    if not neden or toplam >= int(k["en_az"]):
        return niyet, None
    aday = [i for i, r in enumerate(roller) if isinstance(r, dict) and r.get("rol") not in set(k.get("haric_roller", []))]
    if not aday:
        return niyet, {"uygulandi": False, "neden": neden, "gerekce": "çoğaltılabilir askerî rol yok", "toplam": toplam}
    i = max(aday, key=lambda j: (int(roller[j].get("adet", 1)), -j))
    yeni = json.loads(json.dumps(niyet))
    ek = int(k["hedef"]) - toplam
    yeni["roller"][i]["adet"] = int(roller[i].get("adet", 1)) + ek
    return yeni, {"uygulandi": True, "neden": neden, "rol": roller[i]["rol"], "onceki_toplam": toplam,
                  "toplam": toplam + ek}


def dizilis_kur(oyuncular: list[dict], eylem: str | None, tohum: int, dizilis: str | None = None,
                sure: float | None = None) -> tuple[list[dict], str, int]:
    """Konumları ve yönleri atar. Odak (0, odak_onde) konumunda; +Z'ye bakar. Dönüş: (karakterler, diziliş, odak indeksi)."""
    k = veri.kural("dizilis")
    ad = dizilis or (k["eylem_dizilisi"].get(eylem, "kol") if len(oyuncular) > 1 else "tek")
    d = k["dizilisler"][ad]
    odak = [o for o in oyuncular if o["odak"]]
    digerleri = [o for o in oyuncular if not o["odak"]]
    rng = np.random.default_rng(tohum)
    yer = []
    if ad == "tek":
        yer = [(odak[0] if odak else oyuncular[0], (0.0, 0.0), 0.0)]
    elif ad in ("kol", "suvari_kol"):
        yer.append((odak[0], (0.0, d["odak_onde"]), 0.0)) if odak else None
        for i, o in enumerate(digerleri):
            sira, yan = divmod(i, d["yan"])
            yer.append((o, ((yan - (d["yan"] - 1) / 2) * d["yan_aralik"], -sira * d["sira_aralik"]), 0.0))
    elif ad in ("sira", "suvari_sira"):
        yer.append((odak[0], (0.0, d["odak_onde"]), 0.0)) if odak else None
        for i, o in enumerate(digerleri):
            sira, yan = divmod(i, d["en_cok_yan"])
            n = min(d["en_cok_yan"], len(digerleri) - sira * d["en_cok_yan"])
            yer.append((o, ((yan - (n - 1) / 2) * d["yan_aralik"], -sira * d["sira_aralik"]), 0.0))
    elif ad == "dagin":
        noktalar = []
        for o in oyuncular:
            for _ in range(200):
                p = rng.uniform(-d["yaricap"], d["yaricap"], 2)
                if all(math.dist(p, q) >= d["en_az_aralik"] for q in noktalar):
                    break
            noktalar.append(p)
            yy = float(k.get("eylem_yon_yayilimi", {}).get(eylem, 40))   # düşenler farklı yönlere (aynı yöne yığılmasın)
            yer.append((o, (float(p[0]), float(p[1])), float(rng.uniform(-yy, yy))))
    yayilim = k["faz_yayilimi_sn"]
    cs = k["cesitlilik"]
    odak_i = next((i for i, (o, _, _) in enumerate(yer) if o["odak"]), 0)
    sonuc = []
    for i, (o, (x, z), yon) in enumerate(yer):
        kural = veri.kural("animasyon")["animasyonlar"][o["animasyon"]]
        r = np.random.default_rng(tohum * 1000 + i)
        olcek = 1.0 if i == odak_i else float(r.uniform(*cs["olcek"]))
        if i != odak_i and ad != "dagin":
            x += float(r.uniform(-1, 1)) * cs["konum_sapmasi_m"]
            z += float(r.uniform(-1, 1)) * cs["konum_sapmasi_m"]
            if kural["tur"] != "yer_degistiren":
                yon += float(r.uniform(-1, 1)) * cs["yon_sapmasi_derece"]
        hiz = animasyon_izni.zemin_hizi(o["animasyon"]) * olcek if kural["tur"] == "yer_degistiren" else 0.0
        if o.get("binek"):   # binici yerinde oturur; at ölçülen yürüyüş hızıyla ilerler (at ölçeklenmez)
            hiz = o["binek"]["hiz_m_sn"]
        faz = 0.0 if kural["tur"] == "tek_sefer" else round((i * ALTIN) % 1.0 * yayilim, 3)
        c = {"takim": o["takim"], "rol": o["rol"], "konum": [round(x, 2), round(z, 2)], "yon_derece": round(yon, 1),
             "animasyon": o["animasyon"], "faz_sn": faz, "hiz_m_sn": round(hiz, 4)}
        if o.get("binek"):
            c["binek"] = {"id": o["binek"]["id"], "animasyon": o["binek"]["animasyon"]}
        if olcek != 1.0:
            c["olcek"] = round(olcek, 3)
        if kural["tur"] == "tek_sefer" and ad == "dagin" and sure is not None:
            # hepsi aynı anda düşmesin; ama her düşüş çekim bitmeden tamamlansın
            uzunluk = veri.animasyon_olcum()[o["animasyon"]]["sure_sn"]
            bos = max(0.0, sure - k["tek_sefer_bitis_payi_sn"] - uzunluk)
            pay = (i * ALTIN) % 1.0
            if bos >= 0.3:
                c["gecikme_sn"] = round(pay * bos, 2)
            else:   # çekim düşüşten kısa: düşüş ortasından başlar, yine de çekim içinde biter
                gerekli = max(0.0, uzunluk - (sure - k["tek_sefer_bitis_payi_sn"]))
                c["faz_sn"] = round(min(uzunluk * 0.9, gerekli + pay * 0.4), 2)
        sonuc.append(c)
    return sonuc, ad, odak_i


def _yukseklik_sinifi(h: float) -> str:
    s = veri.kural("kamera")["yukseklik_siniflari"]
    return "alcak" if h < s["alcak"] else ("yuksek" if h > s["yuksek"] else "goz")


def _aci_kovasi(a: float) -> str:
    a = abs((a + 180) % 360 - 180)
    for ad, sinir in veri.kural("kamera")["aci_kovalari"].items():
        if a < sinir:
            return ad
    return "arka"


def kamera_tercihleri(amac: str | None, eylem: str | None, odak_rol: str | None, hareketli: bool, kalabalik: int,
                      niyet_kamera: str | None = None) -> tuple[list[str], set, list[str]]:
    """Anlatı grameri: (tercih sırası, yasak türler, gerekçe). Senaryo niyetindeki tür her zaman önce gelir."""
    k = veri.kural("kamera")
    g, yasak, liste = [], set(), []
    if niyet_kamera:
        liste.append(niyet_kamera)
        g.append(f"senaryo niyeti: {niyet_kamera}")
    e = k.get("eylem_kamera", {}).get(eylem or "")
    if e:
        liste += e.get("once", [])
        yasak |= set(e.get("yasak", []))
        g.append(f"eylem '{eylem}': {e.get('once', [])} önce" + (f", yasak {sorted(yasak)}" if yasak else ""))
    r = k.get("rol_kamera", {}).get(odak_rol or "")
    if r and not (r.get("yalniz_yerinde") and hareketli) and amac not in r.get("amaclar_haric", []):
        liste += r["once"]
        g.append(f"rol '{odak_rol}' (yerinde): {r['once']}")
    a = list(k.get("amac_kamera", {}).get(amac or "", []))
    kk = k.get("kalabalik_kamera")
    if kk and kalabalik >= kk["en_az"] and amac in ("baglam", "olay", "final", "gerilim"):
        a = a[:1] + [t for t in kk["once"] if t not in a[:1]] + [t for t in a[1:] if t not in kk["once"]]
        g.append(f"kalabalık ({kalabalik} karakter): {kk['once']} öne alındı")
    liste += a
    g.append(f"amaç '{amac}': {a}")
    sira = []
    for t in liste:
        if t not in sira and t not in yasak and t in k["cekimler"]:
            sira.append(t)
    return sira, yasak, g


def kapsama_kazanci(ad: str, gecmis: list[dict], hedef: dict | None) -> int:
    """Faz-64: çeşitlilik eşiğine ulaşmak için kalan 3D çekim sayısı daraldıysa (eksik ≥ kalan), bu türün getireceği
    YENİ boyut değeri sayısı (hareket / yükseklik sınıfı / açı kovası). Eşik rahatken 0 → sıralama değişmez.
    hedef: {"kalan": bu çekim dahil kalan 3D çekim, "esik": cesitlilik.esikler(...)}. Değerler kamera.yaml'daki gerçek
    render parametreleridir (hareket türü, kamera yüksekliği, açı); etiket değil."""
    if not hedef or not hedef.get("kalan"):
        return 0   # 3D olmayan çekim ya da hedef verilmedi: sıralama Faz 5.x ile aynı
    x = veri.kural("kamera")["cekimler"][ad]
    e = hedef["esik"]
    boyutlar = (("hareket", x["hareket"], e["en_az_farkli_hareket"]),
                ("yukseklik", _yukseklik_sinifi(x["yukseklik_m"]), e["en_az_farkli_yukseklik_sinifi"]),
                ("aci_kovasi", _aci_kovasi(x["aci_derece"]), e["en_az_farkli_aci_kovasi"]))
    kazanc = 0
    for alan, deger, en_az in boyutlar:
        gorulen = {g[alan] for g in gecmis}
        if en_az - len(gorulen) >= hedef["kalan"] and deger not in gorulen:
            kazanc += 1
    # bir hareketin payı sınırı: bu tür seçilirse sınır kesin aşılacaksa en sona (seçilmesi ihlali kesinleştirir)
    if hedef.get("toplam") and (sum(1 for g in gecmis if g["hareket"] == x["hareket"]) + 1) / hedef["toplam"] > \
            e["bir_hareketin_en_cok_payi"]:
        kazanc -= 10
    return kazanc


def cekim_turu_adaylari(mesafe: str, hareketli: bool, gecmis: list[dict], indeks: int, tercih: str | None = None,
                        ayrilmis: set | None = None, tercih_sirasi: list[str] | None = None,
                        yasak: set | None = None, cesitlilik_hedefi: dict | None = None) -> list[str]:
    """Uygun türler, sıralı: (1) başka cümlenin ayırdığı tür sona, (1b) Faz-64: eşiğe ulaşmak için yer kalmadıysa yeni
    hareket/yükseklik/açı getiren türler öne, (2) önceki çekimle aynı hareket sona (çeşitlilik kuralı), (3) anlatı
    tercih sırası, (4) tekrar / aynı yükseklik / aynı açı cezası."""
    kat = veri.kural("kamera")["cekimler"]
    tercih_sirasi = list(tercih_sirasi or ([tercih] if tercih else []))
    adaylar = [ad for ad, x in kat.items() if mesafe in x["mesafeler"] and (x.get("gerekli") != "hareketli" or hareketli)
               and ad not in (yasak or set())]
    if not adaylar:
        return []
    onceki = gecmis[-1] if gecmis else None
    sayac: dict = {}
    for g in gecmis:
        sayac[g["tur"]] = sayac.get(g["tur"], 0) + 1
    ayrilmis = (ayrilmis or set()) - set(tercih_sirasi[:1])

    def anahtar(ad):
        x = kat[ad]
        ayni_hareket = bool(onceki and x["hareket"] == onceki["hareket"])
        sira = tercih_sirasi.index(ad) if ad in tercih_sirasi else len(tercih_sirasi) + 2
        p = sayac.get(ad, 0) * 5
        if onceki:
            p += 3 * (_yukseklik_sinifi(x["yukseklik_m"]) == onceki["yukseklik"])
            p += 2 * (_aci_kovasi(x["aci_derece"]) == onceki["aci_kovasi"])
        return (ad in ayrilmis, -kapsama_kazanci(ad, gecmis, cesitlilik_hedefi), ayni_hareket, sira * 4 + p,
                (adaylar.index(ad) - indeks) % len(adaylar))
    return sorted(adaylar, key=anahtar)


def _yon(a_derece: float) -> np.ndarray:
    a = math.radians(a_derece)
    return np.array([math.sin(a), 0.0, math.cos(a)])


def kamera_kur(tur: str, odak: dict, sure: float, oran: float, tepe: float | None = None, arka_plan_m: float | None = None) -> dict:
    x = veri.kural("kamera")["cekimler"][tur]
    fov = float(x.get("fov", veri.kural("kamera")["fov"]))
    fov_son = float(x.get("fov_son", fov))
    boy = veri.kural("mesafe")["karakter_boyu_m"]
    d = boy / (2 * oran * math.tan(math.radians(fov) / 2))
    k = x.get("perspektif_k")
    if k and arka_plan_m:   # perspektif dengesi: (d + B) / d <= k; ekran oranı korunarak lens daralır
        d_en_az = float(arka_plan_m) / (float(k) - 1.0)
        if d < d_en_az:
            yeni = math.degrees(2 * math.atan(boy / (2 * oran * d_en_az)))
            yeni = max(float(x.get("fov_en_az", 24.0)), yeni)
            fov_son = fov = round(yeni, 1)
            d = boy / (2 * oran * math.tan(math.radians(fov) / 2))
    s0, s1 = kadraj.karakter_konumu(odak, 0.0), kadraj.karakter_konumu(odak, sure)
    sm = (s0 + s1) / 2
    yon = _yon(odak.get("yon_derece", 0.0) + x["aci_derece"])
    h, hy = x["yukseklik_m"], x["hedef_y_m"]
    if veri.kural("animasyon")["animasyonlar"].get(odak.get("animasyon"), {}).get("son_poz") == "yerde":
        hy = min(hy, 0.5)   # çekim sonunda karakterler yerde: bakış yere iner
    if tepe and tepe > boy:
        hy += (tepe - boy) * 0.35   # odak uzun bir nesne (sancak, standart) taşıyorsa bakış noktası biraz yükselir
    yuk = np.array([0, 1.0, 0])

    def an(merkez, uzaklik, yukseklik, yon_v, f=fov):
        return {"konum": [round(float(v), 3) for v in merkez + yon_v * uzaklik + yuk * yukseklik],
                "hedef": [round(float(v), 3) for v in merkez + yuk * hy], "fov": f}

    hr = x["hareket"]
    yan = np.cross(yon, yuk)
    if hr in ("takip", "geri_takip"):
        bas, son = an(s0, d, h, yon), an(s1, d, h, yon)
    elif hr == "yaklasma":
        bas, son = an(s0, d * 1.15, h, yon), an(s1, d * 0.92, h, yon)
    elif hr == "itme":   # dramatik yaklaşma: dolly + daralan lens
        d_son = d * math.tan(math.radians(fov) / 2) / math.tan(math.radians(fov_son) / 2) * 0.82
        bas, son = an(s0, d * 1.45, h, yon, fov), an(s1, d_son, h, yon, fov_son)
    elif hr == "yukselme":
        bas, son = an(sm, d * 0.9, h, yon), an(sm, d * 1.05, h + 4.5, yon)
    elif hr == "yorunge":
        a0 = odak.get("yon_derece", 0.0) + x["aci_derece"]
        bas, son = an(s0, d, h, _yon(a0 - 15)), an(s1, d, h, _yon(a0 + 20))
    elif hr == "yanal_kayma":
        bas, son = an(sm, d, h, yon), an(sm, d, h, yon)
        bas["konum"] = [round(float(v), 3) for v in np.array(bas["konum"]) - yan * d * 0.18]
        son["konum"] = [round(float(v), 3) for v in np.array(son["konum"]) + yan * d * 0.18]
    elif hr == "genis_suzulme":   # mekân tanıtımı: yanal süzülme + hafif yükselme, hedef sabit
        bas, son = an(sm, d, h, yon), an(sm, d, h + 1.0, yon)
        bas["konum"] = [round(float(v), 3) for v in np.array(bas["konum"]) - yan * d * 0.10]
        son["konum"] = [round(float(v), 3) for v in np.array(son["konum"]) + yan * d * 0.10]
    elif hr == "el":   # el kamerası: kameraman çarpışmaya doğru yürür, hafif yana kayar (sarsıntı Godot'da)
        bas, son = an(s0, d * 1.1, h, yon), an(s1, d * 0.94, h - 0.08, yon)
        son["konum"] = [round(float(v), 3) for v in np.array(son["konum"]) + yan * d * 0.07]
    elif hr == "drone":   # yüksekten, sahnenin üzerinden ileri süzülme; bakış noktası da ileri kayar
        ileri_v = -yon
        bas = an(sm - ileri_v * d * 0.25, d, h, yon)
        son = an(sm + ileri_v * d * 0.25, d * 0.7, h * 0.85, yon)
    elif hr == "sabit_suzulme":
        bas = an(sm, d, h, yon)
        son = an(sm, d * 1.04, h + 0.4, yon)
    else:  # sabit
        bas = son = an(sm, d, h, yon)
    yum = "dogrusal" if hr in ("takip", "drone") else ("giris" if hr == "itme" else "giris_cikis")
    sonuc = {"plan": None, "hareket": hr, "bas": bas, "son": son, "yumusatma": yum}
    if x.get("sarsinti"):
        sonuc["sarsinti"] = dict(x["sarsinti"])
    return sonuc


def arka_plan_uzakligi(cekim: dict) -> float | None:
    """Sahnenin belirgin arka plan yapısına uzaklığı (m): yerleşimin 'arka_plan_m' değeri ya da en yakın çevre varlığı."""
    o = cekim.get("ortam", {})
    if o.get("yerlesim"):
        y = veri.kural("yerlesim")["yerlesimler"].get(o["yerlesim"], {})
        if y.get("arka_plan_m"):
            return float(y["arka_plan_m"])
    ks = cekim.get("karakterler", [])
    if o.get("cevre") and ks:
        mx = sum(k["konum"][0] for k in ks) / len(ks)
        mz = sum(k["konum"][1] for k in ks) / len(ks)
        return min(math.dist((mx, mz), cv["konum"]) for cv in o["cevre"])
    return None


def kamera_ayarla(cekim: dict, odak_i: int, mesafe: str, en_boy: float, tur: str, tepe: float | None = None) -> dict:
    """Kadraj ölçümüyle doğrulama: odak karakterin ölçülen en büyük oranı hedef sınıfın içine düşene kadar
    uzaklığı ölçekler (en çok 6 deneme). Sınıf tutmazsa çekim olduğu gibi döner; plan denetimi reddeder."""
    m = veri.kural("mesafe")["sinirlar"]
    x = veri.kural("kamera")["cekimler"][tur]
    hedef = float(x.get(f"oran_{mesafe}", x.get("oran", veri.kural("kamera")["hedef_oran"][mesafe])))
    oran = hedef
    for _ in range(6):
        cekim["kamera"] = kamera_kur(tur, cekim["karakterler"][odak_i], cekim["sure_sn"], oran, tepe, arka_plan_uzakligi(cekim))
        cekim["kamera"]["plan"] = mesafe
        olc = kadraj.olc(cekim, en_boy)
        sinif_en = max((x["ekran_orani"] for x in olc.values() if x["gorunur"]), default=0.0)
        if mesafe == "orta" and m["uzak"] <= sinif_en <= m["yakin"] * 0.92:
            break
        if mesafe == "uzak" and 0 < sinif_en < m["uzak"] * 0.95:
            break
        if sinif_en == 0:
            oran *= 0.8
            continue
        hedef_ust = m["yakin"] * 0.85 if mesafe == "orta" else m["uzak"] * 0.85
        oran *= min(1.6, max(0.5, (hedef_ust if sinif_en > hedef_ust else hedef) / sinif_en))
    return cekim


def cevre_yerlestir(istenen: list[str], cekim: dict, donem: str) -> tuple[list[dict], list[str]]:
    """İstenen çevre varlıkları sahnenin arkasına (kameranın bakış yönünde) yerleştirilir. Döneme uymayan ya da
    kayıtlı olmayan varlık uydurulmaz: eksik olarak döner."""
    from motor.uretim import ortam_secici
    yer, eksik = [], []
    if not istenen:
        return yer, eksik
    k = cekim["kamera"]["bas"]
    ileri = np.array(k["hedef"]) - np.array(k["konum"])
    ileri[1] = 0
    ileri /= np.linalg.norm(ileri) + 1e-9
    yan = np.cross(ileri, [0, 1, 0])
    merkez = np.array(k["hedef"])
    for i, pid in enumerate(istenen):
        if pid not in ortam_secici.donem_cevreleri(donem):
            eksik.append(f"'{pid}' {donem} döneminin çevre varlıklarında yok")
            continue
        p = merkez + ileri * (24 + 7 * i) + yan * ((-1) ** i) * (6 + 3 * i)
        yer.append({"id": pid, "konum": [round(float(p[0]), 2), round(float(p[2]), 2)], "yon_derece": round(37.0 * i % 90, 1)})
    return yer, eksik


def insan_boy_orani(donem: str) -> float:
    """Dönemin ortalama insan boyu / gövde modeli boyu (kurallar/insan_olcek.yaml); kapalıysa 1."""
    k = veri.kural("insan_olcek")
    if not k.get("acik"):
        return 1.0
    return round(float(k["donemler"].get(donem, k["varsayilan_m"])) / float(k["model_boy_m"]), 3)


def insan_olcegi(c: dict, donem: str) -> dict:
    """Çekime dönem boyu oranını yazar; yaya karakterlerin yer değiştirme hızı aynı oranla ölçeklenir (adım boyu boyla
    orantılı, ayak kaymaz). Karakterin 'olcek' alanı (boy çeşitliliği) değişmez. Atlılar ölçeklenmez."""
    oran = insan_boy_orani(donem)
    if oran == 1.0:
        return c
    c["insan_boy_orani"] = oran
    for k in c.get("karakterler", []):
        if not k.get("binek"):
            k["hiz_m_sn"] = round(float(k.get("hiz_m_sn", 0.0)) * oran, 4)
    return c


# Faz-69: üç harita ölçeği — veri dönüşümüyle (harita.py değişmez). Evrenin odağı merkeze alınır, km koordinatları
# s katsayısıyla ölçeklenir: stratejik_genel geniş bağlam (uzaklaşır), ordu_hareketi özgün, taktik_detay yakın çatışma.
# Birlik simgeleri ve etiketler piksel boyutunu korur (taktik detayda birbirinden ayrılır, okunur kalır).
HARITA_OLCEKLERI = {"stratejik_genel": 0.72, "ordu_hareketi": 1.0, "taktik_detay": 1.6}


def harita_olcegi(harita: dict, evre: str, olcek: str | None) -> dict:
    """olcek yoksa ya da ordu_hareketi ise veri aynen (eski planlar bayt bayt aynı)."""
    s = HARITA_OLCEKLERI.get(olcek or "ordu_hareketi", 1.0)
    if s == 1.0:
        return harita
    import copy
    h = copy.deepcopy(harita)
    W, H = h.get("alan_km", [10.0, 10.0])
    e = next(x for x in h["evreler"] if x["id"] == evre)
    ox, oy = e.get("odak_km", [W / 2, H / 2])

    def p(q):
        return [round(W / 2 + (q[0] - ox) * s, 3), round(H / 2 + (q[1] - oy) * s, 3)]
    ar = h.get("arazi") or {}
    for t in ar.get("tepeler", []):
        t["merkez"], t["yaricap_km"] = p(t["merkez"]), round(t["yaricap_km"] * s, 3)
    for d in ar.get("dereler", []):
        d["noktalar"] = [p(q) for q in d["noktalar"]]
    for y in ar.get("yerler", []):
        y["konum"] = p(y["konum"])
    for x in h["evreler"]:
        for b in x.get("birlikler", []):
            b["konum"] = p(b["konum"])
        for o in x.get("oklar", []):
            o["yol"] = [p(q) for q in o["yol"]]
        if "odak_km" in x:
            x["odak_km"] = p(x["odak_km"])
    h["olcek_adi"] = olcek
    return h


def sahne3d_cekim_kur(c: dict, taslak: dict, en_boy: float, gecmis: list[dict], tohum: int,
                      ayrilmis: set | None = None, cesitlilik_hedefi: dict | None = None) -> tuple[dict, list[str], dict]:
    """Faz-77b: 3D çekimi sahne3d (Blender set + zamanlı aksiyon) için kurar — eski Godot oyuncu kütüphanesi gerekmez.
    Karakter listesi boş; ortam (arazi/ışık) ve kamera (kurallar/kamera.yaml türü, plan = niyet mesafesi) gerçek ve
    çekim başına farklıdır (yön/konum tohumla). Set/aksiyon çözülemezse uydurulmaz: eksik raporlanır."""
    from motor.sahne3d import yonlendirme
    n = taslak["niyet"]
    b = dict(n.get("sahne3d") or {})
    set_, ak, h = yonlendirme.niyet_cozumu(n, taslak.get("metin") or "")
    if set_ is None:
        return c, [f"{taslak['id']}: {x}" for x in h], {}
    o = dict(n.get("ortam") or {})
    arazi = o.get("arazi") if o.get("arazi") in veri.kural("arazi")["araziler"] else yonlendirme.SET_ARAZI[set_]
    isiklar = [x for x in yonlendirme.SET_ISIK[set_] if x in veri.kural("arazi")["isiklar"]] or ["aksam_ustu"]
    sahne_anahtari = b.get("sahne") or taslak.get("cumle") or taslak["id"]   # ışık sahne içinde tutarlı kalır
    isik = o.get("isik") if o.get("isik") in veri.kural("arazi")["isiklar"] else \
        isiklar[sum(map(ord, f"{set_}{sahne_anahtari}")) % len(isiklar)]
    c["ortam"] = {"arazi": arazi, "isik": isik}
    mesafe = n.get("mesafe") if n.get("mesafe") in ("orta", "uzak") else "orta"   # yakın plan yönetim kararıyla yok
    tercih = [b.get("kamera") or n.get("kamera")] if (b.get("kamera") or n.get("kamera")) else []
    odak = f"{set_}/{sahne_anahtari}/{ak or '-'}"   # çekimin öznesi: sahne
    ayni_sahne = {g["tur"] for g in gecmis if g.get("odak") == odak}   # aynı sahnede aynı kamera türü tekrarlanmaz
    adaylar = cekim_turu_adaylari(mesafe, True, gecmis, len(gecmis), tercih[0] if tercih else None, ayrilmis,
                                  tercih, ayni_sahne, cesitlilik_hedefi) or \
        cekim_turu_adaylari(mesafe, True, gecmis, len(gecmis), None, ayrilmis, [], None, cesitlilik_hedefi)
    if not adaylar:
        return c, [f"{taslak['id']}: '{mesafe}' mesafesi için çekim türü yok"], {}
    tur = adaylar[0]
    x = veri.kural("kamera")["cekimler"][tur]
    oran = float(x.get(f"oran_{mesafe}", x.get("oran", veri.kural("kamera")["hedef_oran"][mesafe])))
    sanal = {"takim": f"sahne3d:{set_}", "konum": [round(((tohum * 7) % 11) - 5.0, 1), round(((tohum * 3) % 7) - 3.0, 1)],
            "yon_derece": float((tohum * 37) % 360), "animasyon": "", "hiz_m_sn": 0.0}
    c["karakterler"] = []
    c["kamera"] = kamera_kur(tur, sanal, c["sure_sn"], oran)   # sahne merkezine bakan sanal özne
    c["kamera"]["plan"] = mesafe
    c["sahne3d"] = {"set": set_, **({"aksiyon": ak} if ak else {}),
                    **{k: str(b[k])[:120] for k in ("sahne", "mekan", "hareket") if b.get(k)}}
    kayit = {"tur": tur, "hareket": x["hareket"], "yukseklik": _yukseklik_sinifi(x["yukseklik_m"]),
             "aci_kovasi": _aci_kovasi(x["aci_derece"]), "dizilis": "sahne3d", "odak": odak, "arazi": arazi}
    c["meta"] = dict(kayit, aciklama=x["aciklama"], planlama="sahne3d", tercih_sirasi=tercih)
    c["kamera"]["hareket"] = x["hareket"]
    return c, [f"{taslak['id']}: {e}" for e in h], kayit


def cekim_kur(taslak: dict, donem: str, en_boy: float, gecmis: list[dict], tohum: int,
              ayrilmis: set | None = None, karsi_donemler: list[str] | None = None,
              harita: dict | None = None, cesitlilik_hedefi: dict | None = None) -> tuple[dict, list[str], dict]:
    """taslak: sahne_bolucu.cekimlere_bol çıktısı. Dönüş: (plan çekimi, eksikler, çeşitlilik kaydı)."""
    n = taslak["niyet"]
    c = {"id": taslak["id"], "cumleler": [taslak["cumle"]] + list(taslak.get("ek_cumleler") or []),   # Faz-73: aktarılan
         "sure_sn": taslak["sure_sn"], "tur": n["tur"], "amac": taslak.get("amac")}
    if n.get("metin_katmani"):
        c["metin_katmani"] = n["metin_katmani"]
    if n["tur"] == "harita":   # taktik harita: konu verisindeki evre (harita.py); veri yoksa uydurulmaz
        evre = n.get("evre")
        if harita and evre and any(e["id"] == evre for e in harita.get("evreler", [])):
            c["harita"] = {"evre": evre, "veri": harita_olcegi(harita, evre, n.get("olcek"))}
            from motor.uretim import harita as harita_m
            dizi = harita_m.evre_dizisi(harita, evre)   # Faz-75b: doğrulanmış çok evreli taktik → çarpışma + kuşatma
            if len(dizi) > 1:
                c["harita"]["evreler"] = dizi
            c["metin"] = n.get("metin") or next(e.get("baslik", evre) for e in harita["evreler"] if e["id"] == evre)
            return c, [], {}
        c["metin"] = n.get("metin") or n.get("aciklama", "")
        return c, [f"{taslak['id']}: 2D harita çizilemedi — evre '{evre}' konu verisinde yok"], {}
    if n["tur"] == "gorsel25d" and veri.kural("gorsel").get("gorsel25d", {}).get("acik"):
        # Faz-53A A1: tarihî görselden 2.5D çekim. Görsel uydurulmaz; lisans kapısından geçmeyen görsel eksik kaydı olur.
        from motor.varlik import tarihi_gorsel
        c["metin"] = n.get("metin") or n.get("aciklama", "")
        g = dict(n.get("gorsel25d") or {})
        if not g.get("gorsel_id"):
            return c, [f"{taslak['id']}: 2.5D niyetinde görsel kimliği yok"], {}
        try:
            tarihi_gorsel.dogrulanmis_dosya(g["gorsel_id"])
        except tarihi_gorsel.LisansHatasi as e:
            return c, [f"{taslak['id']}: 2.5D görsel kullanılamaz — {e}"], {}
        c["gorsel25d"] = g
        return c, [], {}
    if n["tur"] != "3d":
        c["metin"] = n.get("metin") or n.get("aciklama", "")
        return c, [f"{taslak['id']}: '{n['tur']}' görseli üretecek 2D kart motoru yok"], {}
    from motor.sahne3d import yonlendirme as _y3
    if n.get("sahne3d") or _y3.plan_modu()["mod"] == "sahne3d":   # Faz-77b: eski oyuncu kütüphanesi olmadan 3D çekim
        return sahne3d_cekim_kur(c, taslak, en_boy, gecmis, tohum, ayrilmis, cesitlilik_hedefi)
    n, birlik = birlik_tamamla(n, taslak.get("metin"))   # Faz-65: geniş kadrajda toplu askerî ölçek → birlik
    odak_rol = next((r for r in n.get("roller", []) if r.get("odak")), (n.get("roller") or [{}])[0])
    if odak_rol.get("donem") and odak_rol["donem"] != donem:
        c["donem"] = odak_rol["donem"]   # çekimin dönemi (çevre varlıkları) odak tarafın dönemi
    oyuncular, eksik = oyuncu_sec(n, donem)
    if not oyuncular:
        return c, [f"{taslak['id']}: {e}" for e in eksik] or [f"{taslak['id']}: niyette rol yok"], {}
    karakterler, dizilis, odak_i = dizilis_kur(oyuncular, n.get("eylem"), tohum, n.get("dizilis"), taslak["sure_sn"])
    o = dict(n.get("ortam") or {})
    if o.get("mekan"):   # mekân paketi: tek kelimelik mekân → arazi/ışık/yerleşim (niyette açıkça verilen önceliklidir)
        mk = veri.kural("mekan")["mekanlar"].get(o["mekan"])
        if mk is None:
            eksik.append(f"{taslak['id']}: '{o['mekan']}' mekânı kütüphanede yok")
        else:
            for alan in ("arazi", "isik", "yerlesim", "kalabalik"):
                if alan in mk and alan not in o:
                    o[alan] = mk[alan]
    c["ortam"] = {"arazi": o.get("arazi", "ova_cimen"), "isik": o.get("isik", "aksam_ustu")}
    if o.get("yerlesim"):   # sinematik paket 2: prosedürel yerleşim; kuralı yoksa uydurulmaz, eksik raporlanır
        if o["yerlesim"] in veri.kural("yerlesim")["yerlesimler"]:
            c["ortam"]["yerlesim"] = o["yerlesim"]
        else:
            eksik.append(f"{taslak['id']}: '{o['yerlesim']}' yerleşim kuralı yok")
    if o.get("efekt"):   # olaya bağlı efekt (ok yağmuru, yangın): kuralı olmayan uydurulmaz, eksik raporlanır
        izinli = veri.kural("gorsel").get("vfx", {}).get("efektler", [])
        c["ortam"]["efekt"] = [e for e in o["efekt"] if e in izinli]
        eksik += [f"{taslak['id']}: '{e}' efekt kuralı yok" for e in o["efekt"] if e not in izinli]
    if o.get("kalabalik"):
        if o["kalabalik"] in veri.kural("kalabalik")["kalabaliklar"]:
            c["ortam"]["kalabalik"] = o["kalabalik"]
        else:
            eksik.append(f"{taslak['id']}: '{o['kalabalik']}' kalabalık kuralı yok")
    c["karakterler"] = karakterler
    from motor.uretim import koreografi   # çarpışma: düello çiftleri, çeşitli vuruş/savunma, dağıtılmış zamanlama
    odak_i, kor = koreografi.uygula(c, odak_i, n.get("eylem"), odak_rol.get("donem") or donem, karsi_donemler,
                               n.get("mesafe", "orta"), tohum)
    karakterler = c["karakterler"]
    insan_olcegi(c, donem)
    hareketli = karakterler[odak_i]["hiz_m_sn"] > 0
    mesafe = n.get("mesafe", "orta")
    odak_rol = veri.takimlar()[karakterler[odak_i]["takim"]].get("rol")
    tercih, yasak, gerekce = kamera_tercihleri(taslak.get("amac"), n.get("eylem"), odak_rol, hareketli,
                                               len(karakterler), n.get("kamera"))
    adaylar = cekim_turu_adaylari(mesafe, hareketli, gecmis, len(gecmis), n.get("kamera"), ayrilmis, tercih, yasak,
                                  cesitlilik_hedefi)
    from motor.uretim import uyum
    nesne = next((r["nesne"] for r in n.get("roller", []) if r.get("nesne")), None)
    tepe = uyum.nesne_tepesi(karakterler[odak_i]["takim"], nesne) if nesne else None
    if not adaylar:
        return c, eksik + [f"{taslak['id']}: '{mesafe}' mesafesi için çekim türü yok"], {}
    esik = veri.kural("kamera")["en_az_gorunur_oran"]
    en_iyi, reddedilen = None, []
    for tur in adaylar:   # tercih/çeşitlilik sırasıyla dene; kusursuz, ölçek sınıfı ve görünürlük tutan ilk tür seçilir
        kamera_ayarla(c, odak_i, mesafe, en_boy, tur, tepe)
        olc = kadraj.olc(c, en_boy)
        nesne_ok = tepe is None or kadraj.nokta_gorunurlugu(c, c["karakterler"][odak_i], tepe, en_boy) >= 0.8
        oran = sum(x["gorunur"] for x in olc.values()) / len(olc)
        en_buyuk = max((x["ekran_orani"] for x in olc.values() if x["gorunur"]), default=0.0)
        sinif_tutuyor = olc[odak_i]["gorunur"] and (0.3 <= en_buyuk <= 1.0 if mesafe == "orta" else en_buyuk < 0.3)
        kusur = kamera_denetim.denetle(c, odak_i, en_boy)
        if not sinif_tutuyor:
            kusur.append(f"ölçek sınıfı tutmadı (en büyük oran {en_buyuk:.2f})")
        if not nesne_ok:
            kusur.append("taşınan nesne kadrajda kalmıyor")
        if birlik and birlik.get("uygulandi"):   # Faz-65: birlik çoğaltıldıysa kadrajda birlik olarak görünmeli
            gorunen = sum(1 for x in olc.values() if x["gorunur"])
            en_az = int(veri.kural("kalabalik")["birlik"]["en_az"])
            if gorunen < en_az:
                kusur.append(f"birlik kadrajda değil ({gorunen}/{len(olc)} görünür; en az {en_az})")
        puan = (not kusur, sinif_tutuyor and nesne_ok, oran >= esik, -len(kusur), oran)
        if en_iyi is None or puan > en_iyi[0]:
            en_iyi = (puan, tur, json.loads(json.dumps(c["kamera"])), kusur)
        if not kusur:
            break
        reddedilen.append({"tur": tur, "neden": kusur})
    _, tur, c["kamera"], kalan_kusur = en_iyi
    # hiç görünmeyen yan karakterler budanır: render maliyeti var, anlatıya katkısı yok (odak asla budanmaz)
    olc = kadraj.olc(c, en_boy)
    budanan = [c["karakterler"][i]["takim"] for i, x in olc.items() if not x["gorunur"] and i != odak_i]
    if budanan:
        odak_ad = id(c["karakterler"][odak_i])
        c["karakterler"] = [k for i, k in enumerate(c["karakterler"]) if olc[i]["gorunur"] or i == odak_i]
        odak_i = next(i for i, k in enumerate(c["karakterler"]) if id(k) == odak_ad)
    cevre, ce = cevre_yerlestir(o.get("cevre", []), c, c.get("donem", donem))
    c["ortam"]["cevre"] = cevre
    x = veri.kural("kamera")["cekimler"][tur]
    kayit = {"tur": tur, "hareket": x["hareket"], "yukseklik": _yukseklik_sinifi(x["yukseklik_m"]),
             "aci_kovasi": _aci_kovasi(x["aci_derece"]), "dizilis": dizilis, "odak": karakterler[odak_i]["takim"],
             "arazi": c["ortam"]["arazi"]}
    c["meta"] = dict(kayit, aciklama=x["aciklama"], odak_indeks=odak_i, budanan_gorunmeyen=budanan,
                     lens_fov=[x.get("fov", veri.kural("kamera")["fov"]), x.get("fov_son", x.get("fov", veri.kural("kamera")["fov"]))],
                     secim_gerekcesi=gerekce, tercih_sirasi=tercih, reddedilen_adaylar=reddedilen)
    if kor:
        c["meta"]["koreografi"] = kor
    if birlik:
        c["meta"]["birlik"] = birlik
    c["kamera"]["hareket"] = x["hareket"]
    return c, [f"{taslak['id']}: {e}" for e in eksik + ce], kayit
