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


def hazirla(kuru: bool = False, istek=None, dizin: Path | None = None, durum: Path = Path("yayin/durum.json"),
            eski_sil_oncesi: str | None = None) -> dict:
    """dizin: kanal metin/görsel klasörü (TR: kanal/, EN: kanallar/en/kanal/). eski_sil_oncesi (ISO zaman): kanalın
    yükleme listesinde bu andan ÖNCE yayınlanmış videolar KALICI silinir (kullanıcı onayıyla; önce kanal kimliği
    KANAL_AYAR'daki kanal_id ile doğrulanır, tutmazsa hiçbir şey değişmez)."""
    istek = istek or yy._istek
    KANAL = Path(dizin) if dizin else KOK / "kanal"   # noqa: N806
    ayar = yaml.safe_load((KANAL / "kanal.yaml").read_text())
    r = {"adimlar": {}}
    if not yy.kimlik_var():
        return dict(r, durum="hata", neden="YouTube kimlik bilgileri yok (YOUTUBE_* ya da YT_* secret'ları)")
    token = yy.erisim_jetonu(istek)
    d = istek("GET", f"{yy.API}/channels?part=snippet,brandingSettings,status&mine=true", token)
    ogeler = (d or {}).get("items") or []
    if not ogeler:
        return dict(r, durum="hata", neden="jetonun bağlı olduğu kanal bulunamadı")
    kanal = ogeler[0]
    kid = kanal["id"]
    r.update(kanal_id=kid, mevcut_ad=kanal["snippet"].get("title"), mevcut_tutamac=kanal["snippet"].get("customUrl"))
    # Faz-105b: telefon doğrulaması — longUploadsStatus 'allowed' = doğrulanmış (uzun video + yüksek yükleme sınırı)
    r["dogrulama"] = (kanal.get("status") or {}).get("longUploadsStatus")
    r["banner_once"] = ((kanal.get("brandingSettings") or {}).get("image") or {}).get("bannerExternalUrl")
    beklenen = yy._kanal_ayari("kanal_id")
    if beklenen and kid != beklenen:   # Faz-93: yanlış jeton/kanal → hiçbir şey değiştirilmez
        return dict(r, durum="hata", neden=f"jeton {kid} kanalına bağlı, beklenen {beklenen}: değişiklik yapılmadı")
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
        y = istek("POST", f"{UPLOAD}/channelBanners/insert?uploadType=media", token, veri=veri,
                  basliklar={"Content-Type": "image/jpeg"})
        banner_url["url"] = y["url"]
        r["banner_yeni"] = y["url"]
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
        # Faz-99b: banner gerçekten değişti mi — PUT sonrası kanaldan geri oku
        son = istek("GET", f"{yy.API}/channels?part=brandingSettings&id={kid}", token)
        r["banner_sonra"] = ((((son or {}).get("items") or [{}])[0].get("brandingSettings") or {}).get("image")
                             or {}).get("bannerExternalUrl")
        if banner_url.get("url") and r["banner_sonra"] == r.get("banner_once"):
            return "uyarı: banner yüklendi ama kanalda değişmedi"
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
                "snippet": {"title": p["ad"], "description": p.get("aciklama", ""),
                            "defaultLanguage": ayar.get("dil", "tr")},
                "status": {"privacyStatus": "public"}})
            sonuc[p["ad"]] = y["id"]
        return sonuc
    adim("oynatma_listeleri", listeler)

    def gecmis():   # Faz-83: daha önce yüklenmiş videoları da listelerine yerleştir (idempotent)
        from motor.studyo import yayin_isi
        dp = Path(durum)
        d = json.loads(dp.read_text()) if dp.exists() else {}
        out = {}
        for gorev, v in d.items():
            if v.get("durum") == "yuklendi" and v.get("video_id"):
                bicim = "uzun" if gorev.startswith("u-") else "shorts"
                out[v["video_id"]] = yy.listelere_ekle(v["video_id"], yayin_isi.oynatma_listeleri(bicim, gorev), istek)
        return out or "yüklenmiş video yok"
    adim("gecmis_videolar_listelere", gecmis)

    def eski_sil():   # Faz-93: kanalın eski (konu dışı) videoları — yalnız kullanıcı istediğinde
        sinir = eski_sil_oncesi.replace("Z", "+00:00")
        ch = istek("GET", f"{yy.API}/channels?part=contentDetails&id={kid}", token)
        yuk = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        silinen, sayfa = [], ""
        adaylar = []
        while True:
            d = istek("GET", f"{yy.API}/playlistItems?part=snippet,contentDetails&maxResults=50&playlistId={yuk}"
                      + (f"&pageToken={sayfa}" if sayfa else ""), token)
            for it in d.get("items", []):
                vid = it["contentDetails"]["videoId"]
                zaman = it["contentDetails"].get("videoPublishedAt") or it["snippet"].get("publishedAt") or ""
                if it["snippet"].get("channelId", kid) == kid and zaman and zaman.replace("Z", "+00:00") < sinir:
                    adaylar.append((vid, it["snippet"].get("title", "")[:60], zaman))
            sayfa = d.get("nextPageToken")
            if not sayfa:
                break
        for vid, baslik, zaman in adaylar:
            istek("DELETE", f"{yy.API}/videos?id={vid}", token)
            silinen.append({"video_id": vid, "baslik": baslik, "yayin": zaman})
        return {"silinen": silinen, "adet": len(silinen)} if silinen else "silinecek video yok"
    if eski_sil_oncesi:
        adim("eski_videolari_sil", eski_sil)
    hatali = [k for k, v in r["adimlar"].items() if isinstance(v, str) and v.startswith("hata")]
    r["durum"] = "tamam" if not hatali else ("kismi" if len(hatali) < len(r["adimlar"]) else "hata")
    r["elle_yapilacak"] = [f"Kanal adını '{ayar['ad']}' yap (YouTube Studio → Özelleştirme → Temel bilgiler)",
                           f"Tutamacı {ayar.get('tutamac_onerisi')} yap (aynı sayfa)",
                           f"Profil resmini {KANAL.relative_to(KOK) if KANAL.is_relative_to(KOK) else KANAL}/profil.png "
                           "ile değiştir (Özelleştirme → Markalaşma)"]
    return r


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kuru", action="store_true")
    ap.add_argument("--rapor", default="kanal_hazirla.json")
    ap.add_argument("--dizin", default=str(KANAL))
    ap.add_argument("--durum", default="yayin/durum.json")
    ap.add_argument("--eski-sil-oncesi", default="", help="bu ISO zamandan önce yayınlanmış videoları KALICI sil")
    a = ap.parse_args(argv)
    try:
        r = hazirla(a.kuru, dizin=Path(a.dizin), durum=Path(a.durum), eski_sil_oncesi=a.eski_sil_oncesi or None)
    except yy.YuklemeHatasi as e:
        r = {"durum": "hata", "neden": str(e)[:400]}
    Path(a.rapor).write_text(json.dumps(r, ensure_ascii=False, indent=1))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r.get("durum") in ("tamam", "kuru", "kismi") else 1


if __name__ == "__main__":
    sys.exit(main())
