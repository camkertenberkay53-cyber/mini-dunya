"""Faz-72 — Cinematic Audio Director: katalogdaki yerel SFX'i Voice Director rollerine göre sahneye yerleştirir.

Yalnız yerel dosya + FFmpeg (çözme). Katalogda uygun ses yoksa o cümle için yerleşik (sentez) SFX aynen çalışır.
Anlatım (narration) dizisine HİÇ dokunulmaz; her şey alt katmana (müzik/ambiyans/SFX) eklenir ve kurgunun mevcut
konuşma ducking'i bütün alt katmana uygulanmaya devam eder.

Rol → kategori (Voice Director 'ses.rol' + ses_yonetmeni.sahne_tipi):
  hook      hook_impact (sahne başında, kontrollü) + kısa riser (sonraki sahneye geçişte)
  gerilim   tension_drone (sahne boyunca, düşük, uzun fade)
  aksiyon   battle_clash (+ march_ambient: at/ordu ambiyansı)
  kirilma   alt katman 350–500 ms duck + break_hit (tepe noktası olay anına hizalı) → müzik geri gelir.
            Yalnız gerçek kırılmada (rol 'kirilma' + dönüm/kayıp), Shorts'ta en çok bir kez; break_hit yoksa Voice
            Director'ın dramatik sessizliği (Faz-70) aynen kalır.
  final     outro_ambient (düşük) + alt katman sadeleşir
  harita    general_whoosh (sahne geçişinde)
Güvenlik: her efekt tepe değeri düzeyine ölçeklenir + fade; anlatımla çakışan bölümde efekt anlatımın en az
'sfx_anlatim_payi_db' altına çekilir; aynı dosya videoda arka arkaya kullanılmaz; bozuk/desteklenmeyen dosya atlanır
(sıradaki aday ya da yerleşik ses)."""
from __future__ import annotations

import subprocess

import numpy as np

SURUM = "sinematik-ses-1"
AMBIYANS = ("tension_drone", "march_ambient", "outro_ambient")
# Faz-73: tarihî/savaş finalinde neşeli doğa sesi yok; düşük frekanslı rüzgâr/atmosfer tercih edilir
OUTRO_HARIC = ("bird", "birds", "chirp", "chirping", "kus", "kuslar", "civilti", "songbird", "forest", "spring",
               "summer", "happy", "cheerful", "meadow", "cricket", "crickets")
OUTRO_TERCIH = ("wind", "ruzgar", "atmosphere", "atmosfer", "drone", "low", "dark", "deep", "rumble", "dusk")
OUTRO_EN_COK_TIZ = 0.35   # 2 kHz üstü enerji payı bundan fazlaysa (kuş/cırcır) outro olarak kullanılmaz


def tiz_payi(y: np.ndarray, sr: int) -> float:
    """2 kHz üstü enerji payı (0–1): kuş cıvıltısı ~0.99, rüzgâr/atmosfer < 0.05."""
    x = y[: min(len(y), sr * 20)]
    if len(x) < 64:
        return 0.0
    X = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / sr)
    return float(X[f > 2000].sum() / (X.sum() + 1e-12))
VARSAYILAN_DUZEY = {"hook_impact": -16, "riser": -24, "tension_drone": -30, "battle_clash": -19, "march_ambient": -30,
                    "break_hit": -14, "outro_ambient": -31, "general_whoosh": -25}


class SesYukleHatasi(Exception):
    pass


_ONB: dict = {}


def yukle(yol, sr: int) -> np.ndarray:
    """Herhangi bir biçim/örnekleme/kanal → mono float32 @sr (FFmpeg). Bozuk dosya → SesYukleHatasi."""
    k = (str(yol), sr)
    if k in _ONB:
        return _ONB[k]
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(yol), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, timeout=120)
    y = np.frombuffer(p.stdout, np.float32).copy() if p.returncode == 0 else np.zeros(0, np.float32)
    if p.returncode != 0 or len(y) < sr // 50 or not np.isfinite(y).all() or float(np.abs(y).max()) < 1e-5:
        raise SesYukleHatasi(f"{getattr(yol, 'name', yol)}: okunamadı/boş ({(p.stderr or b'').decode(errors='replace')[-120:]})")
    _ONB[k] = y
    return y


def _fade(y: np.ndarray, sr: int, sn: float) -> np.ndarray:
    f = min(int(sn * sr), len(y) // 2)
    if f > 1:
        y = y.copy()
        y[:f] *= np.linspace(0, 1, f, dtype=np.float32)
        y[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return y


def _hazirla(y: np.ndarray, sr: int, en_cok_sn: float, duzey_db: float, fade_sn: float) -> np.ndarray:
    y = y[: max(1, int(en_cok_sn * sr))]
    y = y / (float(np.abs(y).max()) + 1e-9) * (10 ** (duzey_db / 20))
    return _fade(y.astype(np.float32), sr, fade_sn)


def anlatim_payi(y: np.ndarray, b: int, anlatim: np.ndarray | None, sr: int, pay_db: float) -> np.ndarray:
    """Anlatımla çakışan bölümde efekt RMS'i anlatım RMS'inin pay_db altına çekilir (yumuşatılmış kazanç)."""
    if anlatim is None or not len(y):
        return y
    n = min(len(y), max(0, len(anlatim) - b))
    if n <= 0:
        return y
    pen = max(1, int(0.05 * sr))
    k = np.ones(pen, np.float32) / pen
    a = np.sqrt(np.convolve(anlatim[b:b + n] ** 2, k, "same"))
    e = np.sqrt(np.convolve(y[:n] ** 2, k, "same")) + 1e-9
    hedef = a * 10 ** (-pay_db / 20)
    kaz = np.where(a > 0.01, np.minimum(1.0, hedef / e), 1.0).astype(np.float32)
    h = np.hanning(max(3, int(0.1 * sr)))
    kaz = np.convolve(np.pad(kaz, len(h), mode="edge"), h / h.sum(), "same")[len(h):-len(h)]   # uçta sıfır dolgu yok
    out = y.copy()
    out[:n] *= np.clip(kaz, 0, 1)
    return out


def _ekle(alt: np.ndarray, y: np.ndarray, b: int) -> int:
    if b < 0:
        y, b = y[-b:], 0
    m = max(0, min(len(y), len(alt) - b))
    if m:
        alt[b:b + m] += y[:m]
    return m


def _savas(c: dict) -> bool:
    from motor.studyo import gorsel_efekt
    return gorsel_efekt.savas_mi(c)


def gercek_kirilma(c: dict, senaryo: dict) -> bool:
    from motor.uretim import ses_yonetmeni
    if (c.get("ses") or {}).get("rol") != "kirilma" or c["id"] in (senaryo.get("kanca"), senaryo.get("final")):
        return False
    m = (c.get("metin") or "").lower()
    return c.get("amac") == "donum" or any(k in m for k in ses_yonetmeni.KAYIP)


class Yonetmen:
    def __init__(self, plan: dict, senaryo: dict, sr: int, secici, ayar_: dict):
        self.plan, self.sen, self.sr, self.secici = plan, senaryo, sr, secici
        self.ayar = ayar_ or {}
        self.duzey = dict(VARSAYILAN_DUZEY, **(self.ayar.get("duzey_db") or {}))
        self.fade = float(self.ayar.get("fade_sn", 0.12))
        self.cz = {z["cumle"]: z for z in plan["ses"]["cizelge"]}
        self.rapor: list[dict] = []
        self.yedek: list[dict] = []

    def _sec_yukle(self, kat: str, anahtar: str, sure: float | None = None):
        """Uygun ilk okunabilir dosya (bozuk olan atlanır, raporlanır). outro_ambient: adı ya da tizliği neşeli doğa
        sesi olan (kuş/cırcır) aday elenir, rüzgâr/atmosfer adı taşıyan önce gelir."""
        from motor.studyo import varlik_katalogu as vk
        ek = {"haric": OUTRO_HARIC, "tercih": OUTRO_TERCIH} if kat == "outro_ambient" else {}
        for d in range(4):
            k = self.secici.ses(kat, f"{anahtar}#{d}", sure, **ek)
            if k is None:
                return None, None
            try:
                y = yukle(vk.tam_yol(k), self.sr)
            except (SesYukleHatasi, OSError, subprocess.SubprocessError) as e:
                self.yedek.append({"kategori": kat, "dosya": k.get("ad"), "neden": str(e)[:160]})
                k["gecerli"] = False
                continue
            if kat == "outro_ambient" and tiz_payi(y, self.sr) > OUTRO_EN_COK_TIZ:
                self.yedek.append({"kategori": kat, "dosya": k.get("ad"),
                                   "neden": f"tiz/neşeli ambiyans (2 kHz üstü %{tiz_payi(y, self.sr) * 100:.0f}) — finale uygun değil"})
                k["gecerli"] = False
                continue
            return k, y
        return None, None

    def _yerlestir(self, alt, anlatim, c_id, kat, t, en_cok, ambiyans=False, anahtar=""):
        k, y = self._sec_yukle(kat, f"{c_id}:{kat}{anahtar}", en_cok)
        if k is None:
            return False
        y = _hazirla(y, self.sr, en_cok, float(self.duzey[kat]), self.fade * (4 if ambiyans else 1))
        b = int(round(t * self.sr))
        y = anlatim_payi(y, max(b, 0), anlatim, self.sr, float(self.ayar.get("sfx_anlatim_payi_db", 12)))
        m = _ekle(alt, y, b)
        self.rapor.append({"cumle": c_id, "kategori": kat, "dosya": k["ad"], "bas_sn": round(max(t, 0), 3),
                           "sure_sn": round(m / self.sr, 3), "duzey_db": self.duzey[kat]})
        return True

    def uygula(self, alt: np.ndarray, anlatim: np.ndarray | None) -> set:
        """Kırılma dışındaki sahne sesleri. Dönüş: katalogla karşılanan cümleler (yerleşik SFX bunlarda atlanır)."""
        from motor.uretim import ses_yonetmeni
        kapsanan = set()
        cs = self.sen.get("cumleler") or []
        for c in cs:
            z = self.cz.get(c["id"])
            if not z or not isinstance(c.get("ses"), dict):
                continue
            bas, son = float(z["goruntu_bas_sn"]), float(z["goruntu_son_sn"])
            uz = max(0.3, son - bas)
            rol, tip = c["ses"].get("rol"), ses_yonetmeni.sahne_tipi(c)   # tip: 'kirilma' ayrı adımda
            if rol == "hook":
                if self._yerlestir(alt, anlatim, c["id"], "hook_impact", bas + 0.02, min(3.0, uz)):
                    kapsanan.add(c["id"])
                r_uz = min(2.5, uz / 2)
                self._yerlestir(alt, anlatim, c["id"], "riser", son - r_uz, r_uz)
            elif rol == "final":
                # sonuç: alt katman sadeleşir (rampalı) + düşük outro ambiyansı. Katalogda outro yoksa hiçbir şey
                # değişmez (yerleşik davranış aynen).
                sade = alt.copy()
                gk = float(self.ayar.get("final_alt_kazanc", 0.75))
                a, b = int(bas * self.sr), min(len(alt), int(son * self.sr))
                if b > a:
                    rmp = min(int(0.5 * self.sr), (b - a) // 2)
                    z_ = np.full(b - a, gk, np.float32)
                    if rmp:
                        z_[:rmp] = np.linspace(1, gk, rmp)
                    sade[a:b] *= z_
                    sade[b:] *= gk
                if self._yerlestir(sade, anlatim, c["id"], "outro_ambient", bas, uz + 1.0, ambiyans=True):
                    alt[:] = sade
                    kapsanan.add(c["id"])
            elif tip == "kirilma":
                continue   # kirilma() ayrı ve en son
            elif _savas(c):   # çatışma içeriği (süvari/kılıç/top); yalnız 'gerilim' rolü drone'a gider
                ok = self._yerlestir(alt, anlatim, c["id"], "battle_clash", bas + 0.1, min(uz, 6.0))
                self._yerlestir(alt, anlatim, c["id"], "march_ambient", bas, uz, ambiyans=True)
                if ok:
                    kapsanan.add(c["id"])
            elif rol == "gerilim":
                if self._yerlestir(alt, anlatim, c["id"], "tension_drone", bas, uz, ambiyans=True):
                    kapsanan.add(c["id"])
            elif (c.get("niyet") or {}).get("tur") == "harita":
                if self._yerlestir(alt, anlatim, c["id"], "general_whoosh", max(0.0, bas - 0.15), 0.9):
                    kapsanan.add(c["id"])
        return kapsanan

    def kirilma(self, alt: np.ndarray) -> dict | None:
        """Kırılma cümlesinin başladığı anda alt katman 350–500 ms duck + break_hit (tepe olay anında); anlatım
        dokunulmaz. Uygun kırılma ya da break_hit yoksa None (Voice Director'ın dramatik sessizliği kullanılır)."""
        aday = [c for c in self.sen.get("cumleler") or [] if gercek_kirilma(c, self.sen) and c["id"] in self.cz]
        en_cok = 1 if self.plan.get("format", "shorts") != "uzun" else 3
        if not aday:
            return None
        sonuc = []
        for c in aday[:en_cok]:
            k, y = self._sec_yukle("break_hit", f"{c['id']}:break")
            if k is None:
                return None if not sonuc else sonuc[0]
            t0 = float(self.cz[c["id"]]["ses_bas_sn"])
            duck = min(0.5, max(0.35, float(self.ayar.get("kirilma_duck_ms", 450)) / 1000))
            kaz = float(self.ayar.get("kirilma_duck_kazanc", 0.06))
            sr = self.sr
            a, b = int(t0 * sr), min(len(alt), int((t0 + duck) * sr))
            ini, cik = int(0.03 * sr), int(0.15 * sr)
            zarf = np.ones(len(alt), np.float32)
            a0 = max(0, a - ini)
            zarf[a0:a] = np.linspace(1, kaz, a - a0)
            zarf[a:b] = kaz
            b1 = min(len(alt), b + cik)
            zarf[b:b1] = np.linspace(kaz, 1, b1 - b)
            alt *= zarf
            y = _hazirla(y, sr, 4.0, float(self.duzey["break_hit"]), 0.0)
            y = _fade(y, sr, 0.005)                                          # tıkırtısız uçlar, atak korunur
            tepe = int(np.argmax(np.abs(y[: int(0.5 * sr)])))
            _ekle(alt, y, a - tepe)                                          # tepe olay anına hizalı (duck'tan sonra)
            sonuc.append({"cumle": c["id"], "olay_sn": round(t0, 3), "darbe_tepe_sn": round(a / sr, 3),
                          "duck": {"bas_sn": round(a / sr, 3), "son_sn": round(b / sr, 3), "kazanc": kaz,
                                   "geri_donus_sn": round(b1 / sr, 3)}, "dosya": k["ad"]})
            self.rapor.append({"cumle": c["id"], "kategori": "break_hit", "dosya": k["ad"], "bas_sn": round(t0, 3)})
        return sonuc[0] if len(sonuc) == 1 else {"kirilmalar": sonuc}
