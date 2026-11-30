"""Faz-76A — Anti-Warband kural denetimi: bir çekim tarifinin sinema kurallarına uyup uymadığı (render'dan ÖNCE).

Çekim tarifi (sözleşme; sahne kurucu bu biçimi üretir):
  {"set": "acik_arazi" | "kale_surlari" | "saray_salonu",
   "plan_turu": "genis" | "boy" | "orta" | ...,
   "kamera": {"lens_mm": 85, "f_stop": 2.8, "dof": true, "odak": "ozne_id" | metre, "mesafe_m": 18},
   "render": {"view_transform": "AgX", "look": "None", "pozlama_ev": 0.0, "motion_blur": true, "deklansor": 0.5},
   "atmosfer": {"hacim_yogunluk": 0.008, "anizotropi": 0.6},
   "isiklar": [{"rol": "anahtar" | "ters" | "dolgu", "enerji": 5.0, "kamera_aci_derece": 150}],
   "fizik": ["ruzgar", "toz", ...],
   "ozne": {"tur": "insan" | "at" | ..., "kadraj_orani": 0.3},
   "kalabalik": {"model_varyanti": 3, "zaman_kaydirma": true}}
Dönüş: hata listesi (boş = geçti). Konudan bağımsız; yalnız kurallar/sahne_yonetmeni.yaml okunur."""
from __future__ import annotations

from motor.uretim import veri


def ayar() -> dict:
    return veri.kural("sahne_yonetmeni")


def _aralik(x, a, b) -> bool:
    return isinstance(x, (int, float)) and a <= x <= b


def cekim_denetle(c: dict) -> list[str]:
    k = ayar()
    aw = k["anti_warband"]
    h: list[str] = []
    if c.get("set") not in k["setler"]:
        h.append(f"set '{c.get('set')}' tanımsız (geçerli: {', '.join(k['setler'])})")
    r = c.get("render") or {}
    rm = aw["renk_yonetimi"]
    if r.get("view_transform") != rm["view_transform"]:
        h.append(f"renk yönetimi {r.get('view_transform')!r}; zorunlu {rm['view_transform']}")
    if r.get("look", "None") not in rm["look_izinli"]:
        h.append(f"AgX look {r.get('look')!r} izinli değil")
    if not _aralik(r.get("pozlama_ev", 0.0), *rm["pozlama_ev"]):
        h.append(f"pozlama {r.get('pozlama_ev')} EV; aralık {rm['pozlama_ev']} (high-key oyun görüntüsü yasak)")
    kam = c.get("kamera") or {}
    if not isinstance(kam.get("lens_mm"), (int, float)) or kam["lens_mm"] < aw["lens"]["en_az_mm"]:
        h.append(f"lens {kam.get('lens_mm')} mm; en az {aw['lens']['en_az_mm']} mm telefoto zorunlu")
    ad = aw["alan_derinligi"]
    if ad["zorunlu"] and not kam.get("dof"):
        h.append("alan derinliği (DOF) kapalı")
    elif not _aralik(kam.get("f_stop"), 0.95, ad["f_stop_en_cok"]):
        h.append(f"diyafram f/{kam.get('f_stop')}; en çok f/{ad['f_stop_en_cok']}")
    if ad.get("odak_nesnesi_zorunlu") and kam.get("dof") and kam.get("odak") in (None, ""):
        h.append("DOF odağı tanımsız (özne ya da metre)")
    mb = aw["hareket_bulanikligi"]
    if mb["zorunlu"] and not r.get("motion_blur"):
        h.append("hareket bulanıklığı (motion blur) kapalı")
    elif not _aralik(r.get("deklansor", 0.5), *mb["deklansor"]):
        h.append(f"deklanşör {r.get('deklansor')}; aralık {mb['deklansor']}")
    at = c.get("atmosfer") or {}
    ha = aw["hacimsel_atmosfer"]
    if ha["zorunlu"] and not _aralik(at.get("hacim_yogunluk"), *ha["yogunluk"]):
        h.append(f"hacimsel sis yoğunluğu {at.get('hacim_yogunluk')}; aralık {ha['yogunluk']}")
    if at.get("hacim_yogunluk") and not _aralik(at.get("anizotropi", 0.0), *ha["anizotropi"]):
        h.append(f"sis anizotropisi {at.get('anizotropi')}; aralık {ha['anizotropi']} (ters ışıkta huzme)")
    isk = aw["isik"]
    isiklar = c.get("isiklar") or []
    ters = [i for i in isiklar if float(i.get("kamera_aci_derece", 0)) >= isk["ters_isik_en_az_aci_derece"]
            and i.get("rol") in ("anahtar", "ters")]
    if isk["ters_isik_zorunlu"] and not ters:
        h.append(f"ters ışık/silüet yok (kameraya ≥{isk['ters_isik_en_az_aci_derece']}° açılı anahtar ya da ters ışık)")
    anahtar = sum(float(i.get("enerji", 0)) for i in isiklar if i.get("rol") in ("anahtar", "ters"))
    dolgu = sum(float(i.get("enerji", 0)) for i in isiklar if i.get("rol") == "dolgu")
    if anahtar > 0 and dolgu / anahtar > isk["dolgu_orani_en_cok"]:
        h.append(f"dolgu/anahtar oranı {dolgu / anahtar:.2f}; en çok {isk['dolgu_orani_en_cok']} (düz aydınlatma)")
    if isk.get("tek_duz_gunes_yasak") and len(isiklar) == 1 and not ters:
        h.append("tek düz güneş ışığı (Warband aydınlatması)")
    fz = set(c.get("fizik") or [])
    if aw["fizik"]["ruzgar_zorunlu"] and not fz & {"ruzgar", "perde_ruzgari"}:
        h.append("rüzgâr kuvvet alanı yok (sancak/kumaş/toz durağan kalır)")
    if aw["fizik"]["toz_ya_da_parcacik_zorunlu"] and not fz & {"toz", "duman", "toz_huzmede"}:
        h.append("toz/duman parçacığı yok")
    kd = aw["kadraj"]
    oz = c.get("ozne") or {}
    if kd["yakin_yuz_yasak"] and c.get("plan_turu") in kd["yasak_plan_turleri"]:
        h.append(f"'{c.get('plan_turu')}' planı yasak (yakın yüz planı yok)")
    if oz.get("tur") == "insan":
        if float(oz.get("kadraj_orani", 0)) > kd["insan_ozne_en_cok_kadraj_orani"]:
            h.append(f"insan öznesi kadrajın %{100 * float(oz['kadraj_orani']):.0f}'i; en çok "
                     f"%{100 * kd['insan_ozne_en_cok_kadraj_orani']:.0f} (yüz planına kayıyor)")
        if float(kam.get("mesafe_m", 0)) < kd["en_az_kamera_ozne_mesafesi_m"]:
            h.append(f"kamera-özne mesafesi {kam.get('mesafe_m')} m; en az {kd['en_az_kamera_ozne_mesafesi_m']} m")
    kal = c.get("kalabalik")
    if kal and aw["varlik"]["ayni_model_ayni_poz_kalabalik_yasak"] and \
            (int(kal.get("model_varyanti", 1)) < 3 or not kal.get("zaman_kaydirma")):
        h.append("kalabalıkta aynı model/aynı poz: en az 3 model varyantı ve animasyon zaman kaydırma gerekli")
    return h
