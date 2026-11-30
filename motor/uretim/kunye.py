"""Faz-74 — tarihî muharebe künyesi: kesin yıl/gün ve gerçek taraflar (kurallar/tarihi_kunye.yaml).

Konu künyedeki iyi bilinen bir muharebeyse araştırma kayıtlarından istatistikle çıkan yıl ya da taraflar bu künyeyle
düzeltilir; künyede olmayan (ya da açıkça yasaklanan) taraf eklenmez. Veri yalnız YAML'dadır. Senaryo
kapısı da muharebe adıyla aynı cümlede yanlış yıl ve yasak taraf adını yakalar. Deterministik; API yok."""
from __future__ import annotations

import re

from motor.uretim import veri


def _katla(s: str) -> str:
    return s.lower().translate(str.maketrans("çğıöşüâîûİ", "cgiosuaiui"))


def _sozcukler(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _katla(s or ""))


def kunyeler() -> dict:
    return veri.kural("tarihi_kunye").get("savaslar") or {}


def bul(*metinler: str) -> dict | None:
    """Konu başlığı/kimliği → künye (anahtar 'kimlik' eklenir) ya da None."""
    sz = [w for m in metinler for w in _sozcukler(m)]
    for kimlik, k in kunyeler().items():
        if any(w.startswith(e) for w in sz for e in k["eslesme"]):
            if k.get("zorunlu") and not any(w.startswith(z) for w in sz for z in k["zorunlu"]):
                continue
            return dict(k, kimlik=kimlik)
    return None


def tarih_metni(k: dict) -> str:
    from motor.uretim.konu_profili import _AYLAR_TR
    g = k.get("gun_ay")
    return (f"{g[0]} {_AYLAR_TR[g[1] - 1]} " if g else "") + (f"{k['yil']}" if k["yil"] > 0 else f"MÖ {-k['yil']}")


def taraf_adlari(k: dict) -> list[str]:
    s = veri.kural("konu_profili")["taraflar"]
    return [s[t]["ad"] for t in k["taraflar"] if t in s]


def kural_metni(konu: dict | str) -> str:
    """Senaryo istemine eklenecek künye kuralı ('' = künyesi olmayan konu)."""
    baslik = konu if isinstance(konu, str) else " ".join(str(konu.get(x) or "") for x in ("baslik", "kimlik"))
    k = bul(baslik)
    if not k:
        return ""
    s = veri.kural("konu_profili")["taraflar"]
    yasak = [s[t]["ad"] for t in k.get("yasak_taraflar", []) if t in s]
    return (f"TARİHÎ KÜNYE (kesin, değiştirme): {k['ad']} — {tarih_metni(k)}; taraflar yalnız "
            f"{' ve '.join(taraf_adlari(k))}." + (f" {', '.join(yasak)} bu muharebenin tarafı DEĞİLDİR; anma." if yasak else "")
            + " Muharebenin yılını farklı yazma.")


def senaryo_hatalari(s: dict, konu: dict) -> list[str]:
    """Muharebe adıyla aynı cümlede yanlış yıl; künyede yasak tarafın adı (kök eşleşmesi)."""
    k = bul(" ".join(str(konu.get(x) or "") for x in ("baslik", "kimlik")))
    if not k:
        return []
    sozluk = veri.kural("konu_profili")["taraflar"]
    h = []
    for c in s.get("cumleler") or []:
        n = c.get("niyet") or {}
        metin = " | ".join(x for x in (c.get("metin"), n.get("metin"), n.get("metin_katmani")) if isinstance(x, str))
        sz = _sozcukler(metin)   # anlatım + harita başlığı + ekran yazısı
        if any(w.startswith(e) for w in sz for e in k["eslesme"]) or n.get("tur") == "harita":
            for y in re.findall(r"\b(\d{3,4})\b", metin):
                if abs(int(y) - k["yil"]) <= 10 and int(y) != k["yil"]:
                    h.append(f"{c['id']}: {k['ad']} {k['yil']} yılındadır; cümlede {y} yazıyor — yılı düzelt")
        for t in k.get("yasak_taraflar", []):
            d = sozluk.get(t) or {}
            if any(w.startswith(r) for w in sz for r in d.get("kok", [])) or any(w in d.get("tam", []) for w in sz):
                h.append(f"{c['id']}: '{d.get('ad', t)}' {k['ad']}'nin tarafı değildir (taraflar: "
                         f"{', '.join(taraf_adlari(k))}) — kaldır")
    return h


TAKTIK_TURLERI = ("hilal", "kiskac", "kusatma")


def taktik(k: dict | None) -> dict | None:
    """Faz-75: muharebenin DOĞRULANMIŞ taktiği (hilal / kıskaç / kuşatma) ya da None. Künyede bulunmak taktiğin
    doğrulandığı anlamına gelmez: 'dogrulandi: true', bilinen tür, kazanan taraf (künye taraflarından) ve kaynak şart."""
    t = (k or {}).get("taktik")
    if not isinstance(t, dict) or t.get("dogrulandi") is not True or t.get("tur") not in TAKTIK_TURLERI:
        return None
    if not str(t.get("kaynak") or "").strip() or t.get("kazanan") not in (k.get("taraflar") or []):
        return None
    return dict(t)


_SAVAS_SOZCUKLERI = ("savas", "muharebe", "kusatma", "battle", "siege", "meydan")


def savas_konusu_mu(konu: dict | str) -> bool:
    """Faz-75b: konu bir savaş/muharebe/kuşatma mı? Künyede olan muharebe ya da başlık/kimlik/özette savaş sözcüğü."""
    metin = konu if isinstance(konu, str) else " ".join(str(konu.get(x) or "") for x in ("baslik", "kimlik", "ozet"))
    if bul(metin):
        return True
    return any(w.startswith(k) for w in _sozcukler(metin) for k in _SAVAS_SOZCUKLERI)


def harita_kurali(konu: dict) -> str:
    """Senaryo istemi (sinematik Shorts): savaş konusunda taktik harita cümlesi zorunlu; doğrulanmış taktik varsa
    harita çekimi çarpışma + kuşatma evrelerini birlikte gösterir."""
    if not savas_konusu_mu(konu):
        return ""
    return ("TAKTİK HARİTA ZORUNLU: bu bir savaş konusu; en az bir cümlenin niyeti 'harita' olmalı (ordular karşılaşırken "
            "ya da kuşatma anında). Harita olmadan senaryo reddedilir.")
