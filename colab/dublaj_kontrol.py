"""python3 colab/dublaj_kontrol.py METIN.json SES.m4a ARKA.wav  → İngilizce ses metinle tutuyor mu; anlatımı alınmış müzikte Türkçe konuşma kalmış mı"""
import difflib, json, re, subprocess, sys
import soundfile as sf
from faster_whisper import WhisperModel
D = json.load(open(sys.argv[1])); M = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=6)
def al(y, a, b, o):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", y, "-ac", "1", "-ar", "16000", o], check=True); return sf.read(o, dtype="float32")[0]
n = lambda s: re.sub(r"[^a-z ]", "", s.lower()).split()
k = []
for x in D["satir"]:
    t = " ".join(s.text for s in M.transcribe(al(sys.argv[2], x["bas"], x["son"], "/tmp/dk.wav"), language="en", beam_size=1)[0]); k.append((difflib.SequenceMatcher(None, n(x["metin"]), n(t)).ratio(), x["bas"], t))
k.sort(); print("ORTALAMA", round(sum(q[0] for q in k) / len(k), 3)); [print(round(a, 2), b, t[:110]) for a, b, t in k if a < .9 or re.search(r'\bbin\b', t.lower())]
kal = []
for x in D["satir"][::4]:
    for s in M.transcribe(al(sys.argv[3], x["bas"], x["son"], "/tmp/dk.wav"), language="tr", beam_size=1)[0]:
        if s.no_speech_prob < .5 and s.avg_logprob > -.8: kal.append((x["bas"], s.text[:60]))
print("KALAN_TURKCE", len(kal), kal[:6]); print("KONTROL_TAMAM")
