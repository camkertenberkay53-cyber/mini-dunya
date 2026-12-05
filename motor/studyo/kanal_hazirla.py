"""Faz-82 — kanal kurulumu (YouTube Data API v3): açıklama, anahtar kelimeler, ülke/dil, banner, filigran ve
oynatma listeleri. Her adım ayrı denenir ve sonucu dürüstçe raporlanır (ör. jetonun yetkisi yetmezse 403 yazılır).
Kanal adı ve profil resmi API ile değiştirilemez (YouTube Studio'dan elle).

  python3 -m motor.studyo.kanal_hazirla [--kuru]      (kuru: yalnız mevcut durumu okur, değiştirmez)
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

import yaml

from motor.studyo import youtube_yukle as yy

KOK = Path(__file__).resolve().parents[2]
KANAL = KOK / "kanal"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3"


def anahtar_kelime_metni(kelimeler: list[str]) -> str:
    """YouTube 'keywords' alanı: boşlukla ayrılır, çok kelimeliler tırnak içinde; en çok 500 karakter."""
    out = ""
    for k in kelimeler:
        k = str(k).strip().replace('"', "")
        p = f'"{k}"' if " " in k else k
        if len(out) + len(p) + 1 > 500:
            break
        out = (out + " " + p).strip()
    return out


def _multipart(meta: dict, veri: bytes, tur: str) -> tuple[bytes, str]:
    sinir = uuid.uuid4().hex
    govde = (f"--{sinir}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
             f"--{sinir}\r\nContent-Type: {tur}\r\n\r\n").encode() + veri + f"\r\n--{sinir}--\r\n".encode()
    return govde, f"multipart/related; boundary={sinir}"


def hazirla(kuru: bool = False, istek=None) -> dict:
    istek = istek or yy._istek
    ayar = yaml.safe_load((KANAL / "kanal.yaml").read_text())
    r = {"adimlar": {}}
    if not yy.kimlik_var():
        return dict(r, durum="hata", neden="YouTube kimlik bilgileri yok (YOUTUBE_* ya da YT_* secret'ları)")
    token = yy.erisim_jetonu(istek)
    d = istek("GET", f"{yy.API}/channels?part=snippet,brandingSettings&mine=true", token)
    ogeler = (d or {}).get("items") or []
    if not ogeler:
        return dict(r, durum="hata", neden="jetonun bağlı olduğu kanal bulunamadı")
    kanal = ogeler[0]
    kid = kanal["id"]
    r.update(kanal_id=kid, mevcut_ad=kanal["snippet"].get("title"), mevcut_tutamac=kanal["snippet"].get("customUrl"))
    if kuru:
        return dict(r, durum="kuru")

    def adim(ad, fn):
        try:
            r["adimlar"][ad] = fn() or "tamam"
        except Exception as e:   # noqa: BLE001 — her adım bağımsız; hata raporlanır, diğerleri sürer
            r["adimlar"][ad] = f"hata: {str(e)[:300]}"

    banner_url = {}

    def banner():
        veri = (KANAL / "banner.jpg").read_bytes()
        y = istek("POST", f"{UPLOAD}/channelBanners/insert", token, veri=veri, basliklar={"Content-Type": "image/jpeg"})
        banner_url["url"] = y["url"]
    adim("banner_yukle", banner)

    def marka():
        bs = kanal.get("brandingSettings") or {}
        ch = dict(bs.get("channel") or {})
        ch.update(description=ayar["aciklama"][:1000], keywords=anahtar_kelime_metni(ayar["anahtar_kelimeler"]),
                  country=ayar.get("ulke", "TR"), defaultLanguage=ayar.get("dil", "tr"))
        govde = {"id": kid, "brandingSettings": {"channel": ch}}
        if banner_url.get("url"):
            govde["brandingSettings"]["image"] = {"bannerExternalUrl": banner_url["url"]}
        istek("PUT", f"{yy.API}/channels?part=brandingSettings", token, json_=govde)
    adim("aciklama_anahtar_kelime_banner", marka)

    def filigran():
        meta = {"timing": {"type": "offsetFromStart", "offsetMs": 0},
                "position": {"type": "corner", "cornerPosition": "topRight"}, "imageUrl": ""}
        govde, tur = _multipart(meta, (KANAL / "filigran.png").read_bytes(), "image/png")
        istek("POST", f"{UPLOAD}/watermarks/set?channelId={kid}&uploadType=multipart", token, veri=govde,
              basliklar={"Content-Type": tur})
    adim("filigran", filigran)

    def listeler():
        mevcut = istek("GET", f"{yy.API}/playlists?part=snippet&mine=true&maxResults=50", token)
        adlar = {o["snippet"]["title"]: o["id"] for o in (mevcut or {}).get("items") or []}
        sonuc = {}
        for p in ayar.get("oynatma_listeleri") or []:
            if p["ad"] in adlar:
                sonuc[p["ad"]] = adlar[p["ad"]]
                continue
            y = istek("POST", f"{yy.API}/playlists?part=snippet,status", token, json_={
                "snippet": {"title": p["ad"], "description": p.get("aciklama", ""), "defaultLanguage": "tr"},
                "status": {"privacyStatus": "public"}})
            sonuc[p["ad"]] = y["id"]
        return sonuc
    adim("oynatma_listeleri", listeler)

    def gecmis():   # Faz-83: daha önce yüklenmiş videoları da listelerine yerleştir (idempotent)
        from motor.studyo import yayin_isi
        dp = Path("yayin/durum.json")
        d = json.loads(dp.read_text()) if dp.exists() else {}
        out = {}
        for gorev, v in d.items():
            if v.get("durum") == "yuklendi" and v.get("video_id"):
                bicim = "uzun" if gorev.startswith("u-") else "shorts"
                out[v["video_id"]] = yy.listelere_ekle(v["video_id"], yayin_isi.oynatma_listeleri(bicim, gorev), istek)
        return out or "yüklenmiş video yok"
    adim("gecmis_videolar_listelere", gecmis)
    hatali = [k for k, v in r["adimlar"].items() if isinstance(v, str) and v.startswith("hata")]
    r["durum"] = "tamam" if not hatali else ("kismi" if len(hatali) < len(r["adimlar"]) else "hata")
    r["elle_yapilacak"] = [f"Kanal adını '{ayar['ad']}' yap (YouTube Studio → Özelleştirme → Temel bilgiler)",
                           f"Tutamacı {ayar.get('tutamac_onerisi')} yap (aynı sayfa)",
                           "Profil resmini kanal/profil.png ile değiştir (Özelleştirme → Markalaşma)"]
    return r


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kuru", action="store_true")
    ap.add_argument("--rapor", default="kanal_hazirla.json")
    a = ap.parse_args(argv)
    try:
        r = hazirla(a.kuru)
    except yy.YuklemeHatasi as e:
        r = {"durum": "hata", "neden": str(e)[:400]}
    Path(a.rapor).write_text(json.dumps(r, ensure_ascii=False, indent=1))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r.get("durum") in ("tamam", "kuru", "kismi") else 1


if __name__ == "__main__":
    sys.exit(main())
