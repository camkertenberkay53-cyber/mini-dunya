"""Faz-68 — YouTube Data API v3 otomatik yükleyici (OAuth2 refresh token).

Yalnız iki koşul birlikte sağlanınca yükler: (1) YOUTUBE_YAYIN=1 (açık yayın anahtarı; varsayılan KAPALI) ve
(2) YOUTUBE_CLIENT_ID + YOUTUBE_CLIENT_SECRET + YOUTUBE_REFRESH_TOKEN. Biri eksikse yükleme ATLANIR ve rapor
'atlandi' + nedeni yazar (sahte başarı yok). Video yalnız kalite kapısından geçmişse (kurgu 'gecti') yüklenir.

Adımlar: erişim jetonu (oauth2.googleapis.com/token) → Gemini ile başlık / SEO açıklaması / etiketler (yoksa
belirlenimci yedek) → uzun videoda bölüm zaman damgaları ('00:00 Giriş' …) → videos.insert (resumable, kategori 27
Education) → gelecekteki yayın saati için privacyStatus=private + publishAt (zamanlanmış yayın) → thumbnails.set
(thumbnail.png) → commentThreads.insert (etkileşim başlatan ilk yorum). Thumbnail/yorum hatası videoyu geri almaz;
raporda uyarı olur.

python3 -m motor.studyo.youtube_yukle --rapor <otonom_kurgu_*.json> --is <iş klasörü> [--yayin-tarihi ISO] [--cikti r.json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3"
YUKLEME = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
KAPAK = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}"
JETON = "https://oauth2.googleapis.com/token"
KATEGORI_EGITIM = "27"   # YouTube 'Education' (Tarih için ayrı kategori yoktur)
ZAMANLAMA_PAYI = timedelta(minutes=15)
KAPAK_EN_COK_BAYT = 2 * 1024 * 1024   # YouTube kapak sınırı


class YuklemeHatasi(Exception):
    pass


# Faz-80: kanalın mevcut (eski botun) secret adları YT_* — aynı OAuth istemcisi/jetonu; YOUTUBE_* yoksa onlar kullanılır
ESKI_ADLAR = {"YOUTUBE_CLIENT_ID": "YT_CLIENT_ID", "YOUTUBE_CLIENT_SECRET": "YT_CLIENT_SECRET",
              "YOUTUBE_REFRESH_TOKEN": "YT_REFRESH_TOKEN"}


def kimlik(ad: str) -> str:
    return os.environ.get(ad) or os.environ.get(ESKI_ADLAR.get(ad, ""), "") or ""


def kimlik_var() -> bool:
    return all(kimlik(k) for k in ESKI_ADLAR)


def yayin_acik() -> bool:
    return (os.environ.get("YOUTUBE_YAYIN") or "").strip().lower() in ("1", "true", "evet", "acik", "açık")


def _istek(yontem: str, url: str, token: str | None = None, json_: dict | None = None, veri=None,
           basliklar: dict | None = None, tam: bool = False, zaman_asimi: float = 600):
    h = dict(basliklar or {})
    if token:
        h["Authorization"] = f"Bearer {token}"
    govde = None
    if json_ is not None:
        govde, h["Content-Type"] = json.dumps(json_).encode(), h.get("Content-Type", "application/json; charset=UTF-8")
    elif veri is not None:
        govde = veri
    req = urllib.request.Request(url, data=govde, method=yontem, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            b = r.read()
            if tam:
                return r.status, dict(r.headers), b
            return json.loads(b.decode() or "{}")
    except urllib.error.HTTPError as e:
        govde_ = re.sub(r"ya29[\w.-]+", "***", e.read()[:300].decode("utf-8", "replace"))   # jeton sızmaz
        raise YuklemeHatasi(f"HTTP {e.code}: {govde_}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise YuklemeHatasi(f"ağ: {str(e)[:150]}") from None


def erisim_jetonu(istek=None) -> str:
    istek = istek or _istek
    form = urllib.parse.urlencode({"client_id": kimlik("YOUTUBE_CLIENT_ID"),
                                   "client_secret": kimlik("YOUTUBE_CLIENT_SECRET"),
                                   "refresh_token": kimlik("YOUTUBE_REFRESH_TOKEN"),
                                   "grant_type": "refresh_token"}).encode()
    d = istek("POST", JETON, veri=form, basliklar={"Content-Type": "application/x-www-form-urlencoded"})
    if not d.get("access_token"):
        raise YuklemeHatasi("erişim jetonu alınamadı")
    return d["access_token"]


# ------------------------------------------------------------------ meta veri

def zaman_damgasi(sn: float) -> str:
    sn = int(sn)
    s, d, sa = sn % 60, sn // 60 % 60, sn // 3600
    return f"{sa}:{d:02d}:{s:02d}" if sa else f"{d:02d}:{s:02d}"


def bolumler_metni(bolumler: list[dict]) -> str:
    """YouTube Bölümleri: ilk damga 00:00, en az 3 bölüm, her biri ≥ 10 sn (uymazsa boş — YouTube yok sayar)."""
    b = [x for x in bolumler or [] if x.get("baslik") is not None]
    if len(b) < 3:
        return ""
    def bas_(x):   # anlatım hattı "bas_sn", eski hat "bas" yazar — ikisi de kabul (Faz-87a: yükleme 'bas' hatası)
        return float(x.get("bas", x.get("bas_sn", 0.0)) or 0.0)
    satir = []
    for i, x in enumerate(b):
        bas = 0.0 if i == 0 else bas_(x)
        if i and bas - (0.0 if i == 1 else bas_(b[i - 1])) < 10:
            return ""
        satir.append(f"{zaman_damgasi(bas)} {('Intro' if _dil() == 'en' else 'Giriş') if i == 0 else x['baslik']}")
    return "\n".join(satir)


def _dil() -> str:
    return (os.environ.get("ANLATIM_DIL") or "tr").lower()


def yedek_meta(konu: str, mod: str, senaryo: dict | None) -> dict:
    ozet = " ".join(c["metin"] for c in (senaryo or {}).get("cumleler", [])[:3])
    b = konu.strip()[:90]
    if _dil() == "en":   # Faz-89: İngilizce kanal
        return {"baslik": b[:100],
                "aciklama": f"{konu}: {ozet}".strip()[:1500],
                "etiketler": [konu, "history", "animated map", "world history", "documentary"],
                "ilk_yorum": f"What surprised you most about {konu}? Let's discuss below 👇", "kaynak": "yedek"}
    return {"baslik": b[:100],
            "aciklama": f"{konu}: {ozet}".strip()[:1500],
            "etiketler": [konu, "tarih", "belgesel", "savaş tarihi", "history"],
            "ilk_yorum": f"{konu} hakkında en çok neyi merak ediyorsunuz? Yorumlarda konuşalım 👇", "kaynak": "yedek"}


def hashtagsiz(metin: str) -> str:
    """Faz-92: hashtagli videolar daha az izlenme alıyor (Metricool 2026) — başlık/açıklamadan #kelime çıkarılır."""
    return re.sub(r"[ \t]{2,}", " ", re.sub(r"(?<!\w)#\w+", "", metin)).strip()


def meta_uret(saglayici, konu: str, mod: str, senaryo: dict | None) -> dict:
    """Gemini ile SEO başlık/açıklama/etiket/ilk yorum. Doğrulama: başlık ≤ 100, açıklama ≤ 4500, etiketler toplam ≤ 450
    karakter, '<' ve '>' yok (YouTube reddeder). Uymazsa ya da çağrı başarısızsa belirlenimci yedek."""
    y = yedek_meta(konu, mod, senaryo)
    if saglayici is None:
        return y
    metin = " ".join(c["metin"] for c in (senaryo or {}).get("cumleler", []))[:2500]
    try:
        ham = saglayici.tamamla(
            f'{"İngilizce (English)" if _dil() == "en" else "Türkçe"} YouTube {"Shorts" if mod == "shorts" else "belgesel"} '
            f'videosu için meta veri yaz (bütün alanlar {"English" if _dil() == "en" else "Türkçe"}). Konu: "{konu}". '
            f"Anlatım: {metin}\n{_kanal_ayari('baslik_uslubu') and 'Başlık üslubu: ' + _kanal_ayari('baslik_uslubu') + chr(10)}"
            "Kurallar: başlık merak uyandırır ama yanıltmaz, en çok 90 karakter, en çok 3 vurgulu "
            "kelime; başlıkta ve açıklamada HASHTAG (#) KULLANMA; açıklama 2–4 paragraf, SEO uyumlu, uydurma bilgi yok; "
            "8–15 etiket; izleyiciyi tartışmaya çağıran tek cümlelik ilk yorum (taraf tutmaya ya da tahmine çağıran soru). "
            'Yanıt yalnız JSON: {"baslik": "", "aciklama": "", "etiketler": [], "ilk_yorum": ""}', "youtube_meta", {})
        d = json.loads(re.search(r"\{.*\}", str(ham), re.S).group(0))
        b, a = hashtagsiz(str(d.get("baslik", ""))), hashtagsiz(str(d.get("aciklama", "")))
        e = [str(x).strip()[:60] for x in d.get("etiketler") or [] if str(x).strip()]
        while e and sum(len(x) + 1 for x in e) > 450:
            e.pop()
        if not (5 <= len(b) <= 100 and 20 <= len(a) <= 4500) or any(ch in b + a for ch in "<>"):
            return y
        return {"baslik": b, "aciklama": a, "etiketler": e or y["etiketler"],
                "ilk_yorum": str(d.get("ilk_yorum") or y["ilk_yorum"]).strip()[:500], "kaynak": "gemini"}
    except Exception:   # noqa: BLE001 — meta önerisi alınamazsa yedek meta (yükleme engellenmez)
        return y


def gizlilik(yayin_tarihi: str | None, simdi: datetime | None = None) -> dict:
    """Gelecekteki yayın saati → private + publishAt (UTC, RFC 3339); geçmiş ya da yok → hemen public."""
    simdi = simdi or datetime.now(timezone.utc)
    if yayin_tarihi:
        t = datetime.fromisoformat(yayin_tarihi)
        if t.tzinfo is None:
            raise YuklemeHatasi(f"yayin_tarihi_saati saat dilimi içermeli: {yayin_tarihi}")
        if t - simdi > ZAMANLAMA_PAYI:
            return {"privacyStatus": "private", "publishAt": t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "selfDeclaredMadeForKids": False}
    return {"privacyStatus": "public", "selfDeclaredMadeForKids": False}


# ------------------------------------------------------------------ yükleme

def video_yukle(istek, token: str, video: Path, govde: dict, deneme: int = 3, uyku=time.sleep) -> str:
    boyut = video.stat().st_size
    st, bas, _ = istek("POST", YUKLEME, token, json_=govde, tam=True,
                       basliklar={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(boyut)})
    konum = {k.lower(): v for k, v in bas.items()}.get("location")
    if not konum:
        raise YuklemeHatasi("resumable oturum adresi (Location) dönmedi")
    son = None
    for d in range(deneme):
        try:
            with open(video, "rb") as f:
                st, _, b = istek("PUT", konum, token, veri=f, tam=True,
                                 basliklar={"Content-Type": "video/mp4", "Content-Length": str(boyut)})
            vid = json.loads(b.decode() or "{}").get("id")
            if not vid:
                raise YuklemeHatasi("yükleme yanıtında video kimliği yok")
            return vid
        except YuklemeHatasi as e:
            son = e
            if not re.search(r"HTTP 5\d\d|ağ:", str(e)) or d == deneme - 1:
                break
            uyku(5 * (d + 1))
    raise YuklemeHatasi(f"video yüklenemedi: {son}")


def listelere_ekle(video_id: str, adlar: list[str], istek=None, olustur: set | None = None) -> dict:
    """Faz-83: videoyu adı verilen oynatma listelerine ekler (listeler kanal_hazirla ile açılır; yoksa atlanır).
    Faz-122: 'olustur'daki adlar (seri/tema listeleri) yoksa herkese açık olarak açılır."""
    istek = istek or _istek
    token = erisim_jetonu(istek)
    d = istek("GET", f"{API}/playlists?part=snippet&mine=true&maxResults=50", token)
    kimlikler = {o["snippet"]["title"]: o["id"] for o in (d or {}).get("items") or []}
    out = {}
    for ad in adlar:
        if ad not in kimlikler and ad in (olustur or set()):
            try:
                y = istek("POST", f"{API}/playlists?part=snippet,status", token, json_={
                    "snippet": {"title": ad, "description": f"{ad} — bölümler sırayla.", "defaultLanguage": _dil()},
                    "status": {"privacyStatus": "public"}})
                kimlikler[ad] = y["id"]
            except (YuklemeHatasi, KeyError, TypeError) as e:
                out[ad] = f"liste açılamadı: {str(e)[:120]}"
                continue
        if ad not in kimlikler:
            out[ad] = "liste yok"
            continue
        try:
            var = istek("GET", f"{API}/playlistItems?part=id&playlistId={kimlikler[ad]}&videoId={video_id}", token)
            if (var or {}).get("items"):   # zaten listede (tekrar çalıştırmada çift eklenmez)
                out[ad] = "zaten var"
                continue
            istek("POST", f"{API}/playlistItems?part=snippet", token, json_={"snippet": {
                "playlistId": kimlikler[ad], "resourceId": {"kind": "youtube#video", "videoId": video_id}}})
            out[ad] = "eklendi"
        except YuklemeHatasi as e:
            out[ad] = f"hata: {str(e)[:120]}"
    return out


def kaynakca_metni(kaynaklar) -> str:
    """Faz-122: açıklamada 'Kaynaklar' bölümü (tarih izleyicisinde güven). Boşsa ''."""
    satirlar = []
    for k in kaynaklar or []:
        b = str(k.get("baslik") or "").strip()
        if b:
            satirlar.append(f"• {b}" + (f" — {k['url']}" if k.get("url") else ""))
    if not satirlar:
        return ""
    return ("\n\nSources:\n" if _dil() == "en" else "\n\nKaynaklar:\n") + "\n".join(satirlar)


def _kanal_ayari(anahtar: str) -> str:
    """KANAL_AYAR (ya da config.yaml) içindeki kanal.<anahtar>; yoksa ''."""
    try:
        import yaml
        yol = os.environ.get("KANAL_AYAR") or str(Path(__file__).resolve().parents[2] / "config.yaml")
        return str((yaml.safe_load(Path(yol).read_text()).get("kanal") or {}).get(anahtar) or "").strip()
    except Exception:   # noqa: BLE001
        return ""


def _altbilgi() -> str:
    """Faz-82: config.yaml kanal.aciklama_altbilgi (abone çağrısı + kanal tanımı); yoksa boş."""
    try:
        import yaml
        yol = os.environ.get("KANAL_AYAR") or str(Path(__file__).resolve().parents[2] / "config.yaml")
        k = yaml.safe_load(Path(yol).read_text()).get("kanal") or {}
        return str(k.get("aciklama_altbilgi") or "").strip()
    except Exception:   # noqa: BLE001
        return ""


def yukle(video: Path, konu: str, mod: str, senaryo: dict | None = None, bolumler: list[dict] | None = None,
          kapak: Path | None = None, yayin_tarihi: str | None = None, kalite_gecti: bool = False, saglayici=None,
          istek=None, simdi: datetime | None = None, uyku=time.sleep) -> dict:
    r = {"durum": "atlandi", "video": str(video), "konu": konu, "mod": mod}
    if not yayin_acik():
        return dict(r, neden="YOUTUBE_YAYIN açık değil (varsayılan kapalı; yayın için 1 yapılmalı)")
    if not kimlik_var():
        return dict(r, neden="YouTube kimlik bilgileri tanımlı değil (YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN)")
    if not kalite_gecti:
        return dict(r, durum="hata", neden="video kalite kapısından geçmedi; yüklenmez")
    if not Path(video).is_file():
        return dict(r, durum="hata", neden="video dosyası yok")
    istek = istek or _istek
    try:
        token = erisim_jetonu(istek)
        beklenen = (os.environ.get("BEKLENEN_KANAL_ID") or "").strip() or _kanal_ayari("kanal_id")
        if beklenen:   # Faz-89: iki kanal — video asla yanlış kanala yüklenmesin
            ben = istek("GET", f"{API}/channels?part=id&mine=true", token)
            kid = ((ben or {}).get("items") or [{}])[0].get("id")
            if kid != beklenen:
                return dict(r, durum="hata", neden=f"yetki başka kanala ait ({kid}); beklenen {beklenen} — yüklenmedi")
        m = meta_uret(saglayici, konu, mod, senaryo)
        bol = bolumler_metni(bolumler) if mod == "uzun" else ""
        ilgili = os.environ.get("ILGILI_UZUN_URL", "").strip() if mod == "shorts" else ""
        # Faz-92: Shorts → uzun video köprüsü ("ilgili video" alanı API'de yok; açıklamanın başına bağlantı)
        aciklama = ((("▶ Full documentary: " if _dil() == "en" else "▶ Tam belgesel: ") + ilgili + "\n\n" if ilgili else "")
                    + m["aciklama"] + ("\n\n" + bol if bol else "")
                    + ("\n\n" + os.environ["SERI_METNI"].strip() if os.environ.get("SERI_METNI", "").strip() else "")
                    + ("\n\nMaps: historical borders are approximate (historical-basemaps, Natural Earth)." if _dil() == "en" else
                       "\n\nGörseller: yapay zekâ ile üretilmiş temsilî dönem sahneleri ve kamu malı/atıflı arşiv görselleri.")
                    + kaynakca_metni((senaryo or {}).get("kaynakca"))
                    + ("\n" + senaryo["atif"] if senaryo and senaryo.get("atif") else "")
                    + ("\n\n" + _altbilgi() if _altbilgi() else ""))[:5000]   # Faz-81: harita/simge atıfları
        status = gizlilik(yayin_tarihi, simdi)
        govde = {"snippet": {"title": m["baslik"], "description": aciklama, "tags": m["etiketler"],
                             "categoryId": KATEGORI_EGITIM, "defaultLanguage": _dil(), "defaultAudioLanguage": _dil()},
                 "status": {**status, "containsSyntheticMedia": True}}
        vid = video_yukle(istek, token, Path(video), govde, uyku=uyku)
        r.update(durum="yuklendi", video_id=vid, url=f"https://youtu.be/{vid}", baslik=m["baslik"], meta_kaynagi=m["kaynak"],
                 gizlilik=status["privacyStatus"], publishAt=status.get("publishAt"), bolumler=bool(bol), uyarilar=[])
    except (YuklemeHatasi, KeyError, ValueError) as e:
        return dict(r, durum="hata", neden=str(e)[:300])
    if kapak and Path(kapak).is_file():
        try:
            istek("POST", KAPAK.format(vid=vid), token, veri=Path(kapak).read_bytes(),
                  basliklar={"Content-Type": "image/png" if str(kapak).endswith(".png") else "image/jpeg"})
            r["kapak"] = "yuklendi"
        except YuklemeHatasi as e:
            r["kapak"] = "hata"
            r["uyarilar"].append(f"kapak: {e}"[:200])
    try:
        istek("POST", f"{API}/commentThreads?part=snippet", token, json_={"snippet": {
            "videoId": vid, "topLevelComment": {"snippet": {"textOriginal": m["ilk_yorum"]}}}})
        r["ilk_yorum"] = "gonderildi"
    except YuklemeHatasi as e:   # zamanlanmış (private) videoya yorum yapılamayabilir: uyarı
        r["ilk_yorum"] = "hata"
        r["uyarilar"].append(f"ilk yorum: {e}"[:200])
    return r


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapor", required=True, help="otonom_kurgu_<kimlik>.json")
    ap.add_argument("--is", dest="is_", required=True, help="iş klasörü (senaryo.json, konu.json, thumbnail.png)")
    ap.add_argument("--yayin-tarihi")
    ap.add_argument("--cikti", default="youtube_yukleme.json")
    a = ap.parse_args(argv)
    k = json.loads(Path(a.rapor).read_text())
    is_ = Path(a.is_)
    sen = json.loads((is_ / "senaryo.json").read_text()) if (is_ / "senaryo.json").exists() else None
    konu = json.loads((is_ / "konu.json").read_text()) if (is_ / "konu.json").exists() else {}
    kapak_ = next((p for p in (is_ / "thumbnail.jpg", is_ / "thumbnail.png")
                   if p.exists() and p.stat().st_size <= 2 * 1024 * 1024), None)
    g = None
    if os.environ.get("GEMINI_API_KEY"):
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
            import otonom_uret
            g = otonom_uret.gemini(os.environ["GEMINI_API_KEY"], 120.0)
        except Exception:   # noqa: BLE001
            g = None
    r = yukle(Path((k.get("mp4") or {}).get("yol") or ""), konu.get("baslik") or k.get("konu") or "",
              k.get("format", "shorts"), sen, k.get("bolumler"), kapak_, a.yayin_tarihi, bool(k.get("gecti")), g)
    Path(a.cikti).write_text(json.dumps(r, ensure_ascii=False, indent=1))
    print(json.dumps({x: r.get(x) for x in ("durum", "neden", "url", "publishAt")}, ensure_ascii=False))
    return 0 if r["durum"] in ("yuklendi", "atlandi") else 1


if __name__ == "__main__":
    sys.exit(main())
