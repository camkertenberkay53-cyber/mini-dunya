"""Faz-88b — zamanlanmış (henüz yayınlanmamış) bir videonun yayın saatini değiştirir; kuyruk durumunu da günceller.

Kullanım (Actions): python3 -m motor.studyo.yayin_saati --gorev u-... --saat 2026-12-06T19:00:00+03:00
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from motor.studyo import yayin_isi
from motor.studyo import youtube_yukle as yy

SALT_OKUNUR = ("uploadStatus", "failureReason", "rejectionReason", "madeForKids")


def degistir(gorev: str, saat: str, durum_yolu: Path = Path("yayin/durum.json"), istek=None, simdi=None) -> dict:
    istek = istek or yy._istek
    r = {"gorev": gorev, "saat": saat}
    durum = json.loads(durum_yolu.read_text()) if durum_yolu.exists() else {}
    kayit = durum.get(gorev) or {}
    m = re.search(r"(?:youtu\.be/|v=)([\w-]{11})", kayit.get("url") or "")
    if not m:
        return dict(r, durum="hata", neden="görevin yüklenmiş videosu yok")
    t = datetime.fromisoformat(saat)
    if t.tzinfo is None:
        return dict(r, durum="hata", neden="saat dilimi yok (ör. +03:00)")
    if t <= (simdi or datetime.now(timezone.utc)):
        return dict(r, durum="hata", neden="yeni saat geçmişte")
    vid = m.group(1)
    token = yy.erisim_jetonu(istek)
    d = istek("GET", f"{yy.API}/videos?part=status&id={vid}", token)
    if not d.get("items"):
        return dict(r, durum="hata", neden=f"video bulunamadı: {vid}")
    st = {k: v for k, v in d["items"][0]["status"].items() if k not in SALT_OKUNUR}
    if st.get("privacyStatus") == "public":
        return dict(r, durum="hata", neden="video zaten yayında — saat değiştirilmez")
    yeni = t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    st.update(privacyStatus="private", publishAt=yeni)
    istek("PUT", f"{yy.API}/videos?part=status", token, json_={"id": vid, "status": st})
    kayit["publishAt"] = yeni
    durum[gorev] = kayit
    durum_yolu.write_text(json.dumps(durum, ensure_ascii=False, indent=1))
    return dict(r, durum="tamam", video_id=vid, publishAt=yeni)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gorev", required=True)
    ap.add_argument("--saat", required=True)
    a = ap.parse_args(argv)
    r = degistir(a.gorev, a.saat)
    if r["durum"] == "tamam":
        r["durum_dali"] = yayin_isi.durum_yaz(mesaj=f"yayın saati: {a.gorev} → {a.saat}")
    print(json.dumps(r, ensure_ascii=False))
    Path("yayin_saati.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["durum"] == "tamam" else 1


if __name__ == "__main__":
    sys.exit(main())
