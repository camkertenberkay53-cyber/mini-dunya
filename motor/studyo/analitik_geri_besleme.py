"""Faz-68 — YouTube Analytics geri besleme döngüsü.

Haftalık: son videoların izlenme ve izleyici tutma verisi (YouTube Analytics API v2 'reports.query'; yoksa Data API v3
'videos.list' istatistikleri) → kanal_performans_ozeti.json. Senaryo istemine yalnız ÖZET enjekte edilir: en çok
izlenen videoların kanca cümleleri ve ortalama izlenme oranı (kalıp; konu kopyası değil). Kimlik bilgisi
(YOUTUBE_CLIENT_ID / _SECRET / _REFRESH_TOKEN) yoksa sessizce atlanır ve özet 'atlandi' durumunu yazar.

python3 -m motor.studyo.analitik_geri_besleme [--cikti kanal_performans_ozeti.json] [--gun 28]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from motor.studyo import youtube_yukle as yt

ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
VARSAYILAN = Path(os.environ.get("KANAL_PERFORMANS_OZETI") or "yayin/kanal_performans_ozeti.json")


def _videolar(istek, token: str, kayitlar: list[dict]) -> dict:
    ids = [k["video_id"] for k in kayitlar if k.get("video_id")][:50]
    if not ids:
        return {}
    d = istek("GET", f"{yt.API}/videos?part=statistics,snippet&id={','.join(ids)}", token)
    return {v["id"]: v for v in d.get("items", [])}


def ozet_kur(kayitlar: list[dict], istek=None, gun: int = 28, bugun: date | None = None) -> dict:
    """kayitlar: yayın durumu girdileri ({video_id, konu, mod, kanca}). Dönüş: kanal_performans_ozeti."""
    istek = istek or yt._istek
    if not yt.kimlik_var():
        return {"durum": "atlandi", "neden": "YouTube kimlik bilgileri tanımlı değil", "videolar": []}
    token = yt.erisim_jetonu(istek)
    bugun = bugun or date.today()
    v = _videolar(istek, token, kayitlar)
    tutma = {}
    try:
        ids = ",".join(v)
        if ids:
            r = istek("GET", f"{ANALYTICS}?ids=channel==MINE&startDate={bugun - timedelta(days=gun)}&endDate={bugun}"
                             f"&metrics=views,averageViewPercentage,averageViewDuration&dimensions=video&filters=video=={ids}",
                      token)
            for satir in r.get("rows") or []:
                tutma[satir[0]] = {"izlenme": satir[1], "ort_izlenme_yuzde": satir[2], "ort_izlenme_sn": satir[3]}
    except yt.YuklemeHatasi as e:   # Analytics kapsamı yoksa Data API istatistikleri yeter
        tutma = {"_hata": str(e)[:160]}
    videolar = []
    for k in kayitlar:
        x = v.get(k.get("video_id"))
        if not x:
            continue
        t = tutma.get(x["id"], {}) if isinstance(tutma, dict) else {}
        videolar.append({"video_id": x["id"], "konu": k.get("konu") or k.get("gercek_konu") or (k.get("kimlik") or "")[13:] or None,
                         "mod": k.get("mod") or ({"s": "shorts", "u": "uzun"}.get((k.get("kimlik") or " ")[0])),
                         "tema": k.get("tema"), "kanca": k.get("kanca"),
                         "izlenme": int((x.get("statistics") or {}).get("viewCount", 0)),
                         "begeni": int((x.get("statistics") or {}).get("likeCount", 0)),
                         "ort_izlenme_yuzde": t.get("ort_izlenme_yuzde")})
    videolar.sort(key=lambda x: (-(x["ort_izlenme_yuzde"] or 0), -x["izlenme"]))
    return {"durum": "tamam", "tarih": str(bugun), "gun": gun, "videolar": videolar, "temalar": tema_puanlari(videolar),
            "en_iyi_kancalar": [x["kanca"] for x in videolar if x.get("kanca")][:3],
            "ort_izlenme_yuzde": (round(sum(x["ort_izlenme_yuzde"] or 0 for x in videolar) / len(videolar), 1)
                                  if videolar else None),
            **({"analytics_hatasi": tutma["_hata"]} if isinstance(tutma, dict) and "_hata" in tutma else {})}


def tema_puanlari(videolar: list[dict], en_az: int = 2) -> dict:
    """Faz-123: Shorts temalarının başarısı — tema başına ortalama izlenme (en az en_az video). Kuyruk, günün ikinci
    Shorts'unda en iyi temayı seçer."""
    gr: dict[str, list] = {}
    for v in videolar:
        if v.get("tema") and v.get("mod") == "shorts":
            gr.setdefault(v["tema"], []).append(v)
    out = {}
    for t, vs in gr.items():
        if len(vs) < en_az:
            continue
        yz = [v["ort_izlenme_yuzde"] for v in vs if v.get("ort_izlenme_yuzde") is not None]
        out[t] = {"adet": len(vs), "ort_izlenme": round(sum(v["izlenme"] for v in vs) / len(vs), 1),
                  "ort_izlenme_yuzde": round(sum(yz) / len(yz), 1) if yz else None}
    return out


def kayitlari_hazirla(durum: dict, havuz: dict | None) -> list[dict]:
    """Durum girdilerine kimlik ve tema (konu havuzundaki kategori) eklenir."""
    from motor.studyo import kuyruk_yoneticisi as kq
    out = []
    for k, v in durum.items():
        x = dict(v, kimlik=k)
        if havuz and k[:2] in ("s-", "u-") and len(k) > 13:
            x["tema"] = kq.kategori(havuz, "shorts" if k[0] == "s" else "uzun", k[13:])
        out.append(x)
    return out


def istem_kurali(yol: Path | None = None) -> str:
    """Özet dosyası varsa (ve 'tamam' ise) senaryo istemine eklenen kısa satır; yoksa boş (istem değişmez)."""
    p = Path(yol or os.environ.get("KANAL_PERFORMANS_OZETI") or "")
    if not str(p) or not p.is_file():
        return ""
    try:
        o = json.loads(p.read_text())
    except ValueError:
        return ""
    if o.get("durum") != "tamam" or not o.get("en_iyi_kancalar"):
        return ""
    return ("\nKANAL GERİ BESLEMESİ (son videolar; konu kopyalama, yalnız kalıp): en çok izlenen kancalar — "
            + " | ".join(f"“{k}”" for k in o["en_iyi_kancalar"][:3])
            + (f"; ortalama izlenme oranı %{o['ort_izlenme_yuzde']}" if o.get("ort_izlenme_yuzde") else "")
            + ". Benzer merak yapısı kur; aynı cümleyi kullanma.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--durum", default="yayin/durum.json")
    ap.add_argument("--cikti", default=str(VARSAYILAN))
    ap.add_argument("--gun", type=int, default=28)
    ap.add_argument("--havuz", default=os.environ.get("KONU_HAVUZU") or "konu_havuzu.yaml")
    a = ap.parse_args(argv)
    d = Path(a.durum)
    havuz = None
    try:
        from motor.studyo import kuyruk_yoneticisi as kq
        havuz = kq.havuz_oku(Path(a.havuz)) if Path(a.havuz).exists() else None
    except Exception:   # noqa: BLE001
        havuz = None
    kayitlar = kayitlari_hazirla(json.loads(d.read_text()) if d.exists() else {}, havuz)
    try:
        o = ozet_kur(kayitlar, gun=a.gun)
    except yt.YuklemeHatasi as e:
        o = {"durum": "hata", "neden": str(e)[:300], "videolar": []}
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    Path(a.cikti).write_text(json.dumps(o, ensure_ascii=False, indent=1))
    print(json.dumps({x: o.get(x) for x in ("durum", "neden", "ort_izlenme_yuzde")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
