"""Faz-68 — haftalık yayın kuyruğu yöneticisi (yayin_takvimi.yaml + yayin/durum.json).

Takvim insan tarafından düzenlenir; durum (bekliyor → uretilen → yuklendi | hata) bot tarafından ayrı bir JSON'da
tutulur (workflow 'yayin-durumu' dalına yazar; main'e otomatik commit yok). Sıradaki görev: durumu 'bekliyor' (ya da
deneme hakkı kalmış 'hata') olan, yayın saati üretim ön süresi içinde ya da geçmiş, EN ERKEN yayın saatli görev.

python3 -m motor.studyo.kuyruk_yoneticisi denetle [--takvim yayin_takvimi.yaml]
python3 -m motor.studyo.kuyruk_yoneticisi siradaki [--durum yayin/durum.json] [--simdi ISO]   (GITHUB_OUTPUT'a yazar)
python3 -m motor.studyo.kuyruk_yoneticisi guncelle --kimlik K --yeni-durum uretilen|yuklendi|hata [--ek JSON]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

DURUMLAR = ("bekliyor", "uretilen", "yuklendi", "hata")
GECISLER = {"bekliyor": {"uretilen", "hata"}, "uretilen": {"uretilen", "yuklendi", "hata"}, "hata": {"bekliyor", "uretilen", "hata"},
            "yuklendi": set()}
MODLAR = ("shorts", "uzun")
DILLER = ("tr", "en", "es", "ar")
EN_COK_DENEME = 3


class KuyrukHatasi(Exception):
    pass


def takvim_oku(yol: Path) -> dict:
    t = yaml.safe_load(Path(yol).read_text(encoding="utf-8")) or {}
    h = takvim_denetle(t)
    if h:
        raise KuyrukHatasi("; ".join(h))
    return t


def takvim_denetle(t: dict) -> list[str]:
    h, gor = [], set()
    for i, g in enumerate(t.get("gorevler") or []):
        ad = g.get("kimlik") or f"#{i + 1}"
        if not g.get("kimlik"):
            h.append(f"{ad}: kimlik yok")
        elif g["kimlik"] in gor:
            h.append(f"{ad}: kimlik tekrar ediyor")
        gor.add(g.get("kimlik"))
        if not str(g.get("konu") or "").strip():
            h.append(f"{ad}: konu boş")
        if g.get("mod") not in MODLAR:
            h.append(f"{ad}: mod {g.get('mod')!r} (geçerli: {', '.join(MODLAR)})")
        try:
            if datetime.fromisoformat(str(g.get("yayin_tarihi_saati"))).tzinfo is None:
                h.append(f"{ad}: yayin_tarihi_saati saat dilimi içermeli (ör. +03:00)")
        except ValueError:
            h.append(f"{ad}: yayin_tarihi_saati ISO 8601 değil ({g.get('yayin_tarihi_saati')!r})")
        d = g.get("diller", ["tr"])
        if not isinstance(d, list) or not d or "tr" not in d or any(x not in DILLER for x in d):
            h.append(f"{ad}: diller {d!r} (tr zorunlu; geçerli: {', '.join(DILLER)})")
        if g.get("durum", "bekliyor") not in DURUMLAR:
            h.append(f"{ad}: durum {g.get('durum')!r}")
    return h


def haftalik_ozet(t: dict) -> dict:
    """ISO haftası → {shorts, uzun}; plana göre eksik/fazla uyarıları."""
    plan = t.get("hafta_plani") or {"shorts": 7, "uzun": 2}
    haftalar: dict[str, dict] = {}
    for g in t.get("gorevler") or []:
        y, w, _ = datetime.fromisoformat(g["yayin_tarihi_saati"]).isocalendar()
        haftalar.setdefault(f"{y}-H{w:02d}", {"shorts": 0, "uzun": 0})[g["mod"]] += 1
    uyari = [f"{h}: {m} {n}/{plan[m]}" for h, x in sorted(haftalar.items()) for m, n in x.items() if n != plan.get(m)]
    return {"plan": plan, "haftalar": haftalar, "uyarilar": uyari}


def durum_oku(yol: Path) -> dict:
    p = Path(yol)
    return json.loads(p.read_text()) if p.exists() else {}


def birlestir(t: dict, durum: dict) -> list[dict]:
    out = []
    for g in t.get("gorevler") or []:
        d = durum.get(g["kimlik"], {})
        out.append({"diller": ["tr"], "gorsel_motoru": "sinematik", **g, **d,
                    "durum": d.get("durum", g.get("durum", "bekliyor")), "deneme": d.get("deneme", 0)})
    return out


def siradaki(t: dict, durum: dict, simdi: datetime | None = None) -> dict | None:
    simdi = simdi or datetime.now(timezone.utc)
    on = timedelta(hours=float(t.get("uretim_on_suresi_saat", 30)))
    aday = [g for g in birlestir(t, durum)
            if (g["durum"] == "bekliyor" or (g["durum"] == "hata" and g["deneme"] < EN_COK_DENEME))
            and datetime.fromisoformat(g["yayin_tarihi_saati"]) - simdi <= on]
    aday.sort(key=lambda g: (datetime.fromisoformat(g["yayin_tarihi_saati"]), g["kimlik"]))
    return aday[0] if aday else None


def guncelle(yol: Path, kimlik: str, yeni: str, ek: dict | None = None, simdi: datetime | None = None) -> dict:
    if yeni not in DURUMLAR:
        raise KuyrukHatasi(f"bilinmeyen durum {yeni!r}")
    d = durum_oku(yol)
    eski = d.get(kimlik, {}).get("durum", "bekliyor")
    if yeni not in GECISLER[eski]:
        raise KuyrukHatasi(f"{kimlik}: '{eski}' → '{yeni}' geçişi geçersiz")
    k = dict(d.get(kimlik, {}), **(ek or {}), durum=yeni,
             guncelleme=(simdi or datetime.now(timezone.utc)).isoformat(timespec="seconds"))
    if yeni == "hata":
        k["deneme"] = int(k.get("deneme", 0)) + 1
    d[kimlik] = k
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    Path(yol).write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return k


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=("denetle", "siradaki", "guncelle"))
    ap.add_argument("--takvim", default="yayin_takvimi.yaml")
    ap.add_argument("--durum", default="yayin/durum.json")
    ap.add_argument("--simdi")
    ap.add_argument("--kimlik")
    ap.add_argument("--yeni-durum")
    ap.add_argument("--ek", default="{}")
    a = ap.parse_args(argv)
    simdi = datetime.fromisoformat(a.simdi) if a.simdi else None
    try:
        if a.komut == "denetle":
            t = takvim_oku(Path(a.takvim))
            o = haftalik_ozet(t)
            print(json.dumps(o, ensure_ascii=False, indent=1))
            return 0
        if a.komut == "siradaki":
            g = siradaki(takvim_oku(Path(a.takvim)), durum_oku(Path(a.durum)), simdi)
            print(json.dumps(g, ensure_ascii=False))
            gh = os.environ.get("GITHUB_OUTPUT")
            if gh:
                with open(gh, "a") as f:
                    f.write(f"var={'true' if g else 'false'}\n")
                    if g:
                        f.write(f"kimlik={g['kimlik']}\nkonu={g['konu']}\nmod={g['mod']}\n"
                                f"yayin_tarihi_saati={g['yayin_tarihi_saati']}\ndiller={','.join(g['diller'])}\n"
                                f"gorsel_motoru={g.get('gorsel_motoru', 'sinematik')}\n")
            return 0
        if not (a.kimlik and a.yeni_durum):
            raise KuyrukHatasi("--kimlik ve --yeni-durum gerekli")
        print(json.dumps(guncelle(Path(a.durum), a.kimlik, a.yeni_durum, json.loads(a.ek), simdi), ensure_ascii=False))
        return 0
    except KuyrukHatasi as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
