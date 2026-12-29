"""Anlatıcı ve diyalog sesleri (Gemini TTS, replik başına). Kullanım: GEMINI_API_KEY ortamda; python3 bilgi_topu/ses_v2.py CIKTI_KLASORU   Biten replik yeniden üretilmez; metin değişirse id.txt farkından anlaşılır."""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK + "/.."); os.chdir(KOK + "/..")
from pathlib import Path
from motor.uretim import seslendirme as S
C = os.path.abspath(sys.argv[1]) if os.path.isabs(sys.argv[1]) else sys.argv[1]; os.makedirs(C, exist_ok=True); M = json.load(open(KOK + "/metin_v2.json"))
KISI = {"anlatici": ("Sadaltager", "Türkçe, olgun ve merak uyandıran bir film anlatıcısı. Doğal bir insan gibi konuş, reklam sesi yapma, abartma. Cümle aralarında gerçek nefes ve duraksama bırak."),
        "elif": ("Sulafat", "Türkçe konuşan otuzlarında bir kadın, meteorolog. Bu bir film sahnesi, okuma değil: gündelik, içten, kısık sesle babasıyla konuşuyor. Tiyatro yapma."),
        "kemal": ("Algenib", "Türkçe konuşan altmışlarında, sesi hafif pürüzlü emekli bir vapur kaptanı. Bu bir film sahnesi, okuma değil: kızıyla yan yana, gündelik ve kısık sesle konuşuyor. Tiyatro yapma.")}


def uret(i):
    x = M[i]; w = f"{C}/{x['id']}.wav"; iz = f"{C}/{x['id']}.txt"; im = x["kim"] + "|" + x["ton"] + "|" + x["metin"]
    if os.path.exists(w) and os.path.exists(iz) and open(iz).read() == im: return x["id"], "vardı"
    ses, us = KISI[x["kim"]]; us += f" Bu cümlenin duygusu: {x['ton']}."
    if x["kim"] != "anlatici" and i and M[i - 1]["yer"][:4] == x["yer"][:4]: us += f" Az önce karşısındaki şunu dedi (bunu OKUMA): '{M[i - 1]['metin']}'"
    for d in range(6):
        try: m = S._gemini_istek(x["metin"], ses, us, Path(w + ".h.wav")); break
        except Exception as e: print("tekrar", x["id"], str(e)[:140], flush=True); time.sleep(12 * (d + 1))
    else: return x["id"], "OLMADI"
    r = "silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.04"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", w + ".h.wav", "-af", f"{r},areverse,{r},areverse,highpass=f=70,loudnorm=I=-18:TP=-2:LRA=9,aresample=48000", "-ac", "1", w], check=True); os.remove(w + ".h.wav"); open(iz, "w").write(im); return x["id"], m


with ThreadPoolExecutor(3) as h:
    for a in h.map(uret, range(len(M))): print(*a, flush=True)
def sn(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout or 0)
print("SURELER", " ".join(f"{x['id']}:{sn(C + '/' + x['id'] + '.wav'):.1f}" for x in M if os.path.exists(f"{C}/{x['id']}.wav")), flush=True)
try:      # kulak yerine geçen denetim: ses yazıya dökülür, metinle karşılaştırılır
    subprocess.run([sys.executable, "-m", "pip", "-q", "install", "faster-whisper"], check=True); from faster_whisper import WhisperModel; import difflib, re, numpy as np
    W = WhisperModel("small", device="cpu", compute_type="int8"); n = lambda s: re.sub(r"[^a-zçğıöşü ]", "", s.replace("İ", "i").replace("I", "ı").lower().replace("â", "a"))
    for x in M:
        t = " ".join(s.text for s in W.transcribe(np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", f"{C}/{x['id']}.wav", "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], capture_output=True).stdout, np.float32), language="tr")[0]); o = difflib.SequenceMatcher(None, n(x["metin"]), n(t)).ratio()
        if o < .85: print(f"BAK {x['id']} {o:.2f} | {x['metin']} | {t}", flush=True)
    print("DINLEME TAMAM", flush=True)
except Exception as e: print("dinleme yapılamadı", str(e)[:200])
