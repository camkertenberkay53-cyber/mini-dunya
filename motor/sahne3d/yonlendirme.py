"""Faz-76C — Ana üretim hattı ↔ Çok Modlu 3D Sahne Yönetmeni yönlendirmesi.

Korunan plan_denetim.py ve çekim planı DEĞİŞMEZ: yönlendirme planın yanına ayrı bir tablo olarak yazılır
(<iş klasörü>/sahne3d_yonlendirme.json) ve render anında okunur.

* sahne_sinifi(metin): savaş/meydan → acik_arazi, kuşatma/sur → kale_surlari, saray/taht/divan → saray_salonu, deniz/donanma/gemi → deniz_savasi (Faz-76E).
* mod(): 'final' yalnız GPU üretimi etkinken — MINI_DUNYA_SAHNE3D=final ya da (varsayılan 'otomatik' ve GPU + Blender
  var ve test ortamı değil). CPU önizleme/test ortamında 'kapali' → mevcut hızlı akış (2.5D/harita/…) aynen sürer.
* yonlendirme_plani(plan, senaryo, konu): çekim başına set/aksiyon/tohum; atmosfer profili video başına bir kez
  (senaryodaki iklim/yer ipucu → profil; yoksa tohum) — aynı videoda tutarlı, videolar arasında çeşitli.
* render_et(plan_yolu, plan, cekim): mod 'final' ve çekim yönlendirilmişse sahne yönetmeniyle final render
  (plan çözünürlüğü/fps'i ile) yapar ve render.render sözleşmesinde sonuç döndürür; hata = HATA (sessiz geri düşüş YOK).
  Mod kapalıysa ya da çekim yönlendirilmemişse None → render.render eski yoldan devam eder."""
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


def _pytest() -> bool:
    return "PYTEST_CURRENT_TEST" in os.environ


def blender_var() -> bool:
    return bool(os.environ.get("MINI_DUNYA_BLENDER")) or importlib.util.find_spec("bpy") is not None


def mod() -> dict:
    """{'mod': 'final' | 'kapali', 'neden': …}. Varsayılan 'otomatik': GPU + Blender varsa ve test değilse final."""
    istek = (os.environ.get("MINI_DUNYA_SAHNE3D") or "otomatik").strip().lower()
    if istek in ("kapali", "kapalı", "0", "hayir"):
        return {"mod": "kapali", "neden": "MINI_DUNYA_SAHNE3D=kapali"}
    if istek == "final":
        if not blender_var():
            return {"mod": "kapali", "neden": "final istendi ama Blender yok (MINI_DUNYA_BLENDER / bpy)"}
        return {"mod": "final", "neden": "MINI_DUNYA_SAHNE3D=final"}
    if _pytest():
        return {"mod": "kapali", "neden": "test ortamı (otomatik mod GPU aramaz)"}
    from motor.sahne3d import final_cli
    g = final_cli.gpu_var()
    if g.get("var") and blender_var():
        return {"mod": "final", "neden": f"otomatik: GPU ({g.get('ad', g.get('tur'))}) + Blender"}
    return {"mod": "kapali", "neden": "otomatik: GPU yok → CPU hızlı akış"}


def _metinler(senaryo: dict | None) -> dict:
    return {c["id"]: c.get("metin", "") for c in (senaryo or {}).get("cumleler", [])}


def yonlendirme_plani(plan: dict, senaryo: dict | None = None, konu: dict | None = None,
                      tohum: int | None = None, gecmis: list | tuple = ()) -> dict:
    from motor.sahne3d import cesitlilik
    tohum = int(plan.get("tohum", 7) if tohum is None else tohum)
    metin = _metinler(senaryo)
    tum = " ".join([str((konu or {}).get("baslik", "")), str((konu or {}).get("kimlik", plan.get("konu", ""))),
                    *metin.values()])
    atmosfer = cesitlilik.profil_sec(tohum, tum, gecmis)
    out, atlanan = {}, []
    for i, c in enumerate(plan.get("cekimler", [])):
        if c.get("tur") not in UYGUN_TURLER:
            atlanan.append({"cekim": c.get("id"), "neden": f"tür {c.get('tur')}"})
            continue
        m = " ".join(metin.get(x, "") for x in c.get("cumleler", [])) or " ".join(str(x) for x in c.get("notlar", []))
        s = sahne_sinifi(m)
        if s is None:
            atlanan.append({"cekim": c.get("id"), "neden": "savaş/kuşatma/saray sahnesi değil"})
            continue
        out[c["id"]] = {"cekim": c["id"], "set": s, "sure_sn": float(c.get("sure_sn", 6.0)), "tohum": tohum + i,
                        "atmosfer": atmosfer, "ipucu": m[:300]}
    return {"surum": 1, "konu": plan.get("konu"), "atmosfer": atmosfer, "cozunurluk": plan.get("cozunurluk"),
            "fps": plan.get("fps"), "cekimler": out, "atlanan": atlanan}


def yaz(klasor: Path, plan: dict, senaryo: dict | None, konu: dict | None) -> dict:
    """Planlama aşaması: yönlendirme tablosu + o anki mod. Tablo her zaman yazılır (planı değiştirmez)."""
    y = yonlendirme_plani(plan, senaryo, konu)
    y["mod"] = mod()
    (Path(klasor) / DOSYA).write_text(json.dumps(y, ensure_ascii=False, indent=1))
    return {"mod": y["mod"]["mod"], "neden": y["mod"]["neden"], "atmosfer": y["atmosfer"],
            "yonlendirilen": sorted(y["cekimler"]), "set_sayilari": {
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
    if md["mod"] != "final":
        return None
    y = _tablo(plan_yolu, plan).get("cekimler", {}).get(cekim["id"])
    if not y:
        return None
    from motor import ayar
    from motor.sahne3d import render_blender
    cikti = ayar.ONBELLEK / "sahne3d" / str(plan.get("konu")) / f"{cekim['id']}_{y['set']}_{y['tohum']}"
    video = cikti / "final.mp4"
    sonuc_yolu = cikti / "sonuc.json"
    if onbellek and video.exists() and sonuc_yolu.exists():
        r = json.loads(sonuc_yolu.read_text())
        if r.get("durum") == "TAMAM":
            return _render_sozlesmesi(r, y, plan, True, 0.0)
    t0 = time.time()
    r = render_blender.calistir(y["set"], "final", cikti=cikti, sure_sn=y["sure_sn"], tohum=y["tohum"],
                                atmosfer=y["atmosfer"], ipucu=y.get("ipucu", ""), cozunurluk=plan.get("cozunurluk"),
                                fps=int(plan.get("fps") or 24))
    if r.get("durum") != "TAMAM":
        return {"durum": "HATA", "neden": "sahne yönetmeni final render başarısız (sessiz geri düşüş yok)",
                "motor": "sahne3d", "sahne3d": {k: r.get(k) for k in ("durum", "asama", "hatalar", "son_satirlar", "qa")}}
    return _render_sozlesmesi(r, y, plan, False, time.time() - t0)


def _render_sozlesmesi(r: dict, y: dict, plan: dict, onbellekten: bool, sn: float) -> dict:
    kare = len(r.get("kareler", []))
    return {"durum": "TAMAM", "video": r["video"], "motor": "sahne3d", "onbellekten": onbellekten,
            "sahne3d": {"set": y["set"], "atmosfer": r.get("atmosfer"), "rapor": r.get("rapor")},
            "olculen": {"kare": kare, "uretilen_kare": kare, "render_sn": round(sn, 1),
                        "kare_basina_sn_acilis_dahil": round(sn / max(1, kare), 3), "render_tepe_bellek_gb": None,
                        "karakter": None, "cevre_varligi": None,
                        "cozunurluk": "x".join(str(v) for v in plan.get("cozunurluk", []))}}
