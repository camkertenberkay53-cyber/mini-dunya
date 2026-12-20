"""Faz-80 — anlatıcı sesi seçimi için örnekler: aynı paragraf birkaç Gemini TTS sesiyle ve mevcut Edge sesiyle.

python3 -m motor.studyo.ses_ornekleri --cikti /tmp/ses_ornekleri [--sesler Charon,Gacrux,...]
Çıktı: <ses>.mp3 dosyaları + ozet.json (hangi model, süre, hata). Seçilen ses config.yaml voices.anlatici.gemini'ye yazılır.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ORNEK = ("1514 yazında iki ordu Çaldıran ovasında karşı karşıya geldi. Bir yanda Yavuz Sultan Selim'in topları ve "
         "tüfekli yeniçerileri, öbür yanda Şah İsmail'in efsanevi Kızılbaş süvarisi vardı. Savaş birkaç saat sürdü; "
         "ama sonuçları yüzyıllar boyunca hissedilecekti.")
SESLER = ("Charon", "Gacrux", "Orus", "Algenib", "Sadaltager", "Iapetus", "Alnilam", "Schedar")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default="/tmp/ses_ornekleri")
    ap.add_argument("--sesler", default=",".join(SESLER))
    ap.add_argument("--metin", default=ORNEK)
    a = ap.parse_args(argv)
    from motor.uretim import seslendirme as s
    c = Path(a.cikti)
    c.mkdir(parents=True, exist_ok=True)
    ozet = {}
    for ses in [x.strip() for x in a.sesler.split(",") if x.strip()]:
        wav = c / f"gemini_{ses}.wav"
        try:
            model = s._gemini_istek(a.metin, ses, s.BELGESEL_USLUBU, wav)
            ozet[ses] = {"model": model}
        except Exception as e:   # noqa: BLE001 — bir sesin hatası diğerlerini durdurmaz; rapora yazılır
            ozet[ses] = {"hata": str(e)[:300]}
            continue
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "160k", str(wav.with_suffix(".mp3"))],
                       check=True)
        wav.unlink()
    try:   # karşılaştırma için mevcut ücretsiz ses
        r = s.olc([{"id": "E1", "metin": a.metin}], motor="edge", yedek=False)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", r["E1"]["wav"], "-b:a", "160k", str(c / "edge_AhmetNeural.mp3")],
                       check=True)
        ozet["edge_AhmetNeural"] = {"model": "edge"}
    except Exception as e:   # noqa: BLE001
        ozet["edge_AhmetNeural"] = {"hata": str(e)[:300]}
    (c / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1))
    print(json.dumps(ozet, ensure_ascii=False, indent=1))
    return 0 if any("model" in v and v["model"] != "edge" for v in ozet.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
