"""Faz-83 — yayın sağlık denetimi: aksama varsa kısa bir uyarı metni üretir (Otonom yayın bunu GitHub Issue olarak
açar/yorumlar; GitHub depo sahibine e-posta gönderir).

Denetlenenler:
  - son 48 saatte 'hata' olan görevler (neden ve deneme sayısıyla; deneme hakkı bittiyse 'kaybedildi')
  - otomatik yayın açıkken son 30 saatte hiç yükleme olmaması (bir gün kaçtı)
  - konu havuzunda tema başına 4'ten az konu kalması

  python3 -m motor.studyo.saglik [--durum yayin/durum.json] [--cikti saglik.md]   (sorun yoksa çıktı dosyası boş)
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from motor.studyo import kuyruk_yoneticisi as kq

HAVUZ_ESIGI = 4


def denetle(t: dict, durum: dict, havuz: dict, simdi: datetime | None = None) -> list[str]:
    simdi = simdi or datetime.now(timezone.utc)
    sorunlar = []
    for g in kq.birlestir(t, durum, havuz, simdi):
        if g["durum"] != "hata":
            continue
        ys = datetime.fromisoformat(g["yayin_tarihi_saati"])
        if simdi - ys > timedelta(hours=48):
            continue
        kayip = g.get("deneme", 0) >= kq.EN_COK_DENEME or simdi - ys > timedelta(hours=kq.KACAN_SAAT)
        sorunlar.append(f"{'❌ KAYBEDİLDİ' if kayip else '⚠️ yeniden denenecek'} — {g['kimlik']} ({g['konu']}): "
                        f"{g.get('neden') or 'neden yok'} (deneme {g.get('deneme', 0)}/{kq.EN_COK_DENEME})")
    if (t.get("otomatik") or {}).get("acik"):
        son = [datetime.fromisoformat(v["guncelleme"]) for v in durum.values()
               if v.get("durum") == "yuklendi" and v.get("guncelleme")]
        if son and simdi - max(son) > timedelta(hours=30):
            sorunlar.append(f"⚠️ son yükleme {max(son).astimezone(kq.TR):%d.%m %H:%M}; 30 saattir yeni video yüklenmedi")
    for tema, kalan in kq.havuz_durumu(havuz, durum).items():
        if kalan < HAVUZ_ESIGI:
            sorunlar.append(f"📚 konu havuzu azaldı: {tema} temasında {kalan} konu kaldı (konu_havuzu.yaml)")
    return sorunlar


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--takvim", default="yayin_takvimi.yaml")
    ap.add_argument("--durum", default="yayin/durum.json")
    ap.add_argument("--havuz", default="konu_havuzu.yaml")
    ap.add_argument("--cikti", default="saglik.md")
    a = ap.parse_args(argv)
    s = denetle(kq.takvim_oku(Path(a.takvim)), kq.durum_oku(Path(a.durum)), kq.havuz_oku(Path(a.havuz)))
    metin = ("Tarih Sahnesi yayın hattında dikkat isteyen durumlar:\n\n" + "\n".join(f"- {x}" for x in s) + "\n") if s else ""
    Path(a.cikti).write_text(metin, encoding="utf-8")
    print(metin or "sorun yok")
    print(json.dumps({"sorun": len(s)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
