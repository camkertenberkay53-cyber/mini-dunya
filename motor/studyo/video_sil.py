"""Faz-87b — yüklenmiş bir videoyu YouTube'dan siler ve görevini kuyruk durumundan çıkarır (yeniden üretilsin diye).

Kullanım (Actions, YouTube secret'larıyla): python3 -m motor.studyo.video_sil --video-id ID --gorev u-...
Yalnız kullanıcı açıkça istediğinde çalıştırılır (geri alınamaz). Görev durum dosyasından çıkarılınca otonom kuyruk
onu yeniden seçer ve baştan üretir.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from motor.studyo import yayin_isi
from motor.studyo import youtube_yukle as yy


def sil(video_id: str, gorev: str, durum_yolu: Path | None = None, istek=None) -> dict:
    istek = istek or yy._istek
    durum_yolu = Path(durum_yolu or os.environ.get("YAYIN_DURUM") or "yayin/durum.json")   # Faz-100: kanal başına
    r = {"video_id": video_id, "gorev": gorev}
    durum = json.loads(durum_yolu.read_text()) if durum_yolu.exists() else {}
    kayit = durum.get(gorev) or {}
    if kayit.get("url") and video_id not in kayit["url"]:
        return dict(r, durum="hata", neden=f"görevin videosu farklı: {kayit['url']} (yanlış video silinmesin)")
    token = yy.erisim_jetonu(istek)
    try:
        istek("DELETE", f"{yy.API}/videos?id={video_id}", token, tam=True)
        r["youtube"] = "silindi"
    except yy.YuklemeHatasi as e:
        if "HTTP 404" not in str(e):
            return dict(r, durum="hata", neden=f"silinemedi: {e}")
        r["youtube"] = "zaten yok"
    if gorev in durum:
        r["eski_kayit"] = durum.pop(gorev)
        durum_yolu.write_text(json.dumps(durum, ensure_ascii=False, indent=1))
        r["kuyruk"] = "görev durumdan çıkarıldı (yeniden üretilecek)"
    return dict(r, durum="tamam")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-id", required=True, help="tek kimlik ya da virgüllü liste (Faz-100)")
    ap.add_argument("--gorev", required=True, help="tek görev ya da video kimlikleriyle aynı sırada virgüllü liste")
    a = ap.parse_args(argv)
    vids = [x.strip() for x in a.video_id.split(",") if x.strip()]
    gorevler = [x.strip() for x in a.gorev.split(",") if x.strip()]
    if len(vids) != len(gorevler):
        print(json.dumps({"durum": "hata", "neden": "video ve görev sayısı farklı"}, ensure_ascii=False))
        return 1
    sonuc = [sil(v, g) for v, g in zip(vids, gorevler)]
    r = {"durum": "tamam" if all(x["durum"] == "tamam" for x in sonuc) else "hata", "videolar": sonuc}
    if any("kuyruk" in x for x in sonuc):
        r["durum_dali"] = yayin_isi.durum_yaz(mesaj=f"video silindi: {', '.join(gorevler)}")
    print(json.dumps(r, ensure_ascii=False))
    Path("video_sil.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["durum"] == "tamam" else 1


if __name__ == "__main__":
    sys.exit(main())
