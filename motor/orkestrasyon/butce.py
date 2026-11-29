"""Faz-71 — Global haftalık bütçe kilidi (MINI_DUNYA_WEEKLY_BUDGET_TL, varsayılan 300 TL).

Shorts, uzun belgesel, araştırma, senaryo/onarım, AI görsel, ücretli ses (Chirp 3 HD / ElevenLabs), AI klip (Veo)
ve bütün tekrar/başarısız denemeler TEK haftalık havuzdan düşer. Sayaç maliyet fişinin (maliyet.Fis) kayıtlarından
beslenir, yani `maliyet_fisi.json` ile defter aynı sayıları taşır.

- Hafta: Europe/Istanbul saatiyle Pazartesi 00:00 başlar; anahtar ISO hafta "YYYY-Www". Defterdeki hafta güncel
  haftadan farklıysa sayaç kendiliğinden sıfırlanır (önceki haftanın toplamı 'onceki_hafta' olarak kalır).
- Defter: `butce_defteri.json` (BUTCE_DEFTERI ortam değişkeni; Actions'ta hafta anahtarlı Actions Cache'te taşınır).
  Her harcama kaydında diske yazılır (koşu yarıda ölse de o ana kadarki harcama kaybolmaz).
- Ön rezervasyon: üretim başlamadan tüm aşamaların tahmini maliyeti; harcanan + tahmin > limit ise hiç başlanmaz.
- Çağrı öncesi sert kilit: her ücretli çağrıdan hemen önce harcanan + uçuştaki + çağrı tahmini > limit ise çağrı
  GÖNDERİLMEZ (ButceKilidiAsildi). Paralel çağrılar uçuştaki tahminleri görür (iki iş parçacığı birlikte aşamaz).
- ButceKilidiAsildi bir BaseException'dır: aradaki `except Exception` blokları onu yutup üretime devam edemez.
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Istanbul")
LIMIT_DEGISKENI = "MINI_DUNYA_WEEKLY_BUDGET_TL"
VARSAYILAN_LIMIT_TL = 300.0
DURUM = "BUTCE_KILIDI_ASILDI"

# Ön rezervasyon tahmini (bir biçim için). LLM çağrı sayıları gözlenen tipik koşu: Shorts = sahne planı + 3 senaryo
# denemesi + 1 onarım; uzun = taslak + sahne planı + bölümler (deneme/onarım dahil) + bütün onarımı.
ON_TAHMIN = {
    "llm_cagri": {"shorts": 5, "uzun": 20},
    "llm_cagri_ortak": 1,                     # dinamik profil / görsel sorgusu
    "llm_girdi_token": 12_000, "llm_cikti_token": 6_000,
    "hd_karakter": {"shorts": 900, "uzun": 16_000},
    "klip_sn": 4,
}
# Tek LLM çağrısı tahmini (çağrı öncesi kilit): girdi ≈ istem karakteri / 3.5; çıktı (düşünme dahil) üst tahmini
CAGRI_CIKTI_TOKEN = 6_000


class ButceKilidiAsildi(BaseException):
    """Haftalık bütçe aşılacaktı: çağrı/üretim engellendi. BaseException → ara katmanlarda yutulmaz."""
    durum = DURUM

    def __init__(self, mesaj: str, asama: str, harcanan_tl: float, istenen_tl: float, limit_tl: float):
        super().__init__(mesaj)
        self.asama, self.harcanan_tl, self.istenen_tl, self.limit_tl = asama, harcanan_tl, istenen_tl, limit_tl


def limit_tl() -> float:
    e = os.environ.get(LIMIT_DEGISKENI)
    if e:
        return float(e)
    try:
        import yaml
        cfg = yaml.safe_load((Path(__file__).resolve().parents[2] / "config.yaml").read_text()) or {}
        return float(((cfg.get("butce") or {}).get("haftalik_limit_tl")) or VARSAYILAN_LIMIT_TL)
    except (OSError, ValueError, TypeError, ImportError):
        return VARSAYILAN_LIMIT_TL


def _yerel(an: datetime | None) -> datetime:
    an = an or datetime.now(timezone.utc)
    if an.tzinfo is None:
        an = an.replace(tzinfo=timezone.utc)
    return an.astimezone(TZ)


def hafta_anahtari(an: datetime | None = None) -> str:
    y, w, _ = _yerel(an).isocalendar()
    return f"{y}-W{w:02d}"


def hafta_baslangici(an: datetime | None = None) -> datetime:
    t = _yerel(an)
    return datetime(t.year, t.month, t.day, tzinfo=TZ) - timedelta(days=t.weekday())


def sifirlanma(an: datetime | None = None) -> datetime:
    return hafta_baslangici(an) + timedelta(days=7)


def defter_yolu() -> Path:
    e = os.environ.get("BUTCE_DEFTERI")
    if e:
        return Path(e)
    from motor import ayar
    return ayar.ONBELLEK / "butce" / "butce_defteri.json"


def _yeni_defter(an: datetime | None, lim: float, onceki: dict | None = None) -> dict:
    d = {"hafta": hafta_anahtari(an), "baslangic": hafta_baslangici(an).isoformat(),
         "sifirlanma": sifirlanma(an).isoformat(), "limit_tl": lim, "kosular": []}
    if onceki and onceki.get("hafta"):
        d["onceki_hafta"] = {"hafta": onceki["hafta"], "gercek_tl": round(_gercek(onceki), 2)}
    return d


def _gercek(d: dict) -> float:
    return sum(float(k.get("gercek_tl") or 0) for k in d.get("kosular") or [])


def defter_oku(yol: Path | None = None, an: datetime | None = None) -> dict:
    """Güncel haftanın defteri; hafta değiştiyse sıfırdan (önceki haftanın özeti korunur)."""
    yol = yol or defter_yolu()
    lim = limit_tl()
    try:
        d = json.loads(Path(yol).read_text())
    except (OSError, ValueError):
        d = None
    if not isinstance(d, dict) or d.get("hafta") != hafta_anahtari(an):
        return _yeni_defter(an, lim, d if isinstance(d, dict) else None)
    d["limit_tl"] = lim
    return d


def haftalik_ozet(d: dict) -> dict:
    lim = float(d["limit_tl"])
    gercek = _gercek(d)
    tahmini = sum(float(k.get("tahmini_tl") or 0) for k in d.get("kosular") or [])
    bic = {}
    for b in ("shorts", "uzun"):
        ks = [k for k in d.get("kosular") or [] if b in (k.get("bicimler") or [])]
        bic[b] = {"gercek_tl": round(sum(float((k.get("bicim_gercek_tl") or {}).get(b) or 0) for k in ks), 2),
                  "tahmini_tl": round(sum(float((k.get("bicim_tahmini_tl") or {}).get(b) or 0) for k in ks), 2),
                  "adet": sum(1 for k in ks if k.get("durum") == "tamam"),
                  "kosu": len(ks)}
    return {"hafta": d["hafta"], "limit_tl": round(lim, 2), "sifirlanma": d["sifirlanma"],
            "sifirlanma_metni": "Pazartesi 00:00 (Europe/Istanbul)",
            "haftalik_gercek_tl": round(gercek, 2), "haftalik_tahmini_tl": round(tahmini, 2),
            "kalan_tl": round(lim - gercek, 2), "shorts": bic["shorts"], "uzun": bic["uzun"],
            "kosu_sayisi": len(d.get("kosular") or []), "onceki_hafta": d.get("onceki_hafta")}


def markdown(o: dict) -> str:
    sf = o["sifirlanma"][:16].replace("T", " ")
    s = ["### Haftalık bütçe (ortak havuz)", "",
         "| alan | değer |", "|---|---:|",
         f"| Haftalık limit | {o['limit_tl']:.2f} TL |",
         f"| Sıfırlanma | {o['sifirlanma_metni']} — {sf} |",
         f"| Haftalık harcama — gerçekleşen | {o['haftalik_gercek_tl']:.2f} TL |",
         f"| Haftalık harcama — tahmini (rezervasyon) | {o['haftalik_tahmini_tl']:.2f} TL |",
         f"| Kalan bütçe | {o['kalan_tl']:.2f} TL |",
         f"| Shorts toplam (gerçek / tahmini) · adet | {o['shorts']['gercek_tl']:.2f} / {o['shorts']['tahmini_tl']:.2f} TL "
         f"· {o['shorts']['adet']} |",
         f"| Uzun belgesel toplam (gerçek / tahmini) · adet | {o['uzun']['gercek_tl']:.2f} / {o['uzun']['tahmini_tl']:.2f} TL "
         f"· {o['uzun']['adet']} |", "",
         f"_Hafta {o['hafta']}; adet = plan aşamasını tamamlayan koşu. Tutarlar tahmini liste fiyatıyla hesaplanır._", ""]
    return "\n".join(s)


class Kilit:
    """Bir koşunun bütçe oturumu: defteri okur, harcamayı maliyet fişinden anında günceller, çağrıları kilitler."""

    def __init__(self, kosu_id: str, mod: str, bicimler: list[str], yol: Path | None = None,
                 an=None, saat=time.time):
        self.yol = Path(yol or defter_yolu())
        self._an = an                       # testte sabit zaman
        self._kilit = threading.RLock()
        self.defter = defter_oku(self.yol, self._simdi())
        self.limit = float(self.defter["limit_tl"])
        self.diger_tl = _gercek(self.defter)   # bu haftanın önceki koşuları
        self.ucusta_tl = 0.0
        self.engellenen: list[dict] = []
        self.kosu = {"kosu_id": kosu_id, "mod": mod, "bicimler": list(bicimler), "durum": "suruyor",
                     "baslangic": datetime.fromtimestamp(saat(), timezone.utc).astimezone(TZ).isoformat(),
                     "tahmini_tl": 0.0, "gercek_tl": 0.0, "bicim_tahmini_tl": {}, "bicim_gercek_tl": {}}
        self.defter["kosular"].append(self.kosu)
        self.kaydet()

    def _simdi(self):
        return self._an() if callable(self._an) else self._an

    def kaydet(self) -> None:
        with self._kilit:
            self.yol.parent.mkdir(parents=True, exist_ok=True)
            gecici = self.yol.with_suffix(".tmp")
            gecici.write_text(json.dumps(self.defter, ensure_ascii=False, indent=1))
            gecici.replace(self.yol)

    def harcanan(self) -> float:
        return self.diger_tl + float(self.kosu["gercek_tl"])

    def _engelle(self, asama: str, istenen: float, neden: str):
        ek = self.harcanan() + self.ucusta_tl
        self.engellenen.append({"asama": asama, "istenen_tl": round(istenen, 4), "harcanan_tl": round(ek, 2)})
        self.kosu["engellenen"] = self.engellenen[-20:]
        self.kaydet()
        raise ButceKilidiAsildi(f"{DURUM}: {neden} — haftalık harcanan {ek:.2f} TL + {istenen:.2f} TL > limit "
                                f"{self.limit:.2f} TL (hafta {self.defter['hafta']})", asama, ek, istenen, self.limit)

    def rezerve(self, tahmini_tl: float, kalemler: dict, bicim_tahmini: dict | None = None) -> None:
        """Üretim başlamadan: tahmini toplam sığmıyorsa hiç başlanmaz (yarım video yok)."""
        with self._kilit:
            self.kosu.update(tahmini_tl=round(tahmini_tl, 2), tahmin_kalemleri=kalemler,
                             bicim_tahmini_tl={k: round(v, 2) for k, v in (bicim_tahmini or {}).items()})
            if self.harcanan() + tahmini_tl > self.limit + 1e-9:
                self.kosu["durum"] = DURUM
                self._engelle("rezervasyon", tahmini_tl, "ön rezervasyon sığmıyor; üretime başlanmadı")
            self.kaydet()

    def cagri_oncesi(self, tur: str, asama: str, tahmini_tl: float) -> None:
        with self._kilit:
            if self.harcanan() + self.ucusta_tl + tahmini_tl > self.limit + 1e-9:
                self._engelle(f"{tur}:{asama}", tahmini_tl, f"ücretli {tur} çağrısı engellendi")
            self.ucusta_tl += tahmini_tl

    def serbest(self, tahmini_tl: float) -> None:
        with self._kilit:
            self.ucusta_tl = max(0.0, self.ucusta_tl - tahmini_tl)

    def guncelle(self, ozet: dict, kayitlar: list[dict]) -> None:
        """Maliyet fişinden (anında) gerçekleşen harcama ve biçim payları."""
        with self._kilit:
            self.kosu["gercek_tl"] = round(float(ozet["toplam"]["tl"]), 4)
            self.kosu["bicim_gercek_tl"] = bicim_paylari(kayitlar, self.kosu["bicimler"], ozet["usd_try"])
            self.kaydet()

    def bitir(self, durum: str) -> None:
        with self._kilit:
            self.kosu["durum"] = durum
            self.kosu["bitis"] = datetime.now(timezone.utc).astimezone(TZ).isoformat()
            self.kaydet()

    def ozet(self) -> dict:
        with self._kilit:
            o = haftalik_ozet(self.defter)
        o["kosu"] = {"kosu_id": self.kosu["kosu_id"], "durum": self.kosu["durum"],
                     "tahmini_tl": self.kosu["tahmini_tl"], "gerceklesen_tl": round(self.kosu["gercek_tl"], 2),
                     "engellenen": self.engellenen[-20:]}
        return o


def bicim_paylari(kayitlar: list[dict], bicimler: list[str], kur: float) -> dict:
    """Biçim etiketli kayıtlar o biçime; etiketsiz (ortak: araştırma, profil) eşit bölünür."""
    from motor.orkestrasyon import maliyet
    out = {b: 0.0 for b in bicimler}
    for r in kayitlar:
        usd = maliyet.kayit_usd(r) or 0.0
        b = r.get("bicim")
        if b in out:
            out[b] += usd
        elif bicimler:
            for x in bicimler:
                out[x] += usd / len(bicimler)
    return {b: round(v * kur, 4) for b, v in out.items()}


_AKTIF: Kilit | None = None


def aktif() -> Kilit | None:
    return _AKTIF


def baslat(kosu_id: str, mod: str, bicimler: list[str], yol: Path | None = None, an=None) -> Kilit:
    """Koşunun bütçe oturumunu açar ve maliyet fişine bağlar (her kayıt → defter anında güncellenir)."""
    global _AKTIF
    from motor.orkestrasyon import maliyet
    _AKTIF = Kilit(kosu_id, mod, bicimler, yol, an)
    k = _AKTIF
    maliyet.aktif().dinleyici = lambda fis, kayit: (k.serbest(float(kayit.get("tahmini_tl") or 0.0)),
                                                    k.guncelle(fis.ozet(), fis.kayitlar))
    k.guncelle(maliyet.aktif().ozet(), maliyet.aktif().kayitlar)
    return k


def kapat() -> None:
    global _AKTIF
    from motor.orkestrasyon import maliyet
    _AKTIF = None
    maliyet.aktif().dinleyici = None


def cagri_oncesi(tur: str, asama: str, tahmini_usd: float) -> float:
    """Ücretli çağrıdan hemen önce. Dönüş: uçuşa ayrılan TL (kayıtla birlikte 'tahmini_tl' olarak geri verilir).
    Etkin oturum yoksa (birim testleri, doğrudan çağrılar) kilit uygulanmaz → 0."""
    k = _AKTIF
    if k is None:
        return 0.0
    from motor.orkestrasyon import maliyet
    tl = float(tahmini_usd) * maliyet.kur()
    k.cagri_oncesi(tur, asama, tl)
    return tl


# ------------------------------------------------------------------ ön rezervasyon

def on_tahmin(bicimler: list[str], gorsel_motoru: str, sahne: dict, hd_ses: dict | None = None,
              klip: dict | None = None, dil_sayisi: int = 1) -> tuple[float, dict, dict]:
    """(toplam TL, kalemler, biçim başına TL). Görsellerin tamamı YENİ varsayılır (önbellek isabeti bilinmez →
    muhafazakâr); önbellekten gelenler gerçekleşen maliyete 0 yazılır."""
    from motor.orkestrasyon import maliyet
    from motor.varlik import ai_gorsel
    kur = maliyet.kur()
    f = maliyet.metin_fiyati("gemini-3.7-flash")
    cagri_usd = ON_TAHMIN["llm_girdi_token"] / 1e6 * f["girdi"] + ON_TAHMIN["llm_cikti_token"] / 1e6 * f["cikti"]
    gorsel_usd = maliyet.gorsel_fiyati(ai_gorsel.modeller()[0]) or 0.0
    kalem, bic = {}, {}
    ortak = ON_TAHMIN["llm_cagri_ortak"] * cagri_usd
    kalem["arastirma_ve_profil_llm"] = ortak * kur
    for b in bicimler:
        llm = (ON_TAHMIN["llm_cagri"][b] + (dil_sayisi - 1)) * cagri_usd
        gor = (sahne.get(b, 0) * gorsel_usd) if gorsel_motoru == "sinematik" else 0.0
        hd = (hd_ses or {}).get(b)
        ses = (ON_TAHMIN["hd_karakter"][b] * maliyet.ses_fiyati(hd)) if hd else 0.0
        kl = ((klip or {}).get(b, 0) * ON_TAHMIN["klip_sn"] * maliyet.klip_fiyati()) if klip else 0.0
        kalem[f"{b}_senaryo_llm"] = llm * kur
        kalem[f"{b}_ai_gorsel"] = gor * kur
        if hd:
            kalem[f"{b}_hd_ses"] = ses * kur
        if kl:
            kalem[f"{b}_ai_klip"] = kl * kur
        bic[b] = (llm + gor + ses + kl + ortak / len(bicimler)) * kur
    kalem = {k: round(v, 2) for k, v in kalem.items()}
    return round(sum(bic.values()), 2), kalem, bic
