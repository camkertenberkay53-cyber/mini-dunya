"""Faz-68 — 'yayin' işi (GitHub Actions): kurgu sonucunu kuyruk durumuna işler, kalite kapısından geçen videoyu
youtube_yukle ile yükler (yayın kapalıysa/kimlik yoksa 'atlandi' — durum 'uretilen' kalır) ve durum dosyasını
'yayin-durumu' dalına yazar (main'e otomatik commit yok).

Girdi: --gorev-dosyasi (belgesel_uret 'yayin-gorevi' artifact'ı: {gorev, kimlik, yayin_tarihi_saati}) ya da ortam
GOREV/KIMLIK/YAYIN_TARIHI; ayrıca KURGU_SONUCU (workflow_run sonucu), CIKTI, IS (+ youtube_yukle ortamı).
python3 -m motor.studyo.yayin_isi --gorev-dosyasi gorev.json   → yükle + durum güncelle
python3 -m motor.studyo.yayin_isi --durum-yaz → yayin/*.json → origin/yayin-durumu
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from motor.studyo import kuyruk_yoneticisi as kq
from motor.studyo import youtube_yukle as yt

DAL = "yayin-durumu"
DURUM = Path(os.environ.get("YAYIN_DURUM") or "yayin/durum.json")   # Faz-89: kanal başına durum dosyası


BICIM_LISTESI = {"shorts": "Tek Dakikada Tarih (Shorts)", "uzun": "Uzun Belgeseller"}
if (os.environ.get("ANLATIM_DIL") or "tr").lower() == "en":   # Faz-89: İngilizce kanal listeleri
    BICIM_LISTESI = {"shorts": "History in 60 Seconds (Shorts)", "uzun": "Animated Map Documentaries"}


def _kanal_listeleri() -> dict:
    """Faz-97: kanal ayarındaki (KANAL_AYAR) biçim listeleri: kanal.listeler {shorts: ..., uzun: ...}."""
    try:
        import yaml
        yol = os.environ.get("KANAL_AYAR")
        return dict((yaml.safe_load(Path(yol).read_text()).get("kanal") or {}).get("listeler") or {}) if yol else {}
    except Exception:   # noqa: BLE001
        return {}


def oynatma_listeleri(bicim: str, kimlik: str, havuz_yolu: Path | None = None) -> list[str]:
    """Biçim listesi + (varsa) temanın listesi (konu_havuzu.yaml → oynatma_listesi)."""
    adlar = [_kanal_listeleri().get(bicim) or BICIM_LISTESI.get(bicim, BICIM_LISTESI["shorts"])]
    havuz_yolu = havuz_yolu or Path(os.environ.get("KONU_HAVUZU") or "konu_havuzu.yaml")
    try:
        havuz = kq.havuz_oku(havuz_yolu)
        tema = kq.kategori(havuz, bicim, kimlik[13:]) if len(kimlik) > 13 else None
        ek = (havuz.get("oynatma_listesi") or {}).get(tema)
        if ek and ek not in adlar:
            adlar.append(ek)
    except Exception:   # noqa: BLE001
        pass
    return adlar


def son_uzun_url(durum: dict, simdi: datetime | None = None) -> str:
    """Yayına girmiş (publishAt geçmiş ya da hemen yayınlanmış) en son uzun videonun bağlantısı; yoksa ''."""
    simdi = simdi or datetime.now(timezone.utc)
    adaylar = []
    for k, v in durum.items():
        if k.startswith("u-") and v.get("durum") == "yuklendi" and v.get("url"):
            z = datetime.fromisoformat(str(v.get("publishAt") or v.get("guncelleme") or "1970-01-01T00:00:00+00:00")
                                       .replace("Z", "+00:00"))
            if z <= simdi:
                adaylar.append((z, v["url"]))
    return max(adaylar)[1] if adaylar else ""


def isle(gorev: str, kimlik: str, kurgu_sonucu: str, cikti: Path, is_kok: Path, yayin_tarihi: str | None,
         durum_yolu: Path = DURUM, yukle=None) -> dict:
    yukle = yukle or yt.yukle
    rapor_yolu = cikti / f"otonom_kurgu_{kimlik}.json"
    kg = next((p for p in (cikti / "video" / "kalite_gecmisi.json", cikti / "kalite_gecmisi.json") if p.is_file()), None)
    if kg:   # Faz-69: teknik kalite geçmişi de durum dalına (durum_yaz yayin/*.json yazar)
        Path(durum_yolu).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(kg, Path(durum_yolu).parent / "kalite_gecmisi.json")
    if kurgu_sonucu != "success" or not rapor_yolu.exists():
        neden = f"kurgu: {kurgu_sonucu}; rapor {'var' if rapor_yolu.exists() else 'yok'}"
        try:   # Faz-83: üretim raporundaki hata nedeni (ör. Gemini bakiyesi) uyarıda görünsün
            hata = json.loads(rapor_yolu.read_text()).get("hata") if rapor_yolu.exists() else None
            neden = f"{neden}: {hata}" if hata else neden
        except ValueError:
            pass
        k = kq.guncelle(durum_yolu, gorev, "hata", {"neden": neden[:400], "kimlik": kimlik})
        return {"durum": "hata", "kuyruk": k}
    k = json.loads(rapor_yolu.read_text())
    if not k.get("gecti"):
        neden = "kalite kapısı" + (f": {'; '.join(k['kalite_hatalari'])}" if k.get("kalite_hatalari") else "")
        return {"durum": "hata", "kuyruk": kq.guncelle(durum_yolu, gorev, "hata", {"neden": neden, "kimlik": kimlik})}
    mp4 = (k.get("mp4") or {}).get("yol")
    is_ = is_kok / kimlik
    sen = json.loads((is_ / "senaryo.json").read_text()) if (is_ / "senaryo.json").exists() else None
    kanca = next((c["metin"] for c in (sen or {}).get("cumleler", []) if c.get("id") == (sen or {}).get("kanca")), None)
    kq.guncelle(durum_yolu, gorev, "uretilen", {"kimlik": kimlik, "video": Path(mp4).name if mp4 else None, "kanca": kanca,
                                                 # Faz-92: haftalık rapor için maliyet, tarz, süre ve çeşitlilik seçimi
                                                 "maliyet": k.get("maliyet"), "tarz": k.get("tarz"),
                                                 "sure_sn": k.get("sure_sn"), "cesitlilik": k.get("cesitlilik"),
                                                 "gercek_konu": k.get("konu"), "gundem": k.get("gundem")})
    konu = json.loads((is_ / "konu.json").read_text()) if (is_ / "konu.json").exists() else {}
    if gorev.startswith("s-"):   # Faz-92: Shorts açıklamasında yayındaki en son uzun videoya bağlantı
        os.environ["ILGILI_UZUN_URL"] = son_uzun_url(kq.durum_oku(Path(durum_yolu)))
    kapak = next((p for p in (cikti / "video" / f"{kimlik}_thumbnail.jpg", cikti / "video" / f"{kimlik}_thumbnail.png")
                  if p.exists() and p.stat().st_size <= yt.KAPAK_EN_COK_BAYT), None)
    g = None
    if os.environ.get("GEMINI_API_KEY"):
        try:
            import otonom_uret
            g = otonom_uret.gemini(os.environ["GEMINI_API_KEY"], 120.0)
        except Exception:   # noqa: BLE001 — meta önerisi yoksa belirlenimci meta
            g = None
    baslik = konu.get("baslik") or ""
    if not baslik or baslik.startswith("@gundem"):   # Faz-96: gündem görevi → üretimde seçilen gerçek konu
        baslik = k.get("konu") or kimlik
    y = yukle(Path(mp4 or ""), baslik, k.get("format", "shorts"), sen, k.get("bolumler"), kapak,
              yayin_tarihi or None, True, g)
    (cikti / "youtube_yukleme.json").write_text(json.dumps(y, ensure_ascii=False, indent=1))
    if y["durum"] == "yuklendi":
        listeler = oynatma_listeleri(k.get("format", "shorts"), gorev)   # tema konu kimliğinden (gorev) okunur
        try:   # Faz-83: biçim + tema listesine ekle; hata yüklemeyi bozmaz, rapora yazılır
            y["oynatma_listeleri"] = yt.listelere_ekle(y["video_id"], listeler)
        except Exception as e:   # noqa: BLE001
            y["oynatma_listeleri"] = f"hata: {str(e)[:200]}"
        (cikti / "youtube_yukleme.json").write_text(json.dumps(y, ensure_ascii=False, indent=1))
        kq.guncelle(durum_yolu, gorev, "yuklendi", {x: y.get(x) for x in ("video_id", "url", "publishAt", "gizlilik")})
    elif y["durum"] == "hata":
        kq.guncelle(durum_yolu, gorev, "hata", {"neden": f"yükleme: {y.get('neden')}"})
    else:   # atlandi: üretildi ama yüklenmedi (yayın kapalı / kimlik yok) — tekrar üretilmez
        kq.guncelle(durum_yolu, gorev, "uretilen", {"yukleme": f"atlandi: {y.get('neden')}"})
    return y


def _git(*a, cwd=None, kontrol=True):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=kontrol)


def durum_yaz(kaynak: Path = Path("yayin"), mesaj: str = "yayın durumu güncellendi") -> str:
    if not kaynak.is_dir() or not any(kaynak.glob("*.json")):
        return "yazılacak durum yok"
    gecici = Path(tempfile.mkdtemp())
    var = _git("ls-remote", "--exit-code", "origin", DAL, kontrol=False).returncode == 0
    try:
        if var:
            _git("fetch", "-q", "origin", DAL)
            _git("worktree", "add", "-B", DAL, str(gecici), f"origin/{DAL}")
        else:
            _git("worktree", "add", "--detach", str(gecici))
            _git("checkout", "--orphan", DAL, cwd=gecici)
            _git("rm", "-rfq", ".", cwd=gecici)
        (gecici / "yayin").mkdir(exist_ok=True)
        for f in kaynak.glob("*.json"):
            shutil.copy2(f, gecici / "yayin" / f.name)
        _git("add", "yayin", cwd=gecici)
        if _git("diff", "--cached", "--quiet", cwd=gecici, kontrol=False).returncode == 0:
            return "değişiklik yok"
        _git("-c", "user.name=mini-dunya-bot", "-c", "user.email=actions@users.noreply.github.com",
             "commit", "-qm", f"{mesaj} [skip ci]", cwd=gecici)
        _git("push", "-q", "origin", f"HEAD:{DAL}", cwd=gecici)
        return f"{DAL} güncellendi"
    finally:
        _git("worktree", "remove", "--force", str(gecici), kontrol=False)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--durum-yaz" in argv:
        print(durum_yaz())
        return 0
    e = dict(os.environ)
    if "--gorev-dosyasi" in argv:
        g = json.loads(Path(argv[argv.index("--gorev-dosyasi") + 1]).read_text())
        e.update(GOREV=g["gorev"], KIMLIK=g.get("kimlik") or "", YAYIN_TARIHI=g.get("yayin_tarihi_saati") or "")
    r = isle(e["GOREV"], e.get("KIMLIK", ""), e.get("KURGU_SONUCU", ""), Path(e.get("CIKTI", "/tmp/otonom_cikti")),
             Path(e.get("IS", "/tmp/otonom_is")), e.get("YAYIN_TARIHI") or None)
    print(json.dumps({x: r.get(x) for x in ("durum", "neden", "url", "publishAt")}, ensure_ascii=False))
    return 0 if r["durum"] in ("yuklendi", "atlandi") else 1


if __name__ == "__main__":
    sys.exit(main())
