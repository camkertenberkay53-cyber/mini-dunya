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
import re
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


def _havuz(havuz_yolu: Path | None = None) -> dict:
    return kq.havuz_oku(havuz_yolu or Path(os.environ.get("KONU_HAVUZU") or "konu_havuzu.yaml"))


def _seri(kimlik: str, havuz: dict) -> dict | None:
    """Görevin serisi (Faz-122). Türev Shorts ('t2-<uzun slug>') kendi uzun videosunun serisinde sayılır."""
    slug = kimlik[13:] if len(kimlik) > 13 else ""
    m = re.match(r"t\d+-(.+)", slug)
    if not m and not kimlik.startswith("u-"):   # havuzdan sıradan Shorts seriye girmez (seri = uzunlar + türevleri)
        return None
    if m:
        return next((kq.seri_bul(havuz, k) for _, ks in kq.seriler(havuz) for k in ks
                     if kq._slug(k).startswith(m.group(1))), None)
    return kq.seri_bul(havuz, slug) if slug else None


def oynatma_listeleri(bicim: str, kimlik: str, havuz_yolu: Path | None = None) -> list[str]:
    """Biçim listesi + (varsa) temanın listesi (konu_havuzu.yaml → oynatma_listesi) + (varsa) serinin listesi."""
    adlar = [_kanal_listeleri().get(bicim) or BICIM_LISTESI.get(bicim, BICIM_LISTESI["shorts"])]
    try:
        havuz = _havuz(havuz_yolu)
        tema = kq.kategori(havuz, bicim, kimlik[13:]) if len(kimlik) > 13 else None
        ek = (havuz.get("oynatma_listesi") or {}).get(tema)
        if ek and ek not in adlar:
            adlar.append(ek)
        seri = _seri(kimlik, havuz)
        if seri and seri["ad"] not in adlar:
            adlar.append(seri["ad"])
    except Exception:   # noqa: BLE001
        pass
    return adlar


def _seri_adlari() -> set:
    try:
        return {ad for ad, _ in kq.seriler(_havuz())}
    except Exception:   # noqa: BLE001
        return set()


def seri_metni(gorev: str, durum: dict, havuz_yolu: Path | None = None) -> str:
    """Faz-122: açıklamaya seri satırı — 'Seri: X (2/5)' + yayındaki önceki bölümün bağlantısı."""
    try:
        havuz = _havuz(havuz_yolu)
        seri = _seri(gorev, havuz)
    except Exception:   # noqa: BLE001
        return ""
    if not seri:
        return ""
    satir = [f"📚 {seri['ad']} serisi ({seri['no']}/{seri['toplam']})"]
    if seri["no"] > 1 and not re.match(r"t\d+-", gorev[13:]):
        onceki = kq._slug(seri["konular"][seri["no"] - 2])
        url = next((v.get("url") for k, v in durum.items() if k.startswith("u-") and k[13:] == onceki
                    and v.get("durum") == "yuklendi" and v.get("url")), None)
        if url:
            satir.append(f"◀ Önceki bölüm: {url}")
    return "\n".join(satir)


def turev_acilari(sen: dict, en_cok: int = 4) -> list[dict]:
    """Uzun belgeselin Shorts'a dönüşecek açıları: giriş dışındaki bölümler (ad + özet), en çok en_cok."""
    b = [x for x in sen.get("bolumler") or [] if str(x.get("no")) != "1" and x.get("ad")]
    return [{"ad": x["ad"], "ozet": x.get("ozet") or ""} for x in b[:en_cok]]


def turev_yaz(gorev: str, is_: Path, durum_yolu: Path) -> int:
    """Faz-122: yüklenen uzun belgeselin araştırması + bölüm açıları durum dalına (yayin/turev_<görev>.json);
    kuyruk bunlardan Shorts üretir (araştırma yeniden yapılmaz). Dönüş: açı sayısı."""
    try:
        sen = json.loads((is_ / "anlatim_senaryo.json").read_text())
        ara = json.loads((is_ / "arastirma.json").read_text())
        konu = json.loads((is_ / "konu.json").read_text()) if (is_ / "konu.json").exists() else {}
    except (OSError, ValueError):
        return 0
    acilar = turev_acilari(sen)
    if not acilar:
        return 0
    yol = Path(durum_yolu).parent / f"turev_{gorev}.json"
    yol.write_text(json.dumps({"konu": konu.get("konu") or sen.get("baslik") or gorev, "baslik": sen.get("baslik"),
                               "acilar": acilar, "arastirma": ara}, ensure_ascii=False))
    return len(acilar)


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


KARE_IZI_TUT = 30   # Faz-138: kare izleri yalnız son 30 videoda tutulur (durum dosyası şişmesin)


def kare_izi_budama(durum_yolu: Path, tut: int = KARE_IZI_TUT) -> None:
    d = kq.durum_oku(durum_yolu) if Path(durum_yolu).exists() else {}
    izli = sorted((k for k, v in d.items() if isinstance(v, dict) and v.get("kare_izi")),
                  key=lambda k: str(d[k].get("guncelleme")))
    if len(izli) <= tut:
        return
    for k in izli[:-tut]:
        d[k].pop("kare_izi", None)
    Path(durum_yolu).write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def isle(gorev: str, kimlik: str, kurgu_sonucu: str, cikti: Path, is_kok: Path, yayin_tarihi: str | None,
         durum_yolu: Path = DURUM, yukle=None) -> dict:
    yukle = yukle or yt.yukle
    rapor_yolu = cikti / f"otonom_kurgu_{kimlik}.json"
    kg = next((p for p in (cikti / "video" / "kalite_gecmisi.json", cikti / "kalite_gecmisi.json") if p.is_file()), None)
    if kg:   # Faz-69: teknik kalite geçmişi de durum dalına (durum_yaz yayin/*.json yazar)
        Path(durum_yolu).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(kg, Path(durum_yolu).parent / "kalite_gecmisi.json")
    if not rapor_yolu.exists():   # Faz-129: üretim düşünce kimlik çıktısı boş gelebiliyor; raporu adından bul
        bulunan = sorted(Path(cikti).glob("otonom_kurgu_*.json"))
        if len(bulunan) == 1:
            rapor_yolu = bulunan[0]
    if kurgu_sonucu != "success" or not rapor_yolu.exists():
        neden = f"kurgu: {kurgu_sonucu}; rapor {'var' if rapor_yolu.exists() else 'yok'}"
        ek = {}
        try:   # Faz-83: üretim raporundaki hata nedeni (ör. Gemini bakiyesi) uyarıda görünsün
            r = json.loads(rapor_yolu.read_text()) if rapor_yolu.exists() else {}
            neden = f"{neden}: {r['hata']}" if r.get("hata") else neden
            tl = float((r.get("maliyet") or {}).get("tl") or 0)
            if tl:   # Faz-129: başarısız koşunun parası da kayda geçer (rapor gerçek harcamayı göstersin)
                eski = float(kq.durum_oku(Path(durum_yolu)).get(gorev, {}).get("bosa_tl") or 0)
                ek["bosa_tl"] = round(eski + tl, 2)
        except (ValueError, TypeError):
            pass
        k = kq.guncelle(durum_yolu, gorev, "hata", {"neden": neden[:400], "kimlik": kimlik, **ek})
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
                                                 "gercek_konu": k.get("konu"), "gundem": k.get("gundem"),
                                                 # Faz-135: görsel hafıza (sahne jetonları) + harita teması
                                                 "gorsel_imza": k.get("gorsel_imza"), "tema": k.get("tema"),
                                                 # Faz-138: görsel hafıza 2.0 + özgünlük puanı
                                                 "gorsel_kimlik": k.get("gorsel_kimlik"), "kare_izi": k.get("kare_izi"),
                                                 "ozgunluk_puani": (k.get("ozgunluk") or {}).get("puan"),
                                                 "gorsel_birlesim": k.get("gorsel_birlesim")})   # Faz-139
    kare_izi_budama(Path(durum_yolu))
    konu = json.loads((is_ / "konu.json").read_text()) if (is_ / "konu.json").exists() else {}
    if gorev.startswith("s-"):   # Faz-92: Shorts açıklamasında yayındaki en son uzun videoya bağlantı
        os.environ["ILGILI_UZUN_URL"] = son_uzun_url(kq.durum_oku(Path(durum_yolu)))
        m = re.match(r"t\d+-(.+)", gorev[13:])
        if m:   # Faz-122: türev Shorts kendi uzun belgeseline bağlanır
            du = kq.durum_oku(Path(durum_yolu))
            url = next((v.get("url") for k, v in du.items() if k.startswith("u-") and k[13:].startswith(m.group(1))
                        and v.get("url")), None)
            if url:
                os.environ["ILGILI_UZUN_URL"] = url
    os.environ["SERI_METNI"] = seri_metni(gorev, kq.durum_oku(Path(durum_yolu)))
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
            y["oynatma_listeleri"] = yt.listelere_ekle(y["video_id"], listeler, olustur=_seri_adlari())
        except Exception as e:   # noqa: BLE001
            y["oynatma_listeleri"] = f"hata: {str(e)[:200]}"
        (cikti / "youtube_yukleme.json").write_text(json.dumps(y, ensure_ascii=False, indent=1))
        ek = {}
        if gorev.startswith("u-") and k.get("tarz") != "dunya":   # Faz-122: Tarih Sahnesi uzunu → Shorts türevleri
            try:
                ek["turev"] = turev_yaz(gorev, is_, Path(durum_yolu))
            except Exception as e:   # noqa: BLE001 — türev yazılamazsa yükleme bozulmaz
                y["turev_hatasi"] = str(e)[:200]
        kq.guncelle(durum_yolu, gorev, "yuklendi", {**{x: y.get(x) for x in ("video_id", "url", "publishAt", "gizlilik")},
                                                     **ek})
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
