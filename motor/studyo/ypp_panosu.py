"""Faz-125 — Patron panosu: kanalların para kazanma (YPP) hedefine uzaklığı, haftalık gidişat ve otomatik yönetim
kararları. Her pazartesi kanal başına: abone, 90 günlük Shorts izlenmesi, 365 günlük uzun video izlenme saati,
90 günlük yükleme sayısı (YouTube Data + Analytics API, kanalın kendi jetonuyla). Geçmiş 'yayin/ypp_panosu.json'
(durum dalı); rapor Markdown (koşu özeti + 'Patron panosu' konusu).

Eşikler (YouTube, Ağustos 2026 duyurusu; yeni başvuranlar için 1 Şubat 2027'de iki katına çıkar):
  - Genişletilmiş YPP (bağış/üyelik; reklam YOK): 500 abone + 90 günde 3 yükleme + (3.000 saat | 3M Shorts/90 gün)
  - Tam YPP (reklam geliri): 1.000 abone + (4.000 saat | 10M Shorts/90 gün); 2027-02-01'den sonra 8.000 saat | 20M

    python3 -m motor.studyo.ypp_panosu --kanal tr --kanal-id UC… --durum yayin/durum.json [--rapor rapor.md]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from motor.studyo import youtube_yukle as yt

ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
GECMIS = Path(os.environ.get("YPP_PANOSU") or "yayin/ypp_panosu.json")
YENI_KURAL = date(2027, 2, 1)


def esikler(gun: date) -> dict:
    tam = (8000, 20_000_000) if gun >= YENI_KURAL else (4000, 10_000_000)
    return {"genis": {"abone": 500, "yukleme_90": 3, "saat": 3000, "shorts_90": 3_000_000},
            "tam": {"abone": 1000, "saat": tam[0], "shorts_90": tam[1]}}


def _analitik(istek, token, bas: date, son: date, metrik: str) -> dict:
    q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": str(bas), "endDate": str(son),
                                "metrics": metrik, "dimensions": "creatorContentType"})
    d = istek("GET", f"{ANALYTICS}?{q}", token)
    return {str(r[0]).upper(): r[1] for r in d.get("rows") or []}


def olc(kanal_id: str, durum: dict, istek=None, bugun: date | None = None) -> dict:
    """Kanalın bugünkü ölçümü. Analytics izni yoksa ilgili alanlar None, 'uyari' dolu."""
    istek = istek or yt._istek
    bugun = bugun or date.today()
    token = yt.erisim_jetonu(istek)
    c = istek("GET", f"{yt.API}/channels?part=statistics&id={kanal_id}", token)
    st = ((c.get("items") or [{}])[0]).get("statistics") or {}
    out = {"tarih": str(bugun), "abone": int(st["subscriberCount"]) if st.get("subscriberCount") else None,
           "toplam_izlenme": int(st.get("viewCount") or 0), "video": int(st.get("videoCount") or 0),
           "shorts_90": None, "uzun_saat_365": None, "uyari": None}
    sinir = datetime.combine(bugun - timedelta(days=90), datetime.min.time(), timezone.utc)
    out["yukleme_90"] = sum(1 for v in durum.values() if v.get("durum") == "yuklendi" and v.get("video_id")
                            and _zaman(v) and _zaman(v) >= sinir)
    uzun = [v["video_id"] for k, v in sorted(durum.items()) if k.startswith("u-") and v.get("video_id")][-4:]
    if uzun:
        d = istek("GET", f"{yt.API}/videos?part=statistics&id={','.join(uzun)}", token)
        out["son_uzun_izlenme"] = [int((x.get("statistics") or {}).get("viewCount", 0)) for x in d.get("items") or []]
    try:
        v90 = _analitik(istek, token, bugun - timedelta(days=90), bugun, "views")
        out["shorts_90"] = int(v90.get("SHORTS") or 0)
        d365 = _analitik(istek, token, bugun - timedelta(days=365), bugun, "estimatedMinutesWatched")
        out["uzun_saat_365"] = round(float(d365.get("VIDEO_ON_DEMAND") or d365.get("VIDEOONDEMAND") or 0) / 60, 1)
    except yt.YuklemeHatasi as e:
        out["uyari"] = f"Analytics izni/verisi yok: {str(e)[:120]}"
    return out


def _zaman(v: dict) -> datetime | None:
    for k in ("publishAt", "guncelleme"):
        try:
            t = datetime.fromisoformat(str(v.get(k)).replace("Z", "+00:00"))
            return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def ilerleme(o: dict, gun: date) -> dict:
    """Her hedef için yüzde: abone ve en iyi rota (saat ya da Shorts)."""
    e = esikler(gun)
    out = {}
    for ad, h in e.items():
        ab = (o.get("abone") or 0) / h["abone"]
        rota = max((o.get("uzun_saat_365") or 0) / h["saat"], (o.get("shorts_90") or 0) / h["shorts_90"])
        out[ad] = {"abone_yuzde": round(100 * ab, 1), "rota_yuzde": round(100 * rota, 1),
                   "hazir": ab >= 1 and rota >= 1 and o.get("yukleme_90", 99) >= h.get("yukleme_90", 0)}
    return out


def tahmin(gecmis: list[dict], hedef_abone: int) -> int | None:
    """Son 4 haftanın abone artış hızıyla hedefe kaç hafta (artış yoksa None)."""
    g = [x for x in gecmis if x.get("abone") is not None][-5:]
    if len(g) < 2:
        return None
    hafta = max(1, (date.fromisoformat(g[-1]["tarih"]) - date.fromisoformat(g[0]["tarih"])).days / 7)
    hiz = (g[-1]["abone"] - g[0]["abone"]) / hafta
    if hiz <= 0:
        return None
    return max(0, int(-(-(hedef_abone - g[-1]["abone"]) // hiz)))


def kararlar(kanal: str, o: dict, durum: dict, gecmis: list[dict]) -> list[str]:
    """Otomatik yönetim önerileri (kural tabanlı; veri arttıkça keskinleşir)."""
    k = []
    uzun = o.get("son_uzun_izlenme") or []
    if len(uzun) >= 2 and max(uzun) < 50:
        k.append("Uzun videolar 50 izlenmenin altında: uzun video sıklığını düşür, bütçeyi Shorts'a kaydır.")
    if len(gecmis) >= 2 and gecmis[-2].get("shorts_90") and o.get("shorts_90") is not None:
        d = (o["shorts_90"] - gecmis[-2]["shorts_90"]) / max(1, gecmis[-2]["shorts_90"])
        if d < -0.1:
            k.append(f"90 günlük Shorts izlenmesi %{-d * 100:.0f} düştü: tema ve kanca puanlarını gözden geçir.")
    hata = sum(1 for v in durum.values() if v.get("durum") == "hata")
    if hata >= 3:
        k.append(f"{hata} görev hata durumunda: üretim hattını incele (boşa maliyet).")
    if o.get("uyari"):
        k.append("Analytics izni eksik: Shorts/izlenme saati ölçülemiyor — kanal jetonu yt-analytics.readonly ile "
                 "yenilenmeli.")
    return k


def _s(x) -> str:
    if x is None:
        return "—"
    return f"{x:,}".replace(",", ".") if isinstance(x, int) else str(x)


def _hf(x) -> str:
    return "—" if x is None else f"{x} hf"


def markdown(rapor: dict) -> str:
    m = [f"## 📊 Patron panosu — {rapor['tarih']}", ""]
    e = esikler(date.fromisoformat(rapor["tarih"]))
    m += [f"Hedef 1 (genişletilmiş YPP, bağış/üyelik): {e['genis']['abone']} abone + {e['genis']['saat']:,} saat "
          f"ya da {e['genis']['shorts_90'] / 1e6:.0f}M Shorts/90 gün.",
          f"Hedef 2 (tam YPP, reklam): {e['tam']['abone']:,} abone + {e['tam']['saat']:,} saat ya da "
          f"{e['tam']['shorts_90'] / 1e6:.0f}M Shorts/90 gün"
          + (" (1 Şubat 2027'den sonra başvuruda 8.000 saat / 20M)." if date.fromisoformat(rapor["tarih"]) < YENI_KURAL
             else "."), "",
          "| Kanal | Abone | Shorts (90 g) | Uzun saat (365 g) | Yükleme (90 g) | Hedef 1 | Hedef 2 | 500'e | 1000'e |",
          "|---|---|---|---|---|---|---|---|---|"]
    for kn, r in rapor["kanallar"].items():
        o, p = r["olcum"], r["ilerleme"]
        m.append(" | ".join(["", kn, _s(o.get("abone")), _s(o.get("shorts_90")), _s(o.get("uzun_saat_365")),
                             _s(o.get("yukleme_90")),
                             f"abone %{p['genis']['abone_yuzde']} · rota %{p['genis']['rota_yuzde']}",
                             f"abone %{p['tam']['abone_yuzde']} · rota %{p['tam']['rota_yuzde']}",
                             _hf(r["tahmin_500"]), _hf(r["tahmin_1000"]), ""]).strip())
    for kn, r in rapor["kanallar"].items():
        if r["kararlar"]:
            m += ["", f"**{kn} — yönetim kararları:**"] + [f"- {x}" for x in r["kararlar"]]
    return "\n".join(m) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kanal", required=True)
    ap.add_argument("--kanal-id", required=True)
    ap.add_argument("--durum", required=True)
    ap.add_argument("--gecmis", default=str(GECMIS))
    ap.add_argument("--rapor")
    a = ap.parse_args(argv)
    gp = Path(a.gecmis)
    tum = json.loads(gp.read_text()) if gp.exists() else {}
    dp = Path(a.durum)
    durum = json.loads(dp.read_text()) if dp.exists() else {}
    bugun = date.today()
    try:
        o = olc(a.kanal_id, durum, bugun=bugun)
    except yt.YuklemeHatasi as e:
        o = {"tarih": str(bugun), "abone": None, "shorts_90": None, "uzun_saat_365": None, "yukleme_90": None,
             "uyari": f"ölçüm yapılamadı: {str(e)[:160]}"}
    gecmis = [x for x in tum.get(a.kanal, []) if x.get("tarih") != o["tarih"]] + [o]
    tum[a.kanal] = gecmis[-60:]
    gp.parent.mkdir(parents=True, exist_ok=True)
    gp.write_text(json.dumps(tum, ensure_ascii=False, indent=1))
    r = {"olcum": o, "ilerleme": ilerleme(o, bugun), "tahmin_500": tahmin(gecmis, 500),
         "tahmin_1000": tahmin(gecmis, 1000), "kararlar": kararlar(a.kanal, o, durum, gecmis)}
    if a.rapor:   # kanallar tek rapor dosyasında birikir
        rp = Path(a.rapor)
        tum_r = json.loads(rp.read_text()) if rp.exists() else {"tarih": str(bugun), "kanallar": {}}
        tum_r["kanallar"][a.kanal] = r
        rp.write_text(json.dumps(tum_r, ensure_ascii=False, indent=1))
        Path(rp.with_suffix(".md")).write_text(markdown(tum_r))
    print(json.dumps({"kanal": a.kanal, **{k: o.get(k) for k in ("abone", "shorts_90", "uzun_saat_365", "uyari")}},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
