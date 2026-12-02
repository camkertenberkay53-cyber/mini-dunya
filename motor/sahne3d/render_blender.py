"""Faz-76B — Blender sahne yönetmeni orkestrasyonu: tarif → ön QA → is.json → Blender alt süreci → animatik/video
→ son QA. Godot gl_compatibility hattının yerini alan 3D render yolu.

    python3 -m motor.sahne3d.render_blender acik_arazi --profil onizleme [--kare 6] [--test-proxy]
Profil 'onizleme': bu ortamda (2 çekirdek CPU) 12–15 anahtar kare (ya da --kare N) → ffmpeg çapraz geçişli
24 fps animatik. Profil 'final': her kare (24 fps, motion blur, tam hacimsel ışık) — GPU/Colab için
(motor/sahne3d/final_cli.py). Blender: MINI_DUNYA_BLENDER=/yol/blender ya da bpy Python modülü."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from motor import ayar
from motor.sahne3d import kurallar, onizleme, qa3d, varlik_deposu as vd, yonetmen

REPO = Path(__file__).resolve().parents[2]
BETIK = Path(__file__).with_name("blender_sahne.py")
DOKU_ROLLERI = {"zemin": r"bozkir|camur|kar$|kum|toprak|mud|soil|terrain|dirt|ground|sand|snow|rock|grass",
                "tas": r"kale_tasi|tas|wall|stone|slate|brick|castle", "ahsap": r"ahsap|wood|plank|timber"}


def blender_komutu(is_yolu: Path) -> list[str]:
    b = os.environ.get("MINI_DUNYA_BLENDER")
    if b:
        return [b, "-b", "--factory-startup", "-noaudio", "-P", str(BETIK), "--", str(is_yolu)]
    if importlib.util.find_spec("bpy") is None:
        raise RuntimeError("Blender bulunamadı: MINI_DUNYA_BLENDER=/yol/blender ayarla ya da 'pip install bpy'")
    return [sys.executable, str(BETIK), str(is_yolu)]


def doku_sec(kok: Path | None, test_modu: bool, tercih: dict | None = None) -> dict:
    """Rol başına (zemin/taş/ahşap) PBR seti. Faz-76C: önce profilin tercih sırası (ör. kis_seferi → [kar,
    bozkir_topragi]); yoksa ada göre ilk eşleşen. Tercihin ilki yoksa 'yedek' işaretlenir (yönetmen gölgelendiriciyle
    dönüştürür ve rapora yazar). Eksik rol = hata (sahte doku YOK)."""
    kok = Path(kok or vd.KOK)
    setler = vd.gecerli_varliklar("dokular_pbr", kok, test_modu)
    adlar = {v["id"].split("-", 1)[-1]: v for v in setler}
    out, eksik = {}, []
    for rol, desen in DOKU_ROLLERI.items():
        sira = list((tercih or {}).get(rol) or [])
        v = next((adlar[x] for x in sira if x in adlar), None) or \
            next((x for x in setler if re.search(desen, x["id"].split("-", 1)[-1], re.I)), None)
        if v is None:
            eksik.append(rol)
            continue
        d = kok / v["dosya"]
        out[rol] = {k: str(d / p) for k, p in v["haritalar"].items()}
        out[rol]["id"] = v["id"]
        if sira:
            out[rol]["tercih"] = sira[0]
            out[rol]["yedek"] = v["id"].split("-", 1)[-1] != sira[0]
    if eksik:
        raise ValueError(f"PBR doku seti eksik (rol: {', '.join(eksik)}); assets/3d_library/dokular_pbr/")
    for rol, ad in (("cimen", "cimen_ortusu"), ("kaya", "kaya_yuzeyi")):   # Faz-76E: arazi eğim karışımı (isteğe bağlı)
        if ad in adlar:
            d = kok / adlar[ad]["dosya"]
            out[rol] = {k: str(d / p) for k, p in adlar[ad]["haritalar"].items()}
            out[rol]["id"] = adlar[ad]["id"]
    return out


def hareket_klibi_uygun(varlik: dict, rol: str) -> bool:
    """Reject rigged models whose named clips cannot drive the actions used by the scene director."""
    clips = [str(x).casefold().replace("_", "").replace(" ", "")
             for x in (varlik.get("animasyonlar") or [])]
    if rol == "insan":
        # Infantry needs locomotion; mounted riders need a stable idle pose.
        return any(x.split("|")[-1].startswith(("walk", "run", "march")) for x in clips) and \
               any(x.split("|")[-1].startswith(("idle", "stand")) for x in clips)
    if rol == "at":
        return any(x.split("|")[-1].startswith(("gallop", "run", "horse")) for x in clips)
    return True


def varlik_sec(kok: Path | None, test_modu: bool, final: bool = False) -> dict:
    """Faz-76E: ROL → modeller. İnsan/at seçiminde sahnenin gerçekten çağırdığı animasyon klipleri zorunludur.
    Final profili ayrıca stilize/low-poly modelleri reddeder."""
    kok = Path(kok or vd.KOK)
    out: dict = {}
    for v in vd.tara(kok):
        if v["kategori"] in ("dokular_pbr", "hdri", "animasyon") or \
                Path(kok / v["dosya"]).suffix.lower() not in vd.MODEL_UZANTILARI:
            continue
        if vd.varlik_denetle(v, kok, test_modu=test_modu, final=final):
            continue
        out.setdefault(v["rol"], []).append(dict(v, yol=str(kok / v["dosya"])))
    for r in ("insan", "at"):
        out.setdefault(r, [])
        # A rig alone is insufficient: the director calls named locomotion/idle clips at render time.
        animated = [v for v in out[r] if hareket_klibi_uygun(v, r)]
        gercek = [v for v in animated if not v.get("stilize")]
        indirilen = [v for v in gercek if v.get("kaynak_turu") != "uretim_yedek"]
        if indirilen or gercek:
            out[r] = indirilen or gercek
        else:
            out[r] = animated
    return out


SIVIL = r"kral|king|kadin|woman|queen|medieval_w|ortacag_kadin"   # savaş kalabalığına girmeyen (saray halkı/hükümdar)


def kalabalik_insanlari(set_adi: str, insanlar: list[dict]) -> list[dict]:
    """Savaş/kuşatma kalabalığı: asker modelleri (hükümdar/saray halkı hariç; yetmezse hepsi). Saray: hepsi."""
    if set_adi == "saray_salonu":
        return insanlar
    asker = [v for v in insanlar if not re.search(SIVIL, v["id"], re.I)]
    return asker if len(asker) >= 3 else insanlar


def kalabalik_plani(set_adi: str, insanlar: list[dict], tohum: int, test_modu: bool) -> list[dict]:
    """Model × eylem varyantları (≥ 3). Set yerleşimi: ordu (karşıdan), kol (sura doğru), muhafız sırası (saray)."""
    ids = [v["id"] for v in insanlar]
    varyant = ids if len(ids) >= 3 else [f"{i}:{a}" for i in ids for a in ("Walk", "Run", "Idle")][:max(3, len(ids))]
    if set_adi == "acik_arazi":
        return yonetmen.kalabalik_plani(4, 7 if not test_modu else 5, varyant, tohum, merkez=(0.0, 36.0), yon=-1)
    if set_adi == "kale_surlari":
        return yonetmen.kalabalik_plani(5, 5, varyant, tohum, merkez=(0.0, 0.0), yon=1)
    plan = yonetmen.kalabalik_plani(5, 2, varyant, tohum, merkez=(0.0, 0.0), yon=1)
    for p in plan:   # saray: koridorun iki yanında muhafız sırası, koridora dönük
        s = -1 if p["sutun"] == 0 else 1
        p["x"] = round(s * 3.0 + (p["x"] - round(p["x"])) * 0.1, 3)
        p["y"] = round(12.0 + p["satir"] * 3.0, 3)
        p["donus_derece"] = round(-90.0 * -s + (p["donus_derece"] % 7) - 3, 2)
    return plan


def calistir(set_adi: str, profil: str = "onizleme", kare: int | None = None, cikti: Path | None = None,
             kok: Path | None = None, test_modu: bool = False, sure_sn: float = 6.0, aksiyon: str | None = None,
             tohum: int = 76, motor_zorla: str | None = None, zaman_asimi: int = 3600,
             atmosfer: str | None = None, ipucu: str = "", cozunurluk: list | tuple | None = None,
             fps: int = 24, yalniz_kurulum: bool = False) -> dict:
    """atmosfer: cesitlilik profili (bozkir_safak … gece_baskini; None → tohum/ipucu ile seçilir).
    cozunurluk: profil çözünürlüğünü ezer (ör. uzun video 1920x1080)."""
    t0 = time.time()
    tarif = yonetmen.sahne_tarifi(set_adi, aksiyon, sure_sn, fps=fps, tohum=tohum, profil=atmosfer, ipucu=ipucu)
    p = onizleme.profil(profil)
    p["ad"] = profil
    if cozunurluk:
        p["cozunurluk"] = [int(cozunurluk[0]), int(cozunurluk[1])]
    if motor_zorla:
        p["motor_zorla"] = motor_zorla
    varliklar = varlik_sec(kok, test_modu, final=profil == "final")
    on = qa3d.on_denetim(tarif, profil, kok, test_modu)
    if on:
        return {"durum": "REDDEDİLDİ", "asama": "on_denetim", "hatalar": on}
    try:
        dokular = doku_sec(kok, test_modu, tarif["cesitlilik"]["doku"])
    except ValueError as e:
        return {"durum": "REDDEDİLDİ", "asama": "varlik", "hatalar": [str(e)]}
    kalabalik = [] if set_adi == "deniz_savasi" else \
        kalabalik_plani(set_adi, kalabalik_insanlari(set_adi, varliklar["insan"]), tohum, test_modu)
    kh = yonetmen.kalabalik_denetle(kalabalik) if kalabalik else []
    if kh:
        return {"durum": "REDDEDİLDİ", "asama": "kalabalik", "hatalar": kh}
    plan = onizleme.profil_plani(profil, sure_sn)
    tam = profil in onizleme.TAM_HAREKET   # final / hizli / cpu_onizleme: zaman çizelgesi boyunca gerçek kareler
    adim = int(p.get("kare_adimi") or 1)   # cpu_onizleme: her N. kare (efektif fps = fps / N)
    if tam and not kare:
        kareler = list(range(1, tarif["olaylar"]["toplam_kare"] + 1, adim))
    elif tam:   # Faz-76F: final DOĞRULAMA (tam final sahne kurulumu + yalnız birkaç anahtar kare)
        kareler = yonetmen.anahtar_kareler(tarif, kare)
    else:
        kareler = yonetmen.anahtar_kareler(tarif, kare or len(plan["kareler"]))
    cikti = Path(cikti or ayar.ONBELLEK / "sahne3d" / f"{set_adi}_{profil}")
    k = kurallar.ayar()
    is_ = {"tarif": tarif, "profil": p, "kareler": kareler, "cikti": str(cikti / "kareler"),
           "yalniz_kurulum": yalniz_kurulum,
           "motor": {"view_transform": k["motor"]["view_transform"], "look": k["motor"]["look"]},
           "varliklar": varliklar, "dokular": dokular, "kalabalik": kalabalik, "cycles": k.get("cycles") or {}}
    # Faz-77c: kare bazlı devam — aynı iş (tarif/profil/kareler/varlıklar) için önceki denemenin bitmiş kareleri
    # SİLİNMEZ; iş değiştiyse (ör. yeni plan) klasör temizlenir. MINI_DUNYA_KARE_DEVAM=0 eski davranış (hep sil).
    imza = is_imzasi(is_)
    devam = os.environ.get("MINI_DUNYA_KARE_DEVAM", "1") != "0" and not yalniz_kurulum
    if not (devam and (cikti / "imza.txt").exists() and (cikti / "imza.txt").read_text().strip() == imza):
        shutil.rmtree(cikti, ignore_errors=True)
    cikti.mkdir(parents=True, exist_ok=True)
    (cikti / "imza.txt").write_text(imza)
    for eski in ("rapor.json", "olcum.json"):   # bir önceki denemenin raporu geçerli sayılmaz; kareler kalır
        (cikti / "kareler" / eski).unlink(missing_ok=True)
    onceki = tamam_kareler(cikti / "kareler", kareler)
    is_["devam"] = devam
    is_yolu = cikti / "is.json"
    t1 = time.time()
    denemeler, r, erken = [], None, []
    en_cok = 1 if yalniz_kurulum or profil != "final" else EN_COK_DENEME
    for deneme in range(1, en_cok + 1):
        is_["guvenli"] = guvenli_mod(denemeler[-1]["sinif"] if denemeler else None, deneme)
        is_yolu.write_text(json.dumps(is_, ensure_ascii=False, indent=1))
        gozcu = KareGozcusu(tarif, p["cozunurluk"], cikti / "kareler", kareler) if profil == "final" else None
        try:
            r = _blender_calistir(blender_komutu(is_yolu), zaman_asimi_hesapla(zaman_asimi, len(kareler)),
                                  cikti / "kareler", len(kareler), gozcu=gozcu)
        except subprocess.TimeoutExpired as e:   # takılma/ süre aşımı: bitmiş kareler diskte kalır, devam edilir
            r = subprocess.CompletedProcess(e.cmd, -9, "", f"ZAMAN_ASIMI: {e}")
        (cikti / f"blender_{deneme}.log").write_text(r.stdout[-20000:] + "\n--- stderr ---\n" + r.stderr[-20000:])
        shutil.copyfile(cikti / f"blender_{deneme}.log", cikti / "blender.log")
        rapor_var = (cikti / "kareler" / "rapor.json").exists()
        bitmis = tamam_kareler(cikti / "kareler", kareler)
        erken = gozcu.hatalar if gozcu else []
        sinif = "qa" if erken else hata_sinifi(r.returncode, r.stdout + "\n" + r.stderr)
        denemeler.append({"deneme": deneme, "kod": r.returncode, "sinif": None if rapor_var and not erken else sinif,
                          "guvenli_mod": is_["guvenli"] or None, "bitmis_kare": len(bitmis), "toplam_kare": len(kareler),
                          "sn": round(time.time() - t1, 1)})
        if erken or (rapor_var and (yalniz_kurulum or len(bitmis) == len(kareler))):
            break   # QA ihlali yeniden denemeyle düzelmez; rapor + tüm kareler varsa çıkış kodu ne olursa olsun TAMAM
        if sinif in ("kurulum", "kurtarilamaz"):
            break   # eksik varlık / betik hatası: aynı girdiyle tekrar etmek boşa GPU saati
    blender_sn = round(time.time() - t1, 2)
    rapor_yolu = cikti / "kareler" / "rapor.json"
    if erken:
        sonuc = {"durum": "QA_RED", "asama": erken[0], "set": set_adi, "profil": profil, "hatalar": erken[1],
                 "qa": {"hatalar": erken[1]}, "denemeler": denemeler, "log": str(cikti / "blender.log"),
                 "bitmis_kare": len(tamam_kareler(cikti / "kareler", kareler)), "toplam_kare": len(kareler)}
        (cikti / "sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1))
        return sonuc
    if not rapor_yolu.exists():
        son = (r.stderr or r.stdout).strip().splitlines()[-12:]
        sonuc = {"durum": "HATA", "asama": "blender", "kod": r.returncode, "log": str(cikti / "blender.log"),
                 "son_satirlar": son, "sinif": denemeler[-1]["sinif"], "denemeler": denemeler,
                 "bitmis_kare": len(tamam_kareler(cikti / "kareler", kareler)), "toplam_kare": len(kareler),
                 "onceden_bitmis_kare": len(onceki)}
        (cikti / "hata.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1))
        return sonuc
    rapor = json.loads(rapor_yolu.read_text())
    if yalniz_kurulum:   # Faz-76F: final kurulum doğrulaması — eksik varlık / ilkel yer tutucu / eyer / stilize
        h = []
        if rapor.get("ilkel_yer_tutucu"):
            h.append(f"ilkel yer tutucu: {rapor['ilkel_yer_tutucu']}")
        h += [f"stilize model: {x['id']}" for x in rapor.get("karakterler", []) + rapor.get("statik_modeller", [])
              if x.get("stilize")]
        h += [f"binici eyerde değil: {b['binici']} ({b['fark_m']} m)" for b in rapor.get("binici_eyer", [])
              if abs(b["fark_m"]) > 0.15]
        return {"durum": "KURULUM_TAMAM" if not h else "KURULUM_RED", "set": set_adi, "profil": profil,
                "atmosfer": tarif["cesitlilik"]["profil"], "hatalar": h, "rapor": str(rapor_yolu),
                "sure": {"blender_sn": blender_sn, "kurulum_sn": rapor.get("kurulum_sn")}}
    tahmini = None if tam else round(p["derleme_sn"] + len(kareler) * p["kare_sn_olcum"], 1)
    video = cikti / {"final": "final.mp4", "hizli": "hizli.mp4", "cpu_onizleme": "onizleme_cpu.mp4"}.get(
        profil, "animatik.mp4")
    if tam and kare:   # Faz-76B.1: süre ölçüm sondası (birkaç anahtar kare) — video birleştirilmez
        video = None
    else:
        birlestir(cikti / "kareler", kareler, tarif, profil, video, p)
    son = qa3d.son_denetim(rapor, cikti / "kareler", video, profil, tarif, p["cozunurluk"])
    sonuc = {"durum": "TAMAM" if not son["hatalar"] else "QA_RED", "set": set_adi, "profil": profil,
             "asama": None if not son["hatalar"] else "son_denetim", "hatalar": son["hatalar"],
             "denemeler": denemeler, "devam_edilen_kare": rapor.get("devam_edilen_kare", 0),
             "uyarilar": [f"Blender çıkış kodu {denemeler[-1]['kod']} (tüm kareler ve rapor tam; çıkıştaki çökme "
                          "sonucu etkilemez)"] if denemeler and denemeler[-1]["kod"] not in (0, None) else [],
             "atmosfer": tarif["cesitlilik"]["profil"], "dokular": {r: d["id"] for r, d in dokular.items()},
             "kareler": kareler, "video": str(video) if video else None, "rapor": str(rapor_yolu), "qa": son,
             "butce": {"hedef_sn": p.get("hedef_toplam_sn"), "kare_sayisi": len(kareler),
                       "plan_tahmini_sn": tahmini, "plan_butce_icinde": None if tahmini is None else
                       tahmini <= p.get("hedef_toplam_sn", 0), "olculen_blender_sn": blender_sn,
                       "olculen_butce_icinde": None if tam else blender_sn <= p.get("hedef_toplam_sn", 0),
                       "olculen_kare_sn": round(sum(x["render_sn"] for x in rapor.get("kareler", [])[1:])
                                                / max(1, len(rapor.get("kareler", [])) - 1), 2)},
             "sure": {"blender_sn": blender_sn, "kurulum_sn": rapor.get("kurulum_sn"),
                      "simulasyon_sn": rapor.get("simulasyon_sn"),
                      "kare_render_sn": [x["render_sn"] for x in rapor.get("kareler", [])],
                      "toplam_sn": round(time.time() - t0, 2)}}
    (cikti / "sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1))
    if sonuc["durum"] == "TAMAM" and profil == "final" and video and Path(video).exists() \
            and os.environ.get("MINI_DUNYA_KARE_SAKLA") != "1":
        for f in kareler:   # Faz-77c: checkpoint PNG'leri yalnız render sürerken gerekir (Drive kotası); video + rapor kalır
            (cikti / "kareler" / f"kare_{f:04d}.png").unlink(missing_ok=True)
    return sonuc


# ------------------------------------------------------------------ Faz-77c: uzun render dayanıklılığı
EN_COK_DENEME = 3            # final: ilk deneme + en çok 2 kontrollü yeniden deneme (bitmiş kareler korunur)
TAKILMA_SN = 900             # yeni kare gelmeden geçen süre (ilk kare: derleme/simülasyon için 2x)
_GPU_BELLEK = re.compile(r"out of memory|CUDA_ERROR_OUT_OF_MEMORY|System is out of GPU|OPTIX_ERROR_OUT_OF_MEMORY|"
                         r"cuMemAlloc|failed to allocate", re.I)
_OPTIX = re.compile(r"OPTIX_ERROR|optix", re.I)
_CUDA = re.compile(r"CUDA error|CUDA_ERROR|illegal address|launch failed|cuda", re.I)


def is_imzasi(is_: dict) -> str:
    import hashlib
    alan = {k: is_.get(k) for k in ("tarif", "profil", "kareler", "varliklar", "dokular", "kalabalik", "cycles", "motor")}
    return hashlib.sha256(json.dumps(alan, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:20]


def tamam_kareler(d: Path, kareler: list[int]) -> list[int]:
    """Bitmiş kare = PNG (boş değil) + kare_NNNN.json (Blender kare yazımı bittikten sonra yazar)."""
    return [f for f in kareler if (d / f"kare_{f:04d}.json").exists() and (d / f"kare_{f:04d}.png").exists()
            and (d / f"kare_{f:04d}.png").stat().st_size > 0]


def hata_sinifi(kod: int | None, metin: str) -> str:
    """Blender çıktısından hata sınıfı. Durum satırları ([MD] … 'OPTIX: Tesla T4') sınıflamaya girmez."""
    if "ZAMAN_ASIMI" in metin:
        return "takilma"
    satirlar = [x for x in metin.splitlines() if not x.startswith("[MD]")]
    hatali = [x for x in satirlar if re.search(r"error|fail|hata|illegal|abort", x, re.I)]
    if any(_GPU_BELLEK.search(x) for x in satirlar):
        return "gpu_bellek"
    if any(_OPTIX.search(x) for x in hatali):
        return "optix"
    if any(_CUDA.search(x) for x in hatali):
        return "cuda"
    if "gerçekçi model yok" in metin:
        return "kurulum"
    if "Traceback (most recent call last)" in metin:
        return "kurtarilamaz"   # betik/girdi hatası: aynı girdiyle tekrar etmek boşa GPU saati
    if kod is not None and kod < 0:
        return "cokme"   # sinyal (SIGSEGV/SIGKILL): GPU sürücüsü, bellek baskısı
    return "bilinmiyor"


def guvenli_mod(sinif: str | None, deneme: int) -> dict:
    """Yeniden denemede kararlılık ayarları — hep Cycles GPU final (CPU/EEVEE'ye sessiz düşüş YOK; QA aynı):
    1. deneme: normal. OptiX/CUDA/çökme: CUDA aygıtı + OIDN, kalıcı veri kapalı. GPU belleği: + doku 2048, karo 1024.
    Son deneme hep en güvenli ayarla."""
    if deneme <= 1 or sinif is None:
        return {}
    g = {"aygitlar": ["CUDA", "OPTIX"], "gurultu_giderici": ["OPENIMAGEDENOISE"], "kalici_veri_kapali": True}
    if sinif == "gpu_bellek" or deneme >= EN_COK_DENEME:
        g.update(doku_siniri="2048", karo=1024)
    return g


def zaman_asimi_hesapla(zaman_asimi: int, kare_sayisi: int) -> int:
    """Üst sınır kare sayısıyla ölçeklenir (119 kare × ~25 sn T4 = ~50 dk + kurulum — sabit 3600 sn sınırda kalıyordu);
    asıl koruma takılma bekçisidir (TAKILMA_SN boyunca yeni kare yoksa durdurulur)."""
    return max(int(zaman_asimi), 1800 + 90 * int(kare_sayisi))


class KareGozcusu:
    """Render sürerken (final) erken QA: Blender'ın olcum.json'u gelince geometri kuralları, her yeni karede görüntü
    kuralları (qa3d — aynı eşikler). İhlalde render durdurulur: 49 dk sonra değil, ilk kanıtta. Bitmiş kareler kalır."""

    def __init__(self, tarif: dict, cozunurluk: list, d: Path, kareler: list[int]):
        self.tarif, self.coz, self.d, self.kareler = tarif, list(cozunurluk), Path(d), kareler
        self.olcum_bakildi, self.bakilan, self.hatalar = False, set(), []

    def bak(self) -> list[str]:
        if self.hatalar:
            return self.hatalar
        if not self.olcum_bakildi and (self.d / "olcum.json").exists():
            self.olcum_bakildi = True
            try:
                h = qa3d.kare_geometri_hatalari(json.loads((self.d / "olcum.json").read_text()), self.tarif)
            except (OSError, ValueError, KeyError):
                h = []
            if h:
                self.hatalar = ["on_olcum (render başlamadan geometri QA)", h]
                return self.hatalar
        yeni = [f for f in tamam_kareler(self.d, self.kareler) if f not in self.bakilan]
        if yeni:
            self.bakilan.update(yeni)
            olc = qa3d._goruntu_olcumleri([self.d / f"kare_{f:04d}.png" for f in yeni])
            h = qa3d.kare_goruntu_hatalari(olc, self.tarif, self.coz)
            if h:
                self.hatalar = [f"kare_goruntu (render sürerken; {len(self.bakilan)}/{len(self.kareler)} kare)", h]
        return self.hatalar


def _blender_calistir(komut: list[str], zaman_asimi: int, kare_dizini: Path, toplam: int, gozcu=None):
    """Blender alt süreci. MINI_DUNYA_ILERLEME=1 ise (final_cli / Colab) her ~30 sn'de bir ilerleme satırı basar:
    uzun render 'donmuş' görünmesin. Zaman aşımında süreç öldürülür ve TimeoutExpired yükselir."""
    import tempfile
    with tempfile.NamedTemporaryFile("w+") as o, tempfile.TemporaryFile("w+") as e:
        p = subprocess.Popen(komut, stdout=o, stderr=e, text=True)
        t0, son, okunan = time.time(), 0.0, 0
        ilerleme = os.environ.get("MINI_DUNYA_ILERLEME") == "1"
        aralik = float(os.environ.get("MINI_DUNYA_ILERLEME_SN", "15"))
        son_kare_t, son_n = t0, -1
        while p.poll() is None:
            time.sleep(1)
            gecen = time.time() - t0
            n_simdi = len(list(kare_dizini.glob("kare_*.json"))) if kare_dizini.exists() else 0
            if n_simdi != son_n:
                son_kare_t, son_n = time.time(), n_simdi
            if time.time() - son_kare_t > TAKILMA_SN * (2 if n_simdi == 0 else 1):   # takılmış GPU/sürücü
                p.kill()
                p.wait()
                raise subprocess.TimeoutExpired(komut, int(time.time() - son_kare_t))
            if gozcu is not None and int(gecen) % 5 == 0 and gozcu.bak():
                print(f"    ✗ erken QA: {gozcu.hatalar[0]}: {gozcu.hatalar[1][:3]} — render durduruldu", flush=True)
                p.kill()
                p.wait()
                break
            if ilerleme:   # Blender'ın '[MD]' durum satırları (motor, GPU taraması, aşamalar) anında
                with open(o.name, "rb") as g:
                    g.seek(okunan)
                    yeni = g.read()
                tam = yeni[:yeni.rfind(b"\n") + 1]   # yalnız tamamlanmış satırlar
                okunan += len(tam)
                for satir in tam.decode(errors="replace").splitlines():
                    if satir.startswith("[MD]"):
                        print("   ", satir[5:], flush=True)
            if gecen > zaman_asimi:
                p.kill()
                p.wait()
                raise subprocess.TimeoutExpired(komut, zaman_asimi)
            if ilerleme and gecen - son >= aralik:
                son = gecen
                n = len(list(kare_dizini.glob("kare_*.json"))) if kare_dizini.exists() else 0
                asama = "hazırlık / ilk kare (gölgelendirici derleme)" if n == 0 else "render"
                print(f"    … {int(gecen // 60)} dk {int(gecen % 60):02d} sn — {asama}: {n}/{toplam} kare", flush=True)
        o.seek(0)
        e.seek(0)
        return subprocess.CompletedProcess(komut, p.returncode, o.read(), e.read())


def birlestir(d: Path, kareler: list[int], tarif: dict, profil: str, video: Path, p: dict) -> None:
    """onizleme: anahtar kareler gerçek zaman konumlarında tutulur, aralar ffmpeg 'framerate' ile çapraz geçiş
    (24 fps animatik). final: kare dizisi 24 fps."""
    fps = int(tarif["fps"])
    adim = int(p.get("kare_adimi") or 1)
    if profil in onizleme.TAM_HAREKET and adim > 1:   # seyrek gerçek kareler: fps/adım hızında, çıkış fps (tekrarla)
        komut = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", f"{fps}/{adim}", "-pattern_type", "glob",
                 "-i", str(d / "kare_*.png"), "-r", str(fps), "-t", f"{tarif['sure_sn']:.3f}", "-c:v", "libx264",
                 "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(video)]
    elif profil in onizleme.TAM_HAREKET:
        komut = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(d / "kare_%04d.png"),
                 "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", str(video)]
    else:
        liste = d / "liste.txt"
        satir = []
        sinir = kareler[1:] + [tarif["olaylar"]["toplam_kare"] + 1]
        for f, g in zip(kareler, sinir):
            satir += [f"file '{d / f'kare_{f:04d}.png'}'", f"duration {(g - f) / fps:.4f}"]
        satir.append(f"file '{d / f'kare_{kareler[-1]:04d}.png'}'")
        liste.write_text("\n".join(satir) + "\n")
        komut = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(liste),
                 "-vf", f"framerate=fps={fps}:interp_start=0:interp_end=255:scene=100,format=yuv420p",
                 "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-r", str(fps),
                 "-t", f"{tarif['sure_sn']:.3f}", str(video)]
    gecici = video.with_name(video.stem + ".tmp.mp4")
    subprocess.run(komut[:-1] + [str(gecici)], check=True, timeout=900)
    gecici.rename(video)


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("set", choices=list(kurallar.ayar()["setler"]))
    a.add_argument("--profil", default="onizleme", choices=["onizleme", "cpu_onizleme", "hizli", "final"])
    a.add_argument("--kare", type=int, default=None, help="önizleme anahtar kare sayısı (varsayılan: profil planı)")
    a.add_argument("--sure", type=float, default=6.0)
    a.add_argument("--aksiyon", default=None)
    a.add_argument("--cikti", default=None)
    a.add_argument("--kok", default=None, help="varlık kütüphanesi (varsayılan assets/3d_library)")
    a.add_argument("--test-proxy", action="store_true", help="YALNIZ TEST: test_proxy kütüphanesi kabul edilir")
    a.add_argument("--cycles-gpu", action="store_true", help="final: EEVEE yerine Cycles GPU (açıkça)")
    a.add_argument("--atmosfer", default=None, help="bozkir_safak | kusatma_firtina | kis_seferi | col_seferi | gece_baskini")
    a.add_argument("--ipucu", default="", help="senaryo metni (iklim/yer ipucu → atmosfer)")
    a.add_argument("--tohum", type=int, default=76)
    g = a.parse_args(argv)
    r = calistir(g.set, g.profil, g.kare, Path(g.cikti) if g.cikti else None, Path(g.kok) if g.kok else None,
                 g.test_proxy, g.sure, g.aksiyon, tohum=g.tohum, motor_zorla="CYCLES" if g.cycles_gpu else None,
                 atmosfer=g.atmosfer, ipucu=g.ipucu)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["durum"] == "TAMAM" else 1


if __name__ == "__main__":
    sys.exit(main())
