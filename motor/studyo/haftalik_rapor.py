"""Faz-92 — haftalık kanal raporu: son 7 günde yayınlanan her video için izlenme, beğeni, yorum, (izin varsa)
ortalama izlenme yüzdesi / süresi / kazanılan abone ve üretim maliyeti. Maliyet 'yayin-durumu' dalındaki durum
dosyalarından (yayin_isi 'maliyet' alanı), istatistikler YouTube Data API'den (videos?part=statistics) okunur.
YouTube Analytics API (yt-analytics.readonly) izni yoksa o sütunlar '—' kalır, rapor yine çıkar.

Çıktı: Markdown (GITHUB_STEP_SUMMARY) + yayin/haftalik_rapor.json (son 12 hafta; durum dalına yazılır).
    python3 -m motor.studyo.haftalik_rapor [--gun 7] [--durum yayin/durum.json ...]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

from motor.studyo import youtube_yukle as yt

ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"


def _zaman(v: dict) -> datetime | None:
    for k in ("publishAt", "guncelleme"):
        if v.get(k):
            try:
                return datetime.fromisoformat(str(v[k]).replace("Z", "+00:00"))
            except ValueError:
                pass
    return None


def videolar(durumlar: dict[str, dict], simdi: datetime, gun: int) -> list[dict]:
    """Son `gun` günde yayınlanmış (yayın zamanı geçmiş) yüklenen videolar."""
    out = []
    for kanal, d in durumlar.items():
        for kimlik, v in d.items():
            z = _zaman(v)
            if v.get("durum") == "yuklendi" and v.get("video_id") and z and simdi - timedelta(days=gun) <= z <= simdi:
                m = v.get("maliyet") or {}
                out.append({"kanal": kanal, "kimlik": kimlik, "video_id": v["video_id"], "url": v.get("url"),
                            "bicim": "uzun" if kimlik.startswith("u-") else "shorts", "tarz": v.get("tarz") or "",
                            "yayin": z.astimezone(timezone(timedelta(hours=3))).strftime("%d.%m %H:%M"),
                            # Faz-129: aynı videonun başarısız denemelerinin parası da (bosa_tl) maliyetine eklenir
                            "maliyet_tl": (round(float(m.get("tl") or 0) + float(v.get("bosa_tl") or 0), 2)
                                           if m.get("tl") is not None or v.get("bosa_tl") else None),
                            "ozgunluk": v.get("ozgunluk_puani")})   # Faz-138: görsel özgünlük puanı
    return sorted(out, key=lambda x: x["yayin"])


def istatistik(ids: list[str], istek, token: str) -> dict:
    out = {}
    for i in range(0, len(ids), 50):
        d = istek("GET", f"{yt.API}/videos?part=statistics&id={','.join(ids[i:i + 50])}", token)
        for it in d.get("items", []):
            s = it.get("statistics", {})
            out[it["id"]] = {k: int(s.get(k, 0)) for k in ("viewCount", "likeCount", "commentCount")}
    return out


def analitik(ids: list[str], bas: str, son: str, istek, token: str) -> tuple[dict, str | None]:
    """Analytics API — izin yoksa ({}, neden)."""
    if not ids:
        return {}, None
    q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": bas, "endDate": son, "dimensions": "video",
                                "metrics": "views,averageViewDuration,averageViewPercentage,subscribersGained",
                                "filters": "video==" + ",".join(ids[:200])})
    try:
        d = istek("GET", f"{ANALYTICS}?{q}", token)
    except yt.YuklemeHatasi as e:
        return {}, str(e)[:160]
    basl = [c["name"] for c in d.get("columnHeaders", [])]
    return {r[0]: dict(zip(basl, r)) for r in d.get("rows", [])}, None


def _s(x, bicim="{:,}"):
    return "—" if x is None else bicim.format(x).replace(",", ".")


def markdown(satirlar: list[dict], ozet: dict, uyari: str | None) -> str:
    m = [f"# Haftalık kanal raporu ({ozet['bas']} – {ozet['son']})", "",
         f"**{ozet['video']} video · {_s(ozet['izlenme'])} izlenme · {_s(ozet['abone'])} yeni abone · "
         f"maliyet {_s(ozet['maliyet_tl'], '{:.1f}')} TL**"
         + (f" · görsel özgünlük ort. **{ozet['ozgunluk_ort']}/100**" if ozet.get("ozgunluk_ort") is not None else ""), "",
         "| Yayın | Kanal | Biçim | Tarz | İzlenme | Ort. izlenme % | Ort. süre (sn) | Beğeni | Yorum | Abone | Maliyet (TL) | Video |",
         "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in satirlar:
        m.append(f"| {r['yayin']} | {r['kanal']} | {r['bicim']} | {r['tarz']} | {_s(r.get('izlenme'))} | "
                 f"{_s(r.get('izlenme_yuzde'), '{:.0f}')} | {_s(r.get('ort_sure'))} | {_s(r.get('begeni'))} | "
                 f"{_s(r.get('yorum'))} | {_s(r.get('abone'))} | {_s(r.get('maliyet_tl'), '{:.1f}')} | "
                 f"[{r['kimlik'][13:] or r['kimlik']}]({r['url']}) |")
    if ozet.get("en_iyi"):
        m += ["", f"En çok izlenen: **{ozet['en_iyi']}** · İzlenme başına maliyet: "
                  f"{_s(ozet.get('izlenme_basi_kurus'), '{:.1f}')} kuruş"]
    if uyari:
        m += ["", f"> Ortalama izlenme %, süre ve abone sütunları için YouTube Analytics izni gerekli ({uyari})."]
    return "\n".join(m) + "\n"


def rapor(durumlar: dict[str, dict], istek=None, simdi: datetime | None = None, gun: int = 7) -> tuple[str, dict]:
    istek = istek or yt._istek
    simdi = simdi or datetime.now(timezone.utc)
    vs = videolar(durumlar, simdi, gun)
    ids = [v["video_id"] for v in vs]
    bas, son = (simdi - timedelta(days=gun)).date().isoformat(), simdi.date().isoformat()
    st, an, uyari = {}, {}, None
    if ids and yt.kimlik_var():
        token = yt.erisim_jetonu(istek)
        st = istatistik(ids, istek, token)
        an, uyari = analitik(ids, bas, son, istek, token)
    elif ids:
        uyari = "YouTube kimliği yok"
    for v in vs:
        s, a = st.get(v["video_id"], {}), an.get(v["video_id"], {})
        v.update(izlenme=s.get("viewCount"), begeni=s.get("likeCount"), yorum=s.get("commentCount"),
                 izlenme_yuzde=a.get("averageViewPercentage"), ort_sure=a.get("averageViewDuration"),
                 abone=a.get("subscribersGained"))
    izl = sum(v["izlenme"] or 0 for v in vs)
    mal = sum(v["maliyet_tl"] or 0 for v in vs)
    en = max(vs, key=lambda v: v["izlenme"] or 0, default=None)
    ozet = {"bas": bas, "son": son, "video": len(vs), "izlenme": izl, "maliyet_tl": round(mal, 2),
            "abone": sum(v["abone"] or 0 for v in vs) if an else None,
            "en_iyi": en["kimlik"] if en and en["izlenme"] else None,
            "izlenme_basi_kurus": round(mal * 100 / izl, 2) if izl else None}
    oz_ = [v["ozgunluk"] for v in vs if v.get("ozgunluk") is not None]   # Faz-138
    ozet["ozgunluk_ort"] = round(sum(oz_) / len(oz_)) if oz_ else None
    return markdown(vs, ozet, uyari), {"ozet": ozet, "videolar": vs, "uyari": uyari}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=7)
    ap.add_argument("--durum", nargs="*", default=["tr=yayin/durum.json", "en=yayin/durum_en.json", "yo=yayin/durum_yo.json"])
    ap.add_argument("--cikti", default="yayin/haftalik_rapor.json")
    a = ap.parse_args(argv)
    durumlar = {}
    for x in a.durum:
        kanal, _, yol = x.partition("=")
        if Path(yol).is_file():
            durumlar[kanal] = json.loads(Path(yol).read_text(encoding="utf-8"))
    md, veri = rapor(durumlar, gun=a.gun)
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(md)
    cikti = Path(a.cikti)
    gecmis = json.loads(cikti.read_text(encoding="utf-8")) if cikti.is_file() else []
    gecmis = [g for g in gecmis if g.get("ozet", {}).get("son") != veri["ozet"]["son"]][-11:] + [veri]
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_text(json.dumps(gecmis, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
