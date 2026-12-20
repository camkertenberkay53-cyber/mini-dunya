"""M5 — Sahne bölücü: senaryo cümlelerini ÖLÇÜLEN seslendirme sürelerine göre zaman çizelgesine ve çekimlere böler.

Her cümle en az bir çekimle gösterilir; uzun cümle (kurallar/shorts.yaml cekim.en_cok_sure_sn) yalnızca ikinci çekim
gerçekten farklı bir görüntü olacaksa (Faz-64) iki çekime bölünür.
Çekim süresi = cümlenin seslendirme süresi + ardından gelen duraklama.
Faz-62c: senaryo biçimi 'uzun' ise kurallar/uzun.yaml (bölüm arası duraklama, uzun cümle → eşit parçalar) kullanılır;
Shorts yolu değişmez."""
from __future__ import annotations

from pathlib import Path

from motor.uretim import veri


# Faz-69: dinamik tempo (yalnız senaryo 'tempo': 'dinamik' ise; pilotlar ve eski senaryolar bayt bayt aynı kalır).
# Ağır sahneler (kırılma/gerilim, alıntı kartı, savaş zirvesi) 5–8 sn'ye kadar nefes alır; kurulum ve geçiş sahneleri
# seri akar (duraklama kısalır). Ek süre bütçeli: Shorts toplamı 59 sn'yi, uzun belgeselde toplamın %3'ünü aşmaz.
TEMPO = {"agir_hedef_sn": 5.0, "agir_en_cok_sn": 8.0, "hafif_duraklama_sn": 0.2,
         "shorts_tavan_sn": 59.0, "uzun_ek_pay": 0.03}
AGIR_AMACLAR = ("gerilim", "donum")
HAFIF_AMACLAR = ("baglam",)


def dinamik(senaryo: dict) -> bool:
    return senaryo.get("tempo") == "dinamik"


def agirlik(senaryo: dict, i: int) -> str:
    """'agir' | 'hafif' | 'normal' — anlatı ağırlığı (belirlenimci)."""
    cs = senaryo["cumleler"]
    c = cs[i]
    if c.get("alinti") or c.get("amac") in AGIR_AMACLAR:
        return "agir"
    if senaryo.get("format") == "uzun":
        roller = {b["id"]: b.get("roller") or [] for b in senaryo.get("bolumler") or []}
        son_bolum_cumlesi = i + 1 < len(cs) and cs[i + 1].get("bolum") != c.get("bolum")
        if son_bolum_cumlesi and set(roller.get(c.get("bolum"), [])) & {"savas", "sonuc"}:
            return "agir"   # bölümün kırılma anı
        if set(roller.get(c.get("bolum"), [])) <= {"baglam", "taraflar"} and roller.get(c.get("bolum")):
            return "hafif"
        return "normal"
    return "hafif" if c.get("amac") in HAFIF_AMACLAR else "normal"


def _tempo_uygula(senaryo: dict, sureler: dict, aralar: list[float]) -> list[float]:
    cs = senaryo["cumleler"]
    yeni = list(aralar)
    ek = [0.0] * len(cs)
    for i, c in enumerate(cs):
        if i == len(cs) - 1:
            continue
        a = agirlik(senaryo, i)
        s = sureler[c["id"]]["sure_sn"]
        if a == "agir" and s + aralar[i] < TEMPO["agir_hedef_sn"]:
            ek[i] = min(TEMPO["agir_hedef_sn"], TEMPO["agir_en_cok_sn"]) - s - aralar[i]
        elif a == "hafif" and c.get("amac") != "kanca" and i > 0:
            yeni[i] = min(aralar[i], TEMPO["hafif_duraklama_sn"])
    temel = sum(sureler[c["id"]]["sure_sn"] for c in cs) + sum(yeni)
    butce = (max(0.0, TEMPO["shorts_tavan_sn"] - temel) if senaryo.get("format") != "uzun"
             else temel * TEMPO["uzun_ek_pay"])
    toplam_ek = sum(ek)
    oran = min(1.0, butce / toplam_ek) if toplam_ek > 0 else 0.0
    return [round(y + e * oran, 3) for y, e in zip(yeni, ek)]


def _yonetmen_aralari(senaryo: dict, aralar: list[float], uzun: bool) -> list[float]:
    """Faz-70: ses yönetmeni duraklamaları (önce/sonra ms) gerçek sessizlik olarak; yönetmen yoksa aynen."""
    from motor.uretim import ses_yonetmeni
    return ses_yonetmeni.duraklama_aralari(senaryo, aralar, uzun) if ses_yonetmeni.yonetmen_var(senaryo) else aralar


_UC_ONB: dict = {}


def sessiz_uclar(wav: str | None, esik_db: float = -40.0) -> tuple[float, float]:
    """Seslendirme dosyasının başındaki ve sonundaki sessizlik (sn): tepeye göre esik_db altı. Dosya yoksa (0, 0)."""
    if not wav or not Path(wav).is_file():
        return 0.0, 0.0
    st = Path(wav).stat()
    a = (str(wav), st.st_size, int(st.st_mtime))
    if a not in _UC_ONB:
        import numpy as np
        import soundfile as sf
        try:
            x, sr = sf.read(str(wav), dtype="float32", always_2d=True)
        except Exception:   # noqa: BLE001
            return 0.0, 0.0
        x = np.abs(x).max(axis=1)
        tepe = float(x.max()) if len(x) else 0.0
        if tepe <= 0:
            _UC_ONB[a] = (0.0, 0.0)
        else:
            e = np.flatnonzero(x > tepe * 10 ** (esik_db / 20))
            _UC_ONB[a] = (round(e[0] / sr, 3), round((len(x) - 1 - e[-1]) / sr, 3))
    return _UC_ONB[a]


def olu_bosluk_sikistir(senaryo: dict, sureler: dict, aralar: list[float], uzun: bool) -> list[float]:
    """Faz-75b: cümleler arası GERÇEK ölü sessizlik (önceki kaydın sonundaki sessizlik + ara + sonraki kaydın başındaki
    sessizlik) olu_bosluk.en_cok_sn'yi (0,45) aşıyorsa ara kısaltılır. Ağır (kırılma/gerilim/alıntı) cümleden sonra
    yalnız kısa kasıtlı nefes (dramatik_en_cok_sn, 0,9) kalır. Kapanış duraklaması ve uzun belgeselde bölüm geçişi
    (görüntüde kasıtlı karartma) dokunulmaz. Kural yoksa aralar aynen döner."""
    k = veri.kural("uzun" if uzun else "shorts").get("olu_bosluk") or {}
    if not k.get("en_cok_sn"):
        return aralar
    cs = senaryo["cumleler"]
    out = list(aralar)
    for i in range(len(cs) - 1):
        if uzun and cs[i + 1].get("bolum") != cs[i].get("bolum"):
            continue
        kuyruk = sessiz_uclar((sureler.get(cs[i]["id"]) or {}).get("wav"))[1]
        bas = sessiz_uclar((sureler.get(cs[i + 1]["id"]) or {}).get("wav"))[0]
        tavan = float(k["en_cok_sn"])
        if agirlik(senaryo, i) == "agir":   # kırılma/gerilim/alıntı sonrası kısa kasıtlı nefes (çok saniyelik boşluk değil)
            tavan = max(tavan, float(k.get("dramatik_en_cok_sn", tavan)))
        fazla = kuyruk + out[i] + bas - tavan
        if fazla > 1e-6:
            out[i] = round(max(float(k.get("en_az_ara_sn", 0.05)), out[i] - fazla), 3)
    return out


def zaman_cizelgesi(senaryo: dict, sureler: dict) -> list[dict]:
    if senaryo.get("format") == "uzun":
        return _uzun_cizelge(senaryo, sureler)
    d = veri.kural("shorts")["duraklama_sn"]
    cs = senaryo["cumleler"]
    t = d["baslangic"]
    satirlar = []
    aralar = []
    for i, c in enumerate(cs):
        if c.get("amac") == "kanca":
            aralar.append(d["kanca_sonrasi"])
        elif i == len(cs) - 1:
            aralar.append(d["kapanis"])
        elif cs[i + 1].get("amac") == "final":
            aralar.append(d["final_oncesi"])
        else:
            aralar.append(d["cumle_arasi"])
    aralar = _yonetmen_aralari(senaryo, aralar, uzun=False)
    if dinamik(senaryo):
        aralar = _tempo_uygula(senaryo, sureler, aralar)
    aralar = olu_bosluk_sikistir(senaryo, sureler, aralar, uzun=False)   # Faz-75b
    for i, c in enumerate(cs):
        s = sureler[c["id"]]["sure_sn"]
        ara = aralar[i]
        bas = 0.0 if i == 0 else t
        ses_bas = t
        t += s + ara
        satirlar.append({"cumle": c["id"], "ses_bas_sn": round(ses_bas, 3), "ses_sure_sn": s,
                         "goruntu_bas_sn": round(bas, 3), "goruntu_son_sn": round(t, 3)})
    return satirlar


# Faz-64: 2.5D ikinci çekimde ilk çekimden FARKLI gerçek kamera hareketi (kaos/sinema/kamera.HAREKETLER adları)
G25_HAREKET_SIRASI = ("zoom_in", "pan_sag", "pull_back", "pan_sol", "push_in", "zoom_out", "capraz", "pan_yukari")


def _kokler(metin: str) -> set[str]:
    """İçerik kelimesi kökleri (≥5 harf → ilk 5 harf): Türkçe eklerden bağımsız kaba eşleşme ('Hasan'ın' ~ 'Hasan')."""
    import re
    return {w[:5] for w in re.findall(r"\w+", (metin or "").replace("I", "ı").replace("İ", "i").lower()) if len(w) >= 5}


def ilgili_gorsel(havuz: list[dict], cumle: dict, kullanilan: set[str]) -> dict | None:
    """Faz-64: cümlenin ikinci çekimi için havuzdan kullanılmamış ve İLGİLİ ilk görsel (havuz sırası; belirlenimci).
    İlgi: ilk görselle aynı 'sahne' etiketi ya da cümle metniyle ortak içerik kelimesi kökü. Yoksa None (bölünmez)."""
    ilk = (cumle["niyet"].get("gorsel25d") or {}).get("gorsel_id")
    ilk_sahne = next((g.get("sahne") for g in havuz if g.get("gorsel_id") == ilk), None)
    kok = _kokler(cumle.get("metin", ""))
    for g in havuz:
        if g.get("gorsel_id") in kullanilan or not g.get("aciklama"):
            continue
        if (ilk_sahne and g.get("sahne") == ilk_sahne) or kok & _kokler(g["aciklama"]):
            return g
    return None


def cekimlere_bol(senaryo: dict, cizelge: list[dict], havuz: list[dict] | None = None) -> list[dict]:
    """Faz-64: uzun cümle yalnızca ikinci çekim GERÇEKTEN farklı bir görüntü olacaksa bölünür:
    3D → iki çekim (planlayıcı kamera türünü geçmişe göre değiştirir); harita → bölünmez (aynı evre iki kez aynı
    kareleri üretir); 2.5D → havuzda kullanılmamış ilgili bir görsel varsa ikinci çekim o görselle ve farklı kamera
    hareketiyle, yoksa tek çekim. Kısa cümleler ve 3D için davranış Faz 5.x ile aynı."""
    if senaryo.get("format") == "uzun":
        return _uzun_bol(senaryo, cizelge)
    k = veri.kural("shorts")["cekim"]
    niyet = {c["id"]: c for c in senaryo["cumleler"]}
    kullanilan = {(c["niyet"].get("gorsel25d") or {}).get("gorsel_id") for c in senaryo["cumleler"]
                  if c["niyet"].get("tur") == "gorsel25d"}
    cekimler = []
    for z in cizelge:
        sure = z["goruntu_son_sn"] - z["goruntu_bas_sn"]
        c = niyet[z["cumle"]]
        uzun = sure > k["en_cok_sure_sn"] and sure / 2 >= k["en_az_sure_sn"]
        if uzun and dinamik(senaryo) and agirlik(senaryo, senaryo["cumleler"].index(c)) == "agir":
            uzun = False   # Faz-69: ağır sahne sindirilmek için tek, uzun çekim kalır
        tur = c["niyet"].get("tur")
        if uzun and tur == "gorsel25d" and c["id"] == senaryo.get("final") and veri.kural("shorts").get("final_tek_gorsel", True):
            uzun = False   # Faz-74: sonuç cümlesi tek final görseli üzerinde kesintisiz Ken Burns (ekstra görsele atlama yok)
        niyetler = [c["niyet"]]
        if uzun and tur == "3d":
            niyetler = [c["niyet"], c["niyet"]]
        elif uzun and tur == "gorsel25d" and havuz:
            alt = ilgili_gorsel(havuz, c, kullanilan)
            if alt:
                kullanilan.add(alt["gorsel_id"])
                ilk_h = (c["niyet"].get("gorsel25d") or {}).get("hareket", "zoom_in")
                ilk_h = ilk_h if isinstance(ilk_h, str) else None
                h2 = next(h for h in G25_HAREKET_SIRASI if h != ilk_h)
                niyetler = [c["niyet"], {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": alt["gorsel_id"], "hareket": h2},
                                         "aciklama": alt["aciklama"]}]
        parca = len(niyetler)
        for j, n in enumerate(niyetler):
            cekimler.append({"id": f"{z['cumle']}{'' if parca == 1 else 'abc'[j]}", "cumle": z["cumle"],
                             "parca": j, "parca_sayisi": parca, "sure_sn": round(sure / parca, 3),
                             "bas_sn": round(z["goruntu_bas_sn"] + j * sure / parca, 3), "niyet": n, "amac": c.get("amac")})
    return final_hareketi(harita_ritmi(cekimler))


def harita_ritmi(cekimler: list[dict]) -> list[dict]:
    """Faz-73 (Shorts): taktik harita yalnız ilk harita çekiminde ('Düğüm') ve en çok harita.en_cok_sure_sn kadar.
    Fazla süre ve sonraki harita çekimleri bir sonraki 2.5D/AI çekime aktarılır (o çekim öne doğru uzar, aktarılan
    cümle 'ek_cumleler'e yazılır: her cümle yine bir çekimde görünür). Sonrasında 2.5D yoksa bir önceki 2.5D çekim
    uzar. Planda hiç 2.5D çekim yoksa (blender3d) liste aynen döner. Toplam süre korunur."""
    k = veri.kural("shorts").get("harita") or {}
    limit = k.get("en_cok_sure_sn")
    if not limit or not any(c["niyet"].get("tur") == "gorsel25d" for c in cekimler):
        return cekimler
    out, bekleyen, ilk_goruldu = [], [], False
    for c in cekimler:
        c = dict(c)
        if c["niyet"].get("tur") == "harita":
            if ilk_goruldu and k.get("tek_harita", True):
                bekleyen.append((c["cumle"], c["sure_sn"]))   # ikinci harita: tamamen sonraki sinematik sahneye
                continue
            ilk_goruldu = True
            if c["sure_sn"] > limit:
                bekleyen.append((c["cumle"], round(c["sure_sn"] - limit, 3)))
                c["sure_sn"] = float(limit)
                c["harita_kirpildi"] = True
        elif c["niyet"].get("tur") == "gorsel25d" and bekleyen:
            ek = round(sum(s for _, s in bekleyen), 3)
            c["sure_sn"] = round(c["sure_sn"] + ek, 3)
            c["ek_cumleler"] = list(dict.fromkeys(c.get("ek_cumleler", []) + [x for x, _ in bekleyen if x != c["cumle"]]))
            c["aktarilan_sn"] = round(c.get("aktarilan_sn", 0.0) + ek, 3)
            bekleyen = []
        out.append(c)
    if bekleyen:   # sonrasında 2.5D yok: en yakın önceki 2.5D çekim uzar
        i = max(i for i, c in enumerate(out) if c["niyet"].get("tur") == "gorsel25d")
        ek = round(sum(s for _, s in bekleyen), 3)
        out[i] = dict(out[i], sure_sn=round(out[i]["sure_sn"] + ek, 3), aktarilan_sn=round(out[i].get("aktarilan_sn", 0.0) + ek, 3),
                      ek_cumleler=list(dict.fromkeys(out[i].get("ek_cumleler", []) + [x for x, _ in bekleyen if x != out[i]["cumle"]])))
    t = cekimler[0]["bas_sn"] if cekimler else 0.0
    for c in out:   # başlangıç zamanları ardışık (toplam süre değişmez)
        c["bas_sn"] = round(t, 3)
        t += c["sure_sn"]
    return out


def final_hareketi(cekimler: list[dict]) -> list[dict]:
    """Faz-73 (Shorts): son çekim 2.5D ise kamera eğrisi doğrusal ('lin') — ease-out yavaşlaması kapanış duraklamasında
    görüntüyü dondurmaz (kalite kapısı 'donuk görüntü'); hareket son kareye kadar kesintisiz sürer."""
    if not cekimler or not veri.kural("shorts").get("final_hareket_dogrusal", True):
        return cekimler
    son = cekimler[-1]
    if son["niyet"].get("tur") != "gorsel25d" or not isinstance(son["niyet"].get("gorsel25d"), dict):
        return cekimler
    g = dict(son["niyet"]["gorsel25d"], ease="lin")
    if g.get("hareket") == "sabit":   # neredeyse durağan hazır hareket finalde donuk görünür → yavaş yaklaşma
        g["hareket"] = "zoom_in"
    n = dict(son["niyet"], gorsel25d=g)
    return cekimler[:-1] + [dict(son, niyet=n)]


def toplam_sure(cizelge: list[dict]) -> float:
    return round(cizelge[-1]["goruntu_son_sn"], 2) if cizelge else 0.0


def _uzun_cizelge(senaryo: dict, sureler: dict) -> list[dict]:
    d = veri.kural("uzun")["duraklama_sn"]
    cs = senaryo["cumleler"]
    t = d["baslangic"]
    satirlar = []
    aralar = []
    for i, c in enumerate(cs):
        if i == len(cs) - 1:
            aralar.append(d["kapanis"])
        elif i == 0:
            aralar.append(d["kanca_sonrasi"])
        elif cs[i + 1].get("bolum") != c.get("bolum"):
            aralar.append(d["bolum_arasi"])
        else:
            aralar.append(d["cumle_arasi"])
    aralar = _yonetmen_aralari(senaryo, aralar, uzun=True)
    if dinamik(senaryo):
        aralar = _tempo_uygula(senaryo, sureler, aralar)
    aralar = olu_bosluk_sikistir(senaryo, sureler, aralar, uzun=True)   # Faz-75b
    for i, c in enumerate(cs):
        s = sureler[c["id"]]["sure_sn"]
        ara = aralar[i]
        bas = 0.0 if i == 0 else t
        ses_bas = t
        t += s + ara
        satirlar.append({"cumle": c["id"], "ses_bas_sn": round(ses_bas, 3), "ses_sure_sn": s,
                         "goruntu_bas_sn": round(bas, 3), "goruntu_son_sn": round(t, 3)})
    return satirlar


def _uzun_bol(senaryo: dict, cizelge: list[dict]) -> list[dict]:
    import math
    k = veri.kural("uzun")["cekim"]
    niyet = {c["id"]: c for c in senaryo["cumleler"]}
    cekimler = []
    for z in cizelge:
        sure = z["goruntu_son_sn"] - z["goruntu_bas_sn"]
        c = niyet[z["cumle"]]
        # yalnızca 3D cümle bölünür (kamera çeşitliliği); harita / 2.5D tek, kesintisiz kamera hareketi olarak kalır
        parca = 1 if c["niyet"]["tur"] != "3d" else \
            max(1, min(math.ceil(sure / k["en_cok_sure_sn"]), int(sure // k["en_az_sure_sn"]) or 1, 26))
        for j in range(parca):
            cekimler.append({"id": f"{z['cumle']}{'' if parca == 1 else 'abcdefghijklmnopqrstuvwxyz'[j]}", "cumle": z["cumle"],
                             "parca": j, "parca_sayisi": parca, "sure_sn": round(sure / parca, 3),
                             "bas_sn": round(z["goruntu_bas_sn"] + j * sure / parca, 3), "niyet": c["niyet"], "amac": c.get("amac")})
    return cekimler
