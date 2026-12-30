"""Tek kelimelik 'Uyudu.' repliğini net duyulana kadar yeniden alır; son yeni cümleleri de dinler. python3 bilgi_topu/d3a_dene.py SES_KLASORU"""
import json, os, re, subprocess, sys, shutil
from pathlib import Path
KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK + "/.."); os.chdir(KOK + "/..")
import numpy as np
from faster_whisper import WhisperModel
from motor.uretim import seslendirme as S
C = sys.argv[1]; M = {x["id"]: x for x in json.load(open("bilgi_topu/metin_v2.json"))}; W = WhisperModel("small", device="cpu", compute_type="int8")
def duy(f): return " ".join(s.text for s in W.transcribe(np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", f, "-af", "adelay=400,apad=pad_dur=0.6", "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], capture_output=True).stdout, np.float32), language="tr")[0]).strip()
for k in ("d3a", "n22", "n23", "n24", "n25", "n26", "n27", "n28", "n21"): print("DUY", k, "|", M[k]["metin"], "|", duy(f"{C}/{k}.wav"), flush=True)
r = "silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.04"
if "uyudu" not in duy(f"{C}/d3a.wav").lower():
    for i, us in enumerate(["Kısık sesle ama kelimenin her hecesini tam söyle: u-yu-du.", "Yavaş, yumuşak, son hece net duyulsun.", "Fısıltıya yakın değil, alçak ama anlaşılır.", "Rahatlamış, yorgun. Son hece uzunca kapanır.", "Sakin ve net.", "Tane tane, doğal."]):
        try: S._gemini_istek("Uyudu.", "Sulafat", "Türkçe konuşan otuzlarında bir kadın, uyuyan oğlunu babasına haber veriyor. " + us, Path("/tmp/d.wav"))
        except Exception as e: print("tekrar", str(e)[:120]); continue
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", "/tmp/d.wav", "-af", f"{r},areverse,{r},areverse,highpass=f=70,loudnorm=I=-18:TP=-2:LRA=9,aresample=48000", "-ac", "1", "/tmp/d2.wav"], check=True)
        t = duy("/tmp/d2.wav"); print("DENEME", i, t, flush=True)
        if "uyudu" in t.lower(): shutil.copy("/tmp/d2.wav", f"{C}/d3a.wav"); print("D3A SECILDI", i); break
