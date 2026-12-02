"""Faz-76C — Ana üretim hattı ↔ Çok Modlu 3D Sahne Yönetmeni yönlendirmesi.

Korunan plan_denetim.py ve çekim planı DEĞİŞMEZ: yönlendirme planın yanına ayrı bir tablo olarak yazılır
(<iş klasörü>/sahne3d_yonlendirme.json) ve render anında okunur.

* sahne_sinifi(metin): savaş/meydan → acik_arazi, kuşatma/sur → kale_surlari, saray/taht/divan → saray_salonu, deniz/donanma/gemi → deniz_savasi (Faz-76E).
* mod(): 'final' GPU + Blender varken (MINI_DUNYA_SAHNE3D=final|otomatik); Faz-77: GPU yok ama Blender var →
  'onizleme' (3D çekimler cpu_onizleme profiliyle, plan çözünürlüğüne ölçekli; rapor "yayın kalitesi değil" der);
  Blender yok ya da test ortamı → 'kapali' (mevcut hızlı akış).
* yonlendirme_plani(plan, senaryo, konu): çekim başına set/aksiyon/tohum; atmosfer profili video başına bir kez.
* Eksik 3D set varlığı: yalnız geçerli 2.5D kaynak görseli olan çekimde, setin zorunlu varlığı yoksa 3D yönlendirme atlanır;
  atlama nedeni rapora yazılır ve mevcut 2.5D çekim devam eder. Gerçek 3D çekimlerde sessiz geri düşüş yoktur.
* render_et(plan_yolu, plan, cekim): mod 'final'/'onizleme' ve çekim yönlendirilmişse sahne yönetmeniyle render yapar;
  Mod kapalıysa ya da çekim yönlendirilmemişse None → render.render mevcut harita/2.5D akışına devam eder."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import time
from pathlib import Path

DOSYA = "sahne3d_yonlendirme.json"
UYGUN_TURLER = ("3d", "gorsel25d")   # harita / metin / arşiv çekimleri yönlendirilmez
SET_ANAHTARLARI = {
    "kale_surlari": ["kuşatma", "kuşat", "muhasara", "sur", "surlar", "kale", "hisar", "burç", "mancınık", "gedik",
                     "top atış", "lağım", "kapıları"],
    "saray_salonu": ["saray", "taht", "divan", "padişah", "sultan", "hükümdar", "vezir", "huzur", "ferman",
                     "kurultay", "cülus", "tahta çık", "hünkâr", "han'ın", "kağan"],
    "deniz_savasi": ["deniz savaşı", "deniz muharebesi", "donanma", "gemi", "kadırga", "kalyon", "filo",
                     "liman", "preveze", "inebahtı", "deniz", "baştarda", "kaptan-ı derya"],
    "acik_arazi": ["savaş", "muharebe", "meydan", "süvari", "akıncı", "hücum", "ordu", "cephe", "çarpış", "sefer",
                   "piyade", "yeniçeri", "sipahi", "atlı", "okçu", "kanat", "pusu", "bozgun", "zafer"],
}
_ONCELIK = {"deniz_savasi": 3, "kale_surlari": 2, "saray_salonu": 1, "acik_arazi": 0}


def sahne_sinifi(metin: str) -> str | None:
    """Metindeki sahne türü (en çok anahtar eşleşmesi; eşitlikte kuşatma > saray > açık arazi). Yoksa None."""
    m = (metin or "").lower()
    puan = {}
    for s, anahtarlar in SET_ANAHTARLARI.items():
        n = sum(1 for k in anahtarlar if re.search(rf"(?<!\w){re.escape(k)}", m))
        if n:
            puan[s] = n
    if not puan:
        return None
    return max(puan, key=lambda s: (puan[s], _ONCELIK[s]))


# Faz-77b: sahne3d planlama modu. Eski Godot oyuncu kütüphanesi (MOTOR_ONBELLEK/takim, karakter glb'leri) Colab'da
# yok; 3D çekimler Faz-76'dan beri sahne3d (Blender) ile render edildiği için planlama da set/aksiyon/mekân/kamera
# üzerinden kurulabilir. Mod yalnız 3D niyetlerin nasıl planlandığını seçer; render kalitesi kapıları değişmez.
SET_ARAZI = {"acik_arazi": "kuru_bozkir", "kale_surlari": "dagli_vadi", "saray_salonu": "ova_cimen",
             "deniz_savasi": "deniz_kiyisi"}
SET_ISIK = {"acik_arazi": ("aksam_ustu", "sabah_puslu", "gun_batimi", "kurak_altin"),
            "kale_surlari": ("kapali_kasvetli", "soguk_safak", "aksam_ustu"),
            "saray_salonu": ("oglen_acik", "aksam_ustu"),
            "deniz_savasi": ("sabah_puslu", "gun_batimi", "oglen_acik")}


def plan_modu() -> dict:
    """{'mod': 'sahne3d' | 'eski', 'neden'}. MINI_DUNYA_3D_PLAN=sahne3d|eski zorlar; yoksa eski oyuncu kütüphanesi
    (derlenmiş takım) BOŞSA sahne3d (Colab), doluysa eski planlayıcı (CI / yerel; mevcut davranış bayt bayt aynı)."""
    istek = (os.environ.get("MINI_DUNYA_3D_PLAN") or "otomatik").strip().lower()
    if istek in ("sahne3d", "eski"):
        return {"mod": istek, "neden": f"MINI_DUNYA_3D_PLAN={istek}"}
    from motor.uretim import veri
    try:
        takim = veri.takimlar()
    except Exception:   # noqa: BLE001 — kütüphane okunamıyorsa eski planlayıcı da kuramaz
        takim = {}
    if takim:
        return {"mod": "eski", "neden": f"eski oyuncu kütüphanesi var ({len(takim)} takım)"}
    return {"mod": "sahne3d", "neden": "eski oyuncu kütüphanesi (MOTOR_ONBELLEK/takim) yok → 3D sahneler sahne3d "
                                       "set/aksiyon/mekân/kamera ile planlanır"}


def katalog() -> dict:
    """sahne3d setleri ve zamanlaması tanımlı aksiyonları (senaryo istemi ve doğrulayıcı için tek kaynak)."""
    from motor.sahne3d import kurallar
    ky = kurallar.ayar()
    tanimli = set(ky["kamera_yonetmeni"]["aksiyonlar"])
    return {s: {"aciklama": v.get("aciklama", ""), "aksiyonlar": [a for a in (v.get("aksiyonlar") or []) if a in tanimli]}
            for s, v in ky["setler"].items()}


def niyet_cozumu(niyet: dict, metin: str = "", konu_metni: str = "") -> tuple[str | None, str | None, list[str]]:
    """3D niyetin (set, aksiyon, hatalar). Sıra: niyet.sahne3d.set → cümle metni → konu metni (savaş → açık arazi).
    Aksiyon setin izinli aksiyonlarından olmalı; verilmezse None (yönlendirme sırayla döndürür)."""
    kat = katalog()
    b = (niyet or {}).get("sahne3d") or {}
    h: list[str] = []
    s = b.get("set")
    if s and s not in kat:
        h.append(f"sahne3d.set '{s}' tanımsız (geçerli: {', '.join(kat)})")
        s = None
    s = s or sahne_sinifi(" ".join(str(x) for x in (metin, (niyet or {}).get("aciklama"), b.get("mekan")) if x)) \
        or sahne_sinifi(konu_metni)
    if s is None:
        return None, None, h + ["3D sahne türü çıkarılamadı (savaş/kuşatma/saray/deniz sahnesi değil); "
                                "sahne3d.set ver ya da bu cümleyi 2.5D/harita yap"]
    ak = b.get("aksiyon")
    if ak and ak not in kat[s]["aksiyonlar"]:
        h.append(f"sahne3d.aksiyon '{ak}' '{s}' setinde yok (geçerli: {', '.join(kat[s]['aksiyonlar'])})")
        ak = None
    return s, ak, h


def _pytest() -> bool:
    return "PYTEST_CURRENT_TEST" in os.environ


def blender_var() -> bool:
    return bool(os.environ.get("MINI_DUNYA_BLENDER")) or importlib.util.find_spec("bpy") is not None


def mod() -> dict:
    """{'mod': 'final' | 'kapali', 'neden': …}. Varsayılan 'otomatik': GPU + Blender varsa ve test değilse final."""
    istek = (os.environ.get("MINI_DUNYA_SAHNE3D") or "otomatik").strip().lower()
    if istek in ("kapali", "kapalı", "0", "hayir"):
        return {"mod": "kapali", "neden": "MINI_DUNYA_SAHNE3D=kapali"}
    if istek in ("final", "onizleme"):
        if not blender_var():
            return {"mod": "kapali", "neden": f"{istek} istendi ama Blender yok (MINI_DUNYA_BLENDER / bpy)"}
        return {"mod": istek, "neden": f"MINI_DUNYA_SAHNE3D={istek}"}
    if _pytest():
        return {"mod": "kapali", "neden": "test ortamı (otomatik mod GPU aramaz)"}
    from motor.sahne3d import final_cli
    g = final_cli.gpu_var()
    if g.get("var") and blender_var():
        return {"mod": "final", "neden": f"otomatik: GPU ({g.get('ad', g.get('tur'))}) + Blender"}
    if blender_var():   # Faz-77: GPU yok → 3D çekimler CPU önizleme kalitesinde (üretim durmaz; rapor uyarır)
        return {"mod": "onizleme", "neden": "otomatik: GPU yok → 3D çekimler CPU önizleme (Workbench, ölçekli)"}
    return {"mod": "kapali", "neden": "otomatik: GPU ve Blender yok → CPU hızlı akış"}


def _metinler(senaryo: dict | None) -> dict:
    return {c["id"]: c.get("metin", "") for c in (senaryo or {}).get("cumleler", [])}


def _gorsel25d_yedegi_acik() -> bool:
    """2.5D görsel hattı kapalıysa, eksik 3D setini atlama: başka bir görsel yoluna dönüşemez."""
    from motor.uretim import veri
    return bool(veri.kural("gorsel").get("gorsel25d", {}).get("acik", False))


def yonlendirme_plani(plan: dict, senaryo: dict | None = None, konu: dict | None = None,
                      tohum: int | None = None, gecmis: list | tuple = ()) -> dict:
    from motor.sahne3d import cesitlilik
    tohum = int(plan.get("tohum", 7) if tohum is None else tohum)
    metin = _metinler(senaryo)
    tum = " ".join([str((konu or {}).get("baslik", "")), str((konu or {}).get("kimlik", plan.get("konu", ""))),
                    *metin.values()])
    atmosfer = cesitlilik.profil_sec(tohum, tum, gecmis)
    from motor.sahne3d import kurallar
    ky = kurallar.ayar()
    tanimli = set(ky["kamera_yonetmeni"]["aksiyonlar"])   # yalnız zamanlaması tanımlı aksiyonlar döndürülür
    izinli = {s: [a for a in (v.get("aksiyonlar") or []) if a in tanimli] for s, v in ky["setler"].items()}
    sayac: dict = {}
    out, atlanan = {}, []
    varlik_hazirligi: dict[str, dict] = {}
    # Testlerde yönlendirme saf/deterministik kalır; gerçek üretimde mevcut depo kontrol edilir.
    varlik_kontrolu = not _pytest() and _gorsel25d_yedegi_acik()
    for i, c in enumerate(plan.get("cekimler", [])):
        if c.get("tur") not in UYGUN_TURLER:
            atlanan.append({"cekim": c.get("id"), "neden": f"tür {c.get('tur')}"})
            continue
        m = " ".join(metin.get(x, "") for x in c.get("cumleler", [])) or " ".join(str(x) for x in c.get("notlar", []))
        b3 = c.get("sahne3d") or {}   # Faz-77b: planlayıcının sahne3d çekimi set/aksiyonu açıkça taşır
        s = b3.get("set") if b3.get("set") in izinli else sahne_sinifi(m)
        if s is None:
            atlanan.append({"cekim": c.get("id"), "neden": "savaş/kuşatma/saray sahnesi değil"})
            continue
        # 2.5D kaynak zaten hazırsa, zorunlu 3D modeli olmayan seti zorlamayız:
        # mevcut AI görselinden 2.5D hareket üretimi devam eder; tarih dışı/ilkel model uydurulmaz.
        g25 = c.get("gorsel25d") or {}
        if varlik_kontrolu and c.get("tur") == "gorsel25d" and g25.get("gorsel_id"):
            if s not in varlik_hazirligi:
                from motor.sahne3d import varlik_deposu as vd
                varlik_hazirligi[s] = vd.set_hazir_mi(s)
            hazirlik = varlik_hazirligi[s]
            if not hazirlik.get("hazir"):
                eksik = ", ".join(hazirlik.get("eksik") or ["bilinmeyen zorunlu varlık"])
                atlanan.append({
                    "cekim": c.get("id"),
                    "neden": f"3D seti '{s}' atlandı; zorunlu varlık eksik: {eksik}; mevcut 2.5D görseli kullanılacak",
                })
                continue
        # Faz-77: aynı set tekrar ettikçe setin zamanlaması tanımlı aksiyonları sırayla kullanılır; çekim tohumu farklıdır.
        # her çekimin kendi tohumu (kalabalık/sancak/renk varyasyonu) — aynı sahnenin birebir tekrarı yok
        n = sayac.get(s, 0)
        sayac[s] = n + 1
        ak = izinli.get(s) or [None]
        secilen = b3.get("aksiyon") if b3.get("aksiyon") in (izinli.get(s) or []) else ak[n % len(ak)]
        out[c["id"]] = {"cekim": c["id"], "set": s, "aksiyon": secilen, **({"sahne": b3["sahne"]} if b3.get("sahne") else {}), "sure_sn": float(c.get("sure_sn", 6.0)),
                        "tohum": tohum + i * 7919, "atmosfer": atmosfer, "ipucu": m[:300]}
    return {"surum": 1, "konu": plan.get("konu"), "atmosfer": atmosfer, "cozunurluk": plan.get("cozunurluk"),
            "fps": plan.get("fps"), "cekimler": out, "atlanan": atlanan, "tekrar": tekrar_raporu(out)}


def tekrar_raporu(cekimler: dict) -> dict:
    """Faz-77: 3D sahne tekrarı — (set, aksiyon) çifti başına çekim sayısı; aynı çift + aynı tohum = birebir tekrar."""
    ciftler: dict = {}
    for v in cekimler.values():
        ciftler.setdefault(f"{v['set']}/{v.get('aksiyon')}", []).append(v["tohum"])
    birebir = sum(len(t) - len(set(t)) for t in ciftler.values())
    toplam = len(cekimler)
    return {"cekim_3d": toplam, "farkli_set_aksiyon": len(ciftler), "birebir_tekrar": birebir,
            "en_cok_tekrar": max((len(t) for t in ciftler.values()), default=0),
            "dagilim": {k: len(t) for k, t in sorted(ciftler.items())}}


def yaz(klasor: Path, plan: dict, senaryo: dict | None, konu: dict | None) -> dict:
    """Planlama aşaması: yönlendirme tablosu + o anki mod. Tablo her zaman yazılır (planı değiştirmez)."""
    y = yonlendirme_plani(plan, senaryo, konu)
    y["mod"] = mod()
    (Path(klasor) / DOSYA).write_text(json.dumps(y, ensure_ascii=False, indent=1))
    return {"mod": y["mod"]["mod"], "neden": y["mod"]["neden"], "atmosfer": y["atmosfer"],
            "yonlendirilen": sorted(y["cekimler"]), "atlanan": y["atlanan"], "set_sayilari": {
                s: sum(1 for v in y["cekimler"].values() if v["set"] == s) for s in SET_ANAHTARLARI}}


def _tablo(plan_yolu: str, plan: dict) -> dict:
    p = Path(plan_yolu).parent / DOSYA
    if p.exists():
        return json.loads(p.read_text())
    sen = Path(plan_yolu).parent / "senaryo.json"
    return yonlendirme_plani(plan, json.loads(sen.read_text()) if sen.exists() else None)


def render_et(plan_yolu: str, plan: dict, cekim: dict, onbellek: bool = True) -> dict | None:
    """render.render kancası. None = bu çekim sahne yönetmenine gitmez (mevcut akış)."""
    md = mod()
    if md["mod"] not in ("final", "onizleme"):
        return None
    y = _tablo(plan_yolu, plan).get("cekimler", {}).get(cekim["id"])
    if not y:
        return None
    from motor import ayar
    from motor.sahne3d import render_blender
    profil = "final" if md["mod"] == "final" else "cpu_onizleme"
    ak = y.get("aksiyon")
    cikti = ayar.ONBELLEK / "sahne3d" / str(plan.get("konu")) / \
        f"{cekim['id']}_{y['set']}_{ak or 'v'}_{y['tohum']}_{profil}"   # önbellek: oturumlar arası (Drive) devam
    video = cikti / ("final.mp4" if profil == "final" else "olcekli.mp4")
    sonuc_yolu = cikti / "sonuc.json"
    W, H = (plan.get("cozunurluk") or [1080, 1920])
    fps = int(plan.get("fps") or 24)
    if onbellek and video.exists() and sonuc_yolu.exists():
        r = json.loads(sonuc_yolu.read_text())
        if r.get("durum") == "TAMAM":
            r["video"] = str(video)
            return _render_sozlesmesi(r, y, plan, True, 0.0, profil)
    t0 = time.time()
    k = dict(cikti=cikti, sure_sn=y["sure_sn"], tohum=y["tohum"], atmosfer=y["atmosfer"], ipucu=y.get("ipucu", ""),
             fps=fps, aksiyon=ak)
    if profil == "final":
        # GPU: Cycles (OptiX/CUDA aygıtı Blender içinde seçilir; 3aaf783 T4 ayarları) — EEVEE'nin başsız EGL riski yok
        motor = os.environ.get("MINI_DUNYA_SAHNE3D_MOTOR", "CYCLES")
        r = render_blender.calistir(y["set"], "final", cozunurluk=[W, H], motor_zorla=motor, **k)
    else:   # CPU önizleme: plan en-boy oranında küçük render → plan çözünürlüğü/fps'ine ölçeklenir (kurgu concat uyumu)
        kucuk = [240, 426] if H >= W else [426, 240]
        r = render_blender.calistir(y["set"], "cpu_onizleme", cozunurluk=kucuk, **k)
    kabul = ("TAMAM",) if profil == "final" else ("TAMAM", "QA_RED")   # final: QA kapısı aynen (sahte başarı yok)
    if r.get("durum") not in kabul or not r.get("video"):
        return {"durum": "HATA", "neden": f"sahne yönetmeni {profil} render başarısız (sessiz geri düşüş yok): "
                                          + hata_ozeti(r, cikti),
                "motor": "sahne3d", "sahne3d": {k: r.get(k) for k in ("durum", "asama", "hatalar", "son_satirlar", "qa",
                                                                       "sinif", "denemeler", "bitmis_kare",
                                                                       "toplam_kare", "log")}}
    if profil != "final":
        import subprocess
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", r["video"], "-vf",
                        f"scale={W}:{H}:flags=lanczos,fps={fps},format=yuv420p", "-t", f"{y['sure_sn']:.3f}",
                        "-c:v", "libx264", "-crf", "20",
                        "-preset", "veryfast", "-an", str(video)], check=True, timeout=600)
        r = dict(r, video=str(video), durum="TAMAM")
        sonuc_yolu.write_text(json.dumps(r, ensure_ascii=False, indent=1))
    return _render_sozlesmesi(r, y, plan, False, time.time() - t0, profil)


def hata_ozeti(r: dict, cikti: Path) -> str:
    """Faz-77c: başarısız render'ın GERÇEK nedeni tek satırda (eskiden yalnız 'başarısız' yazılıyordu; ayrıntı
    kayboluyordu). Bitmiş kare sayısı ve kalıcı klasör de yazılır: aynı komut yeniden çalışınca oradan devam eder."""
    p = [f"durum={r.get('durum')}", f"aşama={r.get('asama')}"]
    if r.get("sinif"):
        p.append(f"sınıf={r['sinif']}")
    if r.get("toplam_kare"):
        p.append(f"bitmiş kare {r.get('bitmis_kare')}/{r['toplam_kare']} (korundu)")
    if r.get("denemeler"):
        p.append(f"{len(r['denemeler'])} deneme")
    h = r.get("hatalar") or (r.get("qa") or {}).get("hatalar") or []
    if h:
        p.append("hatalar: " + "; ".join(str(x) for x in h[:4]))
    if r.get("son_satirlar"):
        p.append("son satırlar: " + " | ".join(str(x) for x in r["son_satirlar"][-3:]))
    p.append(f"klasör: {cikti}")
    return " · ".join(p)


def _render_sozlesmesi(r: dict, y: dict, plan: dict, onbellekten: bool, sn: float, profil: str = "final") -> dict:
    kare = len(r.get("kareler", []))
    return {"durum": "TAMAM", "video": r["video"], "motor": "sahne3d", "onbellekten": onbellekten,
            "kalite": "final" if profil == "final" else "cpu_onizleme (yayın kalitesi değil)",
            "sahne3d": {"set": y["set"], "aksiyon": y.get("aksiyon"), "atmosfer": r.get("atmosfer"),
                        "rapor": r.get("rapor"), "profil": profil},
            "olculen": {"kare": kare, "uretilen_kare": kare, "render_sn": round(sn, 1),
                        "kare_basina_sn_acilis_dahil": round(sn / max(1, kare), 3), "render_tepe_bellek_gb": None,
                        "karakter": None, "cevre_varligi": None,
                        "cozunurluk": "x".join(str(v) for v in plan.get("cozunurluk", []))}}
