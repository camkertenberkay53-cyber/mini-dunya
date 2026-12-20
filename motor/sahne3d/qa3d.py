"""Faz-76B — 3D kalite kontrol kapısı (sahne_yonetmeni.yaml'a göre).

on_denetim(tarif, profil): render'dan ÖNCE — her çekim kurallar.cekim_denetle'den geçmeli; yakın yüz yok; kurgu
ritmi kırılmaya doğru daralmalı; match-on-action; set varlıkları hazır; final profilinde test proxy yasak ve
motion blur/hacim gölgesi zorunlu; eski Godot hattı kapalı.
son_denetim(rapor, kareler, video): render'dan SONRA — Blender'ın yazdığı gerçek sahne olguları (AgX, lens, DOF,
ters ışık açısı, kadraj oranı, hacim, rüzgâr, kumaş, parçacık, kalabalık varyantı) + görüntü ölçümleri
(high-key değil, kontrast, kırpılma, kareler arası hareket) + video süresi/fps. Sahte başarı yok: ölçülemeyen = hata."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from motor.sahne3d import kurallar, onizleme, varlik_deposu as vd, yonetmen

GORUNTU = {"ort_parlaklik": [0.035, 0.55], "std_en_az": 0.05, "kirpilma_en_cok": 0.08, "hareket_en_az": 0.004}


def on_denetim(tarif: dict, profil: str, kok=None, test_modu: bool = False) -> list[str]:
    k = kurallar.ayar()
    aw = k["anti_warband"]
    h = list(tarif.get("hatalar") or [])
    if k["motor"].get("godot_uyumluluk_hatti") != "kapali":
        h.append("eski Godot gl_compatibility 3D hattı açık (motor.godot_uyumluluk_hatti: kapali olmalı)")
    if k["motor"]["view_transform"] != aw["renk_yonetimi"]["view_transform"]:
        h.append("motor renk yönetimi AgX değil")
    for c in tarif["cekimler"]:
        dt = c["denetim_tarifi"]
        if dt["plan_turu"] in aw["kadraj"]["yasak_plan_turleri"]:
            h.append(f"çekim {c['no']}: yakın yüz planı yasak")
        if c["mesafe_m"] < aw["kadraj"]["en_az_kamera_ozne_mesafesi_m"]:
            h.append(f"çekim {c['no']}: kamera-özne {c['mesafe_m']} m (yakın yüz riski)")
        if c["no"] > 1 and k["kamera_yonetmeni"]["match_on_action"] and not c["match_on_action"]:
            h.append(f"çekim {c['no']}: match-on-action kesmesi yok")
    cs = tarif["cekimler"]
    # Faz-76B.2: GPU'suz ultra-hızlı doğrulama (2–3 sn) kurgu ritmi için çok kısa — yalnız o profilde atlanır
    kisa = float(tarif.get("sure_sn") or 99) < float(k["kamera_yonetmeni"]["ritim"].get("ic_kurgu_en_az_sn", 0))
    if onizleme.profil(profil).get("hafif") or kisa:   # Faz-77: kısa üretim çekimi tek plan (dış kurgu keser)
        pass
    elif len(cs) < 2:
        h.append("tek çekim: geniş → aksiyon içi geçiş yok")
    else:
        if cs[0]["tur"] != "genis" or cs[1]["tur"] != "omuz_ustu":
            h.append("açılış geniş → omuz üstü takip değil")
        kir = tarif["olaylar"]["kirilma"]
        once = [c["son_kare"] - c["bas_kare"] + 1 for c in cs if c["son_kare"] < kir]
        taban = k["kamera_yonetmeni"]["ritim"]["en_kisa_cekim_sn"] * tarif["fps"] * 1.1
        for a, b in zip(once, once[1:]):
            if b > a and b > taban:
                h.append(f"kurgu ritmi kırılmaya doğru daralmıyor ({once})")
                break
        if not any(c["bas_kare"] == kir for c in cs):
            h.append("kırılma anında kesme yok")
    hz = vd.set_hazir_mi(tarif["set"], kok, test_modu=test_modu and profil != "final", final=profil == "final")
    if not hz["hazir"]:
        h.append(f"set varlıkları eksik: {', '.join(hz['eksik'])} (assets/3d_library)")
    p = onizleme.profil(profil)
    if profil == "final":
        if test_modu:
            h.append("final render'da test proxy (vekil) kütüphanesi yasak")
        if not p.get("hareket_bulanikligi"):
            h.append("final profilinde motion blur kapalı")
        if not p.get("hacim_golge"):
            h.append("final profilinde hacimsel gölge (ışık huzmesi) kapalı")
        if not (aw["hareket_bulanikligi"]["deklansor"][0] <= p.get("deklansor", 0) <= aw["hareket_bulanikligi"]["deklansor"][1]):
            h.append("final deklanşör aralık dışı")
    return h


def _goruntu_olcumleri(yollar: list[Path]) -> list[dict]:
    import numpy as np
    from PIL import Image
    out, onceki = [], None
    for y in yollar:
        a = np.asarray(Image.open(y).convert("RGB"), dtype=np.float32) / 255.0
        lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
        o = {"kare": y.name, "boyut": [a.shape[1], a.shape[0]], "ort": round(float(lum.mean()), 4),
             "std": round(float(lum.std()), 4), "kirpilma": round(float((lum > 0.98).mean()), 4)}
        if onceki is not None and onceki.shape == lum.shape:
            o["fark"] = round(float(abs(lum - onceki).mean()), 4)
        onceki = lum
        out.append(o)
    return out


def kare_geometri_hatalari(kareler: list[dict], tarif: dict) -> list[str]:
    """Kare başına geometri kuralları (ters ışık, kadraj, kamera-özne mesafesi, lens). Faz-77c: render'dan ÖNCE de
    (Blender'ın olcum.json'u) uygulanır — aynı kural, aynı eşik; yalnız ihlal 49 dk sonra değil başta görülür."""
    aw = kurallar.ayar()["anti_warband"]
    isk = aw["isik"]["ters_isik_en_az_aci_derece"]
    kd = aw["kadraj"]
    oz = (tarif.get("ozne") or {}).get("tur")
    h = []
    for f in kareler:
        if f["gunes_kamera_aci"] < isk:
            h.append(f"kare {f['kare']}: ters ışık yok (güneş-kamera {f['gunes_kamera_aci']}° < {isk}°)")
        sinir = kd["insan_ozne_en_cok_kadraj_orani"] if oz == "insan" else 0.75
        if f["ozne_kadraj_orani"] > sinir:
            h.append(f"kare {f['kare']}: özne kadrajın %{100 * f['ozne_kadraj_orani']:.0f}'i (yakın plan)")
        if f["ozne_derinlik_m"] < kd["en_az_kamera_ozne_mesafesi_m"]:
            h.append(f"kare {f['kare']}: kamera-özne {f['ozne_derinlik_m']} m (yakın yüz riski)")
        if f["lens_mm"] < aw["lens"]["en_az_mm"]:
            h.append(f"kare {f['kare']}: lens {f['lens_mm']} mm")
    return h


def kare_goruntu_hatalari(olc: list[dict], tarif: dict, cozunurluk: list) -> list[str]:
    """Kare başına görüntü kuralları (boyut, parlaklık, kontrast, kırpılma). Faz-77c: render sürerken her yeni kareye
    de uygulanır (erken durdurma); kareler arası hareket ölçümü yalnız son denetimde."""
    g = GORUNTU
    kar = ((tarif.get("cesitlilik") or {}).get("profil") == "kis_seferi")
    h = []
    for o in olc:
        if o["boyut"] != list(cozunurluk):
            h.append(f"{o['kare']}: boyut {o['boyut']}")
        ust = g["ort_parlaklik"][1] + (0.05 if kar else 0.0)   # Faz-76E: kar albedosu (~0.8) doğal olarak parlak
        if not (g["ort_parlaklik"][0] <= o["ort"] <= ust):
            h.append(f"{o['kare']}: ortalama parlaklık {o['ort']} (high-key ya da kapkara)")
        if o["std"] < g["std_en_az"]:
            h.append(f"{o['kare']}: kontrast düşük (std {o['std']}; düz aydınlatma)")
        if o["kirpilma"] > g["kirpilma_en_cok"]:
            h.append(f"{o['kare']}: beyaz kırpılma %{100 * o['kirpilma']:.1f}")
    return h


def _video_bilgi(v: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,nb_frames:format=duration", "-of", "json", str(v)],
                       capture_output=True, text=True, timeout=60)
    j = json.loads(r.stdout or "{}")
    s = (j.get("streams") or [{}])[0]
    num, _, den = str(s.get("r_frame_rate", "0/1")).partition("/")
    return {"genislik": s.get("width"), "yukseklik": s.get("height"),
            "fps": round(float(num) / float(den or 1), 2) if num else 0,
            "sure_sn": round(float((j.get("format") or {}).get("duration", 0)), 2)}


def final_yedek_varlik_hatalari(rapor: dict, profil: str) -> list[str]:
    """Final render'da Blender'ın ürettiği yedek/yer tutucu modelleri kesin olarak reddet.

    Önizlemede yalnız uyarıdır; final videoda gerçek ve doğrulanmış kaynak model gerekir.
    Böylece rig'li gerçek karakter/at/gemi yerine basit yedek geometri yayınlanamaz.
    """
    if profil != "final":
        return []
    varliklar = list(rapor.get("karakterler", [])) + list(rapor.get("statik_modeller", []))
    return [
        f"{x.get('id', '?')}: final render'da Blender üretim yedeği kullanılamaz; gerçek kaynak model/varlık eklenmeli"
        for x in varliklar if x.get("kaynak_turu") == "uretim_yedek"
    ]


def son_denetim(rapor: dict, kare_dizini: Path, video: Path | None, profil: str, tarif: dict,
                cozunurluk: list | None = None) -> dict:
    """cozunurluk: çağıranın istediği (ör. plan 1920x1080) — verilmezse profil çözünürlüğü."""
    k = kurallar.ayar()
    aw = k["anti_warband"]
    h: list[str] = []
    h += final_yedek_varlik_hatalari(rapor, profil)
    r = rapor.get("render") or {}
    p = onizleme.profil(profil)
    if cozunurluk:
        p["cozunurluk"] = list(cozunurluk)
    if r.get("view_transform") != aw["renk_yonetimi"]["view_transform"]:
        h.append(f"render renk yönetimi {r.get('view_transform')} (AgX değil)")
    if r.get("look") not in aw["renk_yonetimi"]["look_izinli"]:
        h.append(f"AgX look {r.get('look')} izinli değil")
    e0, e1 = aw["renk_yonetimi"]["pozlama_ev"]
    if not (e0 <= float(r.get("pozlama_ev", 99)) <= e1):
        h.append(f"pozlama {r.get('pozlama_ev')} EV aralık dışı")
    if list(r.get("cozunurluk") or []) != list(p["cozunurluk"]):
        h.append(f"çözünürlük {r.get('cozunurluk')} ≠ profil {p['cozunurluk']}")
    if profil == "final" and not r.get("hareket_bulanikligi"):
        h.append("final render'da motion blur kapalı")
    if profil == "final" and any(c.get("kaynak_turu") == "test_proxy" for c in rapor.get("karakterler", [])):
        h.append("final render'da test proxy karakter var")
    if profil == "final" and rapor.get("eksik_dokular"):   # önizlemede yedek doku uyarıdır, finalde yayına çıkmaz
        h.append(f"final render'da eksik doku yerine yedek kullanıldı: {rapor['eksik_dokular'][:3]}")
    if any(c.get("kaynak_turu") == "prosedurel" for c in rapor.get("karakterler", [])
           if c.get("kategori") in ("insan", "at")):
        h.append("prosedürel insan/at kullanılmış")
    for c in rapor.get("kameralar", []):
        if c["lens_mm"] < aw["lens"]["en_az_mm"]:
            h.append(f"{c['ad']}: lens {c['lens_mm']} mm")
        if not c["dof"] or c["f_stop"] > aw["alan_derinligi"]["f_stop_en_cok"]:
            h.append(f"{c['ad']}: DOF kapalı ya da f/{c['f_stop']}")
    hafif = bool(p.get("hafif"))   # Faz-76B.2: cpu_onizleme'de bilerek kapalı öğeler hata sayılmaz
    kisa = float(tarif.get("sure_sn") or 99) < float(k["kamera_yonetmeni"]["ritim"].get("ic_kurgu_en_az_sn", 0))
    if len(rapor.get("markerlar", [])) < 2 and not hafif and not kisa:
        h.append("kamera kesmesi (marker) yok")
    h += kare_geometri_hatalari(rapor.get("kareler", []), tarif)
    d = rapor.get("dunya") or {}
    if not ((d.get("hacim") or {}).get("yogunluk") or (rapor.get("hacim_kutusu") or {}).get("yogunluk")) and not hafif:
        h.append("hacimsel sis/atmosfer yok")
    if not rapor.get("ruzgar"):
        h.append("rüzgâr kuvvet alanı yok")
    deniz = tarif["set"] == "deniz_savasi"
    if not rapor.get("kumas") and not deniz and not hafif:
        h.append("rüzgârda kumaş (sancak/perde) yok")
    adlar = " ".join(x["ad"] for x in rapor.get("parcacik", []))
    if not deniz and "toz" not in adlar:
        h.append("toz parçacığı yok")
    if deniz and not (rapor.get("deniz") and "duman" in adlar):
        h.append("deniz: Ocean dalgası ya da top dumanı yok")
    if tarif["set"] in ("acik_arazi", "kale_surlari", "deniz_savasi") and "kivilcim" not in adlar:
        h.append("darbe kıvılcımı yok")
    for k in rapor.get("binici_eyer", []):   # Faz-76E: binici eyere oturmalı (ölçülen kalça ↔ eyer)
        if k.get("fark_m") is None:
            h.append(f"binici {k['binici']}: eyer oturuşu ölçülemedi")
        elif abs(k["fark_m"]) > 0.15:
            h.append(f"binici {k['binici']}: eyerden {k['fark_m']:+.2f} m sapma (oturmuyor)")
    if profil == "final":   # Faz-76E: finalde ilkel yer tutucu ve stilize varlık yok
        if rapor.get("ilkel_yer_tutucu"):
            h.append(f"final render'da ilkel yer tutucu: {rapor['ilkel_yer_tutucu']}")
        if any(m.get("stilize") for m in rapor.get("statik_modeller", [])) or \
                any(c.get("stilize") for c in rapor.get("karakterler", [])):
            h.append("final render'da stilize/low-poly model var")
    kal = [x for x in rapor.get("kalabalik", []) if not x.get("suvari")]
    if deniz:
        pass
    elif kal:
        h += yonetmen.kalabalik_denetle([{"varyant": f"{x['id']}:{x['anim']}", "satir": x["satir"],
                                         "sutun": x["sutun"], "zaman_kaydirma": x["zaman_kaydirma"]} for x in kal])
    else:
        h.append("kalabalık yok")
    yollar = [Path(kare_dizini) / f"kare_{f['kare']:04d}.png" for f in rapor.get("kareler", [])]
    eksik = [y.name for y in yollar if not y.exists()]
    if eksik or not yollar:
        h.append(f"render karesi eksik: {eksik or 'hiç kare yok'}")
        olc = []
    else:
        olc = _goruntu_olcumleri(yollar)
        g = GORUNTU
        h += kare_goruntu_hatalari(olc, tarif, p["cozunurluk"])
        farklar = [o["fark"] for o in olc if "fark" in o]
        if farklar and max(farklar) < g["hareket_en_az"]:
            h.append("kareler arası hareket yok (donuk sahne)")
    vb = {}
    if video is not None:
        if not Path(video).exists():
            h.append("video üretilmedi")
        else:
            vb = _video_bilgi(Path(video))
            if abs(vb["sure_sn"] - tarif["sure_sn"]) > 0.35:
                h.append(f"video süresi {vb['sure_sn']} sn ≠ {tarif['sure_sn']} sn")
            if abs(vb["fps"] - tarif["fps"]) > 0.01:
                h.append(f"video fps {vb['fps']} ≠ {tarif['fps']}")
    # Önizlemede yedek modeller raporlanır; final profilde aynı durum yukarıda kritik hata olur.
    uyarilar = ([f"{x['id']}: Blender üretim yedeği (indirilemedi) — final için gerçek kaynak model gerekli"
                 for x in rapor.get("karakterler", []) + rapor.get("statik_modeller", [])
                 if x.get("kaynak_turu") == "uretim_yedek"] if profil != "final" else [])
    return {"hatalar": h, "uyarilar": uyarilar, "goruntu": olc, "video": vb}
