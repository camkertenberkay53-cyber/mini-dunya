"""Faz-76B — Çok Modlu 3D Sahne Yönetmeni: saf Python sahne planı (bpy'siz; test edilebilir, belirlenimci).

sahne_tarifi(set, aksiyon, sure_sn) şunları üretir:
  * aksiyon olayları (adım/toynak vuruşu kareleri, atış ve kırılma karesi),
  * kurgu ritmi: ilk çekim uzun, kırılmaya yaklaştıkça çekimler daralır (ilk_cekim_sn × daralma^k, ≥ en_kisa),
  * match-on-action: her ritim kesmesi en yakın aksiyon olayına kaydırılır; kırılma kesmesi tam kırılma karesindedir,
  * çekim dizisi: geniş (135 mm) → omuz üstü takip (85 mm) → çapraz takip → … → kırılmada geniş,
  * el kamerası salınımı (genlik/frekans; takipte daha güçlü),
  * ışık geometrisi: güneş/pencere ışığı aksiyonun gittiği yönden kameraya doğru (ters ışık ≥ 120°),
  * kalabalık yerleşimi (≥ 3 varyant, komşu aynı varyant yok, zaman kaydırma, boy ölçeği, sapma).
Her çekim kurallar.cekim_denetle() ile denetlenir; tarif hata taşıyorsa render'a girmez (qa3d.on_denetim).
Koordinat sözleşmesi: aksiyon +Y yönünde ilerler; ışık kaynağı +Y uzağında (kameraya karşı)."""
from __future__ import annotations

import math
import random

from motor.sahne3d import kurallar


def ayar() -> dict:
    return kurallar.ayar()


# ------------------------------------------------------------------ aksiyon olayları
def aksiyon_olaylari(aksiyon: str, sure_sn: float, fps: int = 24) -> dict:
    a = ayar()["kamera_yonetmeni"]["aksiyonlar"][aksiyon]
    toplam = max(2, int(round(sure_sn * fps)))
    adim = max(1, int(round(a["adim_sn"] * fps)))
    adimlar = list(range(1 + adim // 2, toplam + 1, adim))
    kirilma = max(2, min(toplam - 2, int(round(a["kirilma_oran"] * toplam))))
    ol = {"toplam_kare": toplam, "adimlar": adimlar, "kirilma": kirilma, "adim_kare": adim}
    if "atis_oran" in a:
        ol["atis"] = max(2, int(round(a["atis_oran"] * toplam)))
    return ol


# ------------------------------------------------------------------ animasyon seçimi
def animasyon_adi_sec(adlar, adaylar, kati=False):
    """İstenen eylem tipine uygun güvenli yedek seç; hareket isteğinde Idle'ı öne alma."""
    norm = lambda x: str(x).casefold().replace(" ", "").replace("_", "").replace("-", "")
    sirali = sorted(adlar)
    for aday in adaylar:
        hedef = norm(aday)
        for ad in sirali:
            kisa = norm(ad.split("|")[-1])
            if kisa == hedef or kisa.startswith(hedef):
                return ad
    if kati:
        return None
    istek = " ".join(norm(x) for x in adaylar)
    if any(x in istek for x in ("gallop", "run", "walk", "charge", "move", "march")):
        tercihler = ("gallop", "run", "walk", "march", "idle", "stand")
    elif any(x in istek for x in ("attack", "hit", "strike", "fight", "defend", "block")):
        tercihler = ("attack", "strike", "hit", "defend", "block", "idle", "stand")
    else:
        tercihler = ("idle", "stand", "walk", "run")
    for tercih in tercihler:
        for ad in sirali:
            if norm(ad.split("|")[-1]).startswith(tercih):
                return ad
    yasak = ("death", "die", "kick", "fall")
    return next((ad for ad in sirali if not any(x in norm(ad.split("|")[-1]) for x in yasak)), None)


# ------------------------------------------------------------------ kurgu ritmi
def kurgu_ritmi(sure_sn: float, kirilma_sn: float, ilk: float, en_kisa: float, daralma: float) -> list[float]:
    """Kesme zamanları (sn). Kırılmaya kadar çekim süreleri geometrik daralır (ilk, ilk·d, ilk·d², …, ≥ en_kisa);
    dizi kırılmaya tam oturacak biçimde ölçeklenir; son kesme tam kırılma anındadır (sonrası kırılma çekimi)."""
    en_iyi = None
    for k in range(1, 12):
        L = [max(en_kisa, ilk * daralma ** i) for i in range(k)]
        olcek = kirilma_sn / sum(L)
        if min(L) * olcek < en_kisa * 0.95 or L[0] * olcek > ilk * 1.6:
            continue
        if en_iyi is None or abs(olcek - 1) < abs(en_iyi[1] - 1) or (abs(olcek - 1) < 0.25 and k > len(en_iyi[0])):
            en_iyi = (L, olcek)
    if en_iyi is None:
        return [round(kirilma_sn, 4)] if 0 < kirilma_sn < sure_sn else []
    L, olcek = en_iyi
    kesmeler, t = [], 0.0
    for x in L:
        t += x * olcek
        kesmeler.append(round(t, 4))
    kesmeler[-1] = round(kirilma_sn, 4)
    if sure_sn - kirilma_sn < en_kisa * 0.95:
        kesmeler.pop()
    return kesmeler


def olaya_kaydir(kesme_kare: int, olaylar: list[int], tolerans: int) -> int:
    """Match-on-action: kesmeyi en yakın aksiyon olayına (adım/darbe) kaydır; tolerans dışındaysa yerinde bırak."""
    if not olaylar:
        return kesme_kare
    en = min(olaylar, key=lambda o: (abs(o - kesme_kare), o))
    return en if abs(en - kesme_kare) <= tolerans else kesme_kare


def carpisma_geri_adim(kare: int, darbe_kare: int, mesafe_m: float = 0.65,
                           sure_kare: int = 12) -> float:
    """Darbe sonrası kısa geri tepme: 0 → tepe → 0; konum ofseti metre cinsindendir."""
    if mesafe_m <= 0 or sure_kare < 2 or kare <= darbe_kare or kare >= darbe_kare + sure_kare:
        return 0.0
    t = (kare - darbe_kare) / sure_kare
    # Tepe tepki sürenin üçte birinde; yumuşak giriş/çıkış, toplam konumda sıçrama yok.
    tepe = 1.0 / 3.0
    if t <= tepe:
        u = t / tepe
        return mesafe_m * (u * u * (3.0 - 2.0 * u))
    u = (t - tepe) / (1.0 - tepe)
    return mesafe_m * (1.0 - u * u * (3.0 - 2.0 * u))

def suvari_hucum_mesafesi(t: float, t_kirilma: float, hiz_giris: float, hiz_cikis: float = 2.0,
                            fren_suresi: float = 0.3) -> float:
    """Kırılma anından sonra süvariyi ani hız sıçraması olmadan yavaşlat; sonuç metre cinsinden."""
    if t <= t_kirilma:
        return hiz_giris * max(0.0, t)
    if hiz_giris < 0 or hiz_cikis < 0 or fren_suresi <= 0:
        return 0.0
    dt = t - t_kirilma
    fren = min(dt, fren_suresi)
    fren_mesafesi = hiz_giris * fren + 0.5 * (hiz_cikis - hiz_giris) * fren * fren / fren_suresi
    return hiz_giris * t_kirilma + fren_mesafesi + hiz_cikis * max(0.0, dt - fren_suresi)



def cekim_dizisi(n: int) -> list[str]:
    """n çekim: geniş → omuz üstü → çapraz takip → omuz üstü … ; kırılmadan sonraki son çekim geniş kırılma."""
    if n <= 1:
        return ["genis"][:n]
    orta = []
    for i in range(n - 2):
        orta.append("omuz_ustu" if i % 2 == 0 else "capraz_takip")
    return ["genis", *orta, "kirilma_genis"]


# ------------------------------------------------------------------ geometri yardımcıları
def dikey_kadraj_m(lens_mm: float, mesafe_m: float, sensor_mm: float = 36.0) -> float:
    """9:16 dikey kadrajda (sensor_fit AUTO → büyük kenar = dikey) mesafedeki kadraj yüksekliği."""
    return mesafe_m * sensor_mm / lens_mm


def kamera_bakis(aci_derece: float, yan: int = 1) -> tuple[float, float]:
    """Kameranın bakış yönü (birim, XY): +Y'den aci_derece kadar sapmış."""
    r = math.radians(aci_derece) * yan
    return (math.sin(r), math.cos(r))


def isik_kamera_acisi(isik_yon: tuple[float, float, float], bakis: tuple[float, float]) -> float:
    """Işığın gidiş yönü ile kamera bakış yönü arasındaki açı (derece; 180 = tam karşıdan, kameraya doğru)."""
    lx, ly, lz = isik_yon
    n = math.sqrt(lx * lx + ly * ly + lz * lz) or 1.0
    bx, by = bakis
    c = (lx * bx + ly * by) / n
    return round(math.degrees(math.acos(max(-1.0, min(1.0, c)))), 1)


def gunes_yonu(yukseklik_derece: float, sapma_derece: float = 8.0) -> tuple[float, float, float]:
    """Güneş +Y uzağında, alçak: ışığın gidiş yönü -Y (kameraya doğru) ve aşağı."""
    e, s = math.radians(yukseklik_derece), math.radians(sapma_derece)
    return (round(-math.sin(s) * math.cos(e), 5), round(-math.cos(s) * math.cos(e), 5), round(-math.sin(e), 5))


# ------------------------------------------------------------------ kalabalık
def kalabalik_plani(satir: int, sutun: int, varyantlar: list[str], tohum: int = 76,
                    merkez: tuple[float, float] = (0.0, 0.0), yon: int = 1) -> list[dict]:
    """Izgara + sapma. Varyant = (c + 2r) mod n (n ≥ 3 ⇒ yatay/dikey komşu asla aynı), sıra tohumla karışır.
    yon=+1: yüz +Y'ye, yon=-1: yüz -Y'ye. Dönüş: {x, y, varyant, zaman_kaydirma, olcek, donus_derece, satir, sutun}."""
    k = ayar()["kalabalik"]
    if len(set(varyantlar)) < k["en_az_varyant"]:
        raise ValueError(f"kalabalık için en az {k['en_az_varyant']} farklı model/poz varyantı gerekli "
                         f"(verilen {len(set(varyantlar))})")
    rnd = random.Random(tohum)
    sira = list(dict.fromkeys(varyantlar))
    rnd.shuffle(sira)
    n = len(sira)
    a0, a1 = k["aralik_m"]
    s0, s1 = k["satir_aralik_m"]
    sx = (a0 + a1) / 2
    sy = (s0 + s1) / 2
    z0, z1 = k["zaman_kaydirma_kare"]
    y0, y1 = k["yukseklik_olcek"]
    sapma = k["sapma_m"]
    kaymalar = list(range(z0, z1 + 1))
    out = []
    for r in range(satir):
        for c in range(sutun):
            x = merkez[0] + (c - (sutun - 1) / 2) * sx + rnd.uniform(-sapma, sapma)
            y = merkez[1] - yon * r * sy + rnd.uniform(-sapma, sapma)
            out.append({"x": round(x, 3), "y": round(y, 3), "varyant": sira[(c + 2 * r) % n],
                        "zaman_kaydirma": rnd.choice(kaymalar), "olcek": round(rnd.uniform(y0, y1), 3),
                        "donus_derece": round((0.0 if yon > 0 else 180.0) + rnd.uniform(-7, 7), 2),
                        "satir": r, "sutun": c})
    return out


def kalabalik_denetle(yer: list[dict]) -> list[str]:
    """Kalabalık yerleşim kuralları: ≥ 3 varyant, komşu (aynı satır/sütun bitişik) aynı varyant yok, zaman kaydırma."""
    k = ayar()["kalabalik"]
    h = []
    if len({p["varyant"] for p in yer}) < k["en_az_varyant"]:
        h.append(f"kalabalıkta {len({p['varyant'] for p in yer})} varyant; en az {k['en_az_varyant']}")
    ix = {(p["satir"], p["sutun"]): p["varyant"] for p in yer}
    for (r, c), v in ix.items():
        for dr, dc in ((0, 1), (1, 0)):
            if ix.get((r + dr, c + dc)) == v:
                h.append(f"komşu aynı varyant: ({r},{c})–({r + dr},{c + dc}) {v}")
    if len(yer) > 1 and len({p["zaman_kaydirma"] for p in yer}) < 2:
        h.append("kalabalıkta animasyon zaman kaydırması yok (hepsi aynı anda aynı poz)")
    return h


# ------------------------------------------------------------------ sahne tarifi
def _set_isiklari(set_adi: str, s: dict, v: dict) -> dict:
    """Anahtar ışık geometrisi + profil (v: cesitlilik.sahne_varyasyonu). Güneş/ay aksiyonun gittiği yönde (+Y),
    kameraya karşı; yükseklik ve küçük sapma profilin tohumla örneklenmiş değerinden."""
    an = v["anahtar"]
    if set_adi == "saray_salonu":
        # yüksek pencerelerden giren güneş/ay: +Y duvarındaki pencereler, ışık -Y ve aşağı (35°)
        oran = min(1.3, max(0.3, an["enerji"] / 7.0))
        return {"anahtar": {"tur": "pencere_" + an["tur"], "yon": gunes_yonu(35.0, 6.0), "enerji": round(10.0 * oran, 2),
                            "renk": an["renk"]},
                "dolgu": {"tur": "alan", "enerji": round(0.9 * max(0.5, oran), 2)},
                "mesale": {"adet": 4, "enerji": 1.2 if an["tur"] != "ay" else 2.2}}
    return {"anahtar": {"tur": an["tur"], "yon": gunes_yonu(an["yukseklik_derece"], an["sapma_derece"]),
                        "enerji": an["enerji"], "renk": an["renk"]},
            "dolgu": {"tur": "gok", "enerji": round(an["enerji"] * 0.14, 3)}}


def sahne_tarifi(set_adi: str, aksiyon: str | None = None, sure_sn: float = 6.0, fps: int = 24,
                 tohum: int = 76, profil: str | None = None, ipucu: str = "", gecmis: list | tuple = ()) -> dict:
    """profil verilmezse cesitlilik.profil_sec(tohum, ipucu, gecmis) seçer (Faz-76C)."""
    from motor.sahne3d import cesitlilik
    profil = profil or cesitlilik.profil_sec(tohum, ipucu, gecmis)
    cv = cesitlilik.sahne_varyasyonu(profil, tohum)
    k = ayar()
    if set_adi not in k["setler"]:
        raise ValueError(f"set '{set_adi}' tanımsız")
    s = k["setler"][set_adi]
    ky = k["kamera_yonetmeni"]
    aksiyon = aksiyon or ky["varsayilan_aksiyon"][set_adi]
    ak = ky["aksiyonlar"][aksiyon]
    ol = aksiyon_olaylari(aksiyon, sure_sn, fps)
    rt = ky["ritim"]
    kes_sn = kurgu_ritmi(sure_sn, (ol["kirilma"] - 1) / fps, rt["ilk_cekim_sn"], rt["en_kisa_cekim_sn"], rt["daralma"])
    kes_kare = [1 + int(round(t * fps)) for t in kes_sn]
    if kes_kare and kes_kare[-1] != ol["kirilma"] and abs(kes_kare[-1] - ol["kirilma"]) <= 1:
        kes_kare[-1] = ol["kirilma"]
    if ky["match_on_action"]:   # kırılma dışındaki kesmeler aksiyon olayına; daralan ritmi bozmuyorsa
        for i, f in enumerate(kes_kare):
            if f == ol["kirilma"]:
                continue
            g = olaya_kaydir(f, sorted(set(ol["adimlar"] + ([ol["atis"]] if "atis" in ol else []))),
                             max(ky["esleme_toleransi_kare"], (ol["adim_kare"] + 1) // 2))
            deneme = [1, *kes_kare[:i], g, *kes_kare[i + 1:]]
            uz = [b - a for a, b in zip(deneme, deneme[1:])]
            taban = rt["en_kisa_cekim_sn"] * fps
            if all(y <= x * 0.9 or y <= taban * 1.1 for x, y in zip(uz, uz[1:])) \
                    and min(uz) >= int(taban * 0.95):
                kes_kare[i] = g
    kes_kare = sorted(set(kes_kare))
    sinirlar = [1, *kes_kare, ol["toplam_kare"] + 1]
    turler = cekim_dizisi(len(sinirlar) - 1)
    isiklar = _set_isiklari(set_adi, s, cv)
    el = ky["el_kamerasi"]
    aw = k["anti_warband"]
    render = {"view_transform": k["motor"]["view_transform"], "look": k["motor"]["look"],
              "pozlama_ev": (-0.3 + (0.5 if cv["anahtar"]["tur"] == "ay" else 0.0)) if set_adi == "saray_salonu"
              else cv["pozlama_ev"],
              "motion_blur": True, "deklansor": 0.5}
    ic = set_adi == "saray_salonu"
    atmosfer = {"hacim": s["atmosfer"]["hacim"],
                "hacim_yogunluk": s["atmosfer"]["yogunluk"] if ic else cv["sis"]["yogunluk"],
                "anizotropi": 0.7 if ic else cv["sis"]["anizotropi"], "renk": cv["sis"]["renk"]}
    cekimler = []
    for i, tur in enumerate(turler):
        ct = {**ky["cekim_turleri"][tur], **((s.get("kamera_ayar") or {}).get(tur) or {})}
        yan = 1 if i % 2 == 0 else -1
        bakis = kamera_bakis(ct["aci_derece"], yan)
        aci_anahtar = isik_kamera_acisi(isiklar["anahtar"]["yon"], bakis)
        kadraj = round(ak["ozne_boy_m"] / dikey_kadraj_m(ct["lens_mm"], ct["mesafe_m"], aw["lens"]["sensor_mm"]), 3)
        c = {"no": i + 1, "tur": tur, "bas_kare": sinirlar[i], "son_kare": sinirlar[i + 1] - 1,
             "lens_mm": ct["lens_mm"], "f_stop": ct["f_stop"], "mesafe_m": ct["mesafe_m"],
             "yukseklik_m": ct["yukseklik_m"], "aci_derece": ct["aci_derece"] * yan, "takip": ct["takip"],
             "bakis": [round(bakis[0], 4), round(bakis[1], 4)],
             "el_kamerasi": {"genlik_derece": round(el["genlik_derece"] * ct["el_kat"], 3),
                             "frekans_hz": el["frekans_hz"]},
             "match_on_action": bool(i > 0 and ky["match_on_action"]),
             "kesme_olayi": ("kirilma" if sinirlar[i] == ol["kirilma"] else
                             "adim" if sinirlar[i] in ol["adimlar"] else None) if i > 0 else None}
        c["denetim_tarifi"] = {
            "set": set_adi, "plan_turu": "genis" if "genis" in tur else "boy",
            "kamera": {"lens_mm": c["lens_mm"], "f_stop": c["f_stop"], "dof": True, "odak": "ozne",
                       "mesafe_m": c["mesafe_m"]},
            "render": render, "atmosfer": atmosfer,
            "isiklar": [{"rol": "anahtar", "enerji": isiklar["anahtar"]["enerji"], "kamera_aci_derece": aci_anahtar},
                        {"rol": "dolgu", "enerji": isiklar["dolgu"]["enerji"], "kamera_aci_derece": 0}],
            "fizik": list(s["fizik"]),
            "ozne": {"tur": ak["ozne"], "kadraj_orani": kadraj},
            "kalabalik": {"model_varyanti": k["kalabalik"]["en_az_varyant"], "zaman_kaydirma": True}}
        c["hatalar"] = kurallar.cekim_denetle(c["denetim_tarifi"])
        cekimler.append(c)
    return {"surum": 1, "set": set_adi, "aksiyon": aksiyon, "sure_sn": sure_sn, "fps": fps, "tohum": tohum,
            "cesitlilik": cv,
            "kamera_sinir": s.get("kamera_sinir"), "nisan_yukseklik_orani": ky.get("nisan_yukseklik_orani", 0.72), "olaylar": ol, "ozne": {"tur": ak["ozne"], "hiz_m_sn": ak["hiz_m_sn"], "boy_m": ak["ozne_boy_m"]},
            "cekimler": cekimler, "isiklar": isiklar, "atmosfer": atmosfer, "render": render,
            "fizik": {"set": list(s["fizik"]), **k["fizik"]},
            "hatalar": [f"çekim {c['no']}: {h}" for c in cekimler for h in c["hatalar"]] + cesitlilik.denetle(cv)}


def anahtar_kareler(tarif: dict, n: int) -> list[int]:
    """Animatik için n anahtar kare: her çekimden en az biri (çekim ortası) + kırılma karesi, kalan eşit aralık."""
    top = tarif["olaylar"]["toplam_kare"]
    zorunlu = [(c["bas_kare"] + c["son_kare"]) // 2 for c in tarif["cekimler"]]
    zorunlu.append(tarif["olaylar"]["kirilma"])
    sec = sorted(set(zorunlu))
    if len(sec) > n:   # çekim sayısı n'den fazlaysa: kırılma + ilk çekimler
        sec = sorted(set(zorunlu[: n - 1] + [tarif["olaylar"]["kirilma"]]))[:n]
    while len(sec) < n:   # en uzak nokta örneklemesi: kalan kareler boşluklara eşit dağılır
        f = max(range(1, top + 1), key=lambda x: (min(abs(x - y) for y in sec) if sec else top, -x))
        if sec and min(abs(f - y) for y in sec) < 2:
            break
        sec.append(f)
        sec.sort()
    return sec[:n]
